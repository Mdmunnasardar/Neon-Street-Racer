"""Premium procedural supercar for Neon Street Racer (no external assets needed).

What is different from a "box car":
  * ONE continuous body shell lofted from ~75 cross-sections.  Every section is a smooth
    spline (flat floor -> rounded sills -> shoulder -> tumblehome -> windshield/roof), so
    hood, fenders, greenhouse and rear deck flow into each other like real bodywork.
  * Real wheel wells are carved into the shell (not a box on top of it).
  * Separate materials: glossy clear-coat paint, tinted glass, carbon trim, chrome/metal,
    emissive lights.  Paint/glass/metal get a fake studio+neon-city reflection (sphere map).
  * Detailed wheels (profiled tyre, dished rim, 10 spokes, brake disc, caliper).
  * Wing on swan-neck pylons, diffuser, slatted tail panel, LED bars, twin exhaust.

Forward = +Y, up = +Z, car centred on X/Y, wheels touch Z=0.  About 4.5 x 2.1 x 1.25 units.

    parts = build_car_model(parent_np, body_color, glow_color, wheel_radius)
    parts["wheels"]        4 pivot NodePaths   (spin with setP)
    parts["flames"]        2 exhaust flame NodePaths
    parts["wheel_radius"]  radius actually used (use it for the spin speed)
"""
import math
from panda3d.core import (Geom, GeomNode, GeomTriangles, GeomVertexData, GeomVertexFormat,
                          GeomVertexWriter, Material, NodePath, PNMImage, TexGenAttrib, Texture,
                          TextureStage, TransparencyAttrib, Vec3)


# =============================================================================== mesh builder
class _Mesh:
    """Vertex-colour mesh builder; normals are computed from the triangles in finish()."""

    def __init__(self):
        self.pos, self.col, self.tris = [], [], []

    def v(self, p, color):
        self.pos.append(Vec3(p[0], p[1], p[2]))
        self.col.append(tuple(color))
        return len(self.pos) - 1

    def tri(self, a, b, c, outward):
        fn = (self.pos[b] - self.pos[a]).cross(self.pos[c] - self.pos[a])
        if fn.dot(outward) < 0:
            b, c = c, b
        self.tris.append((a, b, c))

    def quad(self, a, b, c, d, outward):
        self.tri(a, b, c, outward)
        self.tri(a, c, d, outward)

    def box(self, cx, cy, cz, sx, sy, sz, color, rx=0.0, rz=0.0):
        """Flat-shaded box. Rotated by rx (about X) then rz (about Z) around its own centre."""
        cax, sax = math.cos(math.radians(rx)), math.sin(math.radians(rx))
        caz, saz = math.cos(math.radians(rz)), math.sin(math.radians(rz))

        def rot(x, y, z):
            y1, z1 = y * cax - z * sax, y * sax + z * cax
            return x * caz - y1 * saz, x * saz + y1 * caz, z1

        h = (sx / 2, sy / 2, sz / 2)
        for axis in range(3):
            for sign in (-1, 1):
                o = [(axis + 1) % 3, (axis + 2) % 3]
                ids = []
                for (u, w) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    p = [0.0, 0.0, 0.0]
                    p[axis], p[o[0]], p[o[1]] = sign * h[axis], u * h[o[0]], w * h[o[1]]
                    x, y, z = rot(*p)
                    ids.append(self.v((cx + x, cy + y, cz + z), color))
                n = [0.0, 0.0, 0.0]
                n[axis] = sign
                self.quad(*ids, Vec3(*rot(*n)))

    def cylinder_y(self, cx, cy, cz, r, length, segs, color):
        """Cylinder along Y (exhaust tips, round tail lights)."""
        rings = []
        for a in (-length / 2, length / 2):
            rings.append([self.v((cx + r * math.cos(2 * math.pi * i / segs), cy + a,
                                  cz + r * math.sin(2 * math.pi * i / segs)), color) for i in range(segs)])
        for i in range(segs):
            ang = 2 * math.pi * (i + 0.5) / segs
            self.quad(rings[0][i], rings[0][(i + 1) % segs], rings[1][(i + 1) % segs], rings[1][i],
                      Vec3(math.cos(ang), 0, math.sin(ang)))
        for a, sgn in ((-length / 2, -1), (length / 2, 1)):
            c = self.v((cx, cy + a, cz), color)
            ring = [self.v((cx + r * math.cos(2 * math.pi * i / segs), cy + a,
                            cz + r * math.sin(2 * math.pi * i / segs)), color) for i in range(segs)]
            for i in range(segs):
                self.tri(c, ring[i], ring[(i + 1) % segs], Vec3(0, sgn, 0))

    def lathe_x(self, cx, cy, cz, profile, segs, color):
        """Surface of revolution around the X axis. profile = [(along_x, radius), ...]."""
        rings = [[self.v((cx + a, cy + r * math.cos(2 * math.pi * i / segs),
                          cz + r * math.sin(2 * math.pi * i / segs)), color) for i in range(segs)]
                 for a, r in profile]
        for k in range(len(profile) - 1):
            (a0, r0), (a1, r1) = profile[k], profile[k + 1]
            na, nr = -(r1 - r0), (a1 - a0)
            for i in range(segs):
                j = (i + 1) % segs
                ang = 2 * math.pi * (i + 0.5) / segs
                self.quad(rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i],
                          Vec3(na, nr * math.cos(ang), nr * math.sin(ang)))

    def disc_x(self, cx, cy, cz, r, a, segs, color, sign=1):
        c = self.v((cx + a, cy, cz), color)
        ring = [self.v((cx + a, cy + r * math.cos(2 * math.pi * i / segs),
                        cz + r * math.sin(2 * math.pi * i / segs)), color) for i in range(segs)]
        for i in range(segs):
            self.tri(c, ring[i], ring[(i + 1) % segs], Vec3(sign, 0, 0))

    def cone_y(self, cx, cy, cz, r, length, segs, base_rgba, tip_rgba):
        base = [self.v((cx + r * math.cos(2 * math.pi * i / segs), cy,
                        cz + r * math.sin(2 * math.pi * i / segs)), base_rgba) for i in range(segs)]
        tip = self.v((cx, cy - length, cz), tip_rgba)
        for i in range(segs):
            ang = 2 * math.pi * (i + 0.5) / segs
            self.tri(base[i], base[(i + 1) % segs], tip, Vec3(math.cos(ang), -0.3, math.sin(ang)))

    def finish(self, name):
        acc = [Vec3(0, 0, 0) for _ in self.pos]
        for a, b, c in self.tris:
            fn = (self.pos[b] - self.pos[a]).cross(self.pos[c] - self.pos[a])
            for i in (a, b, c):
                acc[i] += fn
        vdata = GeomVertexData(name, GeomVertexFormat.getV3n3c4(), Geom.UHStatic)
        vdata.setNumRows(len(self.pos))
        vw, nw, cw = (GeomVertexWriter(vdata, n) for n in ("vertex", "normal", "color"))
        for i, p in enumerate(self.pos):
            n = acc[i]
            if n.lengthSquared() < 1e-12:
                n = Vec3(0, 0, 1)
            else:
                n.normalize()
            vw.addData3(p)
            nw.addData3(n)
            cw.addData4(*self.col[i])
        prim = GeomTriangles(Geom.UHStatic)
        for a, b, c in self.tris:
            prim.addVertices(a, b, c)
        prim.closePrimitive()
        geom = Geom(vdata)
        geom.addPrimitive(prim)
        node = GeomNode(name)
        node.addGeom(geom)
        return NodePath(node)


# =============================================================================== small helpers
def _mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(4))


def _mul(c, k):
    return (c[0] * k, c[1] * k, c[2] * k, 1.0)


def _smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# =============================================================================== body design
# (y, half_width, floor_z, shoulder_z, roof_z, roof_half_width)   -- edit these to restyle!
KEYS = [
    (-2.25, 0.76, 0.44, 0.74, 0.79, 0.42),   # tail
    (-2.12, 0.90, 0.36, 0.86, 0.91, 0.52),
    (-1.85, 1.01, 0.24, 0.96, 1.03, 0.62),   # rear haunch + ducktail
    (-1.50, 1.03, 0.20, 0.98, 1.06, 0.68),
    (-1.10, 1.03, 0.19, 0.98, 1.12, 0.70),   # fastback
    (-0.60, 1.02, 0.19, 0.94, 1.21, 0.70),
    (-0.10, 1.00, 0.19, 0.88, 1.25, 0.68),   # roof peak
    (0.35, 0.99, 0.19, 0.84, 1.17, 0.66),    # windshield
    (0.70, 1.00, 0.19, 0.82, 1.02, 0.58),
    (1.00, 1.00, 0.19, 0.80, 0.85, 0.44),    # cowl / hood
    (1.50, 0.98, 0.19, 0.78, 0.83, 0.42),
    (1.95, 0.90, 0.20, 0.70, 0.75, 0.40),
    (2.15, 0.80, 0.21, 0.58, 0.63, 0.34),
    (2.26, 0.64, 0.24, 0.46, 0.51, 0.28),    # nose
]
WHEEL_Y_FRONT, WHEEL_Y_REAR, WHEEL_X = 1.38, -1.38, 0.84
N_STATIONS = 76
ENABLE_REFLECTIONS = True      # fake sphere-map reflections (set False if the car ever looks too dark)


def _params(y):
    """Hermite-interpolate (hw, zf, zs, zr, wr) at position y."""
    n = len(KEYS)
    if y <= KEYS[0][0]:
        return KEYS[0][1:]
    if y >= KEYS[-1][0]:
        return KEYS[-1][1:]
    i = 0
    while not (KEYS[i][0] <= y <= KEYS[i + 1][0]):
        i += 1
    y0, y1 = KEYS[i][0], KEYS[i + 1][0]
    h = y1 - y0
    t = (y - y0) / h
    out = []
    for p in range(1, 6):
        p0, p1 = KEYS[i][p], KEYS[i + 1][p]
        m0 = (p1 - KEYS[i - 1][p]) / (y1 - KEYS[i - 1][0]) if i > 0 else (p1 - p0) / h
        m1 = (KEYS[i + 2][p] - p0) / (KEYS[i + 2][0] - y0) if i + 2 < n else (p1 - p0) / h
        h00, h10 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t
        h01, h11 = -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
        out.append(h00 * p0 + h10 * h * m0 + h01 * p1 + h11 * h * m1)
    return tuple(out)


def _half_profile(hw, zf, zs, zr, wr):
    """11 control points (x, z) of the right half of a cross-section, floor centre -> roof centre."""
    c = max(0.0, min(1.0, (zr - zs - 0.05) / 0.25))       # 0 = hood, 1 = full greenhouse
    x6 = hw * 0.82 - c * (hw * 0.82 - (wr + 0.16))
    p6, p8 = (x6, zs + 0.02), (wr, zr - 0.03)
    pts = [(0.0, zf), (hw * 0.78, zf), (hw * 0.965, zf + 0.06), (hw, zf + 0.30 * (zs - zf)),
           (hw, zs - 0.14 * (zs - zf)), (hw * 0.965, zs), p6,
           ((p6[0] + p8[0]) / 2 + 0.02 * c, (p6[1] + p8[1]) / 2), p8,
           (wr * 0.5, zr - 0.005), (0.0, zr)]
    return pts, c


def _spline(pts, sub=3):
    """Smooth Hermite curve through the control points (no overshoot)."""
    n = len(pts)
    L = [math.dist(pts[i], pts[i + 1]) for i in range(n - 1)]
    tan = []
    for i in range(n):
        if i == 0:
            d, mag = (pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]), L[0]
        elif i == n - 1:
            d, mag = (pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]), L[-1]
        else:
            d, mag = (pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]), min(L[i - 1], L[i])
        nm = math.hypot(*d) or 1.0
        tan.append((d[0] / nm * mag, d[1] / nm * mag))
    out = []
    for i in range(n - 1):
        for s in range(sub):
            t = s / sub
            h00, h10 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t
            h01, h11 = -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
            out.append(tuple(h00 * pts[i][k] + h10 * tan[i][k] + h01 * pts[i + 1][k] + h11 * tan[i + 1][k]
                             for k in (0, 1)))
    out.append(pts[-1])
    return out                                            # 31 points for 11 controls


def top_z(y):
    return _params(y)[3]


def side_x(y, z):
    """x of the car's flank surface at (y, z) - used to stick details onto the body."""
    hw, zf, zs, zr, wr = _params(y)
    half = _spline(_half_profile(hw, zf, zs, zr, wr)[0])
    best = 0.0
    for a, b in zip(half[3:22], half[4:23]):
        lo, hi = min(a[1], b[1]), max(a[1], b[1])
        if lo <= z <= hi and hi - lo > 1e-6:
            best = max(best, a[0] + (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1]))
    return best


# =============================================================================== reflections
def _env_texture(strength):
    """Fake studio + neon-city environment used as a sphere map (adds shine to paint/glass)."""
    n = 64
    img = PNMImage(n, n, 3)
    for py in range(n):
        for px in range(n):
            a, b = 2 * px / (n - 1) - 1, 1 - 2 * py / (n - 1)
            r2 = a * a + b * b
            if r2 > 1:
                s = 1 / math.sqrt(r2)
                a, b, r2 = a * s, b * s, 1.0
            nz = math.sqrt(max(0.0, 1 - r2))
            rx, ry, rz = 2 * nz * a, 2 * nz * b, 2 * nz * nz - 1       # reflection vector
            sky = _smooth((ry + 0.15) / 0.55)
            col = [0.01 + sky * 0.07, 0.01 + sky * 0.06, 0.03 + sky * 0.22]
            g = math.exp(-((ry - 0.02) / 0.10) ** 2)                   # magenta horizon glow
            col[0] += 0.95 * g
            col[1] += 0.25 * g
            col[2] += 0.75 * g
            g2 = math.exp(-((ry - 0.26) / 0.07) ** 2)                  # cyan band
            col[1] += 0.55 * g2
            col[2] += 0.75 * g2
            if -0.1 < ry < 0.35 and abs(math.sin(math.atan2(rx, rz) * 9)) > 0.94:
                col = [c + 0.25 for c in col]                           # distant city lights
            soft = _smooth((ry - 0.62) / 0.2) * _smooth((0.55 - abs(rx)) / 0.2)   # overhead softbox
            col = [c + 0.9 * soft for c in col]
            img.setXel(px, py, *(min(1.0, c * strength) for c in col))
    tex = Texture("env")
    tex.load(img)
    tex.setWrapU(Texture.WMClamp)
    tex.setWrapV(Texture.WMClamp)
    return tex


def _finish_np(mesh, name, parent, spec, shin, refl, lit=True):
    np_ = mesh.finish(name)
    np_.reparentTo(parent)
    if not lit:
        np_.setLightOff()
        return np_
    m = Material()
    m.setSpecular((spec, spec, spec, 1))
    m.setShininess(shin)
    np_.setMaterial(m)
    if refl > 0 and ENABLE_REFLECTIONS:
        ts = TextureStage("env")
        ts.setMode(TextureStage.MAdd)
        np_.setTexGen(ts, TexGenAttrib.MEyeSphereMap)
        np_.setTexture(ts, _env_texture(refl))
    return np_


# =============================================================================== body shell
def _build_shell(paint, glass, trim, body_color, wheel_r):
    carbon = (0.025, 0.027, 0.035, 1)
    well = (0.012, 0.012, 0.016, 1)
    glass_col = (0.015, 0.03, 0.055, 1)
    ra = wheel_r + 0.075                                   # wheel-arch radius
    ys = [KEYS[0][0] + (KEYS[-1][0] - KEYS[0][0]) * i / (N_STATIONS - 1) for i in range(N_STATIONS)]

    rings = []                                             # rings[si] = list of dicts per ring point
    for y in ys:
        hw, zf, zs, zr, wr = _params(y)
        pts, c = _half_profile(hw, zf, zs, zr, wr)
        half = _spline(pts)
        ring = [(p[0], p[1], 1, i) for i, p in enumerate(half)]
        ring += [(-half[i][0], half[i][1], -1, i) for i in range(len(half) - 2, 0, -1)]
        row = []
        for (x, z, side, idx) in ring:
            d = 0.0
            if z <= zs + 0.001:                             # carve wheel wells into the flank
                for yw in (WHEEL_Y_FRONT, WHEEL_Y_REAR):
                    d = max(d, _smooth((ra - math.hypot(y - yw, z - wheel_r)) / 0.07))
            ax = abs(x)
            if d > 0 and ax > 0.55:
                ax -= (ax - 0.55) * d
            x = math.copysign(ax, x) if x else 0.0
            row.append((x, y, z, d, side, idx, zf, c))
        rings.append(row)

    nr = len(rings[0])
    caches = {id(paint): {}, id(glass): {}}

    def vert(mesh, si, j, color):
        key = (si, j)
        cache = caches[id(mesh)]
        if key not in cache:
            x, y, z = rings[si][j][:3]
            cache[key] = mesh.v((x, y, z), color)
        return cache[key]

    def paint_col(si, j):
        x, y, z, d, side, idx, zf, c = rings[si][j]
        t = _smooth((z - zf - 0.03) / 0.17)
        col = _mix(carbon, body_color, t)
        return _mix(col, well, min(1.0, d * 1.2))

    for si in range(len(ys) - 1):
        ym = (ys[si] + ys[si + 1]) / 2
        cmin = min(rings[si][0][7], rings[si + 1][0][7])
        for j in range(nr):
            j2 = (j + 1) % nr
            seg = min(rings[si][j][5], rings[si][j2][5])
            is_glass = False
            if cmin > 0.35:
                if 19 <= seg <= 22 and -1.30 <= ym <= 0.60:
                    is_glass = True                          # side windows
                elif 25 <= seg <= 29 and (-0.10 <= ym <= 0.92 or -1.58 <= ym <= -1.02):
                    is_glass = True                          # windshield / rear glass
            mesh = glass if is_glass else paint
            ids = []
            for (s, jj) in ((si, j), (si, j2), (si + 1, j2), (si + 1, j)):
                col = glass_col if is_glass else paint_col(s, jj)
                ids.append(vert(mesh, s, jj, col))
            a, b = rings[si][j], rings[si][j2]
            mesh.quad(*ids, Vec3((b[2] - a[2]), 0, -(b[0] - a[0])) if (b[0] != a[0] or b[2] != a[2])
                      else Vec3(0, 0, 1))

    for si, sgn, col in ((0, -1, (0.03, 0.032, 0.04, 1)), (len(ys) - 1, 1, carbon)):    # nose / tail panels
        zc = sum(r[2] for r in rings[si]) / nr
        cen = trim.v((0, ys[si], zc), col)
        ids = [trim.v(rings[si][j][:3], col) for j in range(nr)]
        for j in range(nr):
            trim.tri(cen, ids[j], ids[(j + 1) % nr], Vec3(0, sgn, 0))


# =============================================================================== wheels
def _build_wheel(R, glow, trim_np_parent, metal_parent):
    W = 0.32
    tyre, rim, em = _Mesh(), _Mesh(), _Mesh()
    rubber = (0.018, 0.018, 0.022, 1)
    alloy = (0.62, 0.64, 0.70, 1)
    dark_alloy = (0.12, 0.13, 0.16, 1)
    prof = [(-W / 2, R * 0.72), (-W * 0.47, R * 0.90), (-W * 0.38, R * 0.985), (0, R),
            (W * 0.38, R * 0.985), (W * 0.47, R * 0.90), (W / 2, R * 0.72)]
    tyre.lathe_x(0, 0, 0, prof, 28, rubber)
    rim.lathe_x(0, 0, 0, [(W * 0.50, R * 0.74), (W * 0.46, R * 0.735), (W * 0.40, R * 0.64),
                          (W * 0.30, R * 0.60), (W * 0.26, R * 0.26)], 28, alloy)          # dished face
    rim.lathe_x(0, 0, 0, [(-W * 0.50, R * 0.72), (W * 0.50, R * 0.72)], 28, dark_alloy)     # barrel
    for k in range(5):                                                                     # 10 spokes
        rim.box(W * 0.37, 0, 0, 0.045, R * 1.24, 0.05, alloy, rx=k * 36)
    rim.disc_x(0, 0, 0, R * 0.26, W * 0.26, 20, dark_alloy, +1)
    rim.lathe_x(0, 0, 0, [(W * 0.27, R * 0.17), (W * 0.33, R * 0.15), (W * 0.36, 0.0)], 16, alloy)   # hub cap
    rim.lathe_x(0, 0, 0, [(-W * 0.14, R * 0.60), (-W * 0.10, R * 0.60)], 28, (0.35, 0.36, 0.40, 1))  # brake disc
    em.lathe_x(0, 0, 0, [(W * 0.34, R * 0.20), (W * 0.355, R * 0.20)], 16, glow)           # glow ring on hub
    root = NodePath("wheel")
    _finish_np(tyre, "tyre", root, 0.15, 12, 0.06)
    _finish_np(rim, "rim", root, 1.0, 110, 0.8)
    _finish_np(em, "wheel_glow", root, 0, 0, 0, lit=False)
    return root


# =============================================================================== public builder
def build_car_model(parent, body_color, glow_color, wheel_radius=0.38):
    R = max(0.34, min(0.40, wheel_radius))
    body_color = tuple(body_color)
    glow_color = tuple(glow_color)
    carbon = (0.035, 0.037, 0.047, 1)
    carbon2 = (0.07, 0.075, 0.09, 1)
    chrome = (0.80, 0.82, 0.88, 1)
    black = (0.008, 0.008, 0.012, 1)

    paint, glass, trim, metal, em = _Mesh(), _Mesh(), _Mesh(), _Mesh(), _Mesh()
    _build_shell(paint, glass, trim, body_color, R)

    # ---------- front
    trim.box(0, 2.08, 0.185, 1.32, 0.42, 0.025, carbon2)                     # splitter
    trim.box(0, 2.20, 0.33, 0.62, 0.07, 0.15, black)                         # centre intake
    for sx in (-1, 1):
        trim.box(sx * 0.64, 2.12, 0.31, 0.34, 0.07, 0.13, black, rz=-sx * 12)  # side intakes
        trim.box(sx * 0.60, 2.03, 0.585, 0.44, 0.20, 0.035, black, rz=-sx * 24)  # headlight housing
        em.box(sx * 0.60, 2.07, 0.608, 0.40, 0.04, 0.02, (1.0, 1.0, 0.92, 1), rz=-sx * 24)   # LED blade
        em.box(sx * 0.62, 2.05, 0.598, 0.34, 0.03, 0.012, glow_color, rz=-sx * 24)             # DRL
        trim.box(sx * 0.40, 1.12, top_z(1.12) + 0.006, 0.28, 0.55, 0.016, black)               # hood vents

    # ---------- sides
    for sx in (-1, 1):
        for yl in (0.30, -0.70):                                                 # door shut lines
            trim.box(sx * (side_x(yl, 0.5) + 0.004), yl, 0.52, 0.016, 0.012, 0.40, black)
        for yy in [-0.80 + i * 0.13 for i in range(12)]:                          # neon sill line
            em.box(sx * (side_x(yy, 0.27) + 0.008), yy, 0.27, 0.014, 0.14, 0.022, glow_color)
        # mirrors
        trim.box(sx * 0.78, 0.50, 0.93, 0.22, 0.05, 0.04, black, rz=-sx * 20)
        paint.box(sx * 0.98, 0.42, 0.97, 0.20, 0.17, 0.095, body_color, rz=sx * 12)
        trim.box(sx * 0.98, 0.335, 0.97, 0.16, 0.012, 0.07, (0.02, 0.03, 0.05, 1), rz=sx * 12)

    # ---------- rear
    for k in range(5):                                                           # tail slats
        trim.box(0, -2.262, 0.50 + k * 0.05, 1.12, 0.03, 0.022, carbon2)
    em.box(0, -2.275, 0.755, 1.46, 0.035, 0.035, (1.0, 0.04, 0.04, 1))           # LED bar
    for sx in (-1, 1):
        trim.cylinder_y(sx * 0.62, -2.255, 0.64, 0.105, 0.04, 20, black)
        em.cylinder_y(sx * 0.62, -2.268, 0.64, 0.075, 0.02, 20, (1.0, 0.08, 0.04, 1))
        metal.cylinder_y(sx * 0.27, -2.30, 0.50, 0.085, 0.14, 20, chrome)         # twin exhaust
        trim.cylinder_y(sx * 0.27, -2.305, 0.50, 0.062, 0.14, 20, black)
    for x in (-0.55, -0.33, -0.11, 0.11, 0.33, 0.55):                            # diffuser fins
        trim.box(x, -2.18, 0.40, 0.03, 0.30, 0.14, carbon2)
    for sx in (-1, 1):                                                           # engine-deck vents
        for k in range(5):
            yy = -1.52 - k * 0.075
            trim.box(sx * 0.38, yy, top_z(yy) + 0.006, 0.38, 0.035, 0.014, black)
    # wing
    for sx in (-1, 1):
        trim.box(sx * 0.50, -1.97, 1.22, 0.055, 0.12, 0.34, carbon2, rx=-8)
        paint.box(sx * 0.95, -2.02, 1.36, 0.03, 0.46, 0.17, body_color)
    trim.box(0, -2.02, 1.385, 1.92, 0.40, 0.035, carbon, rx=-7)
    em.box(0, -2.215, 1.37, 1.90, 0.012, 0.012, glow_color)                       # neon trailing edge
    em.box(0, 0, 0.12, 1.45, 3.1, 0.02, glow_color)                               # under-glow

    # ---------- assemble nodes
    _finish_np(paint, "paint", parent, 1.0, 85, 0.55)
    _finish_np(glass, "glass", parent, 1.0, 120, 1.0)
    _finish_np(trim, "trim", parent, 0.25, 25, 0.10)
    _finish_np(metal, "metal", parent, 1.0, 120, 0.9)
    _finish_np(em, "glow", parent, 0, 0, 0, lit=False)

    # ---------- wheels
    wheel = _build_wheel(R, glow_color, parent, parent)
    wheels = []
    for sx in (-1, 1):
        for wy in (WHEEL_Y_FRONT, WHEEL_Y_REAR):
            pivot = parent.attachNewNode("wheel_pivot")
            pivot.setPos(sx * WHEEL_X, wy, R)
            w = wheel.copyTo(pivot)
            if sx < 0:
                w.setH(180)                                  # dish faces outward on the left side
            wheels.append(pivot)
            cal = Material()                                  # brake caliper (does not spin)
            cm = _Mesh()
            cm.box(sx * (WHEEL_X + 0.03), wy + 0.0, R + R * 0.40, 0.07, 0.20, 0.12, glow_color)
            _finish_np(cm, "caliper", parent, 0.6, 50, 0.3)
    wheel.removeNode()

    # ---------- exhaust flames
    flames = []
    for sx in (-1, 1):
        fm = _Mesh()
        fm.cone_y(0, 0, 0, 0.085, 1.5, 10, (1.0, 0.85, 0.5, 0.95), (1.0, 0.25, 0.05, 0.0))
        fm.cone_y(0, 0, 0, 0.045, 1.0, 8, (1.0, 1.0, 1.0, 1.0), (1.0, 0.9, 0.6, 0.0))
        f = fm.finish("flame")
        f.reparentTo(parent)
        f.setPos(sx * 0.27, -2.38, 0.50)
        f.setLightOff()
        f.setTwoSided(True)
        f.setTransparency(TransparencyAttrib.MAlpha)
        f.setDepthWrite(False)
        f.setBin("fixed", 10)
        flames.append(f)

    return {"wheels": wheels, "flames": flames, "wheel_radius": R}