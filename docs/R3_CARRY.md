# R3 · Continuous Legacy II generator deliveries

[The controller test](../tests/source_two_carry.py) follows the separate pickup and delivery experiments in [the event audit](R3_EVENTS.md). It closes the gap between those checks for the original game's route through area 253.

```powershell
python -B -m tests.source_two_carry $image checks/r3ii/carry.json
```

Use the verified standalone US Legacy II file and a fresh private report path. The game runs locally with the same mGBA core as the opening test.

## Starting conditions

The test plays the 12,141-frame opening through the training flight. It then uses a single disposable RAM setup to land in area 252 with Gohan active, level 50 XP, flag 113 set and character mask `0x41`. His initial health is 85. The starting position is (248, 330). No part is carried or installed. The test leaves the game image and persistent saves untouched.

## Uninterrupted route

From frame 12,811 to 21,947 the test sends **9,136 frames of controller input** and checks 23 points. There are no intermediate restores, scripted teleports, edits to health or flags, or injected events. Each pass starts with a separate pickup in area 252. Gohan runs south through area 246, uses the east passage to avoid the robots, then turns west and leaves by the southern exit. In area 253 the part installs before any dialogue dismissal. After the first two installations Gohan returns through area 246 to the pickup room.

| Pickup | Carried flag | Installed flags after delivery | Completion flag |
| --- | --- | --- | --- |
| Left | 114 | 117 | Clear |
| Middle | 115 | 117, 118 | Clear |
| Right | 116 | 117, 118, 119 | 93 set |

All 23 samples retain 85 HP. The carried flag clears at each installation and combat becomes available again after dialogue. The report checks the active slot, room, complete observed flag set, health and combat state at the relevant checkpoints.

This establishes a continuous solution in the original game from the staged pickup room. Earning the initial story prerequisites and repeating the route in Windows remain separate checks.
