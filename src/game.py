"""Game class + state machine (Task 1)."""
from direct.showbase.ShowBase import ShowBase
from panda3d.core import loadPrcFileData
import config

loadPrcFileData("", f"win-size {config.WINDOW_SIZE[0]} {config.WINDOW_SIZE[1]}")
loadPrcFileData("", f"window-title {config.TITLE}")

STATES = ["MENU", "TRACK_SELECT", "COUNTDOWN", "RACING", "PAUSED", "FINISHED"]


class Game(ShowBase):
    def __init__(self):
        super().__init__()
        self.setBackgroundColor(*config.COLORS["bg"])
        self.state = None
        self.accept("escape", self.userExit)
        # TODO (Task 1): state machine, update task, per-state setup/teardown

    def change_state(self, new_state):
        assert new_state in STATES
        self.state = new_state
