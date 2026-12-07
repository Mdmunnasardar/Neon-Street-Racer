"""Neon menus: main menu, instructions, pause menu and results screen (Task 10).

All screens are built once and just shown/hidden, so restarting never creates duplicates.
Mouse: hover + click.   Keyboard: UP/DOWN (or W/S) to move, ENTER/SPACE to choose.
"""
import math
from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectButton, DirectFrame
from direct.gui.OnscreenText import OnscreenText
from direct.showbase.DirectObject import DirectObject
from panda3d.core import LineSegs, TextNode, TransparencyAttrib
import config

CYAN = config.COLORS["cyan"]
MAGENTA = config.COLORS["magenta"]
YELLOW = config.COLORS["yellow"]
SOFT = (0.85, 0.85, 0.95, 1)
DARK = (0.02, 0.0, 0.09, 0.80)
MAX_ROWS = 6                                   # most racers the results table can show
ORANGE = (1.0, 0.55, 0.1, 1)
GOLD = (1.0, 0.85, 0.2, 1)


def fmt_time(t):
    """Seconds -> 'mm:ss.mmm' (dashes when there is no time yet)."""
    if t is None:
        return "--:--.---"
    m = int(t // 60)
    return f"{m:02d}:{t - m * 60:06.3f}"

ALEFT, ARIGHT, ACENTER = TextNode.ALeft, TextNode.ARight, TextNode.ACenter


class NeonButton:
    """A dark button with a glowing outline. `selected` buttons light up (mouse hover or keyboard)."""
    W, H, EDGE = 1.0, 0.125, 0.008

    def __init__(self, parent, label, y, command, colour=CYAN, on_hover=None, x=0.0, width=None):
        self.colour = colour
        self.selected = False
        self.W = width or self.W
        self.outline = DirectFrame(parent=parent, frameColor=colour,
                                   frameSize=(-self.W / 2 - self.EDGE, self.W / 2 + self.EDGE,
                                              -self.H / 2 - self.EDGE, self.H / 2 + self.EDGE),
                                   pos=(x, 0, y))
        self.outline.setTransparency(TransparencyAttrib.MAlpha)
        self.button = DirectButton(parent=parent, text=label, text_scale=0.068, text_pos=(0, -0.024),
                                   text_fg=colour, text_shadow=(0, 0, 0, 1),
                                   frameSize=(-self.W / 2, self.W / 2, -self.H / 2, self.H / 2),
                                   frameColor=DARK, relief=DGG.FLAT, pos=(x, 0, y),
                                   command=command, pressEffect=0,
                                   rolloverSound=None, clickSound=None)
        self.button.setTransparency(TransparencyAttrib.MAlpha)
        if on_hover:
            self.button.bind(DGG.WITHIN, lambda event: on_hover(self))
        self.set_selected(False)

    def set_selected(self, selected):
        self.selected = selected
        c = self.colour
        if selected:
            self.outline["frameColor"] = (c[0], c[1], c[2], 1.0)
            self.button["frameColor"] = (c[0] * 0.30, c[1] * 0.30, c[2] * 0.30, 0.92)
            self.button["text_fg"] = (1, 1, 1, 1)
            self.button["text_scale"] = 0.074
        else:
            self.outline["frameColor"] = (c[0], c[1], c[2], 0.45)
            self.button["frameColor"] = DARK
            self.button["text_fg"] = c
            self.button["text_scale"] = 0.068

    def press(self):
        self.button.commandFunc(None)

    def destroy(self):
        self.button.destroy()
        self.outline.destroy()


class Screen:
    """One menu page: some widgets plus a list of buttons that can be selected."""

    def __init__(self, base, parent, name):
        self.base = base
        self.root = parent.attachNewNode(name)
        self.root.hide()
        self.widgets = []
        self.buttons = []
        self.selected = 0
        self.on_change = None                # called with the new index whenever the highlight moves
        self.pulse = []                      # (text, base colour) pairs that glow

    # ---- building blocks
    def text(self, text, pos, scale, fg=SOFT, align=ACENTER):
        t = OnscreenText(text=text, parent=self.root, pos=pos, scale=scale, fg=fg, align=align,
                         shadow=(0, 0, 0, 0.9), mayChange=True)
        self.widgets.append(t)
        return t

    def frame(self, rect, colour):
        f = DirectFrame(parent=self.root, frameColor=colour, frameSize=rect)
        f.setTransparency(TransparencyAttrib.MAlpha)
        self.widgets.append(f)
        return f

    def panel(self, rect, border):
        x0, x1, y0, y1 = rect
        t = 0.007
        self.frame(rect, DARK)
        edge = (border[0], border[1], border[2], 0.95)
        for r in ((x0, x1, y1 - t, y1), (x0, x1, y0, y0 + t), (x0, x0 + t, y0, y1), (x1 - t, x1, y0, y1)):
            self.frame(r, edge)

    def dim(self, alpha=0.55):
        self.frame((-4, 4, -1.5, 1.5), (0.0, 0.0, 0.05, alpha))

    def title(self, text, y, scale, colour):
        """Big title with a pulsing glow layer behind it."""
        glow = self.text(text, (0.008, y - 0.008), scale, fg=MAGENTA)
        main = self.text(text, (0, y), scale, fg=colour)
        self.pulse.append(glow)
        return main

    def button(self, label, y, command, colour=CYAN, x=0.0, width=None):
        b = NeonButton(self.root, label, y, command, colour, on_hover=self._hover, x=x, width=width)
        self.buttons.append(b)
        return b

    # ---- selection
    def _hover(self, btn):
        self.select(self.buttons.index(btn))

    def select(self, index):
        if not self.buttons:
            return
        self.selected = index % len(self.buttons)
        for i, b in enumerate(self.buttons):
            b.set_selected(i == self.selected)
        if self.on_change:
            self.on_change(self.selected)

    def move(self, delta):
        self.select(self.selected + delta)

    def activate(self):
        if self.buttons:
            self.buttons[self.selected].press()

    def show(self):
        self.root.show()
        self.select(0)

    def hide(self):
        self.root.hide()

    def update(self, t):
        for g in self.pulse:
            g.setFg((MAGENTA[0], MAGENTA[1], MAGENTA[2], 0.35 + 0.35 * (0.5 + 0.5 * math.sin(t * 2.5))))

    def destroy(self):
        for b in self.buttons:
            b.destroy()
        for w in self.widgets:
            w.destroy()
        self.root.removeNode()


class Menu(DirectObject):
    """Owns all screens. `actions` = dict of callables: start, quit, resume, restart, main_menu."""

    CONTROLS = [
        ("W / UP", "Accelerate"), ("S / DOWN", "Brake / reverse"),
        ("A / LEFT", "Steer left"), ("D / RIGHT", "Steer right"),
        ("SPACE", "Nitro boost"), ("P", "Pause / resume"),
        ("R", "Restart the race"), ("ESC", "Menu / back"),
    ]
    TIPS = [
        "Pass every checkpoint arch in order - only then does a lap count.",
        "Walls and other cars slow you down. Nitro is limited, so use it on straights.",
    ]

    def __init__(self, base, actions):
        super().__init__()
        self.base = base
        self.actions = actions
        self.t = 0.0
        self.root = base.aspect2d.attachNewNode("menus")
        self.root.setBin("gui-popup", 50)            # always draw on top of the HUD
        self.screens = {}
        self.current = None                          # name of the screen being shown
        self._build_main()
        self._build_instructions()
        self._build_pause()
        self._build_results()
        self._build_tracks()
        # keyboard (a separate DirectObject so we never steal keys from the car)
        for key, delta in (("arrow_up", -1), ("w", -1), ("arrow_down", 1), ("s", 1)):
            self.accept(key, self._key_move, [delta])
        for key in ("enter", "space"):
            self.accept(key, self.activate)
        for key in ("arrow_left", "arrow_right"):
            self.accept(key, self._key_side)

    # ------------------------------------------------------------------ screens
    def _new(self, name):
        s = Screen(self.base, self.root, name)
        self.screens[name] = s
        return s

    def _build_main(self):
        s = self._new("main")
        s.title("NEON STREET RACER", 0.58, 0.16, CYAN)
        s.text("3D ARCADE RACING", (0, 0.44), 0.055, MAGENTA)
        s.panel((-0.66, 0.66, -0.52, 0.27), CYAN)
        s.button("START RACE", 0.12, self.actions["start"], CYAN)
        s.button("INSTRUCTIONS", -0.07, lambda: self.show("instructions"), MAGENTA)
        s.button("QUIT", -0.26, self.actions["quit"], YELLOW)
        s.text("UP / DOWN + ENTER, or use the mouse", (0, -0.66), 0.04, SOFT)
        s.text("Md. Munna Sardar   |   Computer Graphics Lab   |   Python + Panda3D", (0, -0.92), 0.038, (0.6, 0.6, 0.8, 1))

    def _build_instructions(self):
        s = self._new("instructions")
        s.dim(0.45)
        s.panel((-1.05, 1.05, -0.88, 0.80), MAGENTA)
        s.title("HOW TO PLAY", 0.64, 0.12, MAGENTA)
        for i, (key, action) in enumerate(self.CONTROLS):
            y = 0.46 - i * 0.088
            s.text(key, (-0.85, y), 0.055, CYAN, ALEFT)
            s.text(action, (-0.15, y), 0.055, SOFT, ALEFT)
        for i, tip in enumerate(self.TIPS):
            s.text(tip, (0, -0.30 - i * 0.075), 0.042, YELLOW)
        s.button("BACK", -0.70, lambda: self.show("main"), CYAN)

    def _build_pause(self):
        s = self._new("pause")
        s.dim(0.55)
        s.panel((-0.62, 0.62, -0.56, 0.50), CYAN)
        s.title("PAUSED", 0.34, 0.14, CYAN)
        s.button("RESUME", 0.10, self.actions["resume"], CYAN)
        s.button("RESTART", -0.10, self.actions["restart"], MAGENTA)
        s.button("MAIN MENU", -0.30, self.actions["main_menu"], YELLOW)

    def _build_tracks(self):
        s = self._new("tracks")
        s.dim(0.45)
        s.panel((-1.2, 1.2, -0.88, 0.82), MAGENTA)
        s.title("SELECT TRACK", 0.66, 0.11, MAGENTA)
        self.track_infos = []
        self.track_btns = []
        self.preview_np = None
        for i in range(3):                                  # names are filled in by show_track_select()
            self.track_btns.append(s.button(f"TRACK {i + 1}", 0.40 - i * 0.19,
                                            lambda i=i: self.actions["select_track"](i),
                                            (CYAN, MAGENTA, YELLOW)[i], x=-0.72, width=0.92))
        self.diff_btn = s.button("DIFFICULTY: NORMAL", -0.26, self.actions["cycle_difficulty"], ORANGE,
                                 x=-0.72, width=0.92)
        s.button("BACK", -0.66, self.actions["main_menu"], CYAN, x=-0.72, width=0.92)
        s.text("UP / DOWN to choose,  ENTER to race", (-0.72, -0.45), 0.036, SOFT)
        s.text("(DIFFICULTY changes how fast the AI drives)", (-0.72, -0.50), 0.032, (0.6, 0.6, 0.8, 1))
        s.panel((0.02, 1.16, -0.72, 0.58), CYAN)
        self.tr_name = s.text("", (0.59, 0.485), 0.07, YELLOW)
        self.tr_desc = s.text("", (0.59, -0.275), 0.04, SOFT)
        self.tr_desc.textNode.setWordwrap(26)                # keep long descriptions inside the panel
        self.tr_stats = s.text("", (0.59, -0.395), 0.04, CYAN)
        self.tr_stats2 = s.text("", (0.59, -0.455), 0.04, YELLOW)
        self.tr_best_time = s.text("", (0.59, -0.55), 0.045, GOLD)
        self.tr_best_lap = s.text("", (0.59, -0.62), 0.045, GOLD)
        s.on_change = self._preview_track

    def set_difficulty_label(self, name):
        self.diff_btn.button["text"] = f"DIFFICULTY: {name}"

    def _preview_track(self, index):
        """Draw the highlighted track as a little map and show its details."""
        if index >= len(self.track_infos):
            return
        info = self.track_infos[index]
        screen = self.screens["tracks"]
        if self.preview_np:
            self.preview_np.removeNode()
        pts = info["points"]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        k = min(0.96 / max(max(xs) - min(xs), 1), 0.64 / max(max(ys) - min(ys), 1))     # fit the box
        ox, oy = 0.59, 0.10

        def at(p):
            return ((p[0] - cx) * k + ox, 0, (p[1] - cy) * k + oy)

        self.preview_np = screen.root.attachNewNode("track_preview")
        for thick, col in ((7, (0, 0, 0, 0.6)), (3.5, info["color"])):         # dark outline + coloured line
            ls = LineSegs()
            ls.setThickness(thick)
            ls.setColor(*col)
            ls.moveTo(*at(pts[0]))
            for p in pts[1:]:
                ls.drawTo(*at(p))
            ls.drawTo(*at(pts[0]))
            self.preview_np.attachNewNode(ls.create())
        sx, _, sz = at(pts[0])                               # start / finish marker
        ls = LineSegs()
        ls.setThickness(8)
        ls.setColor(*YELLOW)
        ls.moveTo(sx - 0.022, 0, sz)
        ls.drawTo(sx + 0.022, 0, sz)
        self.preview_np.attachNewNode(ls.create())
        self.tr_name.setText(info["name"])
        self.tr_desc.setText(info["description"])
        self.tr_stats.setText(f"LENGTH {info['length']} m      OBSTACLES {info['obstacles']}")
        self.tr_stats2.setText(f"TRACK RATING  {info['difficulty']}")
        self.tr_best_time.setText(f"BEST TIME   {fmt_time(info.get('best_time'))}")
        self.tr_best_lap.setText(f"BEST LAP     {fmt_time(info.get('best_lap'))}")

    def _build_results(self):
        s = self._new("results")
        s.dim(0.60)
        s.panel((-1.05, 1.05, -0.92, 0.90), CYAN)
        self.res_title = s.title("FINISHED", 0.76, 0.13, YELLOW)
        self.res_glow = s.widgets[-2]
        self.res_winner = s.text("", (0, 0.645), 0.06, MAGENTA)
        self.res_stats = s.text("", (0, 0.55), 0.05, SOFT)
        self.res_rec_time = s.text("", (-0.5, 0.455), 0.045, SOFT)
        self.res_rec_lap = s.text("", (0.5, 0.455), 0.045, SOFT)
        s.text("POS", (-0.85, 0.34), 0.04, CYAN, ALEFT)
        s.text("RACER", (-0.60, 0.34), 0.04, CYAN, ALEFT)
        s.text("TIME", (0.85, 0.34), 0.04, CYAN, ARIGHT)
        s.frame((-0.9, 0.9, 0.315, 0.319), (0, 1, 1, 0.6))
        self.res_rows = []
        for i in range(MAX_ROWS):
            y = 0.225 - i * 0.082
            self.res_rows.append((s.text("", (-0.85, y), 0.052, SOFT, ALEFT),
                                  s.text("", (-0.60, y), 0.052, SOFT, ALEFT),
                                  s.text("", (0.85, y), 0.052, SOFT, ARIGHT)))
        s.button("RACE AGAIN", -0.62, self.actions["restart"], CYAN)
        s.button("MAIN MENU", -0.80, self.actions["main_menu"], YELLOW)

    # ------------------------------------------------------------------ show / hide
    def show(self, name):
        self.hide()
        self.current = name
        self.screens[name].show()

    def show_main(self):
        self.show("main")

    def show_pause(self):
        self.show("pause")

    def show_track_select(self, infos, selected=0):
        """infos: list of dicts: name, description, length, obstacles, difficulty, points [(x, y)], color"""
        self.track_infos = infos
        for btn, info in zip(self.track_btns, infos):
            btn.button["text"] = info["name"]
        self.show("tracks")
        self.screens["tracks"].select(selected)

    def show_results(self, data):
        """data: title, won, winner, position, total_time, best_lap, rows [(pos, name, time, is_player)],
        record_time, record_lap (seconds), new_time, new_lap (True if you just set the record)"""
        self.res_title.setText(data["title"])
        self.res_glow.setText(data["title"])
        self.res_title.setFg(YELLOW if data["won"] else CYAN)
        self.res_winner.setText(f"WINNER:  {data['winner']}")
        self.res_stats.setText(f"POSITION {data['position']}      YOUR TIME  {data['total_time']}      "
                               f"BEST LAP  {data['best_lap']}")
        for widget, label, value, new in ((self.res_rec_time, "TRACK RECORD", data.get("record_time"),
                                           data.get("new_time")),
                                          (self.res_rec_lap, "LAP RECORD", data.get("record_lap"),
                                           data.get("new_lap"))):
            widget.setText(f"{label}  {fmt_time(value)}" + ("   NEW!" if new else ""))
            widget.setFg(GOLD if new else SOFT)
        for i, (a, b, c) in enumerate(self.res_rows):
            if i < len(data["rows"]):
                pos, name, when, me = data["rows"][i]
                col = YELLOW if me else SOFT
                for w, txt in ((a, str(pos)), (b, name + ("   (you)" if me else "")), (c, when)):
                    w.setText(txt)
                    w.setFg(col)
            else:
                for w in (a, b, c):
                    w.setText("")
        self.show("results")

    def hide(self):
        if self.current:
            self.screens[self.current].hide()
        self.current = None

    @property
    def visible(self):
        return self.current is not None

    # ------------------------------------------------------------------ input
    def _key_move(self, delta):
        if self.current:
            self.screens[self.current].move(delta)

    def _key_side(self):
        """LEFT / RIGHT on the DIFFICULTY button changes it (the same as pressing it)."""
        if self.current == "tracks":
            scr = self.screens["tracks"]
            if scr.buttons[scr.selected] is self.diff_btn:
                self.actions["cycle_difficulty"]()

    def activate(self):
        if self.current:
            self.screens[self.current].activate()

    def back(self):
        """ESC inside a sub-screen. Returns True if it was handled (so the game should not quit)."""
        if self.current == "instructions":
            self.show("main")
            return True
        return False

    def update(self, dt):
        self.t += dt
        if self.current:
            self.screens[self.current].update(self.t)

    # ------------------------------------------------------------------ cleanup
    def destroy(self):
        self.ignoreAll()
        for s in self.screens.values():
            s.destroy()
        self.screens = {}
        self.root.removeNode()