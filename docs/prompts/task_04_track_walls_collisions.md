# Task 4: Track, Walls and Bullet Collisions

Paste this into your AI chat:

Create track.py. Build a closed-loop 3D track (oval or rounded rectangle with a couple of curves) procedurally from a list of centreline points: generate a road mesh with width, glowing edge lines, and wall meshes on both sides. Add Bullet static collision shapes for the walls and a BulletWorld stepped each frame. Give the player car a Bullet kinematic or character-style body so it collides with the walls. On collision reduce speed by the config percentage and push the car away. Also generate the starting grid positions and expose the centreline as a waypoint list.
