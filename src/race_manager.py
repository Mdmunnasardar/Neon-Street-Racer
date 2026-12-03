"""Laps, timer, positions, results (Tasks 5, 7)."""
"""Race logic: checkpoints, lap validation, race timer, finish, wrong-way detection (Task 5)."""
import math
from panda3d.core import Point3, Vec3
import config
from shapes import make_box
from track import heading_from_vec


def format_time(t):
    """Seconds -> 'mm:ss.mmm' (or dashes when there is no time yet)."""
    if t is None:
        return "--:--.---"
    m = int(t // 60)
    return f"{m:02d}:{t - m * 60:06.3f}"


class Gate:
    """A flat 'line' across the road. A car crosses it when it passes from behind to in front."""

    def __init__(self, track, s):
        self.s = s
        pos, tan = track.point_at(s)
        self.pos = Vec3(pos)
        self.tangent = Vec3(tan)
        self.left = Vec3(-tan.y, tan.x, 0)


class Racer:
    """Race progress of one car (player now, AI cars in Task 6)."""

    def __init__(self, car, name, is_player=False):
        self.car, self.name, self.is_player = car, name, is_player
        self.reset()

    def reset(self):
        self.started = False      # has the car crossed the start line for the first time?
        self.next_gate = 0        # 0 = start/finish line, 1..N-1 = checkpoints (must be passed in order)
        self.passed = 0           # checkpoints passed in the current lap
        self.lap = 1
        self.lap_start = 0.0
        self.lap_times = []
        self.finished = False
        self.finish_time = None
        self.prev_pos = None
        self.hint = None
        self.wrong_time = 0.0
        self.wrong_way = False

    @property
    def best_lap(self):
        return min(self.lap_times) if self.lap_times else None


class RaceManager:
    def __init__(self, base, track, total_laps=None, gate_count=None):
        self.base, self.track = base, track
        self.total_laps = total_laps or config.TOTAL_LAPS
        count = gate_count or config.CHECKPOINT_COUNT
        # gate 0 is the finish line (s = 0); the others are spread evenly around the lap
        self.gates = [Gate(track, track.length * k / count) for k in range(count)]
        self.racers = []
        self.player = None
        self.time = 0.0
        self.running = False
        self._build_arches()

    # ------------------------------------------------------------ setup
    def add_racer(self, car, name, is_player=False):
        racer = Racer(car, name, is_player)
        self.racers.append(racer)
        if is_player:
            self.player = racer
        return racer

    def reset(self):
        self.time = 0.0
        self.running = False
        for r in self.racers:
            r.reset()
        self._refresh_arches()

    def start(self):
        """Call at GO."""
        self.time = 0.0
        self.running = True
        for r in self.racers:
            r.prev_pos = Point3(r.car.root.getPos())

    def stop(self):
        self.running = False

    # ------------------------------------------------------------ per frame
    def update(self, dt):
        """Advance the race clock and check gates. Returns a list of events:
        ('start', racer) ('checkpoint', racer, n) ('lap', racer, lap_time) ('finish', racer)"""
        events = []
        if not self.running:
            return events
        self.time += dt
        for r in self.racers:
            if r.finished:
                continue
            pos = Point3(r.car.root.getPos())
            if r.prev_pos is not None:
                self._check_gate(r, r.prev_pos, pos, dt, events)
            r.prev_pos = pos
            if r.is_player:
                self._check_wrong_way(r, pos, dt)
        if any(e[1] is self.player for e in events):
            self._refresh_arches()
        return events

    def _check_gate(self, r, prev, cur, dt, events):
        gate = self.gates[r.next_gate]
        sa = (prev - gate.pos).dot(gate.tangent)
        sb = (cur - gate.pos).dot(gate.tangent)
        if not (sa < 0 <= sb):                       # must cross from behind to in front (forward)
            return
        if (cur - prev).length() > 30:               # a teleport/restart, not a drive-through
            return
        if abs((cur - gate.pos).dot(gate.left)) > self.track.width / 2 + 2:
            return                                    # crossed outside the road
        t_cross = self.time - dt * (sb / max(sb - sa, 1e-9))     # exact moment of crossing

        if r.next_gate == 0:
            if not r.started:                         # first time over the line: the race is on
                r.started = True
                r.next_gate = 1
                events.append(("start", r))
                return
            lap_time = t_cross - r.lap_start          # all checkpoints were passed in order
            r.lap_times.append(lap_time)
            r.lap_start = t_cross
            events.append(("lap", r, lap_time))
            if len(r.lap_times) >= self.total_laps:
                r.finished = True
                r.finish_time = t_cross
                events.append(("finish", r))
            else:
                r.lap += 1
                r.passed = 0
                r.next_gate = 1
        else:
            r.passed += 1
            events.append(("checkpoint", r, r.next_gate))
            r.next_gate = (r.next_gate + 1) % len(self.gates)

    def _check_wrong_way(self, r, pos, dt):
        d, s, idx = self.track.progress(pos, r.hint)
        r.hint = idx
        fwd = r.car.root.getQuat().getForward()
        fwd.setZ(0)
        move = fwd if r.car.speed >= 0 else -fwd
        if abs(r.car.speed) > 5 and move.dot(self.track.tangents[idx]) < -0.3:
            r.wrong_time += dt
        else:
            r.wrong_time = 0.0
        r.wrong_way = r.wrong_time > 0.7

    # ------------------------------------------------------------ info for the HUD
    def current_lap_time(self, r=None):
        r = r or self.player
        return self.time - r.lap_start

    # ------------------------------------------------------------ gate arches (visual)
    def _build_arches(self):
        W = self.track.width
        self.arches = []
        for k, g in enumerate(self.gates):
            arch = self.base.render.attachNewNode(f"gate{k}")
            arch.setPos(g.pos)
            arch.setH(heading_from_vec(g.tangent))
            for side in (-1, 1):
                post = make_box(0.5, 0.5, 6.4, (1, 1, 1, 1), "post")
                post.reparentTo(arch)
                post.setPos(side * (W / 2 - 0.8), 0, 3.2)
            bar = make_box(W - 1.0, 0.5, 0.7, (1, 1, 1, 1), "bar")
            bar.reparentTo(arch)
            bar.setPos(0, 0, 6.4)
            arch.setLightOff()
            self.arches.append(arch)
        self._refresh_arches()

    def _refresh_arches(self):
        """The gate you must pass next glows yellow; the others stay dim."""
        nxt = self.player.next_gate if self.player else 0
        for k, arch in enumerate(self.arches):
            if k == nxt:
                arch.setColor(*config.COLORS["yellow"])
            elif k == 0:
                arch.setColor(0.55, 0.55, 0.6, 1)
            else:
                arch.setColor(0.0, 0.35, 0.4, 1)