"""Nitro particles, sparks, neon glow (Tasks 8, 11)."""
"""Visual effects: nitro flame trail + boost glow (Task 8). More effects come in Task 11."""
import math
import random
from panda3d.core import ColorBlendAttrib, CardMaker, PNMImage, Point3, Texture, Vec3
import config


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
        tex = _soft_dot_texture()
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