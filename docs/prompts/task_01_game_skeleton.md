# Task 1: Game Skeleton and State Machine

Paste this into your AI chat:

Create game.py and main.py with a Game class (subclass of ShowBase) that has a state machine with the states MENU, TRACK_SELECT, COUNTDOWN, RACING, PAUSED, FINISHED. Provide change_state(), a per-frame update task that uses globalClock.getDt(), and clean setup/teardown for each state so objects are not duplicated on restart. Use config.py for constants. For now, each state just shows a text label so I can verify the transitions with keys.
