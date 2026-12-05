"""Visual effects: nitro flame trail + boost glow (Task 8). More effects come in Task 11."""
import math
import random
from panda3d.core import ColorBlendAttrib, CardMaker, PNMImage, Point3, Texture, Vec3
import config
from shapes import build_mesh


def _soft_dot_texture(size=64):
    """A soft white circle that fades to transparent at the edge (made in code, no image file)."""
    img = PNMImage(size, size, 4)
    c = (size - 1) / 2.0
    for y in range(size):
        for x in range(size):
            r = math.hypot(x - c, y - c) / c
            img.setXelA(x, y, 1, 1, 1, max(0.0, 1.0 - r) ** 1.6)
    tex = Texture("soft_dot")
    tex.load(img)
    return tex


_SOFT_TEX = None


def _get_soft_tex():
    """One shared soft-dot texture for all glow sprites."""
    global _SOFT_TEX
    if _SOFT_TEX is None:
        _SOFT_TEX = _soft_dot_texture()
    return _SOFT_TEX


def _additive(np):
    """Make a node add its light to the picture (glow) and not hide things behind it."""
    np.setLightOff()
    np.setFogOff()
    np.setDepthWrite(False)
    np.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha,
                                       ColorBlendAttrib.OOne))


def _lerp(a, b, t):
    return a + (b - a) * t


class NitroFlame:
    """Glowing flame trail from the car's two exhausts + a blue-white glow on the car body."""
    POOL = 90
    EXHAUSTS = (Point3(-0.6, -2.25, 0.75), Point3(0.6, -2.25, 0.75))

    def __init__(self, base, car):
        self.base, self.car = base, car
        self.root = base.render.attachNewNode("nitro_flames")
        self.root.setLightOff()
        self.root.setFogOff()
        self.root.setDepthWrite(False)
        self.root.setBin("fixed", 40)
        # additive blending = the flames add light, so they glow
        self.root.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd,
                                                  ColorBlendAttrib.OIncomingAlpha, ColorBlendAttrib.OOne))
        tex = _get_soft_tex()
        cm = CardMaker("flame")
        cm.setFrame(-0.5, 0.5, -0.5, 0.5)
        self.free, self.live = [], []
        for _ in range(self.POOL):
            np = self.root.attachNewNode(cm.generate())
            np.setTexture(tex)
            np.setBillboardPointEye()          # always faces the camera
            np.hide()
            self.free.append(np)
        self.acc = 0.0
        self.glow = 0.0
        self._side = 0

    # -------------------------------------------------------------- helpers
    def clear(self):
        for p in self.live:
            p["np"].hide()
            self.free.append(p["np"])
        self.live = []
        self.glow = 0.0
        self.car.body_np.clearColorScale()

    def _spawn(self):
        if not self.free:
            return
        np = self.free.pop()
        render = self.base.render
        self._side ^= 1
        pos = render.getRelativePoint(self.car.root, self.EXHAUSTS[self._side])
        fwd = render.getRelativeVector(self.car.root, Vec3(0, 1, 0))
        vel = fwd * (self.car.speed * 0.2 - 7.0) + Vec3(random.uniform(-1.2, 1.2),
                                                        random.uniform(-1.2, 1.2),
                                                        random.uniform(0.2, 1.4))
        np.setPos(pos)
        np.show()
        self.live.append({"np": np, "pos": Point3(pos), "vel": vel, "age": 0.0,
                          "life": random.uniform(0.28, 0.45)})

    # -------------------------------------------------------------- per frame
    def update(self, dt, active):
        if active:
            self.acc += config.NITRO_FLAME_RATE * dt
            while self.acc >= 1.0:
                self.acc -= 1.0
                self._spawn()
        else:
            self.acc = 0.0

        for p in self.live[:]:
            p["age"] += dt
            t = p["age"] / p["life"]
            if t >= 1.0:
                p["np"].hide()
                self.free.append(p["np"])
                self.live.remove(p)
                continue
            p["vel"] *= max(0.0, 1.0 - 1.5 * dt)
            p["pos"] += p["vel"] * dt
            np = p["np"]
            np.setPos(p["pos"])
            np.setScale(_lerp(1.4, 0.3, t))
            # white-cyan core -> blue -> violet, fading out
            if t < 0.5:
                r, g, b = _lerp(0.8, 0.2, t * 2), _lerp(1.0, 0.6, t * 2), 1.0
            else:
                r, g, b = _lerp(0.2, 0.6, (t - 0.5) * 2), _lerp(0.6, 0.1, (t - 0.5) * 2), 1.0
            np.setColorScale(r, g, b, (1.0 - t) ** 1.2)

        # glow on the car body while boosting (fades in and out smoothly)
        k = 1.0 - math.exp(-9.0 * dt)
        self.glow += ((1.0 if active else 0.0) - self.glow) * k
        if self.glow > 0.01:
            g = self.glow
            self.car.body_np.setColorScale(1.0 + 0.4 * g, 1.0 + 0.7 * g, 1.0 + 1.1 * g, 1.0)
        else:
            self.car.body_np.clearColorScale()


class CarGlow:
    """Light the car throws on the road: coloured underglow pool, headlight beam, red tail-light halos."""

    def __init__(self, base, car, glow_color, beam=0.5):
        self.root = car.root.attachNewNode("car_glow")
        _additive(self.root)
        self.root.setBin("fixed", 30)

        # underglow: soft oval of coloured light on the road under the car
        verts, tris = [(((0, 0, 0.07)), (0, 0, 1), (glow_color[0], glow_color[1], glow_color[2], 0.45))], []
        seg = 24
        for k in range(seg):
            a = 2 * math.pi * k / seg
            verts.append(((3.4 * math.cos(a), 5.0 * math.sin(a), 0.07), (0, 0, 1),
                          (glow_color[0], glow_color[1], glow_color[2], 0.0)))
        for k in range(seg):
            tris.append((0, 1 + k, 1 + (k + 1) % seg))
        build_mesh("underglow", verts, tris).reparentTo(self.root)

        # headlight beam: warm cone of light fading out ahead of the car
        if beam > 0:
            warm = (1.0, 0.95, 0.75)
            bv = [((-0.8, 2.0, 0.09), (0, 0, 1), (*warm, beam)), ((0.8, 2.0, 0.09), (0, 0, 1), (*warm, beam)),
                  ((5.5, 28.0, 0.09), (0, 0, 1), (*warm, 0.0)), ((-5.5, 28.0, 0.09), (0, 0, 1), (*warm, 0.0))]
            build_mesh("beam", bv, [(0, 1, 2), (0, 2, 3)]).reparentTo(self.root)

        # red halos around the tail lights (they ride on the body so they lean with it)
        cm = CardMaker("halo")
        cm.setFrame(-0.5, 0.5, -0.5, 0.5)
        self.halos = car.body_np.attachNewNode("tail_halos")
        _additive(self.halos)
        self.halos.setBin("fixed", 31)
        for sx in (-0.7, 0.7):
            h = self.halos.attachNewNode(cm.generate())
            h.setTexture(_get_soft_tex())
            h.setPos(sx, -2.2, 0.85)
            h.setScale(1.7)
            h.setColorScale(1.0, 0.1, 0.1, 0.9)
            h.setBillboardPointEye()


class SparkBurst:
    """Short-lived sparks that fly off when a car hits a wall or another car."""
    POOL = 160

    def __init__(self, base):
        self.base = base
        self.root = base.render.attachNewNode("sparks")
        _additive(self.root)
        self.root.setBin("fixed", 45)
        cm = CardMaker("spark")
        cm.setFrame(-0.5, 0.5, -0.5, 0.5)
        tex = _get_soft_tex()
        self.free, self.live = [], []
        for _ in range(self.POOL):
            np = self.root.attachNewNode(cm.generate())
            np.setTexture(tex)
            np.setBillboardPointEye()
            np.hide()
            self.free.append(np)

    def clear(self):
        for p in self.live:
            p["np"].hide()
            self.free.append(p["np"])
        self.live = []

    def emit(self, pos, normal, count):
        """pos: where the hit was, normal: direction away from the wall, count: how many sparks."""
        n = Vec3(normal)
        tangent = Vec3(-n.y, n.x, 0)
        for _ in range(count):
            if not self.free:
                return
            np = self.free.pop()
            vel = (n * random.uniform(3, 11) + tangent * random.uniform(-9, 9)
                   + Vec3(0, 0, random.uniform(1.5, 8)))
            start = Point3(pos.x, pos.y, max(0.3, min(pos.z, 1.5)))
            np.setPos(start)
            np.show()
            self.live.append({"np": np, "pos": start, "vel": vel, "age": 0.0,
                              "life": random.uniform(0.3, 0.65), "size": random.uniform(0.25, 0.5)})

    def update(self, dt):
        for p in self.live[:]:
            p["age"] += dt
            t = p["age"] / p["life"]
            p["vel"].setZ(p["vel"].z - 22.0 * dt)             # gravity
            p["pos"] += p["vel"] * dt
            if t >= 1.0 or p["pos"].z < 0.05:
                p["np"].hide()
                self.free.append(p["np"])
                self.live.remove(p)
                continue
            np = p["np"]
            np.setPos(p["pos"])
            np.setScale(p["size"] * (1.0 - 0.7 * t))
            # white-yellow -> orange, fading out
            np.setColorScale(1.0, _lerp(0.95, 0.35, t), _lerp(0.6, 0.1, t), 1.0 - t ** 2)


def try_enable_bloom(base):
    """Optional screen-wide glow using Panda3D's CommonFilters. Returns the filter object, or None
    if it is not supported on this PC (the game then simply runs without it)."""
    try:
        from direct.filter.CommonFilters import CommonFilters
        filters = CommonFilters(base.win, base.cam)
        ok = filters.setBloom(blend=(0, 0, 0, 1), mintrigger=0.6, maxtrigger=1.0, desat=0.3,
                              intensity=0.9, size="small")
        if not ok:
            print("Bloom filter not available on this graphics card - running without it.")
            return None
        return filters
    except Exception as exc:                                    # any driver/shader problem
        print(f"Bloom filter could not start ({exc}) - running without it.")
        return None