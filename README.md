# Neon Street Racer

3D arcade racing game built with **Python 3 + Panda3D** (Bullet for collisions).

**Author:** Md. Munna Sardar | **ID:** 11230321540
Department of CSE, Northern University of Business & Technology Khulna
**Course:** Computer Graphics Lab | **Lab Work:** 01, Part B

## Quick start
```
python -m venv venv
venv\Scripts\activate        (Windows)
pip install -r requirements.txt
python main.py
```

## Controls
| Key | Action |
|---|---|
| W / Up | Accelerate |
| S / Down | Brake / Reverse |
| A / Left, D / Right | Steer |
| Space | Nitro |
| P | Pause / Resume |
| R | Restart |
| ESC | Quit / Back |

## Folder guide
| Folder | Purpose |
|---|---|
| `src/` | All game source code |
| `assets/` | models, textures, sounds, fonts |
| `data/` | saved best times (JSON) |
| `docs/srs/` | Software Requirements Specification (split by section) |
| `docs/prompts/` | One build prompt per task (paste into an AI assistant) |
| `docs/screenshots/` | Screenshots for the report |
| `docs/report/` | Test report and final report |
| `tests/` | Test checklist |

## How to build the game
1. Read `docs/srs/01_introduction.md` to `05_testing_and_plan.md`.
2. Open `docs/prompts/00_master_context.md`, paste it into an AI chat.
3. Paste `task_00` to `task_15` one at a time, test after each, then Git commit.
Tasks 0-10 = playable MVP. 11-13 = extras. 14-15 = submission.
