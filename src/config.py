"""All tunable constants live here."""
WINDOW_SIZE = (1280, 720)
TITLE = "Neon Street Racer"

TOTAL_LAPS = 3
AI_CAR_COUNT = 3
AI_DIFFICULTY = 1.0          # Easy 0.85, Normal 1.0, Hard 1.15

MAX_SPEED = 60.0
ACCELERATION = 25.0
BRAKE_FORCE = 40.0
FRICTION = 8.0
STEER_RATE = 90.0            # degrees per second at full speed factor

NITRO_MULT_SPEED = 1.5
NITRO_MULT_ACCEL = 2.0
NITRO_DRAIN = 25.0
NITRO_RECHARGE = 10.0
NITRO_MIN_RESTART = 15.0

COLLISION_SPEED_LOSS = 0.30
COUNTDOWN_SECONDS = 3

COLORS = {
    "bg": (0.02, 0.0, 0.08, 1),
    "cyan": (0.0, 1.0, 1.0, 1),
    "magenta": (1.0, 0.0, 0.8, 1),
    "yellow": (1.0, 0.9, 0.1, 1),
}
QUALITY_HIGH = True          # set False on low-end PCs
