# R5 native encounter evidence

[Run the route and loss branches](../tests/r5_native.py) before the [input variants](../tests/r5_native_inputs.py). These tests use the [R3 earned route](R3_NATIVE.md) with local content in isolated Windows profiles. No battle initialization, health edits, enemy removal or scripted victory injection is used.

## Results

The release Story observer reproduced 35 recordings, 5,081,582 frames and every final save checksum. Another 8,032,095 frames cover 56 losses from matching approaches. This total includes repeated routes and alternative branches. It cannot be used as a single playthrough duration. The 56 windows cover 35 target types including tournament opponents, phase changes, two defense timers and an optional postgame pair. This is a route sample of the 71 native boss records.

In 53 cases the character reached zero HP, event s000 ran, the title appeared and Continue restored a live character on the last pad. The checks match the saved area, party, current fighter, story flags, seven-year transition and exact slot bytes. A pad can precede multiple rounds. The separate successful recording verifies passage through each segment. These loss branches end at recovery without playing all the way back to another victory.

The [first rematch check](../tests/r5_rematch.py) loaded the preserved slot from each loss that had a complete matching input route starting at that pad. Cases 32, 38, 39, 40, 43 and 44 reproduced the original opponent, exit, reward and fighter state while preserving the save. The [additional controller routes](../tests/r5_retries.py) start from the intermediate pads for all 47 other Continue cases.

Three losses marked with an asterisk follow the game's story logic instead of the title. Each preserves the slot and pays no victory XP to the defeated fighter or fusion owners.

- **03** follows s122 from flag 281 into the next Trunks scene.
- **33** follows s021 from flag 282 into guest control at 0-16.
- **37** follows s226 with flag 283 set. It marks result 130 and restores Goten with 10 HP at 6-7. Event s227 later clears 283.

### Returning to combat

**53 of 53 title returns and all three scripted losses passed.** The release test observer `3c87d331d29c888920793f064e2c23d22765ca3b774d028fe70c99f6cc7ca638` repeated the six original rematches. The 16 additional routes and three scripted branches ran for 789,959 frames in total, including 265,585 on the early route through 8-1. This counts replayed segments. It is not a campaign length.

The original defeat tests go through the title and Continue. Each rematch starts a new Windows process with the exact slot preserved by the defeat test. The 47 cases below share 16 byte-distinct checkpoints. Repeating the original winning inputs after loading often moved the fighter into a different attack or doorway. Fresh controller routes handle that variation. Testers used bookmarks to explore inputs. The verification runs replay the selected inputs without bookmarks, health changes, position edits or injected victories.

| Checkpoint groups | What the replay must do |
| --- | --- |
| 00–02 and 04–18 | Start at 1-10. Finish Other World, play the Earth chapters, advance the junior and adult brackets, defeat Spopovich first and reach 8-1. These 18 cases share one save. |
| 19, 20, 21–25 and 26 | Use four saves. Open the switches, play the changing fighters and collect all four separate awards for type 70. |
| 27, 28, 29, 30 and 31 | Use five saves. Cross the map puzzles, reach the correct rooms and account for both components of the 21,275 XP award in case 28. |
| 34–36, 41 and 42 | Use three saves. Complete the fusion prompt, award both owners, and train Gohan in the wasteland before opening his level 140 gate. |
| 45–47, 48–53 plus 55, and 54 | Use three saves. Rescue the captives, win the brain battle, survive both timers through free flight and defeat both Shadow Colossi on the separate postgame branch. |

For each group the test checks every contributing save hash against the loss records, the fighter, location and opponent at each opening, event delivery or survival transition, and the XP delta of every regular party member. It rejects another knockout, a second title visit or a changed slot. The two timer halves are separate observations of one defense. Neither grants a kill award.

The three scripted branches replay the original defeat inputs from the beginning and continue in that process. In 03, Trunks completes the training interaction and s192 leads to control in 4-1. In 33, moving the guest into the next scene starts s022 and control returns to Goku in 1-1. In 37, the player returns to the chamber, declines another spar, completes the fusion prompt and reaches 6-20 with Gotenks and flag 131.

### Controller variants

The response tests replay the earned approach and bookmark it in memory. The response, gauge and delay probes restore bookmarks to compare alternative controls. The route and loss tests use uninterrupted processes. Each marker must match the uninterrupted trace, each controller endpoint must match the expected tick and held mask, and the original save bytes must survive. Each of the 56 markers has the following tests.

- Tap A, tap or hold B, cycle selected skills with L, guard with R and raise the shield with R+B. A recorded Punch, Skill or Block state establishes a control response. A Skill state alone cannot prove projectile release or impact.
- Move in four directions. Require a gap of at least 64 pixels along one axis from every target of the selected type. For collision, require consecutive stationary positions while trying to walk toward an adjacent blocked tile. Case 37 uses the side of the chamber entrance because each straight path leaves the room.
- Spend up to 21,570 frames on sustained guard and 22,752 on pulsed shield until the encounter changes, the hero falls or recorded EP reaches one or less. Transformed fighters can consume a separate gauge that the R51 observer does not expose.
- Approach and swing at delays of 0, 4, 8 and 12 frames. Compare both HP values on each tick for up to 180 frames in each variant. A simultaneous decrease requires a surviving enemy with matching entity index and type. Despawns, invulnerability and scripted transitions can prevent this observation.

The Pharaoh, chamber sparring and paired Colossi allow retreat. The checks leave and re-enter via 14-23, 6-6 and 20-3 respectively, resume the encounter through ordinary controls and compare active enemies, party and flags. Trunks resumes when spoken to again.

All 956 variants completed on release test observer `c3f74b0cd0e6d0cd53f5cf6c2bd78425599d9681be3dbfb3606a2f9ca0317b6a` (R51). Punch, Skill, Block, spacing and blocked movement were observed in all 56 cases. EP reached one or less in 44. Neither the successful routes nor the 224 timed approaches showed both sides losing HP on the same frame.

[The active energy follow-up](../tests/r5_native_energy.py) used observer `8818be97c43181717a533e927a60dcdfc1b5e708815dfc6d4d72fa6bdde96683` (R53) for the remaining 12 only. It replays the inputs and checks each opening against R51. It samples one tick at a time near depletion and re-presses B while guarding if interrupted. All 12 reached one unit while the target was present and the fighter was alive. That gives a low-energy observation in every window across the two builds. The full route and knockout replays are R51 evidence.

| Cases | Active gauge | Controller sequence |
| --- | --- | --- |
| 26 | Super Saiyan | Pulse the shield. |
| 32, 39, 40, 49 | Super Saiyan 3 | Pulse the shield and re-engage after interruption. |
| 42, 44, 54 | EP | Extend the pulsed shield. |
| 51 | EP | Sustain the shield. |
| 52, 53, 55 | EP | Repeated skill bursts reduce the reserve to three. Guard and shield before the timer expires. |

### Delayed attack test

[The native contact probe](../tests/r5_native_contact.py) applies the [same delay search](../tests/r5_contact.py) to R51. It excludes multi-actor openings 17, 26, 32, 34, 54 and the scripted or timed windows 43, 52, 53, 55. Of 47 eligible starts, ten (00, 01, 20, 28, 30, 33, 40, 44, 46, 48) did not lose a whole HP in 480 idle ticks. Case 19 changed target or scene. The remaining 36 supplied an initial damage tick within 120 pixels on both axes. The probe times A and B up to 44 frames before that tick and requires the same opponent to remain present.

Of 2,424 timed attempts, one produced simultaneous HP decreases. In case 27, run 009, frame 67,969, left+A coincided with Goten going from 766 to 695 HP and the guardian dropping from 10,605 to 10,344 rounded HP. The replay requires this case to recur. The other 35 contact windows showed interruptions or separate damage ticks. This establishes one simultaneous exchange and leaves the rest unconfirmed.

## Encounter matrix

Case numbers are the zero-based indices in the replay tool. HP is the target's opening value rounded up. Drops count consecutive-frame HP decreases on the successful route for the target and player respectively. They exclude removals and changes of type. The event column gives the most recently started event three frames after the window, then at 250 frames if it changed. An i prefix identifies an inline event. These are observed script markers and can include a level-up before a boss callback. XP is the measured change for **each** named regular party member. Case 39 allows time for the second owner after a level-up. The final column gives the recovery area.

| Case | Encounter (type) | Area | Fighter | HP | Drops | Event | XP per owner | Recovery |
| --- | --- | --- | --- | ---: | --- | --- | --- | --- |
| 00 | Olibu (85) | 1-15 | Goku | 565 | 20 / 0 | s003 / s090 | 400 Goku | 1-10 |
| 01 | Pikkon I (91) | 1-20 | Goku | 950 | 41 / 0 | s102 | 225 Goku | 1-10 |
| 02 | Pikkon II (91) | 1-20 | Goku | 950 | 24 / 0 | s103 | 225 Goku | 1-10 |
| 03 | Goten training (37) | 2-90 | Gohan | 1050 | 2 / 2 | s122 | 450 Gohan | 4-25* |
| 04 | Junior 1 (59) | 7-6 | Trunks | 850 | 13 / 2 | s290 | 500 Trunks | 1-10 |
| 05 | Junior 2 (59) | 7-6 | Trunks | 850 | 13 / 3 | s003 / s291 | 500 Trunks | 1-10 |
| 06 | Junior 3 (59) | 7-6 | Trunks | 850 | 13 / 1 | s003 / s292 | 500 Trunks | 1-10 |
| 07 | Junior 4 (59) | 7-6 | Trunks | 850 | 13 / 1 | s293 | 500 Trunks | 1-10 |
| 08 | Idasa (49) | 7-6 | Trunks | 1320 | 26 / 0 | s003 / s294 | 1100 Trunks | 1-10 |
| 09 | Junior 5 (59) | 7-6 | Trunks | 850 | 13 / 1 | s296 | 500 Trunks | 1-10 |
| 10 | Junior 6 (59) | 7-6 | Trunks | 850 | 13 / 0 | s003 / s297 | 500 Trunks | 1-10 |
| 11 | Junior 7 (59) | 7-6 | Trunks | 850 | 13 / 1 | s298 | 500 Trunks | 1-10 |
| 12 | Junior 8 (59) | 7-6 | Trunks | 850 | 13 / 0 | s299 | 500 Trunks | 1-10 |
| 13 | Goten I (37) | 7-6 | Trunks | 1050 | 13 / 0 | s003 / s300 | 450 Trunks | 1-10 |
| 14 | Goten II (37) | 7-6 | Trunks | 1050 | 5 / 0 | s301 | 450 Trunks | 1-10 |
| 15 | Spopovich I (109) | 7-6 | Videl | 225 | 13 / 0 | s305 | 0 | 1-10 |
| 16 | Spopovich II (110) | 7-6 | Videl | 225 | 20 / 2 | s306 | 0 | 1-10 |
| 17 | Spopovich + Yamu (111) | 7-6 | Gohan | 1855 | 6 / 2 | s308 / s309 | 450 Gohan | 1-10 |
| 18 | Yamu (148) | 7-6 | Gohan | 1476 | 4 / 0 | s309 | 400 Gohan | 1-10 |
| 19 | Pui Pui (96) | 8-27 | Vegeta | 50 | 0 / 0 | i0807CDAC | 3170 Vegeta | 8-18 |
| 20 | Yakon (145) | 8-40 | Goku | 1725 | 50 / 0 | s329 | 5300 Goku | 8-28 |
| 21 | Dabura (18) | 8-68 | Gohan | 10000 | 17 / 0 | s003 / s337 | 7850 Gohan | 8-66 |
| 22 | Majin Vegeta 1 (70) | 8-70 | Goku | 8500 | 7 / 1 | s325 / i0807C254 | 7850 Goku | 8-66 |
| 23 | Majin Vegeta 2 (70) | 8-70 | Goku | 8500 | 7 / 0 | s338 | 7850 Goku | 8-66 |
| 24 | Majin Vegeta 3 (70) | 8-70 | Goku | 8500 | 6 / 0 | s340 | 7850 Goku | 8-66 |
| 25 | Majin Vegeta 4 (70) | 8-70 | Goku | 8500 | 9 / 1 | s341 | 7850 Goku | 8-66 |
| 26 | Majin Buu, crater (27) | 8-71 | Vegeta | 14640 | 11 / 22 | s344 / i0807C044 | 15350 Vegeta | 8-1 |
| 27 | Guardian (63) | 10-31 | Goten | 10605 | 36 / 3 | s365 | 25000 Goten | 10-30 |
| 28 | Airship Warlord (0) | 12-28 | Goten | 7680 | 7 / 1 | i080853E8 | 21275 Goten | 12-27 |
| 29 | Ninja boss (80) | 13-53 | Goten | 5770 | 6 / 1 | s398 | 20000 Goten | 13-1 |
| 30 | Pharaoh (129) | 14-24 | Goten | 7320 | 5 / 0 | s420 | 20000 Goten | 14-1 |
| 31 | Broly (10) | 15-32 | Goten | 20240 | 16 / 10 | s436 | 30000 Goten | 15-19 |
| 32 | Majin Buu I (28) | 0-21 | Goku | 45000 | 57 / 1 | s003 / s027 | 26725 Goku | 15-1 |
| 33 | Majin Buu II (28) | 0-15 | Gotenks | 45000 | 98 / 2 | s003 / s021 | 26725 Goten / Trunks | 0-16* |
| 34 | Janemba (51) | 18-14 | Goku | 8880 | 3 / 0 | s450 | 20500 Goku | 18-13 |
| 35 | Super Janemba I (122) | 18-14 | Vegeta | 25840 | 11 / 1 | s451 | 20500 Vegeta | 18-13 |
| 36 | Super Janemba II (122) | 18-14 | Gogeta | 25840 | 9 / 3 | s452 | 20500 Goku / Vegeta | 18-13 |
| 37 | Trunks training (130) | 6-9 | Goten | 5470 | 6 / 0 | s226 | 11500 Goten | 6-7* |
| 38 | Super Buu, chamber (115) | 6-9 | Gotenks | 35330 | 25 / 4 | s003 / s228 | 52900 Goten / Trunks | 10-1 |
| 39 | Super Buu I (116) | 6-1 | Gotenks | 35330 | 21 / 0 | s003 / s222 | 52900 Goten / Trunks | 10-1 |
| 40 | Super Buu II (116) | 6-16 | Gotenks | 35330 | 12 / 1 | s233 | 52900 Goten / Trunks | 10-1 |
| 41 | Super Buu III (116) | 6-16 | Gohan | 35330 | 16 / 5 | s235 | 52900 Gohan | 8-1 |
| 42 | Buu + Gotenks (118) | 20-5 | Gohan | 105300 | 13 / 3 | s470 | 110960 Gohan | 20-1 |
| 43 | Buu + Gohan, bridge (119) | 20-7 | Goku | 125000 | 0 / 6 | s476 | 118740 Goku | 20-1 |
| 44 | Buu + Gohan (120) | 20-7 | Vegito | 125000 | 12 / 1 | s477 | 0 | 20-1 |
| 45 | Gotenks copy (40) | 21-19 | Goku | 50000 | 5 / 0 | i0808DF28 | 109300 Goku | 21-14 |
| 46 | Gohan copy (35) | 21-21 | Goku | 60000 | 6 / 0 | i0808DFE4 | 109300 Goku | 21-14 |
| 47 | Piccolo copy (90) | 21-23 | Goku | 75000 | 6 / 0 | i0808E09C | 109300 Goku | 21-14 |
| 48 | Brain (121) | 21-26 | Goku | 100000 | 8 / 3 | s003 / s489 | 139940 Goku | 21-25 |
| 49 | Kid Buu I (60) | 19-3 | Goku | 125000 | 14 / 0 | s458 | 96175 Goku | 21-25 |
| 50 | Kid Buu II (60) | 19-3 | Vegeta | 125000 | 34 / 14 | s459 | 96175 Vegeta | 21-25 |
| 51 | Kid Buu III (60) | 19-3 | Goku | 125000 | 18 / 8 | s460 | 96175 Goku | 21-25 |
| 52 | Timer 1, start (60) | 19-3 | Vegeta | 125000 | 1 / 0 | s460 | 0 | 21-25 |
| 53 | Timer 1, split (61) | 19-3 | Vegeta | 125001 | 1 / 0 | s009 | 0 | 21-25 |
| 54 | Colossi pair (100) | 20-4 | Goku | 27824+27824 | 8 / 2 | i08711184 / i0808D1E2 | 472530 Goku | 20-1 |
| 55 | Timer 2, split (61) | 19-3 | Vegeta | 62501+62501 | 2 / 0 | i080782FC | 0 | 21-25 |

## Behavior and hazards to check by case

These are reference behaviors from the locally installed enemy definitions, AI branches and the native [enemy](../engine/crates/wf-core/src/enemy.rs) and [player](../engine/crates/wf-core/src/player.rs) implementations. Distances are AI decision thresholds in pixels, not attack hit boxes. A listed behavior may be possible without appearing during the recorded fight.

| Cases | Reference behavior and risk |
| --- | --- |
| 00, 03, 08, 13-14, 18, 37, 45-47 | Chase and step at 100/50, guard and answer with melee. Sparring loss policy differs from tournament elimination and copy fights. |
| 01-02 | Align, guard, fire single or successive blasts. Watch the 72/80 distance checks and phase reset. |
| 04-07, 09-12, 19 | Short chase, step and punch around 100/50. Pui Pui is removed immediately on the finishing strike, so the last live sample retains HP. |
| 15-16 | The opponent walks in, steps and guards at 100/50. Videl earns no XP in either round. |
| 17 | Two enemies at entry. Watch the windup and 16-pixel grab test before the second fighter changes state. |
| 20 | Chase, beam and opening animations. Melee scaling is 7/128, making short-range attacks unusually weak. |
| 21 | Align, guard and counter around 70/80. Watch the petrifying spit and dark sphere. |
| 22-25 | Step, guard, aligned blast and Final Flash around 100/50. Four independent payouts and repeated health resets. |
| 26, 32-33 | Stretch punch and blasts around 72/80. Candy and eating are additional risks at the crater. Loss at 33 is scripted. |
| 27, 54 | Heavy strike near 88 and a guard branch. The guardian's melee scaling is 64/128. Postgame Colossi have separate HP and the XP shown is their combined gain. |
| 28 | Chase and melee around 72. Energy scaling is 96/128. |
| 29 | Close around 100/60 with a guard, ranged stars and teleport. |
| 30 | Align, launch wraps and burst around 100/50. Energy scaling is 96/128. |
| 31 | Rock obstacles, pursuit, charged punch, blasts, jump and landing recovery. Watch the 80-pixel check. |
| 34 | Central body with separate hand and arm actors, ascent and summons. Body melee scaling is 64/128. |
| 35-36 | Teleport, line up and fire a wave around 72/80. Vegeta and Gogeta have separate reward owners. |
| 38-41, 48 | Reach, blasts and candy attacks. Watch distance changes from 72/80 to 110/80 and the brain's 110/20 checks. |
| 42, 44 | Move into alignment near 110/80 and watch summoned actors. Vegito's phase has a zero award. |
| 43 | Waypoint movement and a large projectile during the transition to fusion. The route advances and grants XP without a measured target HP drop. |
| 49-53, 55 | Guard, melee, beam, split and merge. First three rounds change the fighter and pay XP. Cases 52 and 53 share the first defense timer. Case 55 is the second defense before the optional postgame case 54. Split HP changes alone cannot establish damage. |

## Limits and reproduction

This report covers the controller routes. The [R5 overview](R5.md) tracks the separate visual contact, script, placement, respawn and drop checks.

Use an existing [earned route report](../tests/earned_walls.py), its private run directories and a release test executable built with the input observer. The gauge command requires an observer with the active energy channel. Each output directory must be new and inside the ignored checks folder.

```powershell
python -B tests/r5_native_tests.py
python -B tests/r5_native.py --earned checks/earned/earned.json --exe checks/observer.exe --out checks/r5/native-run --jobs 3
python -B tests/r5_native_inputs.py --root checks/r5/native-run --exe checks/observer.exe --jobs 3
python -B tests/r5_rematch.py --root checks/r5/native-run --exe checks/observer.exe --out checks/r5/native-rematch
python -B tests/r5_retries.py --root checks/r5/native-run --inputs checks/r5b/finalInputs --exe checks/observer.exe --out checks/r5/new-retries
python -B tests/r5_native_contact.py --root checks/r5/native-run --exe checks/observer.exe --out checks/r5/native-contact
python -B tests/r5_native_energy.py --root checks/r5/native-run --exe checks/gauge-observer.exe --out checks/r5/native-energy
```

The additional rematches use the private controller recordings in `s<first case>/won.txt` under the inputs directory. Use decimal numbers without leading zeros. For the three scripted losses the recording includes the full loss input prefix. Repeat a route, response or gauge command with `--review` to recheck its local files. Keep generated reports, traces, saves, content and executables private.
