# Task 6: AI Opponent Cars

Paste this into your AI chat:

Create ai_car.py (subclass of Car). Spawn 3 AI cars on the starting grid with different colours. Each follows the waypoint list: steer toward the next waypoint, advance when within a radius, slow down in sharp corners, and have a per-car skill/speed value. Add simple separation steering so AI cars avoid overlapping, a stuck detector that resets the car to the last waypoint, and an AI difficulty multiplier from config.py. Add Bullet collision bodies so cars bump into each other and the player.
