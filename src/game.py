"""Game class + state machine: ties together track, cars, race logic, HUD, menus and effects."""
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

from environment import Environment            # noqa: E402  (after prc settings)
from player_car import PlayerCar               # noqa: E402
from ai_car import AICar                       # noqa: E402
from effects import NitroFlame, CarGlow, SparkBurst, try_enable_bloom  # noqa: E402
from camera_controller import ChaseCamera      # noqa: E402
from track import Track, preview_points, sample_centreline  # noqa: E402
from tracks import TRACKS                      # noqa: E402
from race_manager import RaceManager, format_time  # noqa: E402
from hud import HUD, ordinal                   # noqa: E402
from menu import Menu                          # noqa: E402
from audio import Audio                        # noqa: E402
from save_data import SaveData                 # noqa: E402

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

        self.player = PlayerCar(self, self.render, body_color=config.COLORS["magenta"],
                                glow_color=config.COLORS["cyan"], name="player")
        self.nitro_fx = NitroFlame(self, self.player)
        self.sparks = SparkBurst(self)
        self.player_glows = []
        if config.QUALITY_HIGH:
            self.player_glows.append(CarGlow(self, self.player, config.COLORS["cyan"], beam=0.5))
        self.cam_ctrl = ChaseCamera(self, self.player.root)

        # everything that depends on the chosen track lives in "the world" and is rebuilt when you pick another
        self.world = self.track = self.env = self.race = None
        self.ai_cars, self.ai_glows = [], []
        self.track_index = 0
        self.save = SaveData()                   # best times + settings (data/ folder)
        self.difficulty = self.save.get_setting("difficulty", config.DEFAULT_DIFFICULTY)
        if self.difficulty not in config.DIFFICULTIES:
            self.difficulty = config.DEFAULT_DIFFICULTY
        config.AI_DIFFICULTY = config.DIFFICULTIES[self.difficulty]
        self.audio = Audio(self, muted=bool(self.save.get_setting("muted", False)))
        self.track_infos = self._make_track_infos()
        self._build_world(0)
        self._last_count = None

        self._build_ui()
        self.hud = HUD(self, racer_count=1 + len(self.ai_cars))
        self.hud.hide()
        self.bloom = try_enable_bloom(self) if config.BLOOM_FILTER else None
        self.menu = Menu(self, {
            "start": lambda: self.change_state("TRACK_SELECT"),
            "select_track": self.select_track,
            "quit": self.userExit,
            "resume": lambda: self.change_state("RACING"),
            "restart": lambda: self.change_state("COUNTDOWN"),
            "main_menu": lambda: self.change_state("MENU"),
            "cycle_difficulty": self.cycle_difficulty,
        })
        self.menu.set_difficulty_label(self.difficulty)
        self.accept("m", self.on_mute)
        self.accept("p", self.on_pause)
        self.accept("r", self.on_restart)
        self.accept("escape", self.on_escape)
        self.taskMgr.add(self.update, "update")
        self.change_state("MENU")

    # ---------------- the world (track + scenery + race + AI) ----------------
    @property
    def car_glows(self):
        return self.player_glows + self.ai_glows

    def _make_track_infos(self):
        """What the track-select screen needs to know about each track."""
        infos = []
        for t in TRACKS:
            _, length = sample_centreline(t["control_points"], t.get("scale", config.TRACK_SCALE))
            infos.append({"name": t["name"], "description": t["description"], "length": int(length),
                          "obstacles": len(t.get("obstacles", [])), "difficulty": t["difficulty"],
                          "points": preview_points(t), "color": t["theme"]["left"],
                          "best_time": None, "best_lap": None})
        self._load_records(infos)
        return infos

    def _load_records(self, infos=None):
        """Fill in each track's saved best time / best lap (for the track-select screen)."""
        for info in infos or self.track_infos:
            rec = self.save.get(info["name"], config.TOTAL_LAPS)
            info["best_time"], info["best_lap"] = rec["best_time"], rec["best_lap"]

    def _build_world(self, index):
        self.track_index = index
        self.world = BulletWorld()               # Bullet is used for collision detection only
        self.world.setGravity(0, 0, 0)
        self.track = Track(self, self.world, TRACKS[index])
        self.env = Environment(self, self.track)
        self.player.attach_collision(self.world)
        self.start_pos, self.start_heading = self.track.grid_slot(0)
        self.player.reset(self.start_pos, self.start_heading)
        self.race = RaceManager(self, self.track)
        self.race.add_racer(self.player, "You", is_player=True)
        self._build_ai_cars()

    def _destroy_world(self):
        for ai in self.ai_cars:
            ai.destroy()                         # its glow lights are children, so they go too
        self.ai_cars, self.ai_glows = [], []
        self.race.destroy()
        self.env.destroy()
        self.track.destroy()
        self.sparks.clear()
        self.nitro_fx.clear()

    def select_track(self, index):
        """Called from the track-select screen: load the track if it is a different one, then race."""
        if index != self.track_index:
            self._destroy_world()
            self._build_world(index)
        self.change_state("COUNTDOWN")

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
            if config.QUALITY_HIGH:
                self.ai_glows.append(CarGlow(self, car, glow, beam=0.3))
            self.ai_cars.append(car)
            car.racer = self.race.add_racer(car, f"AI {i + 1}")
        self._place_cars_on_grid()

    def _place_cars_on_grid(self):
        self.player.reset(self.start_pos, self.start_heading)
        self.nitro_fx.clear()
        self.sparks.clear()
        self.cam_ctrl.set_boost(0.0)
        self.track.reset_obstacles()
        for i, car in enumerate(self.ai_cars):
            pos, heading = self.track.grid_slot(i + 1)
            car.reset(pos, heading)

    def _all_cars(self):
        return [self.player] + self.ai_cars

    # ---------------- small helpers ----------------
    def _build_ui(self):
        self.toast_time = 0.0
        self.toast = OnscreenText(text="", pos=(0, 0.9), scale=0.06, fg=config.COLORS["yellow"],
                                  shadow=(0, 0, 0, 1), mayChange=True)
        self.state_text = None
        if config.DEBUG_STATE_LABEL:
            self.state_text = OnscreenText(text="", parent=self.a2dBottomLeft, pos=(0.05, 0.12),
                                           scale=0.04, fg=config.COLORS["magenta"], align=TextNode.ALeft,
                                           shadow=(0, 0, 0, 1), mayChange=True)

    def _clear_messages(self):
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
        self.menu.hide()                     # each state shows its own screen (or none)
        if self.state_text:
            self.state_text.setText(f"State: {new_state}")
        getattr(self, f"_enter_{new_state}", lambda: None)()

    def _enter_MENU(self):
        self._clear_messages()
        self.hud.hide()
        self._place_cars_on_grid()
        self.menu.show_main()

    def _enter_TRACK_SELECT(self):
        self._clear_messages()
        self.hud.hide()
        self._place_cars_on_grid()
        self._load_records()
        self.menu.show_track_select(self.track_infos, self.track_index)

    def _enter_COUNTDOWN(self):
        self._clear_messages()
        self.race.reset()
        self._place_cars_on_grid()
        self.cam_ctrl.snap()
        self.countdown_left = float(config.COUNTDOWN_SECONDS)
        self._last_count = None
        self.hint_time = HINT_SECONDS + config.COUNTDOWN_SECONDS
        self.hud.show()
        self.hud.message(self.track.name, 3.0)

    def _enter_RACING(self):
        if self.prev_state == "COUNTDOWN":
            self.hud.flash_go()
            self.race.start()
            self.audio.play("go")

    def _enter_PAUSED(self):
        self.menu.show_pause()

    def _enter_FINISHED(self):
        self._clear_messages()
        self.hud.hide()
        self.race.finish_race()
        r = self.race.player
        rec = self.save.submit(self.track.name, self.race.total_laps, r.finish_time, r.best_lap)
        self.audio.play("finish")
        rows = []
        for res in self.race.results:
            when = format_time(res["time"]) if res["finished"] else f"DNF  (lap {res['laps_done'] + 1})"
            rows.append((res["position"], res["name"], when, res["is_player"]))
        self.menu.show_results({
            "title": "YOU WON!" if r.position == 1 else f"FINISHED  {ordinal(r.position)}",
            "won": r.position == 1,
            "winner": self.race.winner,
            "position": f"{r.position} / {len(rows)}",
            "total_time": format_time(r.finish_time),
            "best_lap": format_time(r.best_lap),
            "rows": rows,
            "record_time": rec["best_time"], "record_lap": rec["best_lap"],
            "new_time": rec["new_time"], "new_lap": rec["new_lap"],
        })

    # ---------------- difficulty, sound ----------------
    def cycle_difficulty(self):
        names = list(config.DIFFICULTIES)
        self.difficulty = names[(names.index(self.difficulty) + 1) % len(names)]
        config.AI_DIFFICULTY = config.DIFFICULTIES[self.difficulty]
        self.save.set_setting("difficulty", self.difficulty)
        self.menu.set_difficulty_label(self.difficulty)
        self.show_toast(f"AI DIFFICULTY: {self.difficulty}")

    def on_mute(self):
        muted = self.audio.toggle_mute()
        self.save.set_setting("muted", muted)
        self.show_toast("SOUND OFF  (press M to turn it on)" if muted else "SOUND ON")

    def show_toast(self, text, seconds=1.6):
        self.toast.setText(text)
        self.toast_time = seconds

    # ---------------- input handlers ----------------
    def on_enter(self):
        """ENTER / SPACE are handled by the menu itself; this stays for convenience."""
        self.menu.activate()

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
            if not self.menu.back():             # inside "Instructions" ESC just goes back
                self.userExit()
        else:
            self.change_state("MENU")

    # ---------------- main loop ----------------
    def update(self, task):
        dt = min(globalClock.getDt(), 0.05)   # noqa: F821  (globalClock is a Panda3D builtin)
        ratio = abs(self.player.speed) / config.MAX_SPEED

        if self.state in ("MENU", "TRACK_SELECT"):
            self.orbit_angle += 12 * dt
            self.cam_ctrl.orbit(self.orbit_angle)
        elif self.state == "COUNTDOWN":
            self.countdown_left -= dt
            count = max(1, math.ceil(self.countdown_left))
            self.hud.set_countdown(count)
            if count != self._last_count:
                self._last_count = count
                self.audio.play("beep")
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
            self._update_obstacles(dt)
            hit = self.player.handle_collisions(dt)
            self._spark(hit, self.player)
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
            self._update_obstacles(dt)
            self._spark(self.player.handle_collisions(dt), self.player)
            self.cam_ctrl.update(dt, ratio)
        # PAUSED: nothing moves
        if self.state in ("RACING", "FINISHED"):
            self.sparks.update(dt)
        self.env.update(dt)                      # neon signs and roof strips keep pulsing
        self.menu.update(dt)
        self.audio.update(dt, self.state, ratio, self._throttle(), self.player.nitro_active)
        if self.toast_time > 0:
            self.toast_time -= dt
            if self.toast_time <= 0:
                self.toast.setText("")

        if self.state in ("COUNTDOWN", "RACING", "PAUSED"):
            if self.hint_time > 0:
                if self.state != "PAUSED":
                    self.hint_time -= dt
                self.hud.set_hint(self.hint_time > 0)
            self.hud.update(self._hud_data(), dt)
        return task.cont

    def _throttle(self):
        """How hard the player is pressing the accelerator (0..1), for the engine sound."""
        return self.player.read_input()[0] if self.state == "RACING" else 0.0

    def _update_ai(self, dt, stopping=False):
        for ai in self.ai_cars:
            # a car that has finished its laps (or the whole race is over) brakes to a stop
            ai.update(dt, [c for c in self._all_cars() if c is not ai] + self.track.active_obstacles(),
                      stopping=stopping or ai.racer.finished)
            self._spark(ai.handle_collisions(dt), ai)

    def _update_obstacles(self, dt):
        """Knock over cones that cars touch; every cone costs the car some speed."""
        for car, _cone in self.track.update_obstacles(dt, self._all_cars()):
            car.speed *= 1.0 - config.CONE_SPEED_LOSS
            dist = (car.root.getPos() - self.player.root.getPos()).length()
            self.audio.play("cone", volume=max(0.0, 1.0 - dist / 90.0), cooldown=0.05)
            if car is self.player:
                self.hud.crash(f"CONE!  -{int(config.CONE_SPEED_LOSS * 100)}% speed")

    def _spark(self, info, car=None):
        """Sparks where a car hit something (a few for scraping, a burst for a hard hit) and the
        matching crash sound - quieter the further away the crash is from you."""
        if not info:
            return
        count = 22 if info["hard"] else 2
        if info["with_car"]:
            count = max(2, count // 2)
        self.sparks.emit(info["point"], info["normal"], count)
        near = 1.0
        if car is not None and car is not self.player:
            near = max(0.0, 1.0 - (car.root.getPos() - self.player.root.getPos()).length() / 90.0)
        if near <= 0:
            return
        if info["hard"]:
            self.audio.play("crash", volume=min(1.0, 0.45 + info["impact"] / 45.0) * near,
                            rate=0.95 if info["with_car"] else 1.0, cooldown=0.08)
        else:                                                # scraping: soft, higher-pitched, not too often
            self.audio.play("crash", volume=0.25 * near, rate=1.5, cooldown=0.18)

    def _handle_race_events(self, events):
        for ev in events:
            if ev[0] == "lap" and ev[1].is_player:
                self.hud.message(f"LAP {len(ev[1].lap_times)} COMPLETE   {format_time(ev[2])}")
                if len(ev[1].lap_times) < self.race.total_laps:      # the finish jingle covers the last lap
                    self.audio.play("lap")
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