# R2 · Native travel and level walls

Use the [gate register](PRE_8H_GATES.csv) for requirements and the [repair plan](PRE_8H_REPAIR_PLAN.md) for the acceptance criteria. Keep installed content, candidate coordinates, route reports, saves and run logs under the ignored local directories.

## Reproduce

Run from the repository root with the installed Trilogy pack and a private direct Snake Way test slot.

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

The negative fixtures change one story, previous-wall or travel condition at a time and check that the specific action is absent. A second stage at the same coordinates may still block the player. These checks cover the lesson after flag 10, the flag-128 changeover, the flag-149 return, suppression during flag 408, the flag-119 change at 13-1 and the flag-109 requirement at 15-1. The branch tests start from a prepared state. A later visit still needs a trace of how that state arose.

The gate report gives the current curve's XP cost from the previous level and a reference budget from the Trilogy level-60 handoff or native character template. Gotenks uses the mean of the two members' XP. Carried XP, actual recruitment, kills, training opportunities and earliest access change the real cost. The first level-65 gate additionally has a first-clear XP test using scripted enemy defeats. The other stages require an earned chronological route and an actual legal pad save before full sign-off.

The three additional interactions are the upward-facing Computer Room action at `4-22.0.0`, the ship region at `8-17.0.1` sharing the Gohan check, and the pyramid region at `14-6.0.1` alongside its action. The two regions have no independent action. The fixtures exercise their paired handlers and the corresponding flags.

## Observed results

An arrival animation or actor can move the player after staging. The test now records the approach coordinates and uses directional input for up to 32 frames to get within one pixel of the intended start. A load or scene during that walk invalidates the approach. After the exit, each escape attempt starts from the same arrival and checks every frame for up to 16 frames. A second load, an active scene or a move onto solid ground cannot prove escape.

With `--run`, the native audit writes a private `follow-up.csv` next to `routes.json`. It contains one row per approach that neither state confirmed, with both outcomes and a suggested next test. A route that worked in just one state stays in the JSON with both observations.

The two-state Windows probe exercised 839 physical approaches twice. It confirmed 724 in the early state and 721 in the return state. Of the **734 distinct approaches confirmed**, 711 worked in both states, 13 only early and 10 only on return. The other 105 need individual review. A scene, enemy, different exit or story requirement can interrupt a probe. Keep these cases separate from the 111 script and NPC transitions that require different inputs.

The 26 staged wall checks passed across all 13 sites, including the five temporary passages. The second ordering at 20-4 also passed. All 27 negative condition checks passed. Every gate exceeded the reference starting level of its designated fighter. The level-65 Goku wall opened after the scripted first clear at 22,829 XP. The level-175 Goku wall would require 23,265,277 XP from the level-60 floor and 767,050 XP from the start of level 174. This gives a training target. The time to earn it remains open.

The database opened and closed with input. Both flag-101 states passed at the pyramid. At the ship the wrong leader and level-84 Gohan failed as expected. Levels 85 and 86 passed, retreat restored the barrier, and flag 75 disabled the encounter.

At the tournament, the only mapped entrance to 7-4 is across solid ground from 7-3. Both staged departures from 7-4 encounter solid arrivals. The NPC warp from 7-3 to 7-5 bypasses this layout. Retain the isolated connector for chapter review before considering any terrain change. Reverse entrances into 8-2 and 18-12 require the relevant level walls to be open. Recheck the den, pyramid and interior returns with their actual story flags.
