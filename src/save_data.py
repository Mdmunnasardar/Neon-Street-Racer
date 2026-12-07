"""Best-time storage in data/best_times.json (Task 13)."""
"""Saved data: best times per track and the player's settings (Task 13).

Files (in the project's data/ folder, plain JSON you can open in a text editor):
  best_times.json : {"tracks": {"NEON CITY": {"best_lap": 38.2, "races": {"3": {"best_time": 118.4}}}}}
  settings.json   : {"difficulty": "NORMAL", "muted": false}

Best total times are kept per number of laps (a 1-lap race must not beat a 3-lap record).
A missing, empty or damaged file never crashes the game - it just starts fresh.
"""
import json
import os
import config


class SaveData:
    def __init__(self, folder=None):
        self.folder = folder or config.DATA_DIR
        self.times_file = os.path.join(self.folder, "best_times.json")
        self.settings_file = os.path.join(self.folder, "settings.json")
        self.times = self._load(self.times_file, {"tracks": {}})
        self.settings = self._load(self.settings_file, {})

    # ------------------------------------------------------------------ file helpers
    def _load(self, path, default):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError("not a JSON object")
            return data
        except FileNotFoundError:
            return default
        except (ValueError, OSError) as exc:                 # damaged file: keep a copy, start fresh
            print(f"[save] {os.path.basename(path)} is unreadable ({exc}); starting fresh")
            try:
                os.replace(path, path + ".broken")
            except OSError:
                pass
            return default

    def _save(self, path, data):
        """Write to a temporary file first, so a crash never leaves half a file behind."""
        try:
            os.makedirs(self.folder, exist_ok=True)
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            os.replace(tmp, path)
            return True
        except OSError as exc:
            print(f"[save] could not write {os.path.basename(path)}: {exc}")
            return False

    # ------------------------------------------------------------------ records
    def get(self, track, laps):
        """{'best_time': seconds or None, 'best_lap': seconds or None} for a track."""
        t = self.times.get("tracks", {}).get(track, {})
        race = t.get("races", {}).get(str(laps), {})
        return {"best_time": race.get("best_time"), "best_lap": t.get("best_lap")}

    def submit(self, track, laps, total_time, best_lap):
        """Record a finished race. Returns what happened:
        {'new_time': bool, 'new_lap': bool, 'best_time': seconds, 'best_lap': seconds,
         'previous_time': old record or None, 'previous_lap': old record or None}"""
        old = self.get(track, laps)
        entry = self.times.setdefault("tracks", {}).setdefault(track, {})
        new_time = total_time is not None and (old["best_time"] is None or total_time < old["best_time"])
        new_lap = best_lap is not None and (old["best_lap"] is None or best_lap < old["best_lap"])
        if new_time:
            entry.setdefault("races", {}).setdefault(str(laps), {})["best_time"] = round(total_time, 3)
        if new_lap:
            entry["best_lap"] = round(best_lap, 3)
        if new_time or new_lap:
            self._save(self.times_file, self.times)
        now = self.get(track, laps)
        return {"new_time": new_time, "new_lap": new_lap, "best_time": now["best_time"],
                "best_lap": now["best_lap"], "previous_time": old["best_time"], "previous_lap": old["best_lap"]}

    # ------------------------------------------------------------------ settings
    def get_setting(self, key, default=None):
        return self.settings.get(key, default)

    def set_setting(self, key, value):
        if self.settings.get(key) != value:
            self.settings[key] = value
            self._save(self.settings_file, self.settings)