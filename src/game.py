"""Game class + state machine (Tasks 1-3)."""
import math
import os
from direct.showbase.ShowBase import ShowBase
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import loadPrcFileData, TextNode
from panda3d.bullet import BulletWorld
import config

loadPrcFileData("", f"win-size {config.WINDOW_SIZE[0]} {config.WINDOW_SIZE[1]}")
loadPrcFileData("", f"window-title {config.TITLE}")
loadPrcFileData("", "framebuffer-multisample 1\nmultisamples 4\nsync-video 1")
if os.environ.get("NSR_OFFSCREEN"):            # used by tests/smoke_test.py
    loadPrcFileData("", "window-type offscreen\naudio-library-name null")

from environment import build_environment      # noqa: E402  (after prc settings)
from player_car import PlayerCar               # noqa: E402
from ai_car import AICar                       # noqa: E402
from effects import NitroFlame                 # noqa: E402
from camera_controller import ChaseCamera      # noqa: E402
from track import Track                        # noqa: E402
from race_manager import RaceManager, format_time  # noqa: E402

def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


STATES = ["MENU", "TRACK_SELECT", "COUNTDOWN", "RACING", "PAUSED", "FINISHED"]


class Game(ShowBase):
    def __init__(self):
        super().__init__()
        self.state = None
        self.prev_state = None
        self.countdown_left = 0.0
        self.go_flash = 0.0
        self.orbit_angle = 0.0

        self.world = BulletWorld()               # Bullet is used for collision detection only
        self.world.setGravity(0, 0, 0)
        self.track = Track(self, self.world)
        build_environment(self, avoid=self.track.is_near)
        self.player = PlayerCar(self, self.render, body_color=config.COLORS["magenta"],
                                glow_color=config.COLORS["cyan"], name="player")
        self.player.attach_collision(self.world)
        self.nitro_fx = NitroFlame(self, self.player)
        self.start_pos, self.start_heading = self.track.grid_slot(0)
        self.player.reset(self.start_pos, self.start_heading)
        self.hit_flash = 0.0
        self.msg_timer = 0.0
        self.race = RaceManager(self, self.track)
        self.race.add_racer(self.player, "You", is_player=True)
        self.cam_ctrl = ChaseCamera(self, self.player.root)
        self._build_ai_cars()

        self._build_ui()
        self.accept("enter", self.on_enter)
        self.accept("p", self.on_pause)
        self.accept("r", self.on_restart)
        self.accept("escape", self.on_escape)
        self.taskMgr.add(self.update, "update")
        self.change_state("MENU")

    # ---------------- AI cars ----------------
    def _build_ai_cars(self):
        palette = [  # (body colour, glow colour)
            ((0.1, 0.5, 1.0, 1), (1.0, 0.9, 0.1, 1)),
            ((1.0, 0.85, 0.1, 1), (1.0, 0.2, 0.2, 1)),
            ((0.2, 1.0, 0.4, 1), (1.0, 0.1, 0.8, 1)),
            ((1.0, 0.45, 0.1, 1), (0.0, 1.0, 1.0, 1)),
            ((0.9, 0.9, 0.95, 1), (0.4, 0.4, 1.0, 1)),
        ]
        self.ai_cars = []
        for i in range(config.AI_CAR_COUNT):
            slot = i + 1                                   # slot 0 is the player
            side = 1 if slot % 2 == 0 else -1              # which side of the road this grid slot is on
            body, glow = palette[i % len(palette)]
            car = AICar(self.render, self.track,
                        skill=config.AI_SKILLS[i % len(config.AI_SKILLS)],
                        lane=side * self.track.width * 0.2,
                        body_color=body, glow_color=glow, name=f"ai{i + 1}")
            car.attach_collision(self.world)
            self.ai_cars.append(car)
            car.racer = self.race.add_racer(car, f"AI {i + 1}")
        self._place_cars_on_grid()

    def _place_cars_on_grid(self):
        self.player.reset(self.start_pos, self.start_heading)
        self.nitro_fx.clear()
        self.cam_ctrl.set_boost(0.0)
        for i, car in enumerate(self.ai_cars):
            pos, heading = self.track.grid_slot(i + 1)
            car.reset(pos, heading)

    def _all_cars(self):
        return [self.player] + self.ai_cars

    # ---------------- UI (simple text for now; real HUD in Task 9) ----------------
    def _build_ui(self):
        cyan, mag = config.COLORS["cyan"], config.COLORS["magenta"]
        self.title_text = OnscreenText(text="", pos=(0, 0.25), scale=0.14, fg=cyan,
                                       shadow=(0, 0, 0, 1), mayChange=True)
        self.sub_text = OnscreenText(text="", pos=(0, 0.05), scale=0.06, fg=mag,
                                     shadow=(0, 0, 0, 1), mayChange=True)
        self.big_text = OnscreenText(text="", pos=(0, -0.05), scale=0.35, fg=cyan,
                                     shadow=(0, 0, 0, 1), mayChange=True)
        self.speed_text = OnscreenText(text="", parent=self.a2dBottomRight, pos=(-0.08, 0.1),
                                       scale=0.09, fg=cyan, align=TextNode.ARight,
                                       shadow=(0, 0, 0, 1), mayChange=True)
        self.hit_text = OnscreenText(text="", pos=(0, -0.6), scale=0.09, fg=config.COLORS["yellow"],
                                     shadow=(0, 0, 0, 1), mayChange=True)
        self.msg_text = OnscreenText(text="", pos=(0, 0.55), scale=0.1, fg=config.COLORS["yellow"],
                                     shadow=(0, 0, 0, 1), mayChange=True)
        self.wrong_text = OnscreenText(text="", pos=(0, 0.35), scale=0.16, fg=(1, 0.15, 0.15, 1),
                                       shadow=(0, 0, 0, 1), mayChange=True)
        self.lap_text = OnscreenText(text="", parent=self.a2dTopLeft, pos=(0.05, -0.19), scale=0.08,
                                     fg=cyan, align=TextNode.ALeft, shadow=(0, 0, 0, 1), mayChange=True)
        self.cp_text = OnscreenText(text="", parent=self.a2dTopLeft, pos=(0.05, -0.27), scale=0.05,
                                    fg=mag, align=TextNode.ALeft, shadow=(0, 0, 0, 1), mayChange=True)
        self.pos_text = OnscreenText(text="", parent=self.a2dTopLeft, pos=(0.05, -0.38), scale=0.1,
                                     fg=config.COLORS["yellow"], align=TextNode.ALeft,
                                     shadow=(0, 0, 0, 1), mayChange=True)
        self.board_text = OnscreenText(text="", parent=self.a2dTopRight, pos=(-0.05, -0.36), scale=0.05,
                                       fg=(0.85, 0.85, 0.95, 1), align=TextNode.ARight,
                                       shadow=(0, 0, 0, 1), mayChange=True)
        self.time_text = OnscreenText(text="", parent=self.a2dTopRight, pos=(-0.05, -0.1), scale=0.09,
                                      fg=cyan, align=TextNode.ARight, shadow=(0, 0, 0, 1), mayChange=True)
        self.laps_text = OnscreenText(text="", parent=self.a2dTopRight, pos=(-0.05, -0.19), scale=0.05,
                                      fg=(0.85, 0.85, 0.95, 1), align=TextNode.ARight,
                                      shadow=(0, 0, 0, 1), mayChange=True)
        self.state_text = OnscreenText(text="", parent=self.a2dTopLeft, pos=(0.05, -0.09),
                                       scale=0.05, fg=mag, align=TextNode.ALeft,
                                       shadow=(0, 0, 0, 1), mayChange=True)
        self.nitro_text = OnscreenText(text="", parent=self.a2dBottomCenter, pos=(0, 0.13), scale=0.06,
                                       fg=cyan, shadow=(0, 0, 0, 1), mayChange=True)
        self.help_text = OnscreenText(
            text="W/S accelerate/brake   A/D steer   SPACE nitro   P pause   R restart   ESC menu",
            parent=self.a2dBottomLeft, pos=(0.05, 0.05), scale=0.045, fg=(0.8, 0.8, 0.9, 1),
            align=TextNode.ALeft, shadow=(0, 0, 0, 1))

    def _clear_messages(self):
        for t in (self.title_text, self.sub_text, self.big_text, self.hit_text,
                  self.msg_text, self.wrong_text):
            t.setText("")
        self.msg_timer = 0.0
        self.title_text.setPos(0, 0.25)          # back to the normal menu positions
        self.sub_text.setPos(0, 0.05)

    # ---------------- state machine ----------------
    def change_state(self, new_state):
        assert new_state in STATES, new_state
        old = self.state
        if old:
            getattr(self, f"_exit_{old}", lambda: None)()
        self.prev_state = old
        self.state = new_state
        self.state_text.setText(f"State: {new_state}")
        getattr(self, f"_enter_{new_state}", lambda: None)()

    def _enter_MENU(self):
        self._clear_messages()
        self._place_cars_on_grid()
        self.title_text.setText("NEON STREET RACER")
        self.sub_text.setText("Press ENTER to start    ESC to quit")

    def _enter_COUNTDOWN(self):
        self._clear_messages()
        self.race.reset()
        self._place_cars_on_grid()
        self.cam_ctrl.snap()
        self.countdown_left = float(config.COUNTDOWN_SECONDS)

    def _enter_RACING(self):
        self._clear_messages()
        if self.prev_state == "COUNTDOWN":
            self.big_text.setText("GO!")
            self.go_flash = 0.8
            self.race.start()

    def _enter_PAUSED(self):
        self._clear_messages()
        self.title_text.setText("PAUSED")
        self.sub_text.setText("P resume    R restart    ESC main menu")

    def _enter_FINISHED(self):
        self._clear_messages()
        self.race.finish_race()
        r = self.race.player
        total = len(self.race.results)
        self.title_text.setPos(0, 0.72)           # keep the summary above the car
        self.sub_text.setPos(0, 0.56)
        self.title_text.setText("YOU WON!" if r.position == 1 else f"FINISHED  {ordinal(r.position)}")
        lines = []
        for res in self.race.results:
            when = format_time(res["time"]) if res["finished"] else f"did not finish  (lap {res['laps_done'] + 1})"
            mark = "   <-- you" if res["is_player"] else ""
            lines.append(f"{res['position']}. {res['name']}   {when}{mark}")
        self.sub_text.setText(f"Position {r.position} / {total}     Winner: {self.race.winner}\n"
                              f"Your time  {format_time(r.finish_time)}     Best lap  {format_time(r.best_lap)}\n\n"
                              + "\n".join(lines) + "\n\nENTER or R: race again     ESC: main menu")

    # ---------------- input handlers ----------------
    def on_enter(self):
        if self.state in ("MENU", "FINISHED"):
            self.change_state("COUNTDOWN")

    def on_pause(self):
        if self.state == "RACING":
            self.change_state("PAUSED")
        elif self.state == "PAUSED":
            self.change_state("RACING")

    def on_restart(self):
        if self.state in ("COUNTDOWN", "RACING", "PAUSED", "FINISHED"):
            self.change_state("COUNTDOWN")

    def on_escape(self):
        if self.state == "MENU":
            self.userExit()
        else:
            self.change_state("MENU")

    # ---------------- main loop ----------------
    def update(self, task):
        dt = min(globalClock.getDt(), 0.05)   # noqa: F821  (globalClock is a Panda3D builtin)
        ratio = abs(self.player.speed) / config.MAX_SPEED

        if self.state == "MENU":
            self.orbit_angle += 12 * dt
            self.cam_ctrl.orbit(self.orbit_angle)
        elif self.state == "COUNTDOWN":
            self.countdown_left -= dt
            self.big_text.setText(str(max(1, math.ceil(self.countdown_left))))
            self.player.update(dt, locked=True)
            for ai in self.ai_cars:
                ai.update(dt, racing=False)
            self.race.update_standings()
            self.cam_ctrl.update(dt, ratio)
            if self.countdown_left <= 0:
                self.change_state("RACING")
        elif self.state == "RACING":
            self.player.update(dt)
            self.nitro_fx.update(dt, self.player.nitro_active)
            self.cam_ctrl.set_boost(config.CAM_NITRO_FOV if self.player.nitro_active else 0.0)
            self._update_ai(dt)
            hit = self.player.handle_collisions(dt)
            if hit and hit["hard"]:
                self.hit_flash = 0.7
                self.hit_text.setText("BUMP!" if hit["with_car"] else
                                      f"CRASH!  -{int(config.COLLISION_SPEED_LOSS * 100)}% speed")
            self._handle_race_events(self.race.update(dt))
            self.cam_ctrl.update(dt, ratio)
            if self.hit_flash > 0:
                self.hit_flash -= dt
                if self.hit_flash <= 0:
                    self.hit_text.setText("")
            if self.go_flash > 0:
                self.go_flash -= dt
                if self.go_flash <= 0:
                    self.big_text.setText("")
            if self.msg_timer > 0:
                self.msg_timer -= dt
                if self.msg_timer <= 0:
                    self.msg_text.setText("")
        elif self.state == "FINISHED":
            self.player.update(dt, locked=True)          # the car coasts to a stop
            self.nitro_fx.update(dt, False)              # leftover flames fade out
            self.cam_ctrl.set_boost(0.0)
            self._update_ai(dt, stopping=True)
            self.player.handle_collisions(dt)
            self.cam_ctrl.update(dt, ratio)
        # PAUSED: nothing moves

        if self.state in ("COUNTDOWN", "RACING", "PAUSED"):
            self.speed_text.setText(f"{self.player.get_speed_kmh():.0f} km/h")
        else:
            self.speed_text.setText("")
        self._update_nitro_text()
        self._update_race_text()
        return task.cont

    def _update_ai(self, dt, stopping=False):
        for ai in self.ai_cars:
            # a car that has finished its laps (or the whole race is over) brakes to a stop
            ai.update(dt, [c for c in self._all_cars() if c is not ai],
                      stopping=stopping or ai.racer.finished)
            ai.handle_collisions(dt)

    def _update_nitro_text(self):
        """Temporary nitro read-out (the proper bar comes in Task 9)."""
        if self.state not in ("COUNTDOWN", "RACING", "PAUSED"):
            self.nitro_text.setText("")
            return
        p = self.player
        filled = int(round(p.nitro_level * 20))
        self.nitro_text.setText("NITRO [" + "#" * filled + "-" * (20 - filled) + "]")
        if p.nitro_active:
            self.nitro_text.setFg(config.COLORS["yellow"])
        elif p.nitro_locked:
            self.nitro_text.setFg((1.0, 0.3, 0.2, 1))        # recharging, not ready yet
        else:
            self.nitro_text.setFg(config.COLORS["cyan"])

    def _handle_race_events(self, events):
        for ev in events:
            if ev[0] == "lap" and ev[1].is_player:
                self.msg_text.setText(f"Lap {len(ev[1].lap_times)} complete   {format_time(ev[2])}")
                self.msg_timer = 2.5
            elif ev[0] == "finish" and ev[1].is_player:
                self.change_state("FINISHED")

    def _update_race_text(self):
        """Temporary race read-out (the proper HUD comes in Task 9)."""
        if self.state not in ("COUNTDOWN", "RACING", "PAUSED", "FINISHED"):
            self.lap_text.setText("")
            self.cp_text.setText("")
            self.pos_text.setText("")
            self.board_text.setText("")
            self.time_text.setText("")
            self.laps_text.setText("")
            self.wrong_text.setText("")
            return
        r = self.race.player
        total_cp = len(self.race.gates) - 1
        self.lap_text.setText(f"LAP {min(r.lap, self.race.total_laps)} / {self.race.total_laps}")
        if not r.started:
            self.cp_text.setText("Cross the start line")
        else:
            self.cp_text.setText(f"Checkpoint {r.passed} / {total_cp}")
        order = self.race.get_standings()
        self.pos_text.setText(f"POS {r.position} / {len(order)}")
        self.board_text.setText("\n".join(
            f"{x.position}. {x.name}{'  <' if x.is_player else ''}" for x in order))
        shown = r.finish_time if r.finished else self.race.time
        self.time_text.setText(format_time(shown))
        self.laps_text.setText(f"Lap time  {format_time(self.race.current_lap_time())}\n"
                               f"Best lap  {format_time(r.best_lap)}")
        self.wrong_text.setText("WRONG WAY!" if r.wrong_way and self.state == "RACING" else "")