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
from camera_controller import ChaseCamera      # noqa: E402
from track import Track                        # noqa: E402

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
        self.start_pos, self.start_heading = self.track.grid_slot(0)
        self.player.reset(self.start_pos, self.start_heading)
        self.hit_flash = 0.0
        self.cam_ctrl = ChaseCamera(self, self.player.root)

        self._build_ui()
        self.accept("enter", self.on_enter)
        self.accept("p", self.on_pause)
        self.accept("r", self.on_restart)
        self.accept("escape", self.on_escape)
        self.taskMgr.add(self.update, "update")
        self.change_state("MENU")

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
        self.state_text = OnscreenText(text="", parent=self.a2dTopLeft, pos=(0.05, -0.09),
                                       scale=0.05, fg=mag, align=TextNode.ALeft,
                                       shadow=(0, 0, 0, 1), mayChange=True)
        self.help_text = OnscreenText(
            text="W/S accelerate/brake   A/D steer   P pause   R restart   ESC menu",
            parent=self.a2dBottomLeft, pos=(0.05, 0.05), scale=0.045, fg=(0.8, 0.8, 0.9, 1),
            align=TextNode.ALeft, shadow=(0, 0, 0, 1))

    def _clear_messages(self):
        for t in (self.title_text, self.sub_text, self.big_text, self.hit_text):
            t.setText("")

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
        self.player.reset(self.start_pos, self.start_heading)
        self.title_text.setText("NEON STREET RACER")
        self.sub_text.setText("Press ENTER to start    ESC to quit")

    def _enter_COUNTDOWN(self):
        self._clear_messages()
        self.player.reset(self.start_pos, self.start_heading)
        self.cam_ctrl.snap()
        self.countdown_left = float(config.COUNTDOWN_SECONDS)

    def _enter_RACING(self):
        self._clear_messages()
        if self.prev_state == "COUNTDOWN":
            self.big_text.setText("GO!")
            self.go_flash = 0.8

    def _enter_PAUSED(self):
        self._clear_messages()
        self.title_text.setText("PAUSED")
        self.sub_text.setText("P resume    R restart    ESC main menu")

    # ---------------- input handlers ----------------
    def on_enter(self):
        if self.state == "MENU":
            self.change_state("COUNTDOWN")

    def on_pause(self):
        if self.state == "RACING":
            self.change_state("PAUSED")
        elif self.state == "PAUSED":
            self.change_state("RACING")

    def on_restart(self):
        if self.state in ("COUNTDOWN", "RACING", "PAUSED"):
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
            self.cam_ctrl.update(dt, ratio)
            if self.countdown_left <= 0:
                self.change_state("RACING")
        elif self.state == "RACING":
            self.player.update(dt)
            hit = self.player.handle_collisions(dt)
            if hit and hit["hard"]:
                self.hit_flash = 0.7
                self.hit_text.setText(f"CRASH!  -{int(config.COLLISION_SPEED_LOSS * 100)}% speed")
            self.cam_ctrl.update(dt, ratio)
            if self.hit_flash > 0:
                self.hit_flash -= dt
                if self.hit_flash <= 0:
                    self.hit_text.setText("")
            if self.go_flash > 0:
                self.go_flash -= dt
                if self.go_flash <= 0:
                    self.big_text.setText("")
        # PAUSED: nothing moves

        if self.state in ("COUNTDOWN", "RACING", "PAUSED"):
            self.speed_text.setText(f"{self.player.get_speed_kmh():.0f} km/h")
        else:
            self.speed_text.setText("")
        return task.cont