"""The neon world, rebuilt for every track from its theme (tracks.py): grid ground, gradient sky with
stars and a sun/moon, glowing buildings / ruins / containers, animated neon signs, street lamps
(Tasks 2, 11 and 12)."""
import math
import random
from panda3d.core import (AmbientLight, CardMaker, ColorBlendAttrib, CompassEffect, DirectionalLight,
                          Fog, GeomPoints, Geom, GeomNode, GeomVertexData, GeomVertexFormat,
                          GeomVertexWriter, PNMImage, Texture, TextNode, TextureStage, Vec3, Vec4)
import config
from shapes import build_mesh, make_box, make_textured_box
from track import heading_from_vec

CONTAINER_COLOURS = [(0.65, 0.12, 0.10, 1), (0.10, 0.28, 0.60, 1), (0.12, 0.45, 0.25, 1),
                     (0.80, 0.50, 0.08, 1), (0.45, 0.45, 0.50, 1), (0.55, 0.15, 0.40, 1)]


# ---------------------------------------------------------------------- textures
def _grid_texture(bg, line_col, size=256, line=3):
    img = PNMImage(size, size, 3)
    img.fill(*bg)
    for i in range(size):
        for t in range(line):
            for (x, y) in ((i, t), (t, i)):
                img.setXel(x, y, *line_col[:3])
    tex = Texture("grid")
    tex.load(img)
    tex.setWrapU(Texture.WMRepeat)
    tex.setWrapV(Texture.WMRepeat)
    tex.setMinfilter(Texture.FTLinearMipmapLinear)
    tex.setAnisotropicDegree(8)
    return tex


def _window_texture(rng, palette, cells=16, cell_px=8):
    """Dark facade with randomly lit windows."""
    size = cells * cell_px
    img = PNMImage(size, size, 3)
    img.fill(0.025, 0.025, 0.07)
    for cy in range(cells):
        for cx in range(cells):
            if rng.random() < 0.40:
                r, g, b = rng.choice(palette)
                k = rng.uniform(0.45, 1.0)
                for y in range(1, cell_px - 2):
                    for x in range(2, cell_px - 2):
                        img.setXel(cx * cell_px + x, cy * cell_px + y, r * k, g * k, b * k)
    tex = Texture("windows")
    tex.load(img)
    tex.setWrapU(Texture.WMRepeat)
    tex.setWrapV(Texture.WMRepeat)
    tex.setMinfilter(Texture.FTLinearMipmapLinear)
    tex.setAnisotropicDegree(4)
    return tex


def _sun_texture(top, bottom, stripes=True, size=256):
    """Sun (or moon): a disc fading from `top` to `bottom`, optionally with retro stripes."""
    img = PNMImage(size, size, 4)
    c = (size - 1) / 2.0
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - c, y - c) / c
            if d > 1.0:
                img.setXelA(x, y, 0, 0, 0, 0)
                continue
            f = y / size
            a = 1.0 - max(0.0, d - 0.94) / 0.06
            if stripes and f > 0.5 and (y % 22) < (f - 0.5) * 2 * 14:
                a = 0.0
            img.setXelA(x, y, top[0] + (bottom[0] - top[0]) * f, top[1] + (bottom[1] - top[1]) * f,
                        top[2] + (bottom[2] - top[2]) * f, max(0.0, a))
    tex = Texture("sun")
    tex.load(img)
    return tex


def _additive(np):
    np.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha,
                                       ColorBlendAttrib.OOne))


# ---------------------------------------------------------------------- the world
class Environment:
    def __init__(self, base, track):
        self.base, self.track = base, track
        self.theme = track.theme
        self.high = config.QUALITY_HIGH
        self.t = 0.0
        self.root = base.render.attachNewNode("environment")
        self.building_spots = []          # (x, y, radius): everything big that was placed (also used by tests)
        self.pulsers = []                 # (node, phase, speed, low)  neon that breathes
        self.signs = []                   # (node, phase, speed)
        self.beacons = None
        self.sky = None
        self.lights = []
        self.rng = random.Random(11)
        self._ground()
        self._lights_and_fog()
        self._sky()
        self._decorate()
        if self.high:
            self._lamps()

    # ------------------------------------------------------------------ ground, light, fog
    def _ground(self):
        th = self.theme
        size = 3000
        cm = CardMaker("ground")
        cm.setFrame(-size / 2, size / 2, -size / 2, size / 2)
        ground = self.root.attachNewNode(cm.generate())
        ground.setP(-90)
        ground.setTexture(_grid_texture(th["ground_bg"], th["ground_line"]))
        ground.setTexScale(TextureStage.getDefault(), size / 20.0, size / 20.0)
        ground.setLightOff()

    def _lights_and_fog(self):
        render, th = self.base.render, self.theme
        amb = AmbientLight("ambient")
        amb.setColor(Vec4(*th["ambient"], 1))
        a = render.attachNewNode(amb)
        render.setLight(a)
        sun = DirectionalLight("sun")
        sun.setColor(Vec4(0.9, 0.9, 1.0, 1))
        s = render.attachNewNode(sun)
        s.setHpr(-35, -55, 0)
        render.setLight(s)
        self.lights = [a, s]
        self.base.setBackgroundColor(*th["fog"], 1)
        fog = Fog("fog")
        fog.setColor(*th["fog"])
        fog.setExpDensity(th["fog_density"])
        render.setFog(fog)

    # ------------------------------------------------------------------ sky
    def _sky(self):
        th = self.theme
        R = 1800.0
        rings = th["sky"]
        segs = 40
        verts, tris = [], []
        for el, col in rings:
            e = math.radians(el)
            for k in range(segs):
                a = 2 * math.pi * k / segs
                p = (R * math.cos(e) * math.cos(a), R * math.cos(e) * math.sin(a), R * math.sin(e))
                verts.append((p, (0, 0, -1), (col[0], col[1], col[2], 1)))
        for r in range(len(rings) - 1):
            for k in range(segs):
                a, b = r * segs + k, r * segs + (k + 1) % segs
                tris += [(a, b, b + segs), (a, b + segs, a + segs)]
        dome = build_mesh("sky", verts, tris)
        dome.reparentTo(self.base.camera)
        dome.setEffect(CompassEffect.make(self.base.render))     # follows the camera but never turns
        dome.setLightOff()
        dome.setFogOff()
        dome.setDepthWrite(False)
        dome.setDepthTest(False)
        dome.setBin("background", 0)
        self.sky = dome

        if self.high and th.get("stars", True):
            rng = random.Random(3)
            vdata = GeomVertexData("stars", GeomVertexFormat.getV3c4(), Geom.UHStatic)
            vw = GeomVertexWriter(vdata, "vertex")
            cw = GeomVertexWriter(vdata, "color")
            prim = GeomPoints(Geom.UHStatic)
            for i in range(420):
                e = math.radians(rng.uniform(8, 88))
                a = rng.uniform(0, 2 * math.pi)
                vw.addData3(R * 0.97 * math.cos(e) * math.cos(a), R * 0.97 * math.cos(e) * math.sin(a),
                            R * 0.97 * math.sin(e))
                k = rng.uniform(0.35, 1.0)
                tint = rng.choice([(1, 1, 1), (0.7, 0.9, 1), (1, 0.75, 0.95)])
                cw.addData4(tint[0] * k, tint[1] * k, tint[2] * k, 1)
                prim.addVertex(i)
            geom = Geom(vdata)
            geom.addPrimitive(prim)
            node = GeomNode("stars")
            node.addGeom(geom)
            stars = dome.attachNewNode(node)
            stars.setRenderModeThickness(2.5)
            stars.setBin("background", 1)

        sun_cfg = th.get("sun")
        if self.high and sun_cfg:
            cm = CardMaker("sun")
            cm.setFrame(-0.5, 0.5, -0.5, 0.5)
            sun = dome.attachNewNode(cm.generate())
            sun.setTexture(_sun_texture(sun_cfg["top"], sun_cfg["bottom"], sun_cfg["stripes"]))
            sun.setTransparency(1)
            ang = math.radians(sun_cfg["azimuth"])
            el = math.radians(sun_cfg["elevation"])
            sun.setPos(R * 0.9 * math.cos(ang), R * 0.9 * math.sin(ang), R * 0.9 * math.sin(el))
            sun.setBillboardPointEye()
            sun.setScale(sun_cfg["size"])
            sun.setBin("background", 2)

    # ------------------------------------------------------------------ placing things
    def _spot(self, r, off_min, off_max, tries=40):
        """Find a free place beside the road for something of radius r. Returns (centre, tangent, side)."""
        track, W, rng = self.track, self.track.width, self.rng
        for _ in range(tries):
            pos, tan = track.point_at(rng.uniform(0, track.length))
            left = Vec3(-tan.y, tan.x, 0)
            side = rng.choice((-1, 1))
            c = pos + left * (side * (W / 2 + off_min + rng.uniform(0, off_max - off_min)))
            if track.nearest(c)[0] < W / 2 + 8 + r:            # never on or right next to the road
                continue
            if any((c.x - px) ** 2 + (c.y - py) ** 2 < (r + pr + 4) ** 2 for px, py, pr in self.building_spots):
                continue
            self.building_spots.append((c.x, c.y, r))
            return c, tan, side
        return None

    def _decorate(self):
        th = self.theme
        self.neon = th["neon"]
        self.bld = self.root.attachNewNode("buildings")          # lit-window boxes (merged into few draw calls)
        self.bld.setTexture(_window_texture(self.rng, th["windows"]))
        self.bld.setLightOff()
        self.solid = self.root.attachNewNode("solid")            # ordinary lit objects (rocks, containers...)
        self.groups = [self.root.attachNewNode(f"neon_group{i}") for i in range(3)]
        for g in self.groups:
            g.setLightOff()
        self.beacon_root = self.root.attachNewNode("beacons")
        self.beacon_root.setLightOff()
        self.signs_root = self.root.attachNewNode("signs")
        self.signs_root.setLightOff()

        {"city": self._style_city, "desert": self._style_desert, "harbor": self._style_harbor}[th["style"]]()

        self.bld.flattenStrong()                                 # thousands of faces, only a few draw calls
        self.solid.flattenStrong()
        for gi, g in enumerate(self.groups):
            g.flattenStrong()
            self.pulsers.append((g, gi * 2.1, 1.4 + 0.5 * gi, 0.55))
        self.beacon_root.flattenStrong()
        self.beacons = self.beacon_root

    # ---- shared pieces
    def _tower(self, c, heading, w, d, h, strip=True, beacon=False, brightness=None):
        rng = self.rng
        k = brightness or rng.uniform(0.7, 1.0)
        b = make_textured_box(w, d, h, (k, k, k, 1), name="building")
        b.reparentTo(self.bld)
        b.setPos(c.x, c.y, h / 2)
        b.setH(heading)
        if strip:
            gi = rng.randrange(3)
            st = make_box(w + 0.5, d + 0.5, 0.8, self.neon[gi], "roof_strip")
            st.reparentTo(self.groups[gi])
            st.setPos(c.x, c.y, h)
            st.setH(heading)
        if beacon:
            bc = make_box(1.2, 1.2, 1.2, (1, 0.1, 0.1, 1), "beacon")
            bc.reparentTo(self.beacon_root)
            bc.setPos(c.x, c.y, h + 3)

    def _sign(self, c, heading, side, w, d, h, low=0.35, high=0.75):
        """A neon word on the wall that faces the road."""
        rng = self.rng
        word = rng.choice(self.theme["sign_words"])
        tn = TextNode("sign")
        tn.setText(word)
        tn.setAlign(TextNode.ACenter)
        tn.setTextColor(*rng.choice(self.neon))
        pivot = self.signs_root.attachNewNode("pivot")
        pivot.setPos(c.x, c.y, 0)
        pivot.setH(heading)
        np = pivot.attachNewNode(tn.generate())
        np.setScale(min(5.5, 0.8 * d / (len(word) * 0.62)))
        np.setPos(side * (w / 2 + 0.3), 0, h * rng.uniform(low, high))
        np.setH(90 * side)                                       # text faces the road
        self.signs.append((np, rng.uniform(0, 6.28), rng.uniform(1.2, 3.0)))

    # ---- NEON CITY: skyscrapers
    def _style_city(self):
        rng = self.rng
        wanted = 140 if self.high else 60
        placed = 0
        for _ in range(wanted * 12):
            if placed >= wanted:
                break
            w, d, h = rng.uniform(14, 30), rng.uniform(14, 30), rng.uniform(22, 95)
            spot = self._spot(math.hypot(w, d) / 2, 14, 94)
            if not spot:
                continue
            c, tan, side = spot
            placed += 1
            heading = heading_from_vec(tan)
            self._tower(c, heading, w, d, h, beacon=h > 60)
            if self.high and h > 32 and rng.random() < 0.35:
                self._sign(c, heading, side, w, d, h)

    # ---- CYBER DESERT: low ruins, glowing pylons, rocks
    def _style_desert(self):
        rng = self.rng
        hi = self.high
        for _ in range((55 if hi else 25) * 10):                  # ruins
            if len(self.building_spots) >= (55 if hi else 25):
                break
            w, d, h = rng.uniform(16, 34), rng.uniform(12, 22), rng.uniform(5, 16)
            spot = self._spot(math.hypot(w, d) / 2, 16, 90)
            if not spot:
                continue
            c, tan, side = spot
            heading = heading_from_vec(tan)
            self._tower(c, heading, w, d, h, strip=rng.random() < 0.6)
            if hi and rng.random() < 0.4:
                self._sign(c, heading, side, w, d, h, 0.45, 0.8)
        for _ in range(40 if hi else 18):                         # tall glowing pylons
            h = rng.uniform(35, 80)
            spot = self._spot(4, 18, 100)
            if not spot:
                continue
            c, tan, side = spot
            body = make_box(3.0, 3.0, h, (0.12, 0.06, 0.08, 1), "pylon")
            body.reparentTo(self.solid)
            body.setPos(c.x, c.y, h / 2)
            for frac in (0.3, 0.55, 0.8):
                gi = rng.randrange(3)
                band = make_box(3.6, 3.6, 0.9, self.neon[gi], "band")
                band.reparentTo(self.groups[gi])
                band.setPos(c.x, c.y, h * frac)
            bc = make_box(1.2, 1.2, 1.2, (1, 0.1, 0.1, 1), "beacon")
            bc.reparentTo(self.beacon_root)
            bc.setPos(c.x, c.y, h + 2)
        for _ in range(90 if hi else 30):                         # rocks
            sz = rng.uniform(6, 16)
            spot = self._spot(sz * 0.7, 16, 110)
            if not spot:
                continue
            c, tan, side = spot
            k = rng.uniform(0.7, 1.1)
            rock = make_box(sz, sz * rng.uniform(0.6, 1.2), sz * rng.uniform(0.35, 0.8),
                            (0.34 * k, 0.20 * k, 0.12 * k, 1), "rock")
            rock.reparentTo(self.solid)
            rock.setPos(c.x, c.y, sz * 0.2)
            rock.setHpr(rng.uniform(0, 360), rng.uniform(-8, 8), rng.uniform(-8, 8))

    # ---- NIGHT HARBOR: warehouses, container stacks, gantry cranes
    def _style_harbor(self):
        rng = self.rng
        hi = self.high
        for _ in range(300):                                      # warehouses
            if len(self.building_spots) >= (22 if hi else 10):
                break
            w, d, h = rng.uniform(30, 60), rng.uniform(14, 22), rng.uniform(10, 18)
            spot = self._spot(math.hypot(w, d) / 2, 16, 100)
            if not spot:
                continue
            c, tan, side = spot
            heading = heading_from_vec(tan)
            self._tower(c, heading, d, w, h, brightness=rng.uniform(0.6, 0.9))   # long side along the road
            if hi and rng.random() < 0.5:
                self._sign(c, heading, side, d, w, h, 0.4, 0.8)
        for _ in range(45 if hi else 20):                         # container stacks
            spot = self._spot(16, 16, 110)
            if not spot:
                continue
            c, tan, side = spot
            heading = heading_from_vec(tan)
            fwd, right = tan, Vec3(tan.y, -tan.x, 0)
            for col in range(rng.randint(2, 4)):
                for row in range(rng.randint(1, 2)):
                    stack = rng.randint(1, 3)
                    colour = rng.choice(CONTAINER_COLOURS)
                    for lvl in range(stack):
                        p = c + right * (row * 3.4 - 1.7) + fwd * (col * 12.6 - 18)
                        box = make_box(2.6, 12, 2.6, colour, "container")
                        box.reparentTo(self.solid)
                        box.setPos(p.x, p.y, 1.3 + lvl * 2.65)
                        box.setH(heading)
        for _ in range(8 if hi else 4):                           # gantry cranes
            spot = self._spot(20, 18, 70)
            if not spot:
                continue
            c, tan, side = spot
            heading = heading_from_vec(tan)
            crane = self.solid.attachNewNode("crane")
            crane.setPos(c.x, c.y, 0)
            crane.setH(heading)
            steel = (0.22, 0.26, 0.34, 1)
            for lx in (-7, 7):
                for ly in (-12, 12):
                    leg = make_box(1.0, 1.0, 30, steel, "leg")
                    leg.reparentTo(crane)
                    leg.setPos(lx, ly, 15)
            beam = make_box(6, 40, 2.2, steel, "beam")
            beam.reparentTo(crane)
            beam.setPos(0, 6, 31)
            gi = rng.randrange(3)
            band = make_box(6.4, 40.4, 0.5, self.neon[gi], "crane_band")
            band.reparentTo(self.groups[gi])
            band.setPos(self.root.getRelativePoint(crane, Vec3(0, 6, 29.6)))
            band.setH(heading)
            bc = make_box(1.2, 1.2, 1.2, (1, 0.1, 0.1, 1), "beacon")
            bc.reparentTo(self.beacon_root)
            bc.setPos(self.root.getRelativePoint(crane, Vec3(0, 26, 33)))

    # ------------------------------------------------------------------ street lamps
    def _lamps(self):
        track, W, th = self.track, self.track.width, self.theme
        post_root = self.root.attachNewNode("lamps")
        post_root.setLightOff()
        pool_verts, pool_tris = [], []
        n = len(track.points)
        for i in range(0, n, 7):
            for side, col in ((1, th["left"]), (-1, th["right"])):
                p = track.points[i] + track.lefts[i] * (side * (W / 2 + 3.0))
                heading = heading_from_vec(track.tangents[i])
                pole = make_box(0.5, 0.5, 9.0, (0.05, 0.05, 0.12, 1), "pole")
                pole.reparentTo(post_root)
                pole.setPos(p.x, p.y, 4.5)
                head = make_box(0.8, 1.8, 0.5, col, "lamp_head")
                head.reparentTo(post_root)
                head.setPos(p.x, p.y, 9.2)
                head.setH(heading)
                cx = track.points[i] + track.lefts[i] * (side * (W / 2 - 4.0))
                base = len(pool_verts)
                pool_verts.append(((cx.x, cx.y, 0.09), (0, 0, 1), (col[0], col[1], col[2], 0.28)))
                for k in range(16):
                    a = 2 * math.pi * k / 16
                    pool_verts.append(((cx.x + 11 * math.cos(a), cx.y + 11 * math.sin(a), 0.09),
                                       (0, 0, 1), (col[0], col[1], col[2], 0.0)))
                for k in range(16):
                    pool_tris.append((base, base + 1 + k, base + 1 + (k + 1) % 16))
        post_root.flattenStrong()
        pools = build_mesh("lamp_pools", pool_verts, pool_tris)
        pools.reparentTo(self.root)
        pools.setLightOff()
        pools.setFogOff()
        pools.setDepthWrite(False)
        pools.setBin("fixed", 20)
        _additive(pools)

    # ------------------------------------------------------------------ animation
    def update(self, dt):
        self.t += dt
        t = self.t
        for node, phase, speed, low in self.pulsers:          # neon strips breathe
            k = low + (1.0 - low) * (0.5 + 0.5 * math.sin(t * speed + phase))
            node.setColorScale(k, k, k, 1)
        for node, phase, speed in self.signs:                 # signs pulse, and now and then flicker
            k = 0.65 + 0.35 * math.sin(t * speed + phase)
            if int(t * 9 + phase * 7) % 29 == 0:
                k *= 0.25
            node.setColorScale(k, k, k, 1)
        if self.beacons is not None:                          # aircraft lights blink
            on = 1.0 if math.sin(t * 3.2) > 0.2 else 0.12
            self.beacons.setColorScale(on, on, on, 1)

    # ------------------------------------------------------------------ cleanup
    def destroy(self):
        render = self.base.render
        for light in self.lights:
            render.clearLight(light)
            light.removeNode()
        self.lights = []
        render.clearFog()
        if self.sky:
            self.sky.removeNode()
        self.root.removeNode()