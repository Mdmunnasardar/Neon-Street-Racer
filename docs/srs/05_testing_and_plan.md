# 8. Use Cases
| ID | Use case | Flow |
|---|---|---|
| UC-1 | Start race | Menu -> Start Race -> pick track -> countdown -> race |
| UC-2 | Drive and boost | Accelerate, steer, hold Space; nitro drains |
| UC-3 | Collide | Hit wall/car; speed drops; sparks |
| UC-4 | Complete lap | Pass all checkpoints then finish line; lap +1 |
| UC-5 | Pause | P freezes game; Resume continues |
| UC-6 | Finish race | Final lap done; results screen |

# 9. Milestones
| Milestone | Deliverable | Effort |
|---|---|---|
| M1 | Window, camera, ground, drivable car | 2-3 days |
| M2 | Track, walls, checkpoints, laps, timer | 3 days |
| M3 | AI cars and positions | 3 days |
| M4 | Collisions, penalties, nitro | 2-3 days |
| M5 | HUD, menus, pause, results | 3 days |
| M6 | Extra tracks, neon visuals, sound | 3-4 days |
| M7 | Testing, fixes, screenshots, report | 2-3 days |

Rule: the game must run after every milestone; Git commit each time.

# 10. Test Plan
| ID | Test | Expected |
|---|---|---|
| T-01 | Press W then release | Accelerates then slows by friction |
| T-02 | Steer at low/high speed | Smooth turning |
| T-03 | Drive into wall | Speed reduced, no clip-through |
| T-04 | Turn around at start, cross finish | Lap not counted |
| T-05 | Full valid lap | Lap +1 |
| T-06 | Hold Space until empty | Boost stops, bar recharges |
| T-07 | Hit AI car | Both react, player loses speed |
| T-08 | Race 3 laps | Correct position and time shown |
| T-09 | Pause then resume | Timer and AI freeze/continue |
| T-10 | Restart 10 times | No crash, no leak |
| T-11 | Low-end laptop | At least 30 FPS |
| T-12 | Quit from menu and race | Clean exit |

# 11. Risks
| Risk | Mitigation |
|---|---|
| Bullet vehicle unstable | Kinematic movement + Bullet collisions only |
| Models take too long | Primitives and free assets first |
| AI stuck on walls | Wide track, waypoint radius, stuck reset |
| Scope too large | Finish MVP (M1-M5) first |
| Lost work | Git commit per milestone, push to GitHub |
