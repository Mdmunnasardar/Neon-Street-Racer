"""Headless test for Task 4 (track + wall collisions). Run: python tests/test_task4.py"""
import math
import os
import sys

os.environ["NSR_OFFSCREEN"] = "1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from panda3d.core import ClockObject, Filename, Vec3  # noqa: E402
from game import Game  # noqa: E402
import config  # noqa: E402
from car import Car  # noqa: E402

g = Game()
ClockObject.getGlobalClock().setMode(ClockObject.MNonRealTime)
ClockObject.getGlobalClock().setDt(1 / 60)
tr, car = g.track, g.player


def step(n):
    for _ in range(n):
        g.taskMgr.step()


step(3)
print(f"track length {tr.length:.0f} units, {len(tr.points)} points")

# 1. track shape: road must never overlap itself, corners must not be too tight
pts = tr.points
N = len(pts)
min_gap = min((pts[i] - pts[j]).length() for i in range(N) for j in range(N)
              if min(abs(i - j), N - abs(i - j)) > 25)
assert min_gap > config.TRACK_WIDTH + 6, f"road comes too close to itself ({min_gap:.1f})"
min_r = 1e9
for i in range(N):
    a, b = tr.tangents[i], tr.tangents[(i + 1) % N]
    ang = math.acos(max(-1, min(1, a.dot(b))))
    if ang > 1e-4:
        min_r = min(min_r, config.TRACK_STEP / ang)
assert min_r > config.TRACK_WIDTH / 2 + 2, f"corner too tight (radius {min_r:.1f})"
print(f"OK  track shape: gap {min_gap:.0f}, tightest radius {min_r:.0f}")

# 2. start grid is on the road, pointing along it
for i in range(4):
    p, h = tr.grid_slot(i)
    d, _ = tr.nearest(Vec3(p))
    assert d < tr.width / 2 - 1, (i, d)
p0, h0 = tr.grid_slot(0)
print(f"OK  grid slots on the road, slot 0 heading {h0:.1f}")

# 3. no false collisions: park the car at many places on the road
false_hits = 0
for k in range(0, int(tr.length), 8):
    pos, tan = tr.point_at(k)
    car.reset((pos.x, pos.y, 0), math.degrees(math.atan2(-tan.x, tan.y)))
    car.update(1 / 60)
    if car.handle_collisions(1 / 60):
        false_hits += 1
assert false_hits == 0, f"{false_hits} false collisions on open road"
print("OK  no false collisions anywhere on the road")

# 4. drive into the left wall, then the right wall at speed
for turn, name in ((15, "left"), (-15, "right")):
    pos, h = tr.grid_slot(0)
    car.reset(pos, h)
    car.speed = 50.0
    car.root.setH(h + turn * 3)
    hard_hits, worst = 0, 0.0
    for _ in range(180):
        Car.update(car, 1 / 60, throttle=1.0)
        info = car.handle_collisions(1 / 60)
        if info and info["hard"]:
            hard_hits += 1
        d, _ = tr.nearest(car.root.getPos())
        worst = max(worst, d)
    assert hard_hits >= 1, f"no collision registered on the {name} wall"
    assert worst < tr.width / 2 + 0.3, f"car went through the {name} wall (dist {worst:.1f})"
    print(f"OK  {name} wall: {hard_hits} hard hit(s), car stayed on track (max dist {worst:.1f} of {tr.width/2:.0f})")

# 5. head-on crash loses speed
pos, h = tr.grid_slot(0)
car.reset(pos, h)
car.root.setH(h + 90)
car.speed = 40.0
before = car.speed
for _ in range(60):
    Car.update(car, 1 / 60, throttle=0)
    car.handle_collisions(1 / 60)
assert car.speed < before * 0.8
print(f"OK  head-on crash: speed {before:.0f} -> {car.speed:.1f}")

# 6. screenshots: in-race view, then a top-down map of the whole circuit
os.makedirs(os.path.join(ROOT, "docs", "screenshots"), exist_ok=True)
shots = os.path.join(ROOT, "docs", "screenshots")
g.on_enter()
step(int(config.COUNTDOWN_SECONDS * 60) + 5)
car.held.add("w")
step(150)
g.win.saveScreenshot(Filename.fromOsSpecific(os.path.join(shots, "04_track_racing.png")))
car.held.discard("w")

g.state = "NONE"                      # stop the game loop from moving the camera
g._clear_messages()
g.speed_text.setText("")
g.state_text.setText("")
g.help_text.setText("")
g.render.clearFog()                   # fog would hide the map from this height
g.camera.setPos(20, 20, 1900)
g.camera.lookAt(20, 20, 0)
g.camLens.setFov(40)
step(3)
g.win.saveScreenshot(Filename.fromOsSpecific(os.path.join(shots, "04_track_topdown.png")))
print("ALL TESTS PASSED")