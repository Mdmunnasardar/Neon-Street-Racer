"""All tunable constants live here. Change numbers here to change the game feel."""
import os

# ---------------- Folders (relative to the project, so the game works from any start folder) ----------------
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOUND_DIR = os.path.join(ROOT_DIR, "assets", "sounds")
DATA_DIR = os.path.join(ROOT_DIR, "data")

# ---------------- Window ----------------
WINDOW_SIZE = (1280, 720)
TITLE = "Neon Street Racer"

# ---------------- Race ----------------
TOTAL_LAPS = 3
CHECKPOINT_COUNT = 8          # gates per lap: 1 start/finish line + 7 checkpoints
AI_CAR_COUNT = 3
AI_DIFFICULTY = 1.0           # set by the difficulty selector (see DIFFICULTIES)
DIFFICULTIES = {"EASY": 0.85, "NORMAL": 1.0, "HARD": 1.12}   # how fast the AI cars drive (1.0 = normal)
DEFAULT_DIFFICULTY = "NORMAL"

# ---------------- AI opponents (Task 6) ----------------
AI_SPEED_FRACTION = 0.85      # AI top speed as a fraction of MAX_SPEED (before skill/difficulty)
AI_SKILLS = [0.97, 0.93, 0.89, 0.85, 0.81]   # one value per AI car: 1.0 = fastest, lower = slower
AI_CORNER_GRIP = 32.0         # higher = AI takes corners faster (speed = sqrt(grip / curvature))
AI_MIN_CORNER_SPEED = 20.0
AI_LOOKAHEAD = 14.0           # base distance (units) the AI looks ahead along the track
AI_PLAN_BASE = 25.0           # the AI plans its line around cones/barriers this far ahead (units)...
AI_PLAN_TIME = 1.2            # ...plus this many seconds of driving at its current speed
AI_AVOID_DISTANCE = 18.0      # AI starts steering around a car this far ahead
AI_STUCK_SECONDS = 1.5        # AI is put back on the track after being stuck this long
COUNTDOWN_SECONDS = 3

# ---------------- Car handling (units: world units / second) ----------------
MAX_SPEED = 60.0              # top forward speed  (60 units/s = 216 km/h on the HUD)
REVERSE_MAX_SPEED = 15.0
ACCELERATION = 25.0           # higher = quicker pick-up
BRAKE_FORCE = 45.0            # higher = stronger brakes
FRICTION = 8.0                # slows the car when no key is pressed
STEER_RATE = 95.0             # degrees/second of turning at full steering authority
STEER_FULL_SPEED = 0.25       # fraction of MAX_SPEED at which steering reaches 100%
HIGH_SPEED_STEER_DAMP = 0.40  # reduces steering at top speed (0 = none, 0.5 = half)
KMH_FACTOR = 3.6              # units/s -> km/h shown on the HUD

# ---------------- Car visuals ----------------
WHEEL_RADIUS = 0.45
BODY_ROLL_MAX = 5.0           # degrees of lean while cornering
BODY_PITCH_MAX = 3.0          # degrees of nose-up/down while accelerating/braking
BODY_TILT_SMOOTH = 8.0

# ---------------- Nitro (used from Task 8) ----------------
NITRO_MULT_SPEED = 1.5
NITRO_MULT_ACCEL = 2.0
NITRO_DRAIN = 25.0
NITRO_RECHARGE = 10.0
NITRO_MIN_RESTART = 15.0      # after running empty, the bar must refill to this before boosting again
NITRO_MAX = 100.0
OVERSPEED_DECAY = 14.0        # how fast (units/s per second) the car slows back to normal top speed after a boost
NITRO_FLAME_RATE = 150        # flame particles per second while boosting (lower on a slow PC)

# ---------------- Track (Task 4) ----------------
TRACK_WIDTH = 26.0            # road width
TRACK_SCALE = 1.3             # makes the whole circuit bigger/smaller
TRACK_STEP = 6.0              # distance between centreline points (smaller = smoother, heavier)
WALL_HEIGHT = 3.0
WALL_THICKNESS = 1.2

# ---------------- Collisions (Task 4) ----------------
CAR_COLLIDER_SIZE = (1.9, 4.0, 1.0)   # width, length, height of the car's collision box
COLLISION_SPEED_LOSS = 0.30   # speed lost on a hard wall hit (0.30 = 30%)
CAR_HIT_SPEED_LOSS = 0.15     # speed lost by the car that rams another car from behind
HIT_MIN_IMPACT = 4.0          # impact speed needed to count as a hard hit
CONE_SPEED_LOSS = 0.10        # speed lost for each traffic cone you knock over
HIT_COOLDOWN = 0.25           # seconds between hard-hit penalties
WALL_SCRAPE_DRAG = 0.6        # speed lost per second while scraping a wall
WALL_SLIDE_TURN = 4.0         # how strongly the car turns to slide along a wall

# ---------------- Camera ----------------
CAM_DISTANCE = 9.0
CAM_HEIGHT = 3.6
CAM_LOOK_HEIGHT = 1.2
CAM_SMOOTH = 6.0              # higher = camera sticks tighter to the car
CAM_BASE_FOV = 70.0
CAM_SPEED_FOV = 14.0          # extra FOV at top speed
CAM_NITRO_FOV = 10.0          # extra FOV while nitro is on

# ---------------- Look ----------------
COLORS = {
    "bg": (0.02, 0.0, 0.08, 1),
    "cyan": (0.0, 1.0, 1.0, 1),
    "magenta": (1.0, 0.1, 0.8, 1),
    "yellow": (1.0, 0.9, 0.1, 1),
    "white": (1.0, 1.0, 1.0, 1),
}
FOG_COLOR = (0.10, 0.01, 0.16)
FOG_DENSITY = 0.004
DEBUG_STATE_LABEL = False     # True shows the current game state in the top-left corner
QUALITY_HIGH = True           # set False on a slow PC: fewer buildings, no stars/lamps/glow pools
BLOOM_FILTER = False          # experimental screen-wide glow (needs a good GPU; may not work everywhere)

# ---------------- Sound (Task 13) ----------------
SOUND_ON = True               # False = never load or play any sound
MUSIC_VOLUME = 0.45           # menu music volume (it is turned down a little during a race)
MUSIC_RACE_FACTOR = 0.6
SFX_VOLUME = 0.8              # crash, beeps, chimes
ENGINE_VOLUME = 0.35
NITRO_VOLUME = 0.55
ENGINE_RATE_MIN = 0.6         # engine pitch when idling...
ENGINE_RATE_MAX = 1.9         # ...and at top speed (OpenAL works best between 0.5 and 2.0)