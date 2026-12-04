"""In-race HUD (Task 9)."""
"""In-race HUD: neon panels, speedometer, lap/position, timer, nitro bar, standings (Task 9).

Usage:
    hud = HUD(base, racer_count)
    hud.show() / hud.hide()
    hud.update(data, dt)      # data = dict, see HUD.update
    hud.set_countdown(3) / hud.flash_go() / hud.message("Lap 1 complete") / hud.crash("CRASH!")
    hud.destroy()
"""
import math
from direct.gui.DirectGui import DirectFrame
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import TextNode, TransparencyAttrib
import config

CYAN = config.COLORS["cyan"]
MAGENTA = config.COLORS["magenta"]
YELLOW = config.COLORS["yellow"]
GREEN = (0.2, 1.0, 0.4, 1)
RED = (1.0, 0.2, 0.2, 1)
SOFT = (0.85, 0.85, 0.95, 1)
DARK = (0.02, 0.0, 0.09, 0.72)

ALEFT, ARIGHT, ACENTER = TextNode.ALeft, TextNode.ARight, TextNode.ACenter


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def format_time(t):
    if t is None:
        return "--:--.---"
    m = int(t // 60)
    return f"{m:02d}:{t - m * 60:06.3f}"


def _mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(4))


def nitro_colour(level):
    """Full = cyan, half = yellow, empty = red."""
    if level >= 0.5:
        return _mix(YELLOW, CYAN, (level - 0.5) / 0.5)
    return _mix(RED, YELLOW, level / 0.5)


class HUD:
    NITRO_X0, NITRO_X1 = -0.46, 0.46            # nitro bar extent inside its panel

    def __init__(self, base, racer_count=4):
        self.base = base
        self.racer_count = racer_count
        self.t = 0.0
        self.items = []                          # every widget, so show/hide/destroy are easy
        self._cache = {}
        self.visible = True

        # transient messages
        self.countdown = None
        self.countdown_age = 0.0
        self.go_time = 0.0
        self.msg_time = 0.0
        self.msg_total = 1.0
        self.crash_time = 0.0

        self._build_top_left()
        self._build_top_right()
        self._build_standings()
        self._build_speed()
        self._build_nitro()
        self._build_centre()
        self.hint = OnscreenText(
            text="W/S  accelerate / brake      A/D  steer\nSPACE  nitro      P  pause      R  restart      ESC  menu",
            parent=base.a2dBottomLeft, pos=(0.05, 0.10), scale=0.04, fg=(0.8, 0.8, 0.95, 1),
            align=ALEFT, shadow=(0, 0, 0, 1), mayChange=True)

    # ------------------------------------------------------------------ widget helpers
    def _text(self, parent, text, pos, scale, fg, align=ALEFT):
        t = OnscreenText(text=text, parent=parent, pos=pos, scale=scale, fg=fg, align=align,
                         shadow=(0, 0, 0, 0.9), mayChange=True)
        self.items.append(t)
        return t

    def _frame(self, parent, rect, colour):
        f = DirectFrame(parent=parent, frameColor=colour, frameSize=rect)
        f.setTransparency(TransparencyAttrib.MAlpha)
        self.items.append(f)
        return f

    def _panel(self, parent, rect, border):
        """Dark see-through panel with a thin neon outline."""
        x0, x1, y0, y1 = rect
        t = 0.006
        self._frame(parent, rect, DARK)
        edge = (border[0], border[1], border[2], 0.95)
        for r in ((x0, x1, y1 - t, y1), (x0, x1, y0, y0 + t), (x0, x0 + t, y0, y1), (x1 - t, x1, y0, y1)):
            self._frame(parent, r, edge)

    def _set(self, widget, text):
        """Only rebuild a text when it really changed (cheaper)."""
        if self._cache.get(id(widget)) != text:
            self._cache[id(widget)] = text
            widget.setText(text)

    # ------------------------------------------------------------------ layout
    def _build_top_left(self):
        p = self.base.a2dTopLeft
        self._panel(p, (0.04, 0.70, -0.52, -0.04), CYAN)
        self._text(p, "LAP", (0.09, -0.105), 0.042, MAGENTA)
        self.lap_value = self._text(p, "1 / 3", (0.09, -0.215), 0.12, CYAN)
        self._text(p, "POSITION", (0.40, -0.105), 0.042, MAGENTA)
        self.pos_value = self._text(p, "1 / 4", (0.40, -0.215), 0.12, YELLOW)
        self.cp_text = self._text(p, "", (0.09, -0.32), 0.043, SOFT)
        self._frame(p, (0.09, 0.65, -0.40, -0.375), (0.15, 0.15, 0.25, 0.9))          # progress track
        self.cp_fill = self._frame(p, (0.09, 0.09, -0.40, -0.375), CYAN)
        self.next_text = self._text(p, "", (0.09, -0.465), 0.036, (0.6, 0.6, 0.75, 1))

    def _build_top_right(self):
        p = self.base.a2dTopRight
        self._panel(p, (-0.70, -0.04, -0.40, -0.04), MAGENTA)
        self._text(p, "RACE TIME", (-0.65, -0.105), 0.042, CYAN)
        self.time_value = self._text(p, "00:00.000", (-0.65, -0.215), 0.12, SOFT)
        self.lap_time = self._text(p, "", (-0.65, -0.285), 0.042, SOFT)
        self.best_time = self._text(p, "", (-0.65, -0.345), 0.042, YELLOW)

    def _build_standings(self):
        p = self.base.a2dTopRight
        n = self.racer_count
        bottom = -0.44 - 0.07 * n - 0.11
        self._panel(p, (-0.70, -0.04, bottom, -0.44), CYAN)
        self._text(p, "STANDINGS", (-0.65, -0.50), 0.038, CYAN)
        self.rows = []
        for i in range(n):
            y = -0.565 - i * 0.07
            num = self._text(p, "", (-0.65, y), 0.05, SOFT)
            name = self._text(p, "", (-0.57, y), 0.05, SOFT)
            self.rows.append((num, name))

    def _build_speed(self):
        p = self.base.a2dBottomRight
        self._panel(p, (-0.62, -0.04, 0.04, 0.40), CYAN)
        self.speed_value = self._text(p, "0", (-0.26, 0.17), 0.2, CYAN, ARIGHT)
        self._text(p, "KM/H", (-0.235, 0.20), 0.05, MAGENTA)
        self._text(p, "SPEED", (-0.57, 0.335), 0.038, MAGENTA)
        self._frame(p, (-0.57, -0.09, 0.085, 0.115), (0.15, 0.15, 0.25, 0.9))
        self.speed_fill = self._frame(p, (-0.57, -0.57, 0.085, 0.115), CYAN)

    def _build_nitro(self):
        p = self.base.a2dBottomCenter
        self._panel(p, (-0.52, 0.52, 0.04, 0.24), YELLOW)
        self._text(p, "NITRO", (-0.47, 0.185), 0.045, YELLOW)
        self.nitro_state = self._text(p, "READY", (0.47, 0.185), 0.045, CYAN, ARIGHT)
        x0, x1 = self.NITRO_X0, self.NITRO_X1
        self._frame(p, (x0, x1, 0.075, 0.125), (0.15, 0.15, 0.25, 0.9))
        self.nitro_fill = self._frame(p, (x0, x1, 0.075, 0.125), CYAN)
        tick = x0 + (x1 - x0) * (config.NITRO_MIN_RESTART / config.NITRO_MAX)       # "ready again" mark
        self._frame(p, (tick - 0.003, tick + 0.003, 0.068, 0.132), (1, 1, 1, 0.8))

    def _build_centre(self):
        a = self.base.aspect2d
        self.big = OnscreenText(text="", parent=a, pos=(0, 0.2), scale=0.35, fg=CYAN,
                                shadow=(0, 0, 0, 1), mayChange=True)
        self.msg = OnscreenText(text="", parent=a, pos=(0, 0.66), scale=0.085, fg=YELLOW,
                                shadow=(0, 0, 0, 1), mayChange=True)
        self.crash_text = OnscreenText(text="", parent=a, pos=(0, 0.52), scale=0.07, fg=YELLOW,
                                       shadow=(0, 0, 0, 1), mayChange=True)
        self.wrong = OnscreenText(text="", parent=a, pos=(0, 0.36), scale=0.15, fg=RED,
                                  shadow=(0, 0, 0, 1), mayChange=True)
        self.items += [self.big, self.msg, self.crash_text, self.wrong]

    # ------------------------------------------------------------------ show / hide
    def show(self):
        self.visible = True
        for w in self.items:
            w.show()
        self.hint.show()

    def hide(self):
        self.visible = False
        for w in self.items:
            w.hide()
        self.hint.hide()

    def set_hint(self, visible):
        if visible and self.visible:
            self.hint.show()
        else:
            self.hint.hide()

    # ------------------------------------------------------------------ messages
    def set_countdown(self, n):
        """Show a big countdown number (3, 2, 1) or None to clear it."""
        if n != self.countdown:
            self.countdown = n
            self.countdown_age = 0.0
            if n is None:
                self.big.setText("")
            else:
                self.big.setText(str(n))
                self.big.setFg(CYAN)

    def flash_go(self):
        self.countdown = None
        self.go_time = 0.9
        self.big.setText("GO!")
        self.big.setFg(GREEN)

    def message(self, text, seconds=2.5):
        self.msg.setText(text)
        self.msg_time = self.msg_total = seconds

    def crash(self, text, seconds=0.8):
        self.crash_text.setText(text)
        self.crash_time = seconds

    def clear_messages(self):
        self.countdown = None
        self.go_time = self.msg_time = self.crash_time = 0.0
        for t in (self.big, self.msg, self.crash_text, self.wrong):
            t.setText("")

    # ------------------------------------------------------------------ per frame
    def update(self, d, dt):
        """d keys: speed_kmh, speed_ratio (speed / normal top speed), lap, total_laps, position,
        racer_count, started, checkpoints_passed, checkpoints_total, next_label, race_time, lap_time,
        best_lap, nitro_level, nitro_active, nitro_locked, standings [(pos, name, is_player)], wrong_way"""
        self.t += dt

        # ---- top-left: lap, position, checkpoint progress
        self._set(self.lap_value, f"{min(d['lap'], d['total_laps'])} / {d['total_laps']}")
        self._set(self.pos_value, f"{d['position']} / {d['racer_count']}")
        self.pos_value.setFg(YELLOW if d["position"] == 1 else CYAN)
        if not d["started"]:
            self._set(self.cp_text, "CROSS THE START LINE")
            frac = 0.0
        else:
            self._set(self.cp_text, f"CHECKPOINT {d['checkpoints_passed']} / {d['checkpoints_total']}")
            frac = d["checkpoints_passed"] / max(1, d["checkpoints_total"])
        self.cp_fill["frameSize"] = (0.09, 0.09 + 0.56 * frac, -0.40, -0.375)
        self._set(self.next_text, d["next_label"])

        # ---- top-right: timers
        self._set(self.time_value, format_time(d["race_time"]))
        self._set(self.lap_time, f"THIS LAP   {format_time(d['lap_time'])}")
        self._set(self.best_time, f"BEST LAP   {format_time(d['best_lap'])}")

        # ---- standings
        for i, (num, name) in enumerate(self.rows):
            if i < len(d["standings"]):
                pos, nm, me = d["standings"][i]
                self._set(num, str(pos))
                self._set(name, nm)
                col = YELLOW if me else SOFT
                num.setFg(col)
                name.setFg(col)

        # ---- speedometer: number + bar (bar can exceed 1.0 while boosting)
        self._set(self.speed_value, str(int(round(d["speed_kmh"]))))
        ratio = max(0.0, min(1.5, d["speed_ratio"]))
        self.speed_fill["frameSize"] = (-0.57, -0.57 + 0.48 * (ratio / 1.5), 0.085, 0.115)
        boosted = ratio > 1.01
        self.speed_fill["frameColor"] = _mix(CYAN, MAGENTA, (ratio - 0.7) / 0.5) if not boosted else YELLOW
        self.speed_value.setFg(YELLOW if boosted else CYAN)

        # ---- nitro bar: colour follows the level; red + blinking while locked
        level = d["nitro_level"]
        x0, x1 = self.NITRO_X0, self.NITRO_X1
        self.nitro_fill["frameSize"] = (x0, x0 + (x1 - x0) * level, 0.075, 0.125)
        if d["nitro_active"]:
            pulse = 0.88 + 0.12 * math.sin(self.t * 20)
            col = tuple(min(1.0, c * pulse) for c in nitro_colour(level)[:3]) + (1,)
            label, label_col = "BOOST!", YELLOW
        elif d["nitro_locked"]:
            blink = 0.55 + 0.45 * (math.sin(self.t * 8) > 0)
            col = (0.8 * blink, 0.1 * blink, 0.1 * blink, 1)
            label, label_col = "RECHARGING", RED
        else:
            col = nitro_colour(level)
            label, label_col = ("READY", CYAN) if level > 0.999 else ("CHARGING", SOFT)
        self.nitro_fill["frameColor"] = col
        self._set(self.nitro_state, label)
        self.nitro_state.setFg(label_col)

        # ---- centre messages
        self._animate_centre(d, dt)

    def _animate_centre(self, d, dt):
        if self.countdown is not None:                       # number "pops" in
            self.countdown_age += dt
            pop = max(0.0, 1.0 - self.countdown_age / 0.35)
            self.big.setScale(0.32 * (1.0 + 0.6 * pop))
            self.big.setFg(_mix(CYAN, (1, 1, 1, 1), pop))
        elif self.go_time > 0:                               # GO! grows and fades
            self.go_time -= dt
            k = 1.0 - max(0.0, self.go_time) / 0.9
            self.big.setScale(0.32 + 0.25 * k)
            self.big.setFg((GREEN[0], GREEN[1], GREEN[2], max(0.0, 1.0 - k ** 2)))
            if self.go_time <= 0:
                self.big.setText("")
        if self.msg_time > 0:
            self.msg_time -= dt
            fade = min(1.0, self.msg_time / 0.5)
            self.msg.setFg((YELLOW[0], YELLOW[1], YELLOW[2], max(0.0, fade)))
            if self.msg_time <= 0:
                self.msg.setText("")
        if self.crash_time > 0:
            self.crash_time -= dt
            if self.crash_time <= 0:
                self.crash_text.setText("")
        if d["wrong_way"]:
            self.wrong.setText("WRONG WAY!")
            self.wrong.setFg((1.0, 0.2, 0.2, 0.55 + 0.45 * math.sin(self.t * 10)))
        elif self.wrong.getText():
            self.wrong.setText("")

    # ------------------------------------------------------------------ cleanup
    def destroy(self):
        for w in self.items + [self.hint]:
            w.destroy()
        self.items = []