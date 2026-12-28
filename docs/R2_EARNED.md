# Buu’s Fury level walls on Windows

All **26 stages at 13 sites** have a controller crossing with an eligible fighter and earned XP. The first uses [the tournament route](R1.md). The other 25 use 35 private runs starting at the original 141-objective Snake Way handoff or at a save that an earlier run produced at an in-game pad. The campaign reached the postgame by defeating Kid Buu.

The 35 runs contain **5,081,582 frames** including repeated sections and detours. Their cold replays matched every frame and every recorded save. The checks cover distinct paths through the story. The comprehensive Full, Main and recovery playthroughs belong to 8H.

## Crossings

Each row uses the lowest successful level in the 35-run report, then the lowest XP at that level. A higher level means the player had already earned it by that visit. The original threshold remains on the sign. The location is world–area followed by the trigger index. The run and crossing frame identify the first step clear of the wall in that recording. R1 uses its own input counter.

| Wall | Location | Fighter | Required | Earned | XP at A | Run | Crossing frame |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: |
| III01 | 1-15.2 | Goku | 65 | 65 | 22,829 | R1 | 12,625 |
| III02 | 2-33.0 | Gohan | 140 | 140 | 6,053,357 | 016 | 3,116 |
| III03 | 2-90.0 | Gohan | 65 | 65 | 22,915 | 004 | 53,021 |
| III04 | 8-2.0 | Goku | 70 | 70 | 34,339 | 000 | 283,689 |
| III05 | 8-2.1 | Goku | 100 | 175 | 23,382,109 | 018 | 1,664 |
| III06 | 8-2.2 | Gotenks | 125 | 140 | 6,281,275 | 021 | 829,788 |
| III07 | 8-7.0 | Vegeta | 120 | 120 | 2,189,085 | 006 | 467,908 |
| III08 | 9-1.2 | Kid Trunks | 80 | 80 | 94,510 | 003 | 42,744 |
| III09 | 10-1.2 | Kid Trunks | 80 | 80 | 94,510 | 003 | 44,125 |
| III10 | 10-1.3 | Goten | 120 | 125 | 2,994,975 | 013 | 448,235 |
| III11 | 10-1.4 | Goten | 145 | 145 | 7,533,065 | 023 | 1,205 |
| III12 | 11-1.1 | Goten | 80 | 80 | 94,175 | 003 | 18,233 |
| III13 | 11-1.2 | Gohan | 100 | 126 | 3,046,427 | 014 | 23,544 |
| III14 | 11-1.3 | Kid Trunks | 135 | 136 | 5,029,485 | 021 | 826,802 |
| III15 | 13-1.2 | Goten | 80 | 80 | 94,175 | 003 | 19,233 |
| III16 | 13-1.3 | Kid Trunks | 110 | 110 | 1,184,195 | 013 | 445,413 |
| III17 | 13-1.4 | Goku | 135 | 176 | 24,737,619 | 019 | 101,873 |
| III18 | 14-1.1 | Kid Trunks | 80 | 80 | 94,510 | 003 | 45,230 |
| III19 | 14-1.2 | Gohan | 120 | 126 | 3,046,427 | 014 | 24,826 |
| III20 | 14-1.3 | Vegeta | 155 | 155 | 11,555,540 | 019 | 105,148 |
| III21 | 15-1.2 | Goten | 100 | 100 | 578,500 | 034 | 29,764 |
| III22 | 15-1.3 | Gotenks | 140 | 140 | 6,281,275 | 021 | 873,930 |
| III23 | 15-1.4 | Gohan | 165 | 165 | 16,687,197 | 021 | 895,452 |
| III24 | 18-12.0 | Vegeta | 100 | 105 | 891,740 | 013 | 154,503 |
| III25 | 20-4.0 | Gohan | 140 | 140 | 6,153,707 | 017 | 46,212 |
| III26 | 20-4.1 | Goku | 175 | 176 | 24,737,619 | 019 | 98,483 |

The verifier required an active trigger on the correct map, control of the fighter, a blocked lane, an A press, the expected handler and flag result, a walkable lane and movement through the opening. It checked both the level and the character's actual XP against the installed curve. The 25 stages had 18 additional northbound crossings, 20 confirmed refusals and eight recorded southbound reopenings. The reverse count is for barriers that closed and had to be opened again.

A separate III08 interaction opened the wall but Trunks turned left instead of crossing. The verifier kept it as incomplete. The two verified crossings were on different attempts. Isolated [boundary tests](R2_III.md#wall-evidence) still cover values one below, exactly at and one above every threshold.

## Training and returns

- **First course and East District.** A missed trainee left Goku 521 XP short of III01. One respawn earned 525 XP. Early Gohan was refused at 55 at III03 and at 56 at III02. [School route measurements](R2_TRAINING.md#iii02-and-iii03-before-school) show how he earned 65. For III02 he returned after awakening at 126, earned 3,006,930 more XP in 10-2 and 10-4 and entered 2-34. The wall closed behind him. He reopened it from the north and saved at 2-8.
- **Southwest Forest.** The III04 route started at 23,279 XP. Clearing 2-9 79 times added 11,060 XP. Vegeta can open III07 early, but going from 75 to 120 took 435 clears in 8-3. In the recovery branch he was refused at 119 and 2,178,405 XP. Another 10,680 XP sufficed. The shorter choice is to return after HFIL. Vegeta at 155 opened the temporary passage in both directions on the same trip as Goku's III05.
- **Dragon Ball search.** The five level-80 checks first refused the children at 65 or 75. Trunks needed 24 wins and Goten 13 against the opponent in 12-2. At III21 Goten was refused at 93. Returning to 9-2 for 32 clears earned 242,240 XP. His level-100 opening survived a fresh Continue. See [the measured routes](R2_TRAINING.md).
- **After the fusion lesson.** Trunks faced III16 at 82 and 124,395 XP. Another 140 clears of 9-2 earned 1,059,800 XP and level 110. He crossed in both directions. Goten reached III10 at 125. Vegeta first crossed III24 at 105, returned to train in HFIL and reached 155 before leaving. This also qualified him for III20.
- **Gohan and Goku.** III13 and III19 were both available to awakened Gohan at 126. He was refused at III25 at 127 and 129. Nine further circuits of 20-3 and 20-4 earned 2,535,210 XP, enough for 140. Gohan continued training there to 165 for III23. Once control returned to Goku, 47 circuits earned 13,239,430 XP and took him from 152 to 175. He was 176 by the time he reached III17 and III26. The five temporary gates III02, III07, III15, III16 and III17 all have earned reverse openings.
- **Postgame.** Goku opened III26 with the III05 bit clear, then on a separate branch opened III05 before III26. Both orders led into 20-5. The postgame fighters can train before the final village and forest walls. The longer route in run 021 earned 7,570 XP per clear in 9-2. Goten went from 126 to 145 with 577 clears and Trunks from 111 to 136 with 487.

### Faster postgame route for the children

Start at the 20-1 save pad after Kid Buu. Walk north into 20-2, defeat the nearest opponent at the south entrance, then return to 20-1. Each win paid 51,790 XP. Repeat with the same fighter until the target, save and switch. The route favored Endurance as new points arrived and needed no healing stops.

| Fighter | Starting level | Wins | Final level | Final XP | Input frames |
| --- | ---: | ---: | ---: | ---: | ---: |
| Goten | 126 | 85 | 145 | 7,567,325 | 42,786 |
| Kid Trunks | 111 | 67 | 135 | 4,812,825 | 36,829 |

This separate test started from the earned pad at the end of run 020. Both saves matched on replay. After Continue, the party flew to the forest, fused in 8-2 and flew to the village. Gotenks reached 140 at 6,190,075 XP, crossed III22 on frame 3,786 of the follow-up and entered 15-2. The route avoids 9-2's long training loop. The den branch trained Trunks one extra level.

## Two gameplay fixes

### Fusion Dance

After learning Fusion Dance, take Goten or Trunks into a combat area with the other in the party. On the default Windows keyboard press **A** to cycle skills, then **Z** to start the dance. Repeat the displayed sequence. The corresponding GBA buttons are L and B. A successful field fusion lasts 18,000 active ticks. A missed sequence produces an imperfect form and separates after 300 ticks. Both leaders recovered their party and XP after a miss and after success. Story transformations have separate timers.

Gotenks at 120 was refused at III22. After training, the children's mean XP was 6,281,275, giving Gotenks level 140. He crossed III06, returned to 8-2, separated and walked south through the open lane. For the village check the party fused in 8-2 and flew to 15-1. Waiting out the timer left Trunks at 136 unable to open the wall. Repeating the flight and pressing A before separation opened III22. The party returned from 15-2. Leaving the village and landing again allowed level-165 Gohan to take the next stage.

### Pyramid departure

The middle wall at a three-stage site temporarily hides the final barrier so the player can use the passage they just opened. The 14-1 departure script set that same flag on the way out. Before the fix, flying from there to 10-1 let Goten 126 walk into 10-2 without opening the 145 wall. The same flag affects five sites.

Trilogy now clears the temporary flag when the postgame begins and on postgame departure from 14-1. A same-visit opening still works. The isolated test starts with the flag both clear and set. On the real flight the fixed build stopped Goten at 126. At 145 he opened the wall, entered 10-2 and returned. The correction leaves the Classic travel script unchanged.

## Replay the checks

Use [the Windows field run](R2.md#reproduce-locally) with matching US content and the same test executable. All paths below refer to private test inputs. Set `$branches` to the recorded directories in parent-before-child order. Each contains the starting save, controller input, trace and final slot. The first source must be the direct R1 handoff. Set `$proof` to the output directory printed by the first command. The readiness check starts fresh native processes and reproduces the full report before accepting it.

```powershell
python -B tests/earned_walls.py @branches --exe $observer
python -B -m tools.audit.readiness @games --run checks/windows-r2.log --r2 --require-earned --earned "$proof/earned.json" --observer $observer --tournament "$tournament/results.json" --recovery "$recovery/results.json"
```

The strict check requires all 26 crossings and both [Legacy II first-visit routes](R2_II_FIRST.md). The shorter field-only audit remains available while recording new branches. The focused tests below use the post-lesson Goten save in 10-1 or Trunks save in 13-1, two postgame pyramid saves with Goten at 126 and 145, and the 20-1 Goku save at the end of run 020.

```powershell
python -B tests/field_fusion.py $lessonSlot --exe $observer
python -B tests/pyramid_departure.py $underSlot $qualifiedSlot --exe $observer
python -B tests/wasteland_training.py $wastelandSlot --exe $observer
```

The [tested Windows source](https://github.com/eshomali/dbz-rom-pc/commit/d264bd78d125b7a3aa6993d7b6b9b25204b3936f) produced game executable SHA-256 `ea48b1e3d2b23ac463b7e16adf927bb877ce3c06756250dac61e542f00d3ce9d`. Use the test observer for replay. Its SHA-256 was `d4368e78c05c9e5a1aa505b295bc7e095f80bb4b7d4404e6e93f63fc3940fa1a`. Keep saves, cartridge inputs, extracted files, recordings and private reports outside Git.
