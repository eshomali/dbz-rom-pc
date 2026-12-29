# R5 source encounters

The [census](../tools/audit/r5_sources.py) compares the original US Legacy games with installed maps, campaign references and combat rounds. For Buu's Fury it checks the installed base pack, including each variant's object list and both directions of the boss links. The separate mGBA checks below measure inputs in the two original games. They use local verified images, disposable RAM and an isolated game instance. They stage rooms, prior flags and combat stats. They do not establish an earned playthrough, every possible move, every reward or Windows parity.

## Counting appearances

A placement keeps its original room and slot. The Buu key also includes its object list. Copies of the same Buu list across layout variants count once. A repeated group has more than one slot of the same class in one room. The repeated and colocated columns count **all members** of such groups. An entry condition belongs to one slot and is independent of both counts.

| Game | Definitions | Slots | Rooms with slots | Repeated groups / members | Same class and position, groups / members |
| --- | ---: | ---: | ---: | ---: | ---: |
| I | 34 | 208 | 16 | 37 / 199 | 0 / 0 |
| II | 109 | 666 | 167 | 157 / 600 | 2 / 5 |
| Buu | 150 | 1,559 | 268 | 423 / 1,121 | 17 / 45 |

| Game | Always | Requires clear quest or flag | Requires set quest or flag | Entry script | Disabled at entry |
| --- | ---: | ---: | ---: | ---: | ---: |
| I | 204 | 3 | 1 | 0 | 0 |
| II | 519 | 88 | 33 | 0 | 26 |
| Buu | 238 | 386 | 377 | 385 | 173 |

- **I** has 208 kind-2 slots using 18 templates. Eight slots anchor rounds. The other 200 are field placements. The 18 separate boss records are six activation tasks and twelve defeats. Quest actors can begin as NPCs and change in place. Quests 51 and 52 refer to different Vegeta actors. Quests 65–67 change Frieza at a shared location. Quest 63 pays 90,000 XP for Ginyu and leads to dialogue, scene and warp. The guided restoration segment shares that actor. Templates 3, 12 and 13 have no reference in either counted set.
- **II** uses 67 classes in these placements. Among the 30 reviewed boss slots, 29 have guided links and 297.0 is a departure. The two colocated groups are 298.0 and 298.4 for No. 17, and 325.8–10 for the Juniors. The different death callbacks matter. All 26 slots disabled on room entry belong to reviewed rounds. The 636 other placements include 517 unconditional, 86 clear-flag and 33 set-flag entries.
- **Buu** uses 125 definitions in those lists. All 71 boss definitions link to matching enemies. Of these, 58 occur in placement lists, with 175 total slots, including 87 disabled at entry. The other 1,384 slots use field definitions. In all, 82 definitions have drop data and 130 placements reference actions. A missing direct placement in any game leaves indirect use open.

## Field consequences

II has 637 script callbacks, 27 sequences and two return-only nodes. The audit records statically visible calls, including conditional branches. Of 636 field slots, 633 have direct item candidates. Slots 109.0, 119.2 and 322.0 have none. The common room 13 callback can request items 11–16. A call site alone gives no guarantee of a drop.

| II area | What to preserve |
| --- | --- |
| 38, 39, 40 | Four class-86 enemies per room set individual flags 167–170, 172–175 or 177–180. A fifth placement requires 171, 176 or 181 respectively. |
| 49 | Each of three class-65 enemies sets its own flag 14–16. Each reads its two neighbours. |
| 109 | Class 32 requires flag 304 clear and sets it on defeat. |
| 186 | Each of seven class-65 enemies sets its own flag 78–84. Slot 6 reads 84 again and omits 79. This can open the northern barrier early. |

The [field probes](../tools/audit/r5_sources_fields.py) measured idle Goku for 361 frames per I landing, starting at 105 HP. In area 4 the same template-2 wolf starts at (64,584). Landing 48 pixels north cost 72 HP. Landing 48 pixels south, across the cliff, cost zero. In area 5, landing (536,312) cost 72 HP while (536,400) cost zero. The nearby sprite 90 and area 9 sprite 97 moved without hurting Goku in their samples. Area 28 sprite 38 closed in and Goku lost 36 HP. The group near area 34 sprite 43 knocked him out. Multiple enemies can contribute to damage.

In a separate high-level I branch, a real punch against the area 5 wolf paid 70 XP. The area 9 animal paid 5. A staged trip through area 8 and back restored 350 and 1 HP respectively and preserved the XP.

The II neutral probes used Piccolo and sampled 220 frames after placement.

| Room | Classes and counts | HP before → after |
| --- | --- | --- |
| 13 | 17 × 3, 53 × 5 | 640 → 622 |
| 180 | 9 × 1, 66 × 2 | 637 → 625 |
| 201 | 83 × 1, 90 × 1, 103 × 2 | 627 → 583 |

With reduced starting HP and Ki in room 13, defeating one 65 HP class-17 enemy paid 45 XP. Waiting one frame before the punch sequence yielded no observed pickup. Four and six frames yielded a pickup actor, then +65 HP or +15 Ki respectively on collection. Positioning near the eastern edge and walking into room 12 and back restored all eight enemies. XP stayed at 4,395.

**Original barrier defect in room 186.** Three branches staged the remaining class-65 opponents and used normal punches. After each defeat, Piccolo was placed at (208,126) and walked up for 60 frames. With only flags 79 and 84 outstanding, defeating the enemy for 84 opened the barrier despite the surviving enemy for 79. Piccolo reached y=52. With 83 and 84 outstanding, defeating the same enemy for 84 left the barrier up at y=104. Defeating the last enemy for 79 alone allowed y=52. The [Windows gate](R5_FIELDS.md) now counts all seven. Both final pairs passed in gameplay.

## Boss input comparisons

The [boss probes](../tools/audit/r5_sources_bosses.py) restore one snapshot for neutral, four A taps and a B hold. The tables give first damage to an idle hero in frames, total idle HP lost, and **damage dealt to the opponent** in the A and B branches. A zero can result from distance, aim, timing or an interruption. These tests do not establish immunity. Staged stats and initial spacing matter.

I uses 168 frames with Goku at 9,000 HP. The approaches begin with a 62–64 pixel vertical gap. The final form covers the distance faster.

| Room and sprite | Opponent | HP | First hit | Idle loss | A | B |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 23 / 103 | Vegeta | 16,000 | 62 | 2,876 | 8,341 | 2,500 |
| 23 / 104 | Vegeta | 20,000 | 62 | 2,876 | 5,720 | 1,250 |
| 30 / 46 | Ginyu | 150,000 | 63 | 2,876 | 3,050 | 0 |
| 40 / 34 | Frieza first | 300,000 | 61 | 2,876 | 0 | 0 |
| 40 / 35 | Frieza second | 400,000 | 61 | 2,876 | 0 | 0 |
| 40 / 36 | Frieza third | 600,000 | 61 | 2,876 | 0 | 0 |
| 41 / 37 | Frieza final | 1,000,000 | 52 | 2,876 | 7,769 | 0 |

II uses 180 frames per branch. The first two frames of the attack branches face the opponent along the dominant axis. The room 324 contact begins close to Goku. In room 325 the enemy starts 144 pixels left and 51 below Gohan. Gohan takes damage while standing well outside melee range.

| Room | Opponent / hero | HP | First hit | Idle loss | A | B |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 191 | No. 19 / Vegeta | 2,970 | 91 | 32 | 0 | 0 |
| 195 | Gero / Vegeta | 2,810 | 71 | 19 | 0 | 0 |
| 251 | No. 18 / Vegeta | 2,910 | 26 | 49 | 0 | 205 |
| 287 | Imperfect Cell / Piccolo | 5,210 | 9 | 36 | 0 | 0 |
| 296 | No. 17 / Piccolo | 3,550 | 29 | 55 | 209 | 182 |
| 302 | Second Cell / Vegeta | 4,890 | 54 | 90 | 0 | 216 |
| 324 | Cell / Goku | 6,500 | 22 | 153 | 153 | 134 |
| 325 | Cell / Gohan | 6,500 | 116 | 108 | 0 | 129 |

Two longer input branches verify ownership and transitions.

- In 191 with flag 76 set, Vegeta defeated No. 19 and earned 3,500 XP. Control passed to Piccolo in 192 and flag 85 was set. There is one class-5 source placement here. The extra Windows defense must not pay that reward again.
- In 302 Vegeta defeated the 4,890 HP opponent with 388 HP remaining. He gained 30,000 XP by arrival in 303. In 304, Trunks took over with 650 HP. He defeated the 5,160 HP opponent in slot 4. Slot 1 replaced it with 5,500 HP. Trunks carried 566 HP and no extra XP into the replacement, finished at 504 HP and earned 40,000 XP once. Flag 151 followed. The inactive Vegeta record rose to 484 HP.

## No. 17 island

The [transit probe](../tools/audit/r5_sources_transit.py) starts with the original opening flight, then stages Piccolo in 296. It uses buttons through the 3,550 HP fight, 297 and the arrival in 298. Three runs produced identical reports. Frame numbers below are relative to entry into 297.

| Frame | Observation |
| ---: | --- |
| 200 | Two observers stand at (200,152) and (224,176). No. 17 is at (292,176). Background scroll reads (152,56). |
| 339–453 | No. 17 moves to (384,230), disappears by 348 and the observers leave by 453. |
| 514–668 | Flag 146 is set, the sequence releases control and scroll settles to (223,8). Piccolo stands at (336,88). |
| 948 | A launches the crossing. Independent neutral, B, right and down branches stay in 297. Right and down move Piccolo five pixels in five frames. |
| 998–1,180 | Piccolo flies through (434,186) to (696,448). Scroll reaches (424,352). |
| 1,194–1,419 | Area 298 loads. Piccolo enters from (−32,128), reaches (160,304) and faces the next 3,550 HP opponent at (288,232). |

Piccolo retained 595 HP and unchanged XP through the transfer. The 297.0 enemy record exists for the departure. The [Windows crossing](../engine/crates/wf-core/src/legacy/combat/island.rs) uses a shorter camera sequence, bounded island movement and a fresh A press. The [native combat check](../engine/crates/wf-native/src/legacy_test/combat.rs) checks the pause, movement, absence of live enemies and unchanged character record.

## Reproduce locally

Set `$one` and `$two` to your standalone US Legacy I and II image paths. These checks need installed content, the existing private mGBA core and Pillow for the transit frame hashes. Use a fresh output directory for each run. Each command writes a new private file.

```powershell
$out = "checks/r5/sources/run-01"
python -B -m unittest tests.test_r5_sources
python -B -m tools.audit.r5_sources $one $two --out "$out/census.json"
python -B -m tools.audit.r5_sources_fields $one --out "$out/fields-one.json"
python -B -m tools.audit.r5_sources_fields $two --out "$out/fields-two.json"
python -B -m tools.audit.r5_sources_bosses $one --out "$out/bosses-one.json"
python -B -m tools.audit.r5_sources_bosses $two --out "$out/bosses-two.json"
python -B -m tools.audit.r5_sources_transit $two --out "$out/transit.json"
```
