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
- **Native arrivals.** The 10-30 and 4-1 checks start on earned saves. For the other 44 points the harness loads the target area at the trigger before the controller inputs. This isolates save behavior. It leaves a natural first visit to each point for the full route audit. A nearby enemy can knock the player away if left idle after loading 10-30. The position check runs as soon as the fade finishes.
- **Continuous Revisit flight.** A separate controller run flies to each of the 42 original fields, the future training room and 59 Legacy II destinations. It reads the file on disk after every save, verifies the checksum, exact room ID, position and party flag, and requires strictly increasing elapsed time. This uses the completed story's Revisit list.
- **Unsafe moments.** From the Legacy II departure, controller inputs try the action button during both fades, in a temporary training field and during a fight. The original manual slot must remain byte-identical and no automatic slot or backup may appear. Returning home and saving must record the training receipt. The [passage](../engine/crates/wf-native/src/legacy_test/travel.rs), [fight](../engine/crates/wf-native/src/legacy_test/combat.rs) and [Journal](../engine/crates/wf-native/src/legacy_test/optional.rs) tests exercise additional branches.
- **Installed executable.** With `--release`, two fresh launcher Continue processes per earned native arrival save at the same point and advance time. The executable also replays the continuous Revisit flight and training bout on separate profiles. The final saves must match the observer's results.

## Reproduce locally

Use the local content packs and a matching Windows test build from `Build-Windows.ps1 -Test`. Keep the four earned save copies under `checks`. Use the 10-30 save before the ship closure, the post-credits 4-1 save, Kame Island after returning to Revisit, and a pre-Journal Legacy II departure at `ii.area.263`. The test creates a fresh private directory and checks the original hashes after the run.

```powershell
$d = 'checks/r8/pads/trial'
python -B -u tests/r8_pads.py --early "$d/early.sav" --late "$d/late.sav" `
    --revisit "$d/revisit.sav" --departure "$d/departure.sav" --release
```

Pass `--exe` to select a specific native test binary. The installed executable used by `--release` is `bin/buus-fury.exe`.
