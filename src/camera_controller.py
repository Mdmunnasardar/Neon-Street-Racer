"""Smooth 3D chase camera (Task 2)."""
import math
from panda3d.core import Vec3
import config


class ChaseCamera:
    def __init__(self, base, target):
        self.base = base
        self.target = target            # NodePath to follow
        self.fov = config.CAM_BASE_FOV
        self.fov_boost = 0.0            # extra FOV (nitro effect, Task 8)
        base.disableMouse()
        base.camLens.setNearFar(0.5, 3000)
        self.snap()

    def _desired(self):
        fwd = self.base.render.getRelativeVector(self.target, Vec3(0, 1, 0))
        fwd.setZ(0)
        fwd.normalize()
        pos = self.target.getPos(self.base.render)
        return pos - fwd * config.CAM_DISTANCE + Vec3(0, 0, config.CAM_HEIGHT)

    def _look(self):
        cam = self.base.camera
        cam.lookAt(self.target.getPos(self.base.render) + Vec3(0, 0, config.CAM_LOOK_HEIGHT))

    def snap(self):
        """Jump straight behind the car (used on race start / restart)."""
        self.base.camera.setPos(self._desired())
        self._look()

    def set_boost(self, amount):
        self.fov_boost = amount

    def update(self, dt, speed_ratio=0.0):
        k = 1.0 - math.exp(-config.CAM_SMOOTH * dt)
        cam = self.base.camera
        cam.setPos(cam.getPos() + (self._desired() - cam.getPos()) * k)
        self._look()
        target_fov = config.CAM_BASE_FOV + config.CAM_SPEED_FOV * max(0.0, min(1.0, speed_ratio)) + self.fov_boost
        self.fov += (target_fov - self.fov) * k
        self.base.camLens.setFov(self.fov)

    def orbit(self, angle_deg, radius=11.0, height=4.0):
        """Slow orbit around the target (used behind the main menu)."""
        a = math.radians(angle_deg)
        p = self.target.getPos(self.base.render)
        self.base.camera.setPos(p.x + math.cos(a) * radius, p.y + math.sin(a) * radius, p.z + height)
        self._look()
        self.base.camLens.setFov(config.CAM_BASE_FOV)