# R2 · Native travel and level walls

## Breakables and field actions

The [trigger audit](R2_TRIGGERS.md) separates 456 placement records from the effects of their queued scripts. It checks both variants where applicable and records the trigger identities that were present before the scene ran.

For breakables the Windows test covers 125 source objects, including four that also occur on the second layout of 8-17. Each of 129 placements is tested twice, once at full health and once injured. It sends combat hit messages to the engine. It checks contact boundaries, invalid damage, mask restrictions, durability, the deferred callback, removal, collision and a fresh load. No manual aiming or walk from a save point is inferred. Three objects in 21-11 intentionally re-block the boundary through their script. The 14-7 and 14-21 switch fixtures start from the two flags set on room entry.

## Mount checks and scene access

For every area and every variant the native test restores the same snapshot and runs the field loader before processing scripted entry. It checks the actual map selection, collision layer, camera limits and prop count. The readiness join matches all 458 loads to the 452 areas and 427 unique layouts. This catches incorrect aliasing or a missing later version even if a door only visits the first version.

The transition traces cover 420 areas with control at one or both ends of a crossing. Of the remaining 32, 29 have no edge in the installed door graph, two are intermediate scenes, and the isolated tournament layout has no usable walk. The private report labels load-only cases separately and records exact variant coverage. It also links all 99 area exits to the corresponding transition and object index.

A second round starts from the credits roster on a cloned save. The test sets the flags for each stage and removes the credits receipt for pre-clear stages. It opens the wall with the required leader and level, stages the return to the West City party pad, and checks all 26 save files in memory through the launcher encoder, decoder and internal slot codec. The loaded bytes must match exactly. The test re-enters each room, checks the action and collision, and walks against or through the passage. This covers persistence of each wall at a legal pad. The trip back to West City is staged.

Use the [gate register](PRE_8H_GATES.csv) for requirements and the [repair plan](PRE_8H_REPAIR_PLAN.md) for the acceptance criteria. Keep installed content, candidate coordinates, route reports, saves and run logs under the ignored local directories.

## Reproduce

For the full two-pass procedure use [R2](R2.md#reproduce-locally). The following shorter commands inspect geometry and the first survey only. Run from the repository root with the installed Trilogy pack and a private direct Snake Way test slot.

```powershell
python -B -m unittest discover -s tests -p test_r2_native.py
python -B -m tools.audit.r2_native
```

The second command creates a fresh directory under `checks`. Set `WF_R2_APPROACHES` to the absolute path of its `approaches.txt` before running the ignored native test `third_test::play_third` with `WF_THIRD_TEST_SLOT` and `--nocapture`. Capture both output streams to a private UTF-8 log. Omit `WF_R2_APPROACHES` for the shorter gate suite. Merge the log with the same active pack. Supply only the switch matching the evidence being checked if the two probes ran separately.

```powershell
python -B -m tools.audit.r2_native --run checks/r2/paths.log --gates checks/r2/gates.log
```

## Route coverage

The installed overlay inventory resolves 452 areas, 427 layouts, 11 layouts shared by multiple area records and six areas with multiple variants. It binds 950 directed edges to source objects and enumerates 969 combinations of layouts. The 839 physical edges include 570 map exits, 170 edge exits and 99 area exits. The other 111 originate in scripts, events and NPCs.

The private `routes.json` records each layout's connected components for 16 × 8 feet, the source rectangle, direction, destination variant, projected camera, potential return and onward edges, and save pads sharing ground. The projection uses the initial terrain and scans unaligned pixels. Of 842 physical layout combinations, 799 have a candidate with 16 pixels of clear approach and straight departure. Another 17 need a source check, 25 need an arrival check and one needs an alternate departure. The other 127 combinations depend on scripts. Ground connectivity cannot establish access through scripted props, enemies, flags or story locks.

The opt-in input probe restores a separate snapshot per candidate in each of two states, early and after a staged return. It stages the source approach, holds a direction and watches for a fade. It checks the requested destination, variant and fixed landing coordinates at fade-out to separate exits sharing a threshold. On the first controllable frame it checks the loaded area and variant, walkable feet, camera overlap and expected facing. A clear result also requires at least four pixels of escape. Enemies, collision and damage remain active. Each trace records the observed area, leader, form, level, XP and camera. Missing or duplicate observations and a clear result with the wrong variant, facing or camera fail the merge. A busy scene or redirected warp needs a chapter-specific follow-up. A candidate on the destination side represents a possible continuation until an actual route reaches it.

## Wall evidence

The native fixture checks the 26 entries across 13 sites and repeats the final wall without flag 163. It matches a unique sign's level and fighter to the action. It walks from below the wall, presses A, verifies the handler, collision and completion, and pushes against a locked wall or crosses and walks back. It covers a missing fighter, a qualified reserve, one level below, exact and one level above. The return uses a room departure, internal slot byte round trip and re-entry. Five temporary passages should close. The separate Classic fixture protects its original flag behavior.

The negative fixtures change one story, previous-wall or travel condition at a time and check that the specific action is absent. A second stage at the same coordinates may still block the player. These checks cover the lesson after flag 10, the flag-128 changeover, the flag-149 return, suppression during flag 408, the flag-119 change at 13-1 and the flag-109 requirement at 15-1. These boundary tests start from prepared states. The [earned crossings](R2_EARNED.md) independently establish how the player got there. They include postgame visits to 20-4 in both orders relative to 8-2.

The gate report gives the current curve's XP cost from the previous level and a reference budget from the Trilogy level-60 handoff or native character template. Gotenks uses the mean of the two members' XP. Carried XP, actual recruitment, kills, training opportunities and earliest access change the real cost. The first level-65 gate additionally has a first-clear XP test using scripted enemy defeats. The [training projections](R2_TRAINING.md) show how much a repeat visit to an ordinary opponent would contribute. The [recorded routes](R2_EARNED.md#training-and-returns) separate actual XP gains from those projections.

The three additional interactions are the upward-facing Computer Room action at `4-22.0.0`, the ship region at `8-17.0.1` sharing the Gohan check, and the pyramid region at `14-6.0.1` alongside its action. The two regions have no independent action. The fixtures exercise their paired handlers and the corresponding flags.

## Observed results

An arrival animation or actor can move the player after staging. The test now records the approach coordinates and uses directional input for up to 32 frames to get within one pixel of the intended start. A load or scene during that walk invalidates the approach. After the exit, each escape attempt starts from the same arrival and checks every frame for up to 16 frames. A second load, an active scene or a move onto solid ground cannot prove escape.

With `--run`, the native audit writes a private `follow-up.csv` next to `routes.json`. It contains one row per approach that neither state confirmed, with both outcomes and a suggested next test. A route that worked in just one state stays in the JSON with both observations.

The two-state Windows probe exercised 839 physical approaches twice. It confirmed 724 in the early state and 721 in the return state. Of the **734 distinct approaches confirmed**, 711 worked in both states, 13 only early and 10 only on return. The second pass follows those 105 routes and all 111 scripted records individually.

The 26 staged wall checks passed across all 13 sites, including the five temporary passages. The second ordering at 20-4 also passed. All 27 negative condition checks passed. Every gate exceeded the reference starting level of its designated fighter. The level-65 Goku wall opened after the scripted first clear at 22,829 XP. The level-175 Goku wall would require 23,265,277 XP from the level-60 floor and 767,050 XP from the start of level 174. This gives a training target. The time to earn it remains open.

The database opened and closed with input. Both flag-101 states passed at the pyramid. At the ship the wrong leader and level-84 Gohan failed as expected. Levels 85 and 86 passed, retreat restored the barrier, and flag 75 disabled the encounter.

## Follow-up results

The private `branches.json` identifies a source room, variant, object and destination for each follow-up. The test restores a disposable snapshot, stages the prerequisites and sends inputs. It traces the object that actually fired and the load request, including the coordinates on fixed exits. It then checks camera overlap, ground clearance and movement after control returns. The 3D flight map uses flight movement. Scripts may redirect the party or turn the player. The test checks the initial door facing separately from the scripted turn. No recorder is included in the released game.

| Source records | Count | Evidence |
| --- | ---: | --- |
| Original physical survey | 734 | Early or return walk with observed arrival and escape |
| Additional physical exits | 101 | Source activation, matching load and control on arrival |
| Scripted destinations | 97 | Event, NPC or script followed through control and escape |
| Scripted waypoints | 12 | Exact intermediate load, final scripted load and escape at the final stop |
| Disabled triggers | 2 | Absent at load and after trigger refresh |
| Isolated tournament layout | 3 | Exhaustive collision check, failed entry and both blocked reverse arrivals |
| Covered header | 1 | Two higher-priority active exits cover the whole rectangle |

The total is 950. A waypoint gives the player no independent control. Only the final destination of the chain can supply that evidence.

- **Door 2-41 → 2-42.** The source requests (24, 86). During the arrival walk to x=40, neither y=86 nor 87 fits. In Trilogy the fixed exit now lands at y=88. The audit checks all 17 positions, the corrected load and departure. Classic retains 86. The initial survey still compares against source coordinates so this case remains in the second pass.
- **Den.** In 9-11 the two mutually exclusive flag-82 exits take precedence over the smaller header. With the flag clear the upper door reaches 9-12. With the flag set the guard refuses a fighter missing the accessory. Equipped with item 126, the fighter talks to the guard, walks through and reaches 0-95. The audit requires both branches and the refusal.
- **Tournament.** The sole entry to 7-4 has zero viable foot positions across 297 source offsets. Neither reverse doorway has a viable landing across its 297 or 81 possible offsets. The tested NPC route in 7-3 passes through 7-5 and ends in 7-6. No collision was removed to expose the unused layout.
- **Dormant pair.** The button objects in 2-8 and 2-39 carry the original false condition. No installed script in these rooms forces those trigger indices. Actor spawns and trigger spawns use different lists. The two objects remain absent on reload and refresh.
- **Triggered encounters.** Two return-to-flight exits run their encounter entry callbacks before the player moves. On 1-17 the preceding button creates the destination trigger. In 8-59 moving sideways to the door controller avoids the fire-breathing enemy. Both timed throws in the sword sequence use the live prop position. The test follows the scene through handoff in 6-5.
- **Story restriction.** The separate 20-6 action checks Goku at level 140. It has no sign in the 26-wall register. The test refuses Goku at 139 and Gohan at 140 and reaches 20-7 with Goku at 140 and 141. The final scripted walk moves the party from an off-grid staging position to walkable ground.

The strict readiness merge requires the full second pass. `follow-up.csv` preserves the initial survey. `branch-review.csv` lists any still-open cases. `routes.json` separates the six nonplayable records from successful arrivals. This is field evidence with selected flags, positions, equipment and levels. It cannot establish how early a player earns each prerequisite in a continuous campaign.
