# 1. Introduction

## 1.1 Purpose
Defines the requirements for **Neon Street Racer**, a 3D arcade racing game in Python 3 + Panda3D.

## 1.2 Scope
Single-player offline desktop game. The player drives a closed neon track against AI opponents, completes laps, uses limited nitro and finishes in the best position. Multiplayer, online and mobile are out of scope.

## 1.3 Definitions
| Term | Meaning |
|---|---|
| HUD | Heads-up display (speed, lap, timer, position, nitro) |
| Waypoint | 3D point the AI steers toward |
| Checkpoint | Invisible gate that validates a lap in order |
| Nitro | Temporary boost with a limited energy bar |
| MVP | Smallest fully playable version |
| Kinematic movement | Motion computed from speed, heading, steering in code |

## 1.4 References
Panda3D manual (docs.panda3d.org); Panda3D Bullet docs; IEEE 830/29148 (structure).

# 2. Overall Description
- **Perspective:** standalone desktop app; assets are code-generated primitives or free models (Kenney.nl, OpenGameArt); Blender optional.
- **Users:** Player (keyboard only); Evaluator (runs game, reads docs).
- **Environment:** Windows 10/11, Python 3.9-3.12, panda3d (+panda3d-gltf), OpenGL 3.3+ GPU, keyboard.
- **Design decisions:** (1) kinematic arcade movement, (2) Bullet only for collisions, (3) 3D chase camera with FOV boost on nitro, (4) primitives first, Blender later.
- **Constraints:** Python + Panda3D; 60 FPS on average laptop; finish MVP before extras.
- **Assumptions:** 1280x720+ monitor; third-party assets are free and credited.
