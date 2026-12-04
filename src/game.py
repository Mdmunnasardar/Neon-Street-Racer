"""Game class + state machine: ties together track, cars, race logic, HUD and effects."""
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
if os.environ.get("NSR_OFFSCREEN"):            # used by automatic tests
    loadPrcFileData("", "window-type offscreen\naudio-library-name null")

from environment import build_environment      # noqa: E402  (after prc settings)
from player_car import PlayerCar               # noqa: E402
from ai_car import AICar                       # noqa: E402
from effects import NitroFlame                 # noqa: E402
from camera_controller import ChaseCamera      # noqa: E402
from track import Track                        # noqa: E402
from race_manager import RaceManager, format_time  # noqa: E402
from hud import HUD, ordinal                   # noqa: E402

STATES = ["MENU", "TRACK_SELECT", "COUNTDOWN", "RACING", "PAUSED", "FINISHED"]
HINT_SECONDS = 10.0                            # how long the controls hint stays on screen


class Game(ShowBase):
    def __init__(self):
        super().__init__()
        self.state = None
        self.prev_state = None
        self.countdown_left = 0.0
        self.orbit_angle = 0.0
        self.hint_time = 0.0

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
        self.race = RaceManager(self, self.track)
        self.race.add_racer(self.player, "You", is_player=True)
        self.cam_ctrl = ChaseCamera(self, self.player.root)
        self._build_ai_cars()

        self._build_ui()
        self.hud = HUD(self, racer_count=1 + len(self.ai_cars))
        self.hud.hide()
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

    # ---------------- menu / pause / finish text (proper menus come in Task 10) ----------------
    def _build_ui(self):
        cyan, mag = config.COLORS["cyan"], config.COLORS["magenta"]
        self.title_text = OnscreenText(text="", pos=(0, 0.25), scale=0.14, fg=cyan,
                                       shadow=(0, 0, 0, 1), mayChange=True)
        self.sub_text = OnscreenText(text="", pos=(0, 0.05), scale=0.06, fg=mag,
                                     shadow=(0, 0, 0, 1), mayChange=True)
        self.state_text = None
        if config.DEBUG_STATE_LABEL:
            self.state_text = OnscreenText(text="", parent=self.a2dBottomLeft, pos=(0.05, 0.12),
                                           scale=0.04, fg=mag, align=TextNode.ALeft,
                                           shadow=(0, 0, 0, 1), mayChange=True)

    def _clear_messages(self):
        self.title_text.setText("")
        self.sub_text.setText("")
        self.title_text.setPos(0, 0.25)          # back to the normal menu positions
        self.sub_text.setPos(0, 0.05)
        if getattr(self, "hud", None):
            self.hud.clear_messages()

    # ---------------- state machine ----------------
    def change_state(self, new_state):
        assert new_state in STATES, new_state
        old = self.state
        if old:
            getattr(self, f"_exit_{old}", lambda: None)()
        self.prev_state = old
        self.state = new_state
        if self.state_text:
            self.state_text.setText(f"State: {new_state}")
        getattr(self, f"_enter_{new_state}", lambda: None)()

    def _enter_MENU(self):
        self._clear_messages()
        self.hud.hide()
        self._place_cars_on_grid()
        self.title_text.setText("NEON STREET RACER")
        self.sub_text.setText("Press ENTER to start    ESC to quit")

    def _enter_COUNTDOWN(self):
        self._clear_messages()
        self.race.reset()
        self._place_cars_on_grid()
        self.cam_ctrl.snap()
        self.countdown_left = float(config.COUNTDOWN_SECONDS)
        self.hint_time = HINT_SECONDS + config.COUNTDOWN_SECONDS
        self.hud.show()

    def _enter_RACING(self):
        self.title_text.setText("")
        self.sub_text.setText("")
        if self.prev_state == "COUNTDOWN":
            self.hud.flash_go()
            self.race.start()

    def _enter_PAUSED(self):
        self.title_text.setText("PAUSED")
        self.sub_text.setText("P resume    R restart    ESC main menu")

    def _enter_FINISHED(self):
        self._clear_messages()
        self.hud.hide()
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
            self.hud.set_countdown(max(1, math.ceil(self.countdown_left)))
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
                self.hud.crash("BUMP!" if hit["with_car"] else
                               f"CRASH!  -{int(config.COLLISION_SPEED_LOSS * 100)}% speed")
            self._handle_race_events(self.race.update(dt))
            self.cam_ctrl.update(dt, ratio)
        elif self.state == "FINISHED":
            self.player.update(dt, locked=True)          # the car coasts to a stop
            self.nitro_fx.update(dt, False)              # leftover flames fade out
            self.cam_ctrl.set_boost(0.0)
            self._update_ai(dt, stopping=True)
            self.player.handle_collisions(dt)
            self.cam_ctrl.update(dt, ratio)
        # PAUSED: nothing moves

        if self.state in ("COUNTDOWN", "RACING", "PAUSED"):
            if self.hint_time > 0:
                if self.state != "PAUSED":
                    self.hint_time -= dt
                self.hud.set_hint(self.hint_time > 0)
            self.hud.update(self._hud_data(), dt)
        return task.cont

    def _update_ai(self, dt, stopping=False):
        for ai in self.ai_cars:
            # a car that has finished its laps (or the whole race is over) brakes to a stop
            ai.update(dt, [c for c in self._all_cars() if c is not ai],
                      stopping=stopping or ai.racer.finished)
            ai.handle_collisions(dt)

    def _handle_race_events(self, events):
        for ev in events:
            if ev[0] == "lap" and ev[1].is_player:
                self.hud.message(f"LAP {len(ev[1].lap_times)} COMPLETE   {format_time(ev[2])}")
            elif ev[0] == "finish" and ev[1].is_player:
                self.change_state("FINISHED")

    def _hud_data(self):
        """Everything the HUD needs, gathered in one place."""
        r = self.race.player
        order = self.race.get_standings()
        if not r.started:
            nxt = "NEXT: START LINE"
        elif r.next_gate == 0:
            nxt = "NEXT: FINISH LINE"
        else:
            nxt = f"NEXT: CHECKPOINT {r.next_gate}"
        p = self.player
        return {
            "speed_kmh": p.get_speed_kmh(),
            "speed_ratio": abs(p.speed) / config.MAX_SPEED,
            "lap": r.lap, "total_laps": self.race.total_laps,
            "position": r.position, "racer_count": len(order),
            "started": r.started,
            "checkpoints_passed": r.passed, "checkpoints_total": len(self.race.gates) - 1,
            "next_label": nxt,
            "race_time": self.race.time, "lap_time": self.race.current_lap_time(), "best_lap": r.best_lap,
            "nitro_level": p.nitro_level, "nitro_active": p.nitro_active, "nitro_locked": p.nitro_locked,
            "standings": [(x.position, x.name, x.is_player) for x in order],
            "wrong_way": r.wrong_way and self.state == "RACING",
        }