# 4. External Interfaces
- **Window:** 1280x720, resizable, title "Neon Street Racer".
- **HUD layout:** lap + position top-left, timer top-right, speed bottom-right, nitro bottom-centre.
- **Software:** Panda3D (ShowBase, DirectGUI, Bullet, audio, particles); Python stdlib (json, math, random, time).

| Key | Action |
|---|---|
| W / Up | Accelerate |
| S / Down | Brake / Reverse |
| A / Left | Steer left |
| D / Right | Steer right |
| Space | Nitro |
| P | Pause / Resume |
| R | Restart |
| ESC | Quit / Back |

# 5. Non-Functional Requirements
| ID | Category | Requirement |
|---|---|---|
| NFR-1 | Performance | 60 FPS target, 30 minimum on mid-range laptop |
| NFR-2 | Responsiveness | Input delay under 100 ms |
| NFR-3 | Usability | New player driving within 30 s |
| NFR-4 | Reliability | No crash on restart/pause/menu; objects cleaned up |
| NFR-5 | Maintainability | One class per file, constants in config.py, docstrings |
| NFR-6 | Portability | Windows; Linux/macOS via Panda3D |
| NFR-7 | Visual quality | Consistent neon style, lighting, glow |
| NFR-8 | Documentation | README, SRS, screenshots, test report |
