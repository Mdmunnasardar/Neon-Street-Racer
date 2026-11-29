# 6. System Architecture

## 6.1 Modules
| Module | Responsibility |
|---|---|
| main.py | Entry point |
| src/game.py | State machine (MENU, TRACK_SELECT, COUNTDOWN, RACING, PAUSED, FINISHED), main loop |
| src/config.py | All constants |
| src/car.py | Base car (model, movement, Bullet body) |
| src/player_car.py | Input, nitro, camera hooks |
| src/ai_car.py | Waypoint following, skill, avoidance |
| src/track.py | Track, walls, checkpoints, waypoints, grid |
| src/race_manager.py | Laps, timer, positions, results |
| src/camera_controller.py | Chase camera, FOV effects |
| src/hud.py | In-race UI |
| src/menu.py | Menus and screens |
| src/effects.py | Particles, sparks, glow |
| src/audio.py | Music and SFX |
| src/save_data.py | Best times |

## 6.2 State flow
MENU -> TRACK_SELECT -> COUNTDOWN -> RACING <-> PAUSED -> FINISHED -> (restart -> COUNTDOWN) or MENU

## 6.3 Core algorithms
- **Movement:** speed from throttle/brake/friction; heading += steer * speed_factor * dt; position += forward * speed * dt.
- **AI:** angle to next waypoint -> proportional steer; slow on sharp angles; advance within radius.
- **Position score:** laps*1000 + checkpoint_index*10 - distance_to_next/100; sort descending.
- **Chase camera:** target = car_pos - forward*distance + up*height; lerp each frame; look at car.

# 7. Default Tunables
| Parameter | Default |
|---|---|
| Laps | 3 |
| AI cars | 3 |
| Max speed | 60 units/s (~216 km/h on HUD) |
| Nitro | 1.5x speed, 2x accel |
| Nitro drain / recharge | 25 / 10 per second |
| Collision speed loss | 30% |
| Countdown | 3 s |
