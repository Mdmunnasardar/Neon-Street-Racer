# 3. Functional Requirements
Priority: **M** Must (MVP), **S** Should, **C** Could.

## 3.1 Player Car
| ID | Requirement | Pri |
|---|---|---|
| FR-1.1 | Control a 3D car with W/Up, S/Down, A/D or Left/Right | M |
| FR-1.2 | Acceleration, braking, friction, top speed are tunable | M |
| FR-1.3 | Steering depends on speed | M |
| FR-1.4 | Optional drift/grip effect | C |

## 3.2 AI Opponents
| ID | Requirement | Pri |
|---|---|---|
| FR-2.1 | Spawn 3-5 AI cars on the grid | M |
| FR-2.2 | AI follows the waypoint path | M |
| FR-2.3 | Per-car speed/skill values | S |
| FR-2.4 | Slow in sharp corners; avoid other cars | S |
| FR-2.5 | Easy/Normal/Hard scales AI speed | C |

## 3.3 Nitro
| ID | Requirement | Pri |
|---|---|---|
| FR-3.1 | Hold Space to boost while energy is available | M |
| FR-3.2 | Energy 0-100 drains while boosting, recharges otherwise | M |
| FR-3.3 | Flame trail, FOV increase, glow | S |
| FR-3.4 | Minimum threshold (15) to restart after empty | S |

## 3.4 Collision Detection
| ID | Requirement | Pri |
|---|---|---|
| FR-4.1 | Cars cannot pass through walls | M |
| FR-4.2 | Car-to-car collisions via Bullet | M |
| FR-4.3 | Collision reduces speed by configurable % | M |
| FR-4.4 | Obstacles cause a penalty | S |
| FR-4.5 | Collision sound and sparks | C |

## 3.5 Laps and Timer
| ID | Requirement | Pri |
|---|---|---|
| FR-5.1 | Lap counts only if all checkpoints passed in order then finish crossed | M |
| FR-5.2 | HUD shows "Lap X / N" (default 3) | M |
| FR-5.3 | Timer starts at GO, stops at finish | M |
| FR-5.4 | Lap times and best lap recorded | S |
| FR-5.5 | 3-2-1-GO countdown with locked start | S |

## 3.6 Position and Results
| ID | Requirement | Pri |
|---|---|---|
| FR-6.1 | Real-time position from laps, checkpoint, distance | M |
| FR-6.2 | HUD shows position, e.g. "2 / 5" | M |
| FR-6.3 | Save final position and time for results screen | M |
| FR-6.4 | Best times per track saved to JSON | C |

## 3.7 Menu and UI
| ID | Requirement | Pri |
|---|---|---|
| FR-7.1 | Main menu: Start Race, Instructions, Quit | M |
| FR-7.2 | HUD: speed, lap, timer, position, nitro bar | M |
| FR-7.3 | P pauses; menu: Resume, Restart, Main Menu | M |
| FR-7.4 | R restarts; ESC quits/back | M |
| FR-7.5 | Instructions screen lists controls | M |
| FR-7.6 | Neon-styled UI | S |

## 3.8 Game Over / Winner
| ID | Requirement | Pri |
|---|---|---|
| FR-8.1 | Show winner, player position, total time, best lap | M |
| FR-8.2 | Buttons: Restart Race, Main Menu | M |

## 3.9 Tracks and Environment
| ID | Requirement | Pri |
|---|---|---|
| FR-9.1 | At least one full track with walls, grid, checkpoints | M |
| FR-9.2 | Two more tracks with different themes | S |
| FR-9.3 | Track selection screen | S |
| FR-9.4 | Neon environment: dark sky, glowing lines, emissive buildings, glow | S |

## 3.10 Optional
Car selection/colours, music and engine sounds, weather, animated neon lights, difficulty levels.
