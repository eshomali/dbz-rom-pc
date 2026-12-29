# R6 · Endgame without the two optional training loops

Gohan cleared the required level 140 wall. Goku took over at level 151 and completed the ending at level 154. The run skips the optional training toward Gohan 165 and Goku 175. Those targets remain relevant to their later optional walls. Neither was needed to defeat Kid Buu or see the credits.

The [regression](../tests/r6_lean.py) starts from a copy of an earned checkpoint in 8-1. It retains the first 46,320 frames of run017, including the original knockout at frame 15,865 and retry. At the first successful level 140 crossing, the [new controller inputs](../tests/inputs/r6-lean.txt) stay in 20-5. The full replay contains 175,014 frames, all driven by buttons. There are no edits to starting stats, inventory, story state or saves.

| Frame | Observed result |
| ---: | --- |
| 46,320 | Gohan enters 20-5 at 140 with 1,410 HP and wall flag 185. |
| 62,318 | After the dance and first fight, Goku takes control at 151 with 2,704 HP. |
| 65,029 | Goku enters the Instant Transmission fight at 152. He completes the three targeting stages with 1,824 HP left. |
| 70,351 | Vegito clears the next fight. Vegeta then opens all four pods. |
| 97,353 | The three rescues finish. Goku has reached 153. |
| 102,816 | The brain battle ends with 2,092 HP remaining. |
| 122,312 | Goku reaches 154 during the final encounter. |
| 127,595 | Vegeta finishes the timed defense with 251 HP. |
| 150,737 | The Spirit Bomb sequence completes and flag 149 is set. |
| 151,978 | Goku returns to the postgame world map. Gohan is still at 140. |
| 167,364–175,014 | Credits appear and the game returns to Title. |

Waiting for Super Buu to approach led to a knockout in a separate trial. The successful route closes the distance before aiming Instant Transmission. Inside Buu, Goku fell to 151 HP in 21-16, used two foods and reached the next level during the rescues. The winning branch had no knockout after the split. This demonstrates a viable lower-level route, without establishing a minimum level, a typical win rate or a no-training run. The earlier earned route still includes training.

## Repeat locally

Use the release Windows native test executable and a private run017 checkpoint and input file under `checks`. The slot must start in 8-1 as Gohan at 126, with Goku at 151. The input file must have the original opening controls. Set the environment variables below to those local paths. Choose an unused output directory.

```powershell
python -B tests/r6_lean.py --slot $env:WF_R6_SLOT --prefix $env:WF_R6_PREFIX --exe $env:WF_R6_OBSERVER --out checks/r6close/lean/replay
```

Each input line contains a repeat count followed by a comma-separated sequence of ordinary controller commands. The test verifies the combined controller masks, encounter types, roster levels, all 14 story flags from 136 through 149, boss transitions, postgame, credits and Title. The copied checkpoint, expanded button stream, save and report stay in the chosen private directory.

The Windows observer produced identical frame traces when starting from the older earned checkpoint and from a separate checkpoint earned on the current campaign. The source saves have different file hashes. Neither was modified. This check covers the ending branch and does not replace a continuous three-era playthrough.

The installed Windows game replayed the same 175,014 frames from the current campaign. Its West City epilogue save matched the observer byte for byte. Continue preserved that file and the 64,470 Z wallet. From the same starting pad, the longer route took 326,139 frames through Title, including training, additional saves and a postgame detour.
