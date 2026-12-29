# R3 · Native story replay evidence

[The verifier](../tools/audit/r3_native.py) consumes the private report from [earned_walls.py](../tests/earned_walls.py). [The R3 collector](../tools/audit/r3.py) separately binds the observed executable to the report. The public tests use synthetic data.

## What the verifier follows

The original direct handoff identifies the starting slot by digest. Each later run must begin at that slot or at an earlier run's recorded pad save. The audit reads the controls, checks the frame number and held buttons on **every frame**, streams the complete trace through SHA-256, checks the starting and final slot digests, and matches saved area, party, flags, time jump and carry data on every child Continue. It follows one actual ancestry to the postgame. Taking a save on a branch copies only the events observed up to that frame.

The observer's separate change log records Gohan's available points, Goku's visible skills, stored loadout and learned IDs, and the complete Future Trunks record. This leaves the R2 frame stream byte-for-byte comparable. Older reports without a sidecar cannot establish carry preservation. Older sidecars can show the skill list changing before the live ledger was refreshed. The audit checks what the original save routine captures from the visible slots in that case. For the newer observer with a credits field, the audit also requires the live loadout and visible skills to agree on each change.

## Results on the private input set

The 35 runs contain 5,081,582 observed frames, 138 pad saves and 33 child Continue checks. Two runs begin at the original handoff. Some runs are alternate paths that share an earlier save. The frame total therefore cannot be used as a single playthrough duration.

| Observation | Evidence |
| --- | --- |
| Seven-year jump | Run 000 frame 26,090 changes from Goku to Gohan at 2-1 in event 103. The alternate route repeats the handoff. Gohan retains 19 points. |
| Goku | Move 20 is initially remembered, becomes usable at the tournament, is hidden and restored on Earth. Move 22 is added later. In run 019 move 21 temporarily replaces 20 at frame 59,134. The slot returns to 20 at 59,679, and both moves remain learned after Continue. |
| Trunks | Future Trunks stays in slot 9. The observer checks the complete reserved record against its baseline and limits Kid Trunks in slot 3 to forms 21 through 25. |
| Guests | The story branch visits guest forms 52 and 47 in that order. |
| Fusions | The continuing story branch enters Gotenks, Gogeta, Gotenks again and Vegito. The first Gotenks scene hands control to a guest after restoring the two children. Subsequent retirement is checked separately. Four postgame Gotenks switches also return to the children. |
| Death and recovery | The trace contains 27 title returns after the defeat handler. There are 23 same-run reloads and four recordings that stop at the title and have verified child branches. Run 009 uses the earlier pad at run 008 frame 208,744, skipping the failed attempt. For example, run 017 restores the save at 10,472 after a knockout. Three Gohan points earned after that save are lost along with the unsaved level. |
| Free travel | Run 019 at frame 93,244 sets flag 149 in event 463. A child Continue retains the five regular party members and the cleared state. |

A partial attempt can stop at a game over during fusion. The audit lists unfinished fusions independently. Such a run contributes no successful separation to the ancestry of the clear. The flag-149 endpoint establishes postgame free travel. The collector's Classic comparisons are staged checks of individual scenes.

## Controller ending

[The separate ending test](../tests/story_credits.py) starts with the verified final pad from run 019. Vegeta flies from the pyramid to West City and saves at the pad. Walking through areas 4-20 and 4-21 triggers event 190 with flag 149 already set. The trace follows events 311 and 312 through 7,520 credits frames to the title at frame 24,317. Two fresh processes produce identical controls, 24,319 frames, carry changes and final save bytes. This additional branch is counted separately from the 35 wall runs.

The only change to the progress ledger is the credits event at frame 16,665. The test checks Gohan's remaining points and the full Future Trunks character record. The Windows launcher and in-game title each load Goku at the West City pad from that credited slot. Both leave the slot unchanged. This controller route complements the staged ending comparisons, which start in the lobby.

The tested Windows game SHA-256 was `2cd8ed50cebe48ddeb9b13645a8a21c443d60b7e41600dae79e9ba77e56a8f86`. The matching test observer SHA-256 was `fc4ea5c8cc311fa1333d323e180d1604b736536862247fa05b166f2b8516fd5c`.

Recheck with `python -B -m unittest discover -s tests -p "test_r3_native.py"`. Full verification requires the private replay directory, including its input controls, frame streams, save files and carry sidecars.
