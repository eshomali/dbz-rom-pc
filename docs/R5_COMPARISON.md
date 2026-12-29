# R5 original and guided boss comparisons

The three columns that matter are **where the opponent comes from, who is playing, and how the opponent fights**. A shared sprite, template or room alone does not establish a shared encounter. The [source census](R5_SOURCES.md) lists field and quest counts. The [combat sheets](R5_GUIDED.md) describe the native patterns and payouts. This page links those records to new observations.

## Matched actions

In the owner's original games, [the comparison probe](../tools/audit/r5_sources_bosses.py) staged seven Legacy I encounters and eight Legacy II encounters. Seventeen starting states include two extra changes of leader. Each state had five independent branches, neutral, four A taps, held B, and two perpendicular moves. The [earlier action measurements](R5_SOURCES.md) describe the A and B tests. The extra original probes also check the live defeat pointer and behaviour list against the original II object records.

On Windows, [the movement test](../tests/r5_guided_motion.py) followed the earned all-objectives inputs with installed era art. It sampled neutral and both perpendicular directions in **all 64 rounds**. When all three branches produced identical positions after 30 ticks, it advanced the opening by six neutral ticks and retried until a directional response was measurable. The normal route was restored after each sample.

Both tests held one direction for 30 ticks and released for the rest of 168 ticks in I or 180 in II. These are local tests of reaction to movement. Starting ranges, stage geometry, character stats, advancement and damage units differ. A zero means no whole HP was lost in that interval. The controls do not guarantee a clear path or successful evasion.

The table gives the **first whole-HP loss tick** in the order neutral, first direction, second direction. The first direction is left for L/R or up for U/D. A dash means no loss. Each original row uses the same fighter as the matched Windows sample.

| Encounter | Original slot | Source directions | Original ticks | Windows type | Windows directions | Windows ticks |
| --- | --- | --- | --- | --- | --- | --- |
| Vegeta 1 | 23.0 | L/R | 62/-/- | 534 | U/D | 91/90/90 |
| Vegeta 2 | 23.4 | L/R | 62/-/- | 734 | U/D | 38/41/47 |
| Ginyu | 30.3 | L/R | 63/-/- | 551 | U/D | 89/88/88 |
| Frieza 1 | 40.0 | L/R | 61/-/- | 558 | U/D | 124/139/123 |
| Frieza 2 | 40.0 | L/R | 61/-/- | 559 | U/D | 63/61/61 |
| Frieza 3 | 40.0 | L/R | 61/-/- | 560 | U/D | 89/88/88 |
| Final Frieza | 41.0 | L/R | 52/-/148 | 562 | U/D | 46/59/64 |
| No. 19 | 191.2 | U/D | 91/90/105 | 605 | U/D | 3/3/3 |
| Gero | 195.1 | L/R | 71/70/70 | 606 | U/D | 99/91/91 |
| No. 18 | 251.0 | L/R | 26/35/40 | 612 | U/D | 69/69/69 |
| Imperfect Cell | 287.0 | L/R | 9/9/9 | 616 | U/D | 90/88/88 |
| No. 17 | 296.1 | L/R | 29/37/37 | 620 | U/D | 71/66/66 |
| Second Cell | 302.1 | L/R | 54/73/64 | 622 | U/D | -/-/- |
| Cell duel 1 | 324.1 | L/R | 22/22/36 | 638 | U/D | 84/83/83 |
| Cell duel 2 | 325.0 | U/D | 116/157/66 | 838 | U/D | 48/55/70 |

## What carries over

- **Vegeta.** Two different actors in 23 remain two rounds with Goku. Both original forms reach an idle Goku at tick 62, and both lateral moves avoid damage in that short sample. The native first round uses a duel and pays no kill credit. The second adds the pressure pattern and pays once. Quicker second-round pursuit and shorter safe distances are deliberate uses of the native system.
- **Ginyu.** The original class 17 links to the swap and warp. The recovery fight is a separate Windows objective using a counter pattern. It has no second original placement. Both native objectives retain Goku's record.
- **Frieza.** The original final form reaches neutral first, at tick 52 versus 61 for the preceding forms. Lateral movement avoids all damage for the early forms. Final Frieza still hurts a right-moving Goku at tick 148. Windows preserves the faster final approach. It distinguishes the earlier forms through retreat, pressure and volley patterns. It keeps the native hit boxes, equipment and guard rules.
- **Androids.** No. 19 in 191.2 is one placement. The Gohan defense is a zero-credit adaptation before Vegeta wins. Piccolo then leads against Gero. The additional Piccolo probe in original 195.1 reproduced Vegeta's neutral, left and right loss of 19 HP each. Gero has separate approach and ambush handlers in 215, 229 and 242. The [order checks](R5_GERO.md) keep both rewards independent. No. 18 and No. 17 use Rush on first contact. The original No. 17 in 297.0 is a departure with no kill. The two fights in 298 keep different slots and require both victories.
- **Cell.** The original 302.1 idle response cost 90 HP, versus 60 and 28 on lateral inputs. Windows uses Heavy with a longer wind-up. The subsequent Trunks fights preserve 304.4 before 304.1 and do not heal or pay between them. Original 325 with a staged Gohan still selected **slot 0**, not the later slot 5. A repeat with Goku confirmed the same slot and 108, 36 and 108 HP lost on neutral, up and down. The comparison consequently uses 838. The later Gohan and Junior rounds have their own entries below.
- **Tuning boundaries.** The native attacks, guard and energy mechanics, character advancement and guided kill XP are intentional campaign adaptations. The reference games establish ordering and actor identity where identified. Short experiments cannot establish cartridge AI equality, immunity or a permanent safe position.

## Source and fighter register

For Legacy I, the source column gives room.slot, template and quest where relevant. A quest can change an NPC into an enemy. The two starred entries change the first actor in place. Quest 36 has two candidate slots. For Legacy II, room.slot and class identify the original actor independently of which leader fights it. “Room only” means the guided objective uses a source location without a unique direct boss link in this census. This includes added training and future encounters. The field slots of those rooms retain separate identities.

The pattern describes the **Windows** opponent. The last column gives **Windows HP lost**, in order neutral and the two listed directions, using the all-objectives fighter. The figures show what happened in the sample even if the player was hit during the attempt.

| Type | Original anchor | Fighter | Pattern | Directions | HP lost |
| ---: | --- | --- | --- | --- | --- |
| 505 | 2.0 / 0 | Goku | Spar | U/D | 0/0/0 |
| 513 | 9.0 / 4 / q23 | Goku | Duel | U/D | 2/2/2 |
| 515 | 11.0 / 30 / q26 | Goku | Skirmish | U/D | 1/2/1 |
| 523 | 13.1 or 2 / 15 / q36 | Goku | Rush | U/D | 2/2/2 |
| 524 | 13.3 / 16 / q37 | Goku | Skirmish | U/D | 5/5/5 |
| 529 | 17.10 / 10 / q45 | Goku | Spar | U/D | 1/1/1 |
| 530 | 17.11 / 11 / q46 | Goku | Skirmish | U/D | 4/4/4 |
| 531 | 17.12 / 10 / q47 | Goku | Counter | U/D | 7/7/7 |
| 533 | 23.1 / 5 / q50 | Goku | Heavy | U/D | 0/0/0 |
| 534 | 23.0 / 32 / q51 | Goku | Duel | U/D | 9/9/9 |
| 734 | 23.4 / 33 / q52 | Goku | Pressure | U/D | 14/12/9 |
| 548 | 30.0 / 18 / q57 | Goku | Heavy | U/D | 0/0/0 |
| 549 | 30.1 / 19 / q59 | Goku | Rush | U/D | 16/17/17 |
| 550 | 30.2 / 19 / q61 | Goku | Skirmish | U/D | 7/7/7 |
| 551 | 30.3 / 17 / q63 | Goku | Duel | U/D | 13/13/13 |
| 553 | 30.3 / 17 / q63 | Goku | Counter | U/D | 6/6/6 |
| 581 | 32.0 / 22 | Goku | Rush | U/D | 13/14/14 |
| 582 | 33.0 / 22 | Goku | Duel | U/D | 15/16/16 |
| 555 | 34.1 / 24 | Goku | Skirmish | U/D | 8/7/7 |
| 558 | 40.0 / 26 / q65 | Goku | Skirmish | U/D | 8/7/7 |
| 559 | 40.0\* / 27 / q66 | Goku | Pressure | U/D | 20/20/20 |
| 560 | 40.0\* / 28 / q67 | Goku | Volley | U/D | 11/11/11 |
| 562 | 41.0 / 29 / q68 | Goku | Frieza | U/D | 21/8/15 |
| 584 | room 0 only | Trunks | Spar | U/D | 1/1/1 |
| 585 | room 1 only | Trunks | Rush | U/D | 3/3/3 |
| 588 | room 50 only | Trunks | Skirmish | U/D | 5/5/5 |
| 589 | room 54 only | Trunks | Volley | U/D | 9/9/9 |
| 592 | 14.1 / 41 | Gohan | Duel | U/D | 6/6/2 |
| 596 | room 134 only | Piccolo | Spar | U/D | 1/1/1 |
| 597 | room 112 only | Piccolo | Heavy | U/D | 2/0/0 |
| 656 | 105.0 / 101 | Piccolo | Heavy | U/D | 0/0/0 |
| 600 | 155.1 / 74 | Vegeta | Spar | U/D | 4/2/4 |
| 658 | 175.3 / 106 | Vegeta | Rush | U/D | 6/6/6 |
| 659 | 175.5 / 98 | Vegeta | Skirmish | U/D | 12/7/7 |
| 601 | 175.4 / 64 | Vegeta | Spar | U/D | 4/4/4 |
| 604 | 191.2 / 5 | Gohan | Counter | U/D | 8/6/6 |
| 605 | 191.2 / 5 | Vegeta | Counter | U/D | 8/8/8 |
| 606 | 195.1 / 6 | Piccolo | Counter | U/D | 6/6/6 |
| 607 | 215.1 / 7 | Piccolo | Counter | U/D | 6/7/7 |
| 608 | 229.3 / 7 | Piccolo | Skirmish | U/D | 8/8/8 |
| 609 | 242.1 / 7 | Piccolo | Counter | U/D | 6/6/6 |
| 612 | 251.0 / 4 | Vegeta | Rush | U/D | 8/11/11 |
| 616 | 287.0 / 60 | Piccolo | Duel | U/D | 15/14/14 |
| 619 | room 266 only | Trunks | Heavy | U/D | 0/0/0 |
| 620 | 296.1 / 3 | Piccolo | Rush | U/D | 17/17/17 |
| 820 | 298.0 / 3 | Piccolo | Counter | U/D | 11/11/11 |
| 1020 | 298.4 / 3 | Piccolo | Pressure | U/D | 22/22/22 |
| 622 | 302.1 / 76 | Vegeta | Heavy | U/D | 0/0/0 |
| 624 | 304.4 / 78 | Trunks | Counter | U/D | 13/11/11 |
| 824 | 304.1 / 79 | Trunks | Pressure | U/D | 24/16/22 |
| 663 | 172.1 / 29 | Piccolo | Volley | U/D | 24/24/24 |
| 626 | room 267 only | Gohan | Duel | U/D | 9/10/10 |
| 632 | 46.1 / 44 | Goku | Skirmish | U/D | 17/17/17 |
| 638 | 324.1 / 21 | Goku | Duel | U/D | 18/18/18 |
| 838 | 325.0 / 22 | Goku | Volley | U/D | 29/13/29 |
| 640 | 325.5 / 23 | Gohan | Duel | U/D | 19/18/7 |
| 840 | 325.8 / 26 | Piccolo | Rush | U/D | 20/20/13 |
| 1040 | 325.9 / 26 | Vegeta | Skirmish | U/D | 10/11/11 |
| 1240 | 325.10 / 26 | Trunks | Heavy | U/D | 6/0/0 |
| 642 | 325.11 / 24 | Gohan | Volley | U/D | 23/22/22 |
| 644 | 325.12 / 25 | Gohan | Final | U/D | 23/23/6 |
| 646 | room 1 only | Trunks | Skirmish | U/D | 22/18/18 |
| 647 | room 4 only | Trunks | Duel | U/D | 19/18/24 |
| 648 | room 7 only | Trunks | Pressure | U/D | 18/18/18 |

One or both directions reduced damage in 20 of the 64 Windows rounds. A direction increased it in nine. Those counts can overlap. The upward attempt ended at the same 30-tick position as neutral in types 581, 592, 620 and 647. These are directional input tests. They do not establish four successful sidesteps. No whole-HP loss occurred in any of the three short branches for 505, 533, 548, 656, 619 and 622. The [longer defeat and retry runs](R5.md) cover those fights separately.

## Reproduction

Use the two private original images, the installed art pack, and the normal Windows all-objectives input directory described in [R5](R5.md). The original probes require the existing local mGBA core. Use new private outputs.

```powershell
python -B -m tools.audit.r5_sources_bosses $one --motion --out checks/r5/motion-one.json
python -B -m tools.audit.r5_sources_bosses $two --motion --out checks/r5/motion-two.json
python -B tests/r5_guided_motion.py --run checks/legacy-run-normal --exe checks/observer.exe --out checks/r5/movement
```

Legacy I probe keys are sprite IDs. Legacy II uses room numbers and, for the two added leaders, room.leader keys 195.1 and 325.4. These keys describe a test. Use the recorded slot and class in the first sample for the actual placement. The Windows file records each type, objective, phase, live fighter, pattern, starting positions, sampled positions, first damage tick and final HP loss.
