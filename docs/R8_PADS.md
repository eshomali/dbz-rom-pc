# R8 save points

## Why 43 becomes 44

The [source audit](../tools/audit/third.py) compares object lists across variants and counts each placement once. It finds 43 regular save points. The game can load **two variants of 7-1**, each with that same point. This gives 44 regular interactions. Two more interactions at **6-20** and **18-9** open the save menu through scripts. These two saves have the party flag cleared and do not qualify as automatic party checkpoints.

The [pad check](../tests/r8_pads.py) expands the source rows to individual map variants and compares the complete set of world, area, variant and party flag values with the [running game](../engine/crates/wf-native/src/third_test/pads.rs). It fails on duplicates as well as missing or unexpected locations.

| Regular world | Areas with a save point, variant 1 unless marked |
| --- | --- |
| 1–5 | 1-10, 2-8, 2-14, 3-1, 3-10, 4-1, 5-1 |
| 6–7 | 6-1, 6-6, 7-1 (variants 1 and 2), 7-5 |
| 8–9 | 8-1, 8-15, 8-18, 8-26, 8-28, 8-38, 8-41, 8-66, 9-1, 9-11 |
| 10–13 | 10-1, 10-14, 10-30, 11-13, 12-1, 12-27, 13-1, 13-47 |
| 14–18 | 14-1, 14-16, 15-1, 15-19, 15-31, 18-1, 18-11, 18-13 |
| 20–22 | 20-1, 20-6, 21-1, 21-14, 21-25, 22-1 |

The 6-1 pad closes when flag 131 is set and 132 is clear. Both ship points in world 12 close when flag 95 is set. The test also attempts to encode a save with each closed condition.

## What the tests exercise

- **148 locations, 296 saves and Continues.** At all 46 native points and all 102 persistent Legacy rooms the test presses A, waits for the Save screen and checks for exactly one new generation. It encodes the slot, checks that decoding preserves its bytes and resumes from a clean title state using the game's Continue path. It compares room, variant, coordinates, time, money, equipment, supplies and the campaign ledger. It repeats the operation from the restored position. These cycles run in the native test process.
- **Native arrivals.** The original isolated check starts from earned saves at 10-30 and 4-1 and stages the other 44 placements. The separate [controller routes](../tests/r8_arrivals.py) start outside the destination room and use normal movement, flight, combat, scripts and the save menu. Every route runs first with an observer and then from the same input save in a new Windows process. The two files must match byte for byte.
- **Continuous Revisit flight.** A separate controller run flies to each of the 42 original fields, the future training room and 59 Legacy II destinations. It reads the file on disk after every save, verifies the checksum, exact room ID, position and party flag, and requires strictly increasing elapsed time. This uses the completed story's Revisit list.
- **Unsafe moments.** From the Legacy II departure, controller inputs try the action button during both fades, in a temporary training field and during a fight. The original manual slot must remain byte-identical and no automatic slot or backup may appear. Returning home and saving must record the training receipt. The [passage](../engine/crates/wf-native/src/legacy_test/travel.rs), [fight](../engine/crates/wf-native/src/legacy_test/combat.rs) and [Journal](../engine/crates/wf-native/src/legacy_test/optional.rs) tests exercise additional branches.
- **Installed executable.** With `--release`, two fresh launcher Continue processes per earned native arrival save at the same point and advance time. The executable also replays the continuous Revisit flight and training bout on separate profiles. The final saves must match the observer's results.

## What happens during Continue

The Windows release ran 5,960,614 frames on the 46 approaches and 81,098 more on the 92 cold Continues. The 6,041,712 total includes overlapping recorded routes. Each successful approach produced one release save and two further saves after fresh starts through launcher Continue and title Continue. The two paths agreed on the increase in saved time at every point. In 36 rooms each added 272 frames and in 10 rooms each added 89. Each new backup exactly matched the preceding primary. The final release SHA-256 was `c90d8e8a64e95a5ad90923d0808ac8409747e0e313ede19068d58336e916d9cc`.

At 10-30 the first playable visit exposed a shot that hit Goten as the screen became visible. The original Continue took him from 263 HP to 135 HP at frame 64. Knockback then moved him off the saved position. Both launcher and title Continue start the same field recovery.

Trilogy now absorbs incoming hits while the player is idle on the exact saved spot during the Continue fade and for 30 frames from the time the pause controls are available. Walking, fighting and leaving the saved position fall outside that protection. Ordinary doors, the two Legacy eras and Classic keep their existing behavior. The test holds still at (62, 94), checks all 263 HP at frame 88 and observes a later hit with 141 HP remaining at frame 260. Two more fresh Continues move into the shot or attack from the original position. Both take the hit and reach 135 HP on frame 64. The manual save stays intact.

Four findings in the first sweep needed closer observation. At 7-5 and 8-1 Gohan's transformation cooldown counted down by 17,920 units across 70 active frames. At 10-14 an enemy had already hit Goten and knockback moved him from (193, 139) to (193, 140) on the A input. At 21-14 the player moved from (170, 240) to (170, 239) on that input. The test checks the exact timer decrement and both positions on either side of each moving interaction. In both cases the position on the frame the script starts must be the one that survives both restarts.

## Reproduce locally

Use the local content packs and a matching Windows test build from `Build-Windows.ps1 -Test`. Keep the four earned save copies under `checks`. Use the 10-30 save before the ship closure, the post-credits 4-1 save, Kame Island after returning to Revisit, and a pre-Journal Legacy II departure at `ii.area.263`. The test creates a fresh private directory and checks the original hashes after the run.

```powershell
$d = 'checks/r8/pads/trial'
python -B -u tests/r8_pads.py --early "$d/early.sav" --late "$d/late.sav" `
    --revisit "$d/revisit.sav" --departure "$d/departure.sav" --release
```

Pass `--exe` to select a specific native test binary. The installed executable used by `--release` is `bin/buus-fury.exe`.

For the earned approaches, use [the R6 campaign](R6_CAMPAIGN.md) observer folders, a controller recording from the 2-8 save toward 2-14 and the return recording from the earned 6-1 save toward 22-1. Each directory must include `start.sav` and `buttons.txt`. The script takes 1,730 and 1,495 frames respectively from those last two recordings. Both 5-1 and the early variant of 7-1 branch from frame 38,933 of leg 0. The other 42 approaches branch on the first controllable visit to each location in the numbered recordings.

```powershell
python -B -u tests/r8_arrivals.py $nativeRecordings $from2_8 $from6_1 --jobs 3
```

Use `--only 10-30-1` to repeat the incoming-shot case. Use `--observer` to choose the test build and `--exe` for a matching release. The script keeps the inputs and results under `checks` and verifies that the original recordings and saves did not change.
