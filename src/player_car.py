"""PlayerCar: keyboard control + nitro boost on top of Car (Tasks 3 and 8)."""
from panda3d.core import ModifierButtons
import config
from car import Car

ACCEL_KEYS = ("w", "arrow_up")
BRAKE_KEYS = ("s", "arrow_down")
LEFT_KEYS = ("a", "arrow_left")
RIGHT_KEYS = ("d", "arrow_right")
NITRO_KEYS = ("space",)


class PlayerCar(Car):
    def __init__(self, base, parent, **kw):
        super().__init__(parent, **kw)
        self.held = set()
        # ignore shift/ctrl/alt so "shift-w" does not break the key events
        for bt in (base.buttonThrowers or []):   # empty when running headless
            bt.node().setModifierButtons(ModifierButtons())
        for k in ACCEL_KEYS + BRAKE_KEYS + LEFT_KEYS + RIGHT_KEYS + NITRO_KEYS:
            base.accept(k, self.held.add, [k])
            base.accept(k + "-up", self.held.discard, [k])
        self._reset_nitro()

    # ---------------- nitro ----------------
    def _reset_nitro(self):
        self.nitro_energy = config.NITRO_MAX
        self.nitro_active = False
        self.nitro_locked = False      # True after running empty, until the bar refills a little

    @property
    def nitro_level(self):
        """0.0 (empty) .. 1.0 (full) - used by the HUD."""
        return self.nitro_energy / config.NITRO_MAX

    def _update_nitro(self, dt, wants_boost):
        if self.nitro_locked and self.nitro_energy >= config.NITRO_MIN_RESTART:
            self.nitro_locked = False
        self.nitro_active = wants_boost and self.nitro_energy > 0 and not self.nitro_locked
        if self.nitro_active:
            self.nitro_energy -= config.NITRO_DRAIN * dt
            if self.nitro_energy <= 0:
                self.nitro_energy = 0.0
                self.nitro_locked = True
                self.nitro_active = False
        else:
            self.nitro_energy = min(config.NITRO_MAX, self.nitro_energy + config.NITRO_RECHARGE * dt)

    def reset(self, pos=(0, 0, 0), heading=0.0):
        super().reset(pos, heading)
        self._reset_nitro()

    # ---------------- input ----------------
    def _any(self, keys):
        return any(k in self.held for k in keys)

    def read_input(self):
        throttle = 1.0 if self._any(ACCEL_KEYS) else 0.0
        brake = 1.0 if self._any(BRAKE_KEYS) else 0.0
        steer = (1.0 if self._any(LEFT_KEYS) else 0.0) - (1.0 if self._any(RIGHT_KEYS) else 0.0)
        return throttle, brake, steer

    def update(self, dt, locked=False):
        if locked:                      # countdown / race over: engine idles, no input, no boost
            self.nitro_active = False
            super().update(dt, 0, 0, 0)
            return
        throttle, brake, steer = self.read_input()
        # boost works while Space is held and you are not braking
        self._update_nitro(dt, self._any(NITRO_KEYS) and brake == 0)
        if self.nitro_active:
            throttle = 1.0              # the boost pushes the car forward by itself
            super().update(dt, throttle, brake, steer,
                           speed_mult=config.NITRO_MULT_SPEED, accel_mult=config.NITRO_MULT_ACCEL)
        else:
            super().update(dt, throttle, brake, steer)