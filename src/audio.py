"""Music and sound effects (Task 13)."""
"""Audio: looping music, engine sound that follows speed, nitro loop, one-shot effects, mute (Task 13).

Everything is optional: if a sound file is missing or sound is switched off (config.SOUND_ON), the
matching play call simply does nothing and the game carries on.
"""
import config
import soundgen
from panda3d.core import Filename

NAMES = ("music", "engine", "nitro", "crash", "cone", "beep", "go", "lap", "finish")
DRIVING = ("COUNTDOWN", "RACING", "FINISHED")          # states in which the engine is running


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


class Audio:
    def __init__(self, base, muted=False):
        self.base = base
        self.muted = muted
        self.enabled = config.SOUND_ON
        self.sounds = {}                  # name -> AudioSound (only the ones that loaded)
        self.clock = 0.0
        self.last_play = {}               # name -> time of the last play() (for cooldowns)
        self.engine_on = False
        self.nitro_on = False
        self.nitro_vol = 0.0
        self.music_vol = config.MUSIC_VOLUME
        if not self.enabled:
            return
        soundgen.ensure_sounds(config.SOUND_DIR)          # creates any missing file; never raises
        for name in NAMES:
            self.sounds[name] = self._load(name)
        self.sounds = {k: v for k, v in self.sounds.items() if v is not None}
        for name in ("music", "engine", "nitro"):
            if name in self.sounds:
                self.sounds[name].setLoop(True)
        self.apply_mute()
        if "music" in self.sounds:
            self.sounds["music"].setVolume(self.music_vol)
            self.sounds["music"].play()
        missing = [n for n in NAMES if n not in self.sounds]
        if missing:
            print(f"[sound] playing without: {', '.join(missing)}")

    # ------------------------------------------------------------------ loading
    def _load(self, name):
        path = soundgen.find_sound(config.SOUND_DIR, name)
        if path is None:
            return None
        try:
            fn = Filename.fromOsSpecific(path)
            loader = self.base.loader
            return loader.loadMusic(fn) if name == "music" else loader.loadSfx(fn)
        except Exception as exc:                          # unreadable / unsupported file
            print(f"[sound] could not load {path}: {exc}")
            return None

    @property
    def loaded(self):
        return sorted(self.sounds)

    # ------------------------------------------------------------------ mute
    def apply_mute(self):
        vol = 0.0 if self.muted else 1.0
        try:
            for mgr in self.base.sfxManagerList:
                mgr.setVolume(vol)
            self.base.musicManager.setVolume(vol)
        except Exception:                                 # no audio device
            pass

    def toggle_mute(self):
        self.muted = not self.muted
        self.apply_mute()
        return self.muted

    # ------------------------------------------------------------------ one-shot effects
    def play(self, name, volume=1.0, rate=1.0, cooldown=0.0):
        """Play an effect once. volume 0..1, rate = pitch (1.0 normal). Missing sound = nothing happens."""
        snd = self.sounds.get(name)
        if snd is None:
            return
        if cooldown and self.clock - self.last_play.get(name, -99.0) < cooldown:
            return
        self.last_play[name] = self.clock
        snd.setVolume(_clamp(volume * config.SFX_VOLUME, 0.0, 1.0))
        snd.setPlayRate(_clamp(rate, 0.5, 2.0))
        snd.play()

    # ------------------------------------------------------------------ per frame
    def update(self, dt, state, speed_ratio=0.0, throttle=0.0, nitro_active=False):
        """Call every frame. Keeps the music level, engine pitch and nitro loop up to date."""
        self.clock += dt
        if not self.sounds:
            return
        k = min(1.0, 3.0 * dt)

        music = self.sounds.get("music")
        if music:                                         # quieter during a race, so effects stay clear
            target = config.MUSIC_VOLUME * (config.MUSIC_RACE_FACTOR if state in DRIVING else 1.0)
            self.music_vol += (target - self.music_vol) * k
            music.setVolume(self.music_vol)

        engine = self.sounds.get("engine")
        if engine:
            if state in DRIVING:
                if not self.engine_on:
                    engine.play()
                    self.engine_on = True
                r = _clamp(speed_ratio, 0.0, 1.5) / 1.5
                engine.setPlayRate(_clamp(config.ENGINE_RATE_MIN + (config.ENGINE_RATE_MAX - config.ENGINE_RATE_MIN) * r,
                                          0.5, 2.0))
                engine.setVolume(config.ENGINE_VOLUME * (0.55 + 0.25 * min(speed_ratio, 1.0) + 0.2 * throttle))
            elif self.engine_on:
                engine.stop()
                self.engine_on = False

        nitro = self.sounds.get("nitro")
        if nitro:
            want = config.NITRO_VOLUME if (nitro_active and state == "RACING") else 0.0
            self.nitro_vol += (want - self.nitro_vol) * min(1.0, (12.0 if want else 5.0) * dt)
            if self.nitro_vol > 0.03:
                if not self.nitro_on:
                    nitro.play()
                    self.nitro_on = True
                nitro.setVolume(self.nitro_vol)
                nitro.setPlayRate(1.0 + 0.12 * (self.nitro_vol / max(config.NITRO_VOLUME, 1e-6)))
            elif self.nitro_on:
                nitro.stop()
                self.nitro_on = False

    def stop_all(self):
        for snd in self.sounds.values():
            snd.stop()
        self.engine_on = self.nitro_on = False