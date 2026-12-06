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
        self.lane_now = self.base_lane        # sideways offset the car is currently aiming for

    def reset(self, pos=(0, 0, 0), heading=0.0):
        super().reset(pos, heading)
        self._reset_ai()

    def destroy(self):
        self.root.removeNode()

    # ------------------------------------------------------------------
    def _plan_lane(self, preferred, half, obstacles):
        """Pick the sideways position closest to `preferred` that is clear of every obstacle
        ahead (like a driver choosing a line through the cones). The faster the car, the further
        ahead it looks, because changing lanes takes about a second."""
        L = self.track.length
        horizon = config.AI_PLAN_BASE + abs(self.speed) * config.AI_PLAN_TIME
        near = [o for o in obstacles if 0 < (o.s - self.s) % L < horizon or (o.s - self.s) % L > L - 4.0]
        if not near:
            return preferred
        best, best_cost = preferred, 1e9
        steps = int(half * 2 / 0.5) + 1
        for k in range(steps):
            cand = -half + k * 0.5
            if all(abs(cand - o.lateral) >= o.avoid_lat for o in near):
                cost = abs(cand - preferred) + 0.4 * abs(cand - self.lane_now)   # prefer small, smooth moves
                if cost < best_cost:
                    best, best_cost = cand, cost
        return best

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
        wanted = _clamp(self.base_lane + math.sin(self.age * 0.4 + self.phase) * 1.5, -half, half)
        wanted = self._plan_lane(wanted, half, [o for o in others if hasattr(o, "lateral")])
        # slide to the planned lane quickly but smoothly (up to 12 units per second sideways)
        self.lane_now += _clamp(wanted - self.lane_now, -12.0 * dt, 12.0 * dt)
        lane = self.lane_now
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
            planned = hasattr(o, "lateral")               # cones/barriers: lane planning already steers around them
            if planned:
                if 0 < ahead < 9 and abs(rel.dot(right)) < o.avoid_lat - 1.0:
                    slow = min(slow, 0.75)                # still about to hit it: ease off
                continue
            if 0 < ahead < config.AI_AVOID_DISTANCE:
                lat = rel.dot(right)
                clear = getattr(o, "avoid_lat", 3.8)      # cars: 3.8, cones: 2.6, barriers: 4.8
                if abs(lat) < clear:
                    avoid += (1.0 if lat >= 0 else -1.0) * (1.0 - ahead / config.AI_AVOID_DISTANCE) * 0.9
                    if ahead < 8 and abs(lat) < clear - 1.0:
                        slow = min(slow, 0.7)         # right behind someone / something: ease off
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