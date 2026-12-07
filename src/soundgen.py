"""Makes the game's sound effects and music from scratch (no downloads needed).

Audio.py calls ensure_sounds() at start-up: any sound file that is missing from assets/sounds/ is
generated once and then reused. To use your own sounds, just put files with the same names there
(.wav, .ogg or .mp3):  music  engine  nitro  crash  cone  beep  go  lap  finish
"""
import math
import os
import random
import struct
import wave

SR = 22050                       # sample rate (Hz)
TAU = 2 * math.pi


def _write(path, samples):
    """Normalise to a safe volume and save as a 16-bit mono WAV file."""
    peak = max(1e-9, max(abs(s) for s in samples))
    k = 0.85 / peak if peak > 0.85 else 1.0
    data = struct.pack("<%dh" % len(samples), *[int(max(-1.0, min(1.0, s * k)) * 32767) for s in samples])
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data)


def _noise(n, seed):
    rng = random.Random(seed)
    return [rng.uniform(-1, 1) for _ in range(n)]


def _lowpass_circular(buf, k):
    """One-pole low-pass that wraps around, so a looping noise buffer has no click at the seam."""
    n = len(buf)
    y = buf[:]
    for _ in range(2):                       # two passes around the loop
        prev = y[-1]
        for i in range(n):
            prev = prev + k * (y[i] - prev)
            y[i] = prev
    return y


def _midi(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


# ---------------------------------------------------------------- effects
def make_engine(path):
    """1-second loop. Its pitch is changed while playing, so it follows the car's speed."""
    n, f0 = SR, 70.0                          # 70 whole cycles in the loop -> seamless
    noise = _lowpass_circular(_noise(n, 1), 0.12)
    out = []
    for i in range(n):
        t = i / SR
        v = sum(math.sin(TAU * k * f0 * t + k * 0.7) / k ** 1.05 for k in range(1, 9))
        v *= 0.72 + 0.28 * math.sin(TAU * 14 * t)            # putt-putt rumble
        out.append(v * 0.5 + noise[i] * 0.9)
    _write(path, out)


def make_nitro(path):
    """1-second whooshing loop."""
    n = SR
    hiss = _lowpass_circular(_noise(n, 2), 0.35)
    out = []
    for i in range(n):
        t = i / SR
        v = hiss[i] * (0.8 + 0.2 * math.sin(TAU * 20 * t))
        v += 0.35 * math.sin(TAU * 220 * t) * (0.6 + 0.4 * math.sin(TAU * 7 * t))
        v += 0.25 * math.sin(TAU * 330 * t + 1.0)
        out.append(v)
    _write(path, out)


def make_crash(path):
    n = int(0.45 * SR)
    noise = _lowpass_circular(_noise(n, 3), 0.5)
    out, phase = [], 0.0
    for i in range(n):
        t = i / SR
        freq = 40 + 110 * math.exp(-t * 14)                  # falling thump
        phase += TAU * freq / SR
        v = math.sin(phase) * math.exp(-t * 9) * 1.0
        v += noise[i] * math.exp(-t * 13) * 1.1              # crunch
        if i < 60:
            v += (1 - i / 60.0) * 0.8                        # click on impact
        out.append(v)
    _write(path, out)


def make_cone(path):
    n = int(0.28 * SR)
    out, phase = [], 0.0
    rng = random.Random(4)
    for i in range(n):
        t = i / SR
        phase += TAU * (260 + 380 * math.exp(-t * 22)) / SR
        out.append(math.sin(phase) * math.exp(-t * 12) + rng.uniform(-1, 1) * math.exp(-t * 60) * 0.5)
    _write(path, out)


def _tone(freq, dur, decay, harmonics=((1, 1.0),)):
    n = int(dur * SR)
    out = []
    for i in range(n):
        t = i / SR
        env = min(1.0, t / 0.004) * math.exp(-t * decay) * min(1.0, (dur - t) / 0.02)
        out.append(sum(a * math.sin(TAU * freq * h * t) for h, a in harmonics) * env)
    return out


def make_beep(path):
    _write(path, _tone(660, 0.18, 6))


def make_go(path):
    _write(path, _tone(990, 0.5, 4, ((1, 1.0), (2, 0.35), (3, 0.15))))


def make_lap(path):
    a = _tone(659.3, 0.55, 5, ((1, 1.0), (2, 0.3)))          # E5
    b = _tone(987.8, 0.7, 4, ((1, 1.0), (2, 0.3)))           # B5
    out = a + [0.0] * 0
    out = [0.0] * (int(0.14 * SR) + len(b))
    for i, v in enumerate(a):
        out[i] += v
    for i, v in enumerate(b):
        out[i + int(0.14 * SR)] += v
    _write(path, out)


def make_finish(path):
    notes = [523.3, 659.3, 784.0, 1046.5]                    # C major arpeggio, then a long top note
    out = [0.0] * int(1.6 * SR)
    for k, f in enumerate(notes):
        tone = _tone(f, 0.9 if k == 3 else 0.35, 3.5 if k == 3 else 6, ((1, 1.0), (2, 0.35), (3, 0.12)))
        start = int(k * 0.15 * SR)
        for i, v in enumerate(tone):
            out[start + i] += v
    _write(path, out)


# ---------------------------------------------------------------- music
def make_music(path):
    """16-second synthwave loop: kick, snare, hats, bass, arpeggio and a soft pad (A minor, 120 BPM)."""
    bpm = 120
    beat = 60.0 / bpm
    bars = 8
    total = int(bars * 4 * beat * SR)
    buf = [0.0] * total

    def add(start_s, samples):
        s0 = int(start_s * SR)
        for i, v in enumerate(samples):                      # wrap around the end so the loop is seamless
            buf[(s0 + i) % total] += v

    # chord progression: Am - F - C - G, two bars each: (bass note, chord notes)
    chords = [(33, (57, 60, 64)), (29, (53, 57, 60)), (36, (60, 64, 67)), (31, (55, 59, 62))]
    noise = _noise(SR, 5)

    for ci, (bass, tones) in enumerate(chords):
        t0 = ci * 8 * beat
        # pad: soft sustained chord
        dur = 8 * beat
        n = int(dur * SR)
        pad = [0.0] * n
        for m in tones:
            f = _midi(m)
            for i in range(n):
                t = i / SR
                env = min(1.0, t / 0.8) * min(1.0, (dur - t) / 0.8)
                pad[i] += (math.sin(TAU * f * t) + 0.5 * math.sin(TAU * f * 1.004 * t)) * env * 0.045
        add(t0, pad)
        # bass: eighth notes, octave bounce
        for k in range(16):
            m = bass + (12 if k % 3 == 2 else 0)
            f = _midi(m)
            nn = int(0.25 * SR)
            add(t0 + k * beat / 2, [sum(math.sin(TAU * f * h * (i / SR)) / h for h in range(1, 5)) *
                                     math.exp(-(i / SR) * 7) * 0.22 for i in range(nn)])
        # arpeggio: sixteenth notes up and down the chord (an octave higher)
        notes = [tones[0] + 12, tones[1] + 12, tones[2] + 12, tones[1] + 12]
        for k in range(32):
            f = _midi(notes[k % 4] + (12 if (k // 4) % 2 else 0))
            nn = int(0.2 * SR)
            add(t0 + k * beat / 4, [(1 if math.sin(TAU * f * (i / SR)) > 0 else -1) * 0.5 *
                                     math.exp(-(i / SR) * 11) * 0.10 for i in range(nn)])

    for b in range(bars * 4):
        tb = b * beat
        # kick on every beat
        nk = int(0.25 * SR)
        ph = 0.0
        kick = []
        for i in range(nk):
            t = i / SR
            ph += TAU * (45 + 105 * math.exp(-t * 28)) / SR
            kick.append(math.sin(ph) * math.exp(-t * 11) * 0.55)
        add(tb, kick)
        # snare on beats 2 and 4
        if b % 2 == 1:
            ns = int(0.18 * SR)
            add(tb, [(noise[i % SR] * 0.9 + math.sin(TAU * 190 * i / SR) * 0.4) * math.exp(-(i / SR) * 20) * 0.20
                     for i in range(ns)])
        # hi-hat on the off-beats
        nh = int(0.05 * SR)
        add(tb + beat / 2, [noise[(i * 3) % SR] * math.exp(-(i / SR) * 70) * 0.10 for i in range(nh)])
    _write(path, buf)


GENERATORS = {
    "engine": make_engine, "nitro": make_nitro, "crash": make_crash, "cone": make_cone,
    "beep": make_beep, "go": make_go, "lap": make_lap, "finish": make_finish, "music": make_music,
}
EXTENSIONS = (".ogg", ".mp3", ".wav")


def find_sound(folder, name):
    """Path of an existing sound file called `name` (any of .ogg/.mp3/.wav), or None."""
    for ext in EXTENSIONS:
        p = os.path.join(folder, name + ext)
        if os.path.isfile(p):
            return p
    return None


def ensure_sounds(folder):
    """Create every sound that is not in `folder` yet. Never raises: a failure just means that
    sound stays missing (the game then simply plays without it)."""
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError as exc:
        print(f"[sound] cannot create {folder}: {exc}")
        return
    for name, make in GENERATORS.items():
        if find_sound(folder, name):
            continue
        try:
            make(os.path.join(folder, name + ".wav"))
        except Exception as exc:                  # disk full, read-only folder, ...
            print(f"[sound] could not create '{name}': {exc}")