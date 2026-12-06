"""Track data: three circuits, each with its own look (theme) and obstacles.

To add your own track, copy one entry of TRACKS and change it:
  control_points : (x, y) points the road passes through (a smooth closed curve is drawn through them).
                   The FIRST point is the start/finish line, and the road must run straight for a while
                   before it, because the starting grid sits just behind the line.
  scale          : makes the whole circuit bigger or smaller.
  obstacles      : (distance along the lap 0..1, sideways offset, kind)   kind = "cone" or "barrier"
                   sideways offset: + is left of the driving direction, - is right.
  theme          : colours, sky and decoration style (see the THEMES below).
"""

CYAN = (0.0, 1.0, 1.0, 1)
MAGENTA = (1.0, 0.1, 0.8, 1)
YELLOW = (1.0, 0.9, 0.1, 1)

_CITY_FOG = (0.10, 0.01, 0.16)
_DESERT_FOG = (0.30, 0.09, 0.04)
_HARBOR_FOG = (0.02, 0.08, 0.14)

THEMES = {
    "city": {
        "style": "city",
        "fog": _CITY_FOG, "fog_density": 0.004,
        "sky": [(-20, _CITY_FOG), (0, _CITY_FOG), (5, (0.55, 0.05, 0.45)), (12, (0.25, 0.02, 0.38)),
                (25, (0.09, 0.01, 0.25)), (50, (0.03, 0.0, 0.13)), (90, (0.01, 0.0, 0.05))],
        "ground_bg": (0.01, 0.0, 0.05), "ground_line": (0.0, 0.85, 1.0),
        "ambient": (0.42, 0.42, 0.58),
        "left": CYAN, "right": MAGENTA, "neon": [CYAN, MAGENTA, YELLOW],
        "sun": {"top": (1.0, 0.85, 0.15), "bottom": (1.0, 0.25, 0.75), "azimuth": 35, "elevation": 13,
                "size": 650, "stripes": True},
        "stars": True,
        "windows": [(1.0, 0.85, 0.4), (0.4, 0.9, 1.0), (1.0, 1.0, 0.9), (1.0, 0.4, 0.85)],
        "sign_words": ["NEON", "RACE", "BAR", "24H", "DRIFT", "HOTEL", "CYBER", "GO!", "ARCADE", "TURBO", "CLUB"],
        "cone": (1.0, 0.45, 0.05, 1),
    },
    "desert": {
        "style": "desert",
        "fog": _DESERT_FOG, "fog_density": 0.003,
        "sky": [(-20, _DESERT_FOG), (0, _DESERT_FOG), (5, (0.95, 0.38, 0.08)), (12, (0.65, 0.15, 0.20)),
                (25, (0.30, 0.06, 0.28)), (50, (0.10, 0.03, 0.22)), (90, (0.02, 0.01, 0.08))],
        "ground_bg": (0.10, 0.04, 0.02), "ground_line": (1.0, 0.5, 0.1),
        "ambient": (0.55, 0.45, 0.45),
        "left": (1.0, 0.55, 0.05, 1), "right": (0.1, 1.0, 0.8, 1),
        "neon": [(1.0, 0.55, 0.05, 1), (0.1, 1.0, 0.8, 1), (1.0, 0.2, 0.6, 1)],
        "sun": {"top": (1.0, 0.95, 0.3), "bottom": (1.0, 0.35, 0.05), "azimuth": -40, "elevation": 7,
                "size": 900, "stripes": True},
        "stars": True,
        "windows": [(1.0, 0.7, 0.3), (1.0, 0.5, 0.2), (1.0, 0.9, 0.6), (0.3, 1.0, 0.9)],
        "sign_words": ["OASIS", "DUNE", "MOTEL", "SALOON", "MIRAGE", "DINER", "ROUTE 66"],
        "cone": (1.0, 0.1, 0.6, 1),
    },
    "harbor": {
        "style": "harbor",
        "fog": _HARBOR_FOG, "fog_density": 0.0045,
        "sky": [(-20, _HARBOR_FOG), (0, _HARBOR_FOG), (5, (0.04, 0.30, 0.45)), (12, (0.03, 0.16, 0.35)),
                (25, (0.02, 0.08, 0.25)), (50, (0.01, 0.03, 0.14)), (90, (0.0, 0.01, 0.06))],
        "ground_bg": (0.0, 0.02, 0.06), "ground_line": (0.1, 0.45, 1.0),
        "ambient": (0.35, 0.42, 0.60),
        "left": (0.2, 0.6, 1.0, 1), "right": (1.0, 0.35, 0.2, 1),
        "neon": [(0.2, 0.6, 1.0, 1), (1.0, 0.35, 0.2, 1), (0.3, 1.0, 0.7, 1)],
        "sun": {"top": (0.95, 0.98, 1.0), "bottom": (0.65, 0.78, 1.0), "azimuth": 20, "elevation": 25,
                "size": 380, "stripes": False},                        # a pale moon
        "stars": True,
        "windows": [(0.6, 0.9, 1.0), (1.0, 0.95, 0.7), (0.4, 0.8, 1.0), (1.0, 0.7, 0.4)],
        "sign_words": ["PORT", "CARGO", "DOCK", "HARBOR", "SHIPS", "FERRY"],
        "cone": (1.0, 0.6, 0.1, 1),
    },
}

TRACKS = [
    {
        "name": "NEON CITY",
        "description": "Downtown at night. Smooth, flowing corners.",
        "difficulty": "MEDIUM",
        "scale": 1.3,
        "theme": THEMES["city"],
        "control_points": [
            (0, 0), (0, 120), (10, 200), (60, 260), (140, 280), (220, 250), (260, 190), (250, 120),
            (200, 80), (150, 60), (150, 10), (200, -30), (260, -70), (280, -140), (250, -210),
            (180, -250), (100, -240), (50, -200), (30, -150), (0, -100)],
        "obstacles": [
            (0.12, -9.0, "cone"), (0.12, -7.5, "cone"), (0.12, -6.0, "cone"),
            (0.30, 6.5, "barrier"), (0.335, -6.5, "barrier"),
            (0.50, 3.0, "cone"), (0.50, 4.5, "cone"), (0.505, 6.0, "cone"), (0.505, 7.5, "cone"),
            (0.66, -7.0, "barrier"),
            (0.80, -4.0, "cone"), (0.82, 4.0, "cone"), (0.84, -4.0, "cone"),
            (0.93, -8.0, "cone"), (0.93, -6.5, "cone"),
        ],
    },
    {
        "name": "CYBER DESERT",
        "description": "Long, fast straights under a burning sky. Brake for the pinch!",
        "difficulty": "EASY",
        "scale": 1.3,
        "theme": THEMES["desert"],
        "control_points": [
            (0, 0), (0, 150), (0, 300), (15, 385), (55, 445), (125, 475), (195, 455), (240, 400),
            (255, 330), (255, 262), (220, 212), (250, 152), (255, 82), (255, 0), (243, -80),
            (200, -140), (130, -172), (60, -162), (15, -120), (0, -60)],
        "obstacles": [
            (0.12, 6.0, "barrier"), (0.15, -6.0, "barrier"),
            (0.26, 8.0, "cone"), (0.26, 6.5, "cone"), (0.26, 5.0, "cone"),
            (0.42, -8.0, "cone"), (0.42, -6.5, "cone"), (0.42, -5.0, "cone"),
            (0.62, 0.0, "barrier"),
            (0.80, -6.0, "cone"), (0.83, 6.0, "cone"),
        ],
    },
    {
        "name": "NIGHT HARBOR",
        "description": "Wide quays with slalom barriers. Keep your nerve.",
        "difficulty": "HARD",
        "scale": 1.3,
        "theme": THEMES["harbor"],
        "control_points": [
            (0, 0), (0, 140), (0, 280), (30, 350), (100, 385), (190, 388), (250, 368), (312, 386),
            (375, 372), (420, 330), (430, 262), (414, 200), (430, 142), (428, 82), (398, 10),
            (340, -68), (262, -108), (166, -118), (84, -112), (28, -96), (2, -58), (0, -24)],
        "obstacles": [
            (0.10, 6.5, "barrier"), (0.135, -6.5, "barrier"), (0.17, 6.5, "barrier"),
            (0.32, 3.0, "cone"), (0.32, -3.0, "cone"), (0.325, 7.0, "cone"), (0.325, -7.0, "cone"),
            (0.45, 0.0, "barrier"),
            (0.62, -6.0, "cone"), (0.62, -4.5, "cone"), (0.64, 6.0, "cone"), (0.64, 4.5, "cone"),
            (0.80, 6.5, "barrier"), (0.835, -6.5, "barrier"),
            (0.93, -8.0, "cone"), (0.93, -6.5, "cone"), (0.93, 8.0, "cone"),
        ],
    },
]