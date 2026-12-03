"""AICar: a computer-driven racing car that follows the track (Task 6)."""
import math
import random
from panda3d.core import Vec3
import config
from car import Car
from track import heading_from_vec


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


class AICar(Car):
    def __init__(self, parent, track, skill=0.9, lane=0.0, **kw):
        super().__init__(parent, **kw)
        self.track = track
        self.skill = skill                    # 1.0 = fastest driver, lower = slower
        self.base_lane = lane                 # preferred sideways offset from the centre line
        self.phase = random.uniform(0, 6.28)  # makes each car wander a little differently
        self._reset_ai()

    def _reset_ai(self):
        self.hint = None                      # last track segment (speeds up the search)
        self.s = 0.0                          # distance along the track
        self.stuck_time = 0.0
        self.age = 0.0

    def reset(self, pos=(0, 0, 0), heading=0.0):
        super().reset(pos, heading)
        self._reset_ai()

    # ------------------------------------------------------------------
    def update(self, dt, others=(), racing=True, stopping=False):
        """others: the other cars on the track (used to avoid crashing into them).
        stopping=True: the race is over, so brake to a halt while staying on the road."""
        if not racing:                        # countdown: engine idles
            Car.update(self, dt, 0, 0, 0)
            return

        track = self.track
        pos = self.root.getPos()
        _, self.s, self.hint = track.progress(pos, self.hint)
        self.age += dt

        # --- where to aim: a point ahead on the track, slightly off the centre line
        half = track.width / 2 - 3.5
        lane = _clamp(self.base_lane + math.sin(self.age * 0.4 + self.phase) * 1.5, -half, half)
        look = config.AI_LOOKAHEAD + abs(self.speed) * 0.45
        tpos, ttan = track.point_at(self.s + look)
        target = tpos + Vec3(-ttan.y, ttan.x, 0) * lane
        want = heading_from_vec(target - pos)
        err = (want - self.root.getH() + 180.0) % 360.0 - 180.0
        steer = err / 18.0

        # --- avoid other cars
        fwd = self.root.getQuat().getForward()
        fwd.setZ(0)
        right = Vec3(fwd.y, -fwd.x, 0)
        avoid, slow = 0.0, 1.0
        for o in others:
            rel = o.root.getPos() - pos
            ahead = rel.dot(fwd)
            if 0 < ahead < config.AI_AVOID_DISTANCE:
                lat = rel.dot(right)
                if abs(lat) < 3.8:
                    avoid += (1.0 if lat >= 0 else -1.0) * (1.0 - ahead / config.AI_AVOID_DISTANCE) * 0.9
                    if ahead < 8 and abs(lat) < 2.8:
                        slow = min(slow, 0.7)         # right behind someone: ease off
        steer = _clamp(steer + avoid, -1.0, 1.0)

        # --- how fast to go: slower when the road ahead bends
        _, t0 = track.point_at(self.s)
        _, t1 = track.point_at(self.s + 45)
        bend = math.acos(_clamp(t0.dot(t1), -1.0, 1.0))
        curvature = max(bend / 45.0, 1e-4)
        cap = config.AI_SPEED_FRACTION * self.skill * config.AI_DIFFICULTY    # share of MAX_SPEED
        v_target = min(config.MAX_SPEED * cap, math.sqrt(config.AI_CORNER_GRIP / curvature))
        v_target = max(v_target, config.AI_MIN_CORNER_SPEED * self.skill) * slow
        if stopping:
            v_target = 0.0

        if self.speed < v_target:
            throttle, brake = 1.0, 0.0
        elif self.speed > v_target + 5.0:
            throttle, brake = 0.0, 0.6
        else:
            throttle, brake = 0.0, 0.0
        Car.update(self, dt, throttle, brake, steer, speed_mult=cap)

        # --- stuck? put the car back on the track
        if stopping:
            return
        if abs(self.speed) < 3.0:
            self.stuck_time += dt
        else:
            self.stuck_time = 0.0
        if self.stuck_time > config.AI_STUCK_SECONDS:
            p, t = track.point_at(self.s + 4.0)
            self.root.setPos(p.x, p.y, 0)
            self.root.setH(heading_from_vec(t))
            self.speed = 8.0
            self.stuck_time = 0.0