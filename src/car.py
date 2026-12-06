"""Base Car class: 3D model built from primitives + kinematic arcade movement (Task 3)."""
import math
from panda3d.core import NodePath, Point3, TransformState, Vec3
from panda3d.bullet import BulletBoxShape, BulletRigidBodyNode
import config
from shapes import make_box, make_cylinder


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


class Car:
    """Forward is +Y. Heading (H) turns the car left when increased."""

    def __init__(self, parent, body_color=(1.0, 0.1, 0.8, 1), glow_color=(0.0, 1.0, 1.0, 1), name="car"):
        self.root = parent.attachNewNode(name)      # moves + turns (heading only)
        self.body_np = self.root.attachNewNode("tilt")  # leans / pitches visually
        self.wheels = []
        self.speed = 0.0
        self._prev_speed = 0.0
        self._steer_vis = 0.0
        self.world = None
        self.collider = None
        self.hit_cooldown = 0.0
        self._build_model(body_color, glow_color)

    # ---------- model ----------
    def _build_model(self, body_color, glow_color):
        b = self.body_np
        dark = (0.04, 0.06, 0.14, 1)

        body = make_box(2.0, 4.2, 0.7, body_color, "body")
        body.reparentTo(b)
        body.setPos(0, 0, 0.75)

        nose = make_box(1.7, 1.0, 0.35, body_color, "nose")
        nose.reparentTo(b)
        nose.setPos(0, 1.9, 0.62)

        cabin = make_box(1.6, 1.9, 0.6, dark, "cabin")
        cabin.reparentTo(b)
        cabin.setPos(0, -0.3, 1.38)

        spoiler = make_box(1.9, 0.45, 0.08, dark, "spoiler")
        spoiler.reparentTo(b)
        spoiler.setPos(0, -1.95, 1.55)
        for sx in (-0.6, 0.6):
            post = make_box(0.08, 0.1, 0.45, dark, "post")
            post.reparentTo(b)
            post.setPos(sx, -1.95, 1.3)

        glow = make_box(1.7, 3.8, 0.05, glow_color, "underglow")
        glow.reparentTo(b)
        glow.setPos(0, 0, 0.22)
        glow.setLightOff()

        for sx in (-0.7, 0.7):
            hl = make_box(0.4, 0.08, 0.18, (1, 1, 0.8, 1), "headlight")
            hl.reparentTo(b)
            hl.setPos(sx, 2.12, 0.78)
            hl.setLightOff()
            tl = make_box(0.45, 0.08, 0.14, (1, 0.05, 0.05, 1), "taillight")
            tl.reparentTo(b)
            tl.setPos(sx, -2.12, 0.85)
            tl.setLightOff()

        # wheels: pivot spins (pitch), cylinder is turned so its axis lies along X
        for sx, sy in ((-1.1, 1.4), (1.1, 1.4), (-1.1, -1.4), (1.1, -1.4)):
            pivot = b.attachNewNode("wheel_pivot")
            pivot.setPos(sx, sy, config.WHEEL_RADIUS)
            tyre = make_cylinder(config.WHEEL_RADIUS, 0.4, 20, (0.03, 0.03, 0.05, 1), "tyre")
            tyre.reparentTo(pivot)
            tyre.setR(90)
            rim = make_cylinder(config.WHEEL_RADIUS * 0.55, 0.42, 12, glow_color, "rim")
            rim.reparentTo(pivot)
            rim.setR(90)
            rim.setLightOff()
            self.wheels.append(pivot)

    # ---------- collisions (Task 4) ----------
    def attach_collision(self, world):
        """Give the car a Bullet collision box. Walls and (later) other cars are tested against it."""
        if self.collider is not None:                 # moving to a new world (new track): drop the old box
            self.collider.removeNode()
        self.world = world
        node = BulletRigidBodyNode(self.root.getName() + "_collider")
        sx, sy, sz = config.CAR_COLLIDER_SIZE
        node.addShape(BulletBoxShape(Vec3(sx / 2, sy / 2, sz / 2)),
                      TransformState.makePos(Point3(0, 0, 0.8)))
        node.setKinematic(True)                 # we move the car ourselves; Bullet only detects contacts
        node.setDeactivationEnabled(False)
        self.collider = self.root.attachNewNode(node)
        world.attachRigidBody(node)

    def handle_collisions(self, dt):
        """Push the car out of whatever it touches (walls or other cars) and apply the speed penalty.
        Returns None, or a dict {"impact": float, "hard": bool, "with_car": bool} when something was hit."""
        if self.world is None:
            return None
        self.hit_cooldown = max(0.0, self.hit_cooldown - dt)
        # one tiny step so Bullet notices where the cars moved to (they are kinematic)
        self.world.doPhysics(0.001, 1, 0.001)
        own_name = self.collider.node().getName()
        result = self.world.contactTest(self.collider.node())
        # Copy the numbers out of each contact right away: Bullet's contact objects are
        # temporary, and keeping a reference to one after the loop gives garbage values.
        best_depth, n, hit_point, with_car = 0.0, None, None, False
        for c in result.getContacts():
            mp = c.getManifoldPoint()
            depth = mp.getDistance()
            nrm = Vec3(mp.getNormalWorldOnB())
            nrm.setZ(0)
            if not (nrm.lengthSquared() > 0.25):        # skip empty / NaN normals
                continue
            if depth < best_depth:
                names = (c.getNode0().getName(), c.getNode1().getName())
                other = names[1] if names[0] == own_name else names[0]
                best_depth, n, hit_point = depth, nrm, Point3(mp.getPositionWorldOnB())
                with_car = other.endswith("_collider")
        if n is None:
            return None

        n.normalize()
        car_pos = self.root.getPos()
        if n.dot(car_pos - hit_point) < 0:               # make the normal point away from what we hit
            n = -n
        # walls: push out fully. Other cars: both cars move, so each takes a share.
        share = 0.6 if with_car else 1.0
        self.root.setPos(car_pos + n * (-best_depth * share + 0.02))

        fwd = self.root.getQuat().getForward()
        fwd.setZ(0)
        move_dir = fwd if self.speed >= 0 else -fwd
        impact = -(move_dir * abs(self.speed)).dot(n)            # speed going into the obstacle
        hard = False
        if impact > config.HIT_MIN_IMPACT and self.hit_cooldown <= 0:
            loss = config.CAR_HIT_SPEED_LOSS if with_car else config.COLLISION_SPEED_LOSS
            self.speed *= 1.0 - loss
            self.hit_cooldown = config.HIT_COOLDOWN
            hard = True
        elif not with_car:
            self.speed *= max(0.0, 1.0 - config.WALL_SCRAPE_DRAG * dt)   # scraping drag

        # turn the car so it slides along a wall instead of sticking to it
        if not with_car and self.speed > 1.0:
            t = Vec3(-n.y, n.x, 0)
            if move_dir.dot(t) < 0:
                t = -t
            if abs(move_dir.dot(t)) > 0.2:
                target_h = math.degrees(math.atan2(-t.x, t.y))
                diff = (target_h - self.root.getH() + 180.0) % 360.0 - 180.0
                self.root.setH(self.root.getH() + diff * min(1.0, config.WALL_SLIDE_TURN * dt))
        return {"impact": impact, "hard": hard, "with_car": with_car,
                "point": Point3(hit_point), "normal": Vec3(n)}

    # ---------- state ----------
    def reset(self, pos=(0, 0, 0), heading=0.0):
        self.root.setPos(*pos)
        self.root.setH(heading)
        self.speed = 0.0
        self._prev_speed = 0.0
        self.body_np.setHpr(0, 0, 0)

    def get_speed_kmh(self):
        return abs(self.speed) * config.KMH_FACTOR

    # ---------- movement ----------
    def update(self, dt, throttle=0.0, brake=0.0, steer=0.0, speed_mult=1.0, accel_mult=1.0):
        """throttle/brake in 0..1, steer in -1 (right) .. +1 (left)."""
        max_speed = config.MAX_SPEED * speed_mult
        accel = config.ACCELERATION * accel_mult
        start_speed = self.speed

        if throttle > 0:
            # accelerate harder at low speed, ease off near top speed
            ease = 1.0 - 0.6 * _clamp(self.speed / max_speed, 0, 1)
            self.speed += accel * ease * throttle * dt
        if brake > 0:
            if self.speed > 0.5:
                self.speed -= config.BRAKE_FORCE * brake * dt     # brake
            else:
                self.speed -= accel * 0.6 * brake * dt            # then reverse
        if throttle <= 0 and brake <= 0:
            f = config.FRICTION * dt
            if abs(self.speed) <= f:
                self.speed = 0.0
            else:
                self.speed -= math.copysign(f, self.speed)

        if self.speed > max_speed:
            # above top speed (a boost just ended): slow down smoothly instead of snapping,
            # even if the throttle is still pressed
            self.speed = max(max_speed, min(self.speed, start_speed - config.OVERSPEED_DECAY * dt))
        else:
            self.speed = _clamp(self.speed, -config.REVERSE_MAX_SPEED, max_speed)

        # steering depends on speed: none when parked, full at STEER_FULL_SPEED, damped near top speed
        ratio = abs(self.speed) / config.MAX_SPEED
        authority = _clamp(ratio / config.STEER_FULL_SPEED, 0, 1)
        authority *= 1.0 - config.HIGH_SPEED_STEER_DAMP * _clamp(ratio, 0, 1)
        direction = 1.0 if self.speed >= 0 else -1.0
        self.root.setH(self.root.getH() + steer * config.STEER_RATE * authority * direction * dt)

        # move along heading
        fwd = self.root.getQuat().getForward()
        self.root.setPos(self.root.getPos() + fwd * (self.speed * dt))

        self._animate(dt, steer, ratio)

    def _animate(self, dt, steer, ratio):
        # wheel spin: rolling forward = negative pitch about X
        spin = math.degrees(self.speed / config.WHEEL_RADIUS) * dt
        for w in self.wheels:
            w.setP(w.getP() - spin)

        # body lean (roll) and nose dive/squat (pitch), smoothed
        accel_amount = _clamp((self.speed - self._prev_speed) / max(dt, 1e-4) / config.ACCELERATION, -1.5, 1.0)
        self._prev_speed = self.speed
        k = 1.0 - math.exp(-config.BODY_TILT_SMOOTH * dt)
        target_roll = -steer * _clamp(ratio, 0, 1) * config.BODY_ROLL_MAX
        target_pitch = accel_amount * config.BODY_PITCH_MAX
        b = self.body_np
        b.setR(b.getR() + (target_roll - b.getR()) * k)
        b.setP(b.getP() + (target_pitch - b.getP()) * k)