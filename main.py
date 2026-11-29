"""Entry point: run `python main.py`."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))
from game import Game

if __name__ == "__main__":
    Game().run()
