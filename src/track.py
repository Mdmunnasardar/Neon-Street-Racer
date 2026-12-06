"""Track: smooth closed circuit built from data in tracks.py - road, neon walls, Bullet wall
colliders, obstacles (cones and barriers), start grid (Tasks 4 and 12)."""
import bisect
import math
import random
from panda3d.core import ColorBlendAttrib, Point3, Vec3, NodePath
from panda3d.bullet import BulletBoxShape, BulletRigidBodyNode
import config
from shapes import build_mesh, make_box, make_cone, make_cylinder
from tracks import TRACKS


def heading_from_vec(v):
    """Panda3D heading (degrees) for a direction on the XY plane. Heading 0 = +Y."""
    return math.degrees(math.atan2(-v.x, v.y))


def _catmull(p0, p1, p2, p3, t):
    """Catmull-Rom spline point between p1 and p2 (t from 0 to 1)."""
    t2, t3 = t * t, t * t * t
    return (p1 * 2 + (p2 - p0) * t + (p0 * 2 - p1 * 5 + p2 * 4 - p3) * t2
            + (p1 * 3 - p0 - p2 * 3 + p3) * t3) * 0.5


def sample_centreline(control_points, scale, step=None):
    """Smooth closed curve through the control points, resampled at equal spacing.
    Returns (list of Vec3 points, total length)."""
    step = step or config.TRACK_STEP
    pts = [Vec3(x * scale, y * scale, 0) for x, y in control_points]
    n = len(pts)
    dense = []
    for i in range(n):
        p0, p1, p2, p3 = pts[(i - 1) % n], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        for k in range(40):
            dense.append(_catmull(p0, p1, p2, p3, k / 40.0))
    dense.append(dense[0])
    total = 0.0
    cum = [0.0]
    for a, b in zip(dense, dense[1:]):
        total += (b - a).length()
        cum.append(total)
    count = max(8, int(round(total / step)))
    out, j = [], 0
    for i in range(count):
        target = total * i / count
        while cum[j + 1] < target:
            j += 1
        f = (target - cum[j]) / max(cum[j + 1] - cum[j], 1e-9)
        out.append(dense[j] + (dense[j + 1] - dense[j]) * f)
    return out, total


def preview_points(definition, count=140):
    """A few (x, y) points along a track, for the little map on the track-select screen."""
    pts, _ = sample_centreline(definition["control_points"], definition.get("scale", config.TRACK_SCALE), 12.0)
    stride = max(1, len(pts) // count)
    return [(p.x, p.y) for p in pts[::stride]]


class Obstacle:
    """A traffic cone (knocked over when hit) or a solid barrier (acts like a wall)."""

    def __init__(self, kind, root, pos, heading, avoid_lat, s=0.0, lateral=0.0):
        self.kind = kind
        self.s = s                        # distance along the lap
        self.lateral = lateral            # sideways offset from the centre line (+ = left)
        self.root = root                  # NodePath; AI cars read its position to steer around it
        self.pos0, self.h0 = Vec3(pos), heading
        self.avoid_lat = avoid_lat        # how far to the side an AI car keeps away
        self.active = True                # False once a cone has been knocked over
        self.flying = False
        self.vel = Vec3(0, 0, 0)
        self.spin = Vec3(0, 0, 0)

    def reset(self):
        self.active = True
        self.flying = False
        self.root.setPos(self.pos0)
        self.root.setHpr(self.h0, 0, 0)


class Track:
    def __init__(self, base, world, definition=None):
        definition = definition or TRACKS[0]
        self.base = base
        self.world = world
        self.definition = definition
        self.name = definition["name"]
        self.theme = definition["theme"]
        self.scale = definition.get("scale", config.TRACK_SCALE)
        self.width = config.TRACK_WIDTH
        self.root = base.render.attachNewNode("track")
        self.bullet_nodes = []
        self.obstacles = []
        self._make_centreline(definition["control_points"])
        self._make_road()
        self._make_walls()
        self._make_finish_line()
        if config.QUALITY_HIGH:
            self._make_glow()
        self._make_obstacles(definition.get("obstacles", []))

    # ------------------------------------------------------------------ centreline
    def _make_centreline(self, control_points):
        self.points, _ = sample_centreline(control_points, self.scale)
        N = len(self.points)
        self.tangents, self.lefts = [], []
        for i in range(N):
            t = self.points[(i + 1) % N] - self.points[(i - 1) % N]
            t.setZ(0)
            t.normalize()
            self.tangents.append(t)
            self.lefts.append(Vec3(-t.y, t.x, 0))
        self.cum = [0.0]
        for i in range(N):
            self.cum.append(self.cum[-1] + (self.points[(i + 1) % N] - self.points[i]).length())
        self.length = self.cum[-1]

    @property
    def waypoints(self):
        """Points for the AI to follow (every ~18 units)."""
        return [Vec3(p) for p in self.points[::3]]

    def point_at(self, s):
        """Position and tangent at distance s (wraps around the loop)."""
        s %= self.length
        i = bisect.bisect_right(self.cum, s) - 1
        i = min(i, len(self.points) - 1)
        f = (s - self.cum[i]) / max(self.cum[i + 1] - self.cum[i], 1e-9)
        a, b = self.points[i], self.points[(i + 1) % len(self.points)]
        t = self.tangents[i] * (1 - f) + self.tangents[(i + 1) % len(self.points)] * f
        t.normalize()
        return a + (b - a) * f, t

    def nearest(self, pos):
        """(distance to centreline, s along the track) for a world position."""
        best = (1e18, 0.0)
        N = len(self.points)
        for i in range(N):
            a, b = self.points[i], self.points[(i + 1) % N]
            ab = b - a
            f = max(0.0, min(1.0, ((pos.x - a.x) * ab.x + (pos.y - a.y) * ab.y) / max(ab.lengthSquared(), 1e-9)))
            d = math.hypot(pos.x - (a.x + ab.x * f), pos.y - (a.y + ab.y * f))
            if d < best[0]:
                best = (d, self.cum[i] + ab.length() * f)
        return best

    def _project(self, i, pos):
        """Distance from pos to segment i and the distance along the track of the closest point."""
        a, b = self.points[i], self.points[(i + 1) % len(self.points)]
        ab = b - a
        f = max(0.0, min(1.0, ((pos.x - a.x) * ab.x + (pos.y - a.y) * ab.y) / max(ab.lengthSquared(), 1e-9)))
        d = math.hypot(pos.x - (a.x + ab.x * f), pos.y - (a.y + ab.y * f))
        return d, self.cum[i] + ab.length() * f

    def progress(self, pos, hint=None):
        """(distance to centreline, s along the track, segment index) for a position.
        Pass the previous index as `hint` to search only nearby segments (fast)."""
        N = len(self.points)
        indices = range(N) if hint is None else [(hint + k) % N for k in range(-15, 16)]
        best = (1e18, 0.0, 0)
        for i in indices:
            d, s = self._project(i, pos)
            if d < best[0]:
                best = (d, s, i)
        return best

    def is_near(self, x, y, margin=45.0):
        """True if (x, y) is on or close to the road (used to keep scenery off the track)."""
        return self.nearest(Vec3(x, y, 0))[0] < self.width / 2 + margin

    def grid_slot(self, index):
        """Starting position (Point3) and heading for grid slot 0, 1, 2, ...
        Slots alternate between the left and right side and are staggered 5 units apart,
        so the starting order is always slot 0 (pole position) first."""
        side = 1 if index % 2 == 0 else -1
        pos, tan = self.point_at(self.length - 5.0 - index * 5.0)
        left = Vec3(-tan.y, tan.x, 0)
        pos = pos + left * (side * self.width * 0.2)
        return Point3(pos.x, pos.y, 0), heading_from_vec(tan)

    # ------------------------------------------------------------------ visuals
    def _edge(self, i, offset):
        return self.points[i] + self.lefts[i] * offset

    def _make_road(self):
        N, W = len(self.points), self.width
        up = (0, 0, 1)
        road_c = (0.09, 0.09, 0.15, 1)
        road_v, road_t = [], []
        line_v, line_t = [], []

        def quad(verts, tris, a, b, c, d, color, normal=up):
            base = len(verts)
            for p in (a, b, c, d):
                verts.append(((p.x, p.y, p.z), normal, color))
            tris.extend([(base, base + 1, base + 2), (base, base + 2, base + 3)])

        def strip(verts, tris, i, j, o1, o2, z, color):
            quad(verts, tris, self._edge(i, o1) + Vec3(0, 0, z), self._edge(i, o2) + Vec3(0, 0, z),
                 self._edge(j, o2) + Vec3(0, 0, z), self._edge(j, o1) + Vec3(0, 0, z), color)

        cyan, mag = self.theme["left"], self.theme["right"]
        for i in range(N):
            j = (i + 1) % N
            strip(road_v, road_t, i, j, W / 2, -W / 2, 0.02, road_c)
            strip(line_v, line_t, i, j, W / 2 - 0.9, W / 2 - 0.3, 0.06, cyan)
            strip(line_v, line_t, i, j, -W / 2 + 0.3, -W / 2 + 0.9, 0.06, mag)
            if i % 2 == 0:                                   # dashed centre line
                strip(line_v, line_t, i, j, 0.25, -0.25, 0.06, (0.9, 0.9, 0.5, 1))
        road = build_mesh("road", road_v, road_t)
        road.reparentTo(self.root)
        lines = build_mesh("road_lines", line_v, line_t)
        lines.reparentTo(self.root)
        lines.setLightOff()

    def _make_walls(self):
        N, W, H, T = len(self.points), self.width, config.WALL_HEIGHT, config.WALL_THICKNESS
        wall_c = (0.06, 0.06, 0.13, 1)
        wv, wt, nv, nt = [], [], [], []
        for side, neon in ((1, self.theme["left"]), (-1, self.theme["right"])):
            for i in range(N):
                j = (i + 1) % N
                a = self._edge(i, side * W / 2)
                b = self._edge(j, side * W / 2)
                inward = self.lefts[i] * (-side)
                nrm = (inward.x, inward.y, 0)
                # visible inner face of the wall
                base = len(wv)
                for p, z in ((a, 0), (b, 0), (b, H), (a, H)):
                    wv.append(((p.x, p.y, z), nrm, wall_c))
                wt.extend([(base, base + 1, base + 2), (base, base + 2, base + 3)])
                # glowing neon top strip
                base = len(nv)
                oa = a + self.lefts[i] * (side * T)
                ob = b + self.lefts[j] * (side * T)
                for p in (a, b, ob, oa):
                    nv.append(((p.x, p.y, H + 0.02), (0, 0, 1), neon))
                nt.extend([(base, base + 1, base + 2), (base, base + 2, base + 3)])

                # Bullet collider: one static box per wall segment
                mid = (a + b) * 0.5 + self.lefts[i] * (side * T / 2)
                seg = b - a
                length = seg.length() + 0.8
                node = BulletRigidBodyNode("wall")
                node.addShape(BulletBoxShape(Vec3(T / 2, length / 2, H / 2)))
                np = self.root.attachNewNode(node)
                np.setPos(mid.x, mid.y, H / 2)
                np.setH(heading_from_vec(seg))
                self.world.attachRigidBody(node)
                self.bullet_nodes.append(node)
        walls = build_mesh("walls", wv, wt)
        walls.reparentTo(self.root)
        tops = build_mesh("wall_tops", nv, nt)
        tops.reparentTo(self.root)
        tops.setLightOff()

    def _make_finish_line(self):
        """Black/white checkered strip across the road at s = 0."""
        pos, tan = self.point_at(0.0)
        left = Vec3(-tan.y, tan.x, 0)
        cols, rows, depth = 10, 2, 1.6
        cw = self.width / cols
        verts, tris = [], []
        for r in range(rows):
            for c in range(cols):
                color = (1, 1, 1, 1) if (r + c) % 2 == 0 else (0.05, 0.05, 0.05, 1)
                x0, x1 = -self.width / 2 + c * cw, -self.width / 2 + (c + 1) * cw
                d0, d1 = (r - rows / 2) * depth, (r + 1 - rows / 2) * depth
                base = len(verts)
                for lat, dep in ((x0, d0), (x1, d0), (x1, d1), (x0, d1)):
                    p = pos + left * lat + tan * dep
                    verts.append(((p.x, p.y, 0.08), (0, 0, 1), color))
                tris.extend([(base, base + 1, base + 2), (base, base + 2, base + 3)])
        line = build_mesh("finish_line", verts, tris)
        line.reparentTo(self.root)
        line.setLightOff()

    def _make_glow(self):
        """Soft neon light: glows on the wall faces and along the road edges (adds light, no solid colour)."""
        N, W, H = len(self.points), self.width, config.WALL_HEIGHT
        verts, tris = [], []

        def quad(pts):
            base = len(verts)
            for (x, y, z), col, a in pts:
                verts.append(((x, y, z), (0, 0, 1), (col[0], col[1], col[2], a)))
            tris.extend([(base, base + 1, base + 2), (base, base + 2, base + 3)])

        for side, col in ((1, self.theme["left"]), (-1, self.theme["right"])):
            for i in range(N):
                j = (i + 1) % N
                # wall face, nudged 6 cm towards the road so it does not flicker against the wall itself
                wa, wb = self._edge(i, side * (W / 2 - 0.06)), self._edge(j, side * (W / 2 - 0.06))
                quad([((wa.x, wa.y, H), col, 0.5), ((wb.x, wb.y, H), col, 0.5),
                      ((wb.x, wb.y, H - 2.2), col, 0.0), ((wa.x, wa.y, H - 2.2), col, 0.0)])
                ra, rb = self._edge(i, side * (W / 2 - 0.6)), self._edge(j, side * (W / 2 - 0.6))   # road edge
                ia, ib = self._edge(i, side * (W / 2 - 4.2)), self._edge(j, side * (W / 2 - 4.2))
                quad([((ra.x, ra.y, 0.07), col, 0.28), ((rb.x, rb.y, 0.07), col, 0.28),
                      ((ib.x, ib.y, 0.07), col, 0.0), ((ia.x, ia.y, 0.07), col, 0.0)])
        glow = build_mesh("track_glow", verts, tris)
        glow.reparentTo(self.root)
        glow.setLightOff()
        glow.setDepthWrite(False)
        glow.setBin("fixed", 10)
        glow.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha,
                                             ColorBlendAttrib.OOne))

    # ------------------------------------------------------------------ obstacles
    def _make_obstacles(self, entries):
        for entry in entries:
            frac, lateral, kind = entry[0], entry[1], entry[2]
            s_dist = frac * self.length
            pos, tan = self.point_at(s_dist)
            left = Vec3(-tan.y, tan.x, 0)
            p = pos + left * lateral
            heading = heading_from_vec(tan)
            if kind == "cone":
                self._make_cone(p, heading, s_dist, lateral)
            else:
                self._make_barrier(p, heading, s_dist, lateral)

    def _make_cone(self, p, heading, s_dist, lateral):
        col = self.theme["cone"]
        root = self.root.attachNewNode("cone")
        root.setPos(p.x, p.y, 0)
        root.setH(heading)
        make_box(0.95, 0.95, 0.08, (0.05, 0.05, 0.1, 1), "cone_base").reparentTo(root)
        body = make_cone(0.42, 1.3, 12, col, "cone_body")
        body.reparentTo(root)
        body.setZ(0.08)
        ring = make_cylinder(0.3, 0.16, 12, (1, 1, 1, 1), "cone_stripe")
        ring.reparentTo(root)
        ring.setZ(0.62)
        ring.setLightOff()
        self.obstacles.append(Obstacle("cone", root, Vec3(p.x, p.y, 0), heading, 2.6, s_dist, lateral))

    def _make_barrier(self, p, heading, s_dist, lateral):
        root = self.root.attachNewNode("barrier")
        root.setPos(p.x, p.y, 0)
        root.setH(heading)                                   # local X runs across the road
        for k in range(5):                                   # yellow / black warning stripes
            col = (1.0, 0.85, 0.0, 1) if k % 2 == 0 else (0.05, 0.05, 0.08, 1)
            seg = make_box(1.1, 0.7, 1.0, col, "stripe")
            seg.reparentTo(root)
            seg.setPos((k - 2) * 1.1, 0, 0.5)
        top = make_box(5.6, 0.74, 0.12, self.theme["neon"][0], "barrier_light")
        top.reparentTo(root)
        top.setPos(0, 0, 1.06)
        top.setLightOff()
        node = BulletRigidBodyNode("barrier")                # solid like a wall (Bullet)
        node.addShape(BulletBoxShape(Vec3(2.8, 0.4, 0.6)))
        np = root.attachNewNode(node)
        np.setZ(0.6)
        self.world.attachRigidBody(node)
        self.bullet_nodes.append(node)
        self.obstacles.append(Obstacle("barrier", root, Vec3(p.x, p.y, 0), heading, 4.8, s_dist, lateral))

    def active_obstacles(self):
        """Obstacles the AI should steer around (knocked-over cones no longer count)."""
        return [o for o in self.obstacles if o.active]

    def reset_obstacles(self):
        for o in self.obstacles:
            o.reset()

    def update_obstacles(self, dt, cars):
        """Move cones that were knocked over, and knock over any cone a car is touching.
        Returns a list of (car, cone) hits this frame."""
        hits = []
        render = self.base.render
        for o in self.obstacles:
            if o.kind != "cone":
                continue
            if o.flying:                                      # tumbling through the air
                o.vel.setZ(o.vel.z - 22.0 * dt)
                p = o.root.getPos() + o.vel * dt
                o.root.setPos(p)
                o.root.setHpr(o.root.getHpr() + o.spin * dt)
                if p.z <= 0.3 and o.vel.z < 0:                # landed: lie on its side
                    o.flying = False
                    o.root.setPos(p.x, p.y, 0.3)
                    o.root.setHpr(random.uniform(0, 360), 90, 0)
                continue
            if not o.active:
                continue
            for car in cars:
                local = car.root.getRelativePoint(render, o.root.getPos())
                if abs(local.x) < 1.5 and abs(local.y) < 2.6:          # inside the car's footprint
                    o.active = False
                    o.flying = True
                    fwd = car.root.getQuat().getForward()
                    o.vel = fwd * (abs(car.speed) * 0.8 + 4.0) + Vec3(random.uniform(-3, 3),
                                                                      random.uniform(-3, 3), 7.0)
                    o.spin = Vec3(random.uniform(-400, 400), random.uniform(-400, 400), random.uniform(-400, 400))
                    hits.append((car, o))
                    break
        return hits

    # ------------------------------------------------------------------ cleanup
    def destroy(self):
        for node in self.bullet_nodes:
            self.world.removeRigidBody(node)
        self.bullet_nodes = []
        self.obstacles = []
        self.root.removeNode()