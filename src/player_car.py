"""Keyboard input, nitro, camera hooks (Tasks 3, 8)."""
"""PlayerCar: keyboard control on top of Car (Task 3). Nitro is added in Task 8."""
from panda3d.core import ModifierButtons
from car import Car

ACCEL_KEYS = ("w", "arrow_up")
BRAKE_KEYS = ("s", "arrow_down")
LEFT_KEYS = ("a", "arrow_left")
RIGHT_KEYS = ("d", "arrow_right")


class PlayerCar(Car):
    def __init__(self, base, parent, **kw):
        super().__init__(parent, **kw)
        self.held = set()
        # ignore shift/ctrl/alt so "shift-w" does not break the key events
        for bt in (base.buttonThrowers or []):   # empty when running headless
            bt.node().setModifierButtons(ModifierButtons())
        for k in ACCEL_KEYS + BRAKE_KEYS + LEFT_KEYS + RIGHT_KEYS:
            base.accept(k, self.held.add, [k])
            base.accept(k + "-up", self.held.discard, [k])

    def _any(self, keys):
        return any(k in self.held for k in keys)

    def read_input(self):
        throttle = 1.0 if self._any(ACCEL_KEYS) else 0.0
        brake = 1.0 if self._any(BRAKE_KEYS) else 0.0
        steer = (1.0 if self._any(LEFT_KEYS) else 0.0) - (1.0 if self._any(RIGHT_KEYS) else 0.0)
        return throttle, brake, steer

    def update(self, dt, locked=False):
        if locked:                      # countdown: engine idles, no input
            super().update(dt, 0, 0, 0)
            return
        throttle, brake, steer = self.read_input()
        super().update(dt, throttle, brake, steer)