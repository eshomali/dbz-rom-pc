# Buu’s Fury training before each level wall

See [all 26 earned crossings](R2_EARNED.md) for the controller results, including the postgame walls. The commands here compare the estimates with isolated tests.

Run these commands at the repository root. Supply a private Windows gate log
to compare the mounted XP table with the executable, or omit the option to
calculate the projections alone.

```powershell
python -B -m tools.audit.r2_training --gates checks/r2/combined.log
python -B -m unittest discover -s tests -p test_r2_training.py
```

Keep `checks/r2-training-*/training.json` private. Its keys match the
[gate register](PRE_8H_GATES.csv). The observed part of this comparison is
the executable's **budget** for each staged door. All 27 checks, including
both final-door orders, matched the Python reference, target and final-level
XP. No kill, trip or earned arrival is asserted by this tool.

## What the projections say

Three of 26 stages have ordinary, unconditional placements on the approach
side with a projected round trip. Four more have flag-dependent placements.
For the remaining 19, the only candidate in this search requires a flight
detour. Two of the four conditional sites also have a projected detour.
Nearest means fewest room transitions, then shortest return by transitions,
then higher XP. The report preserves alternatives and separates each switch
state using `nearest_index`. It never adds encounters from incompatible states.

| Stage | Candidate condition | XP per win | Wins from reference | Wins for last level |
| --- | --- | ---: | ---: | ---: |
| III01 | Training flags 7, 8 or 9, counted separately | 525 | 10 | 3 |
| III02 | Local | 110 | 54,808 | 2,437 |
| III03 | Local | 75 | 107 | 19 |
| III07 | Flag 163 clear | 1,665 | 1,280 | 74 |
| III07 | Flag 164 set | 22,375 | 96 | 6 |
| III24 | Local | 21,465 | 25 | 3 |
| III25 | Flag 149 clear | 59,370 | 102 | 5 |
| III25 | Flag 149 set | 104,050 | 58 | 3 |
| III26 | Flag 149 set | 104,050 | 224 | 8 |

The flight-only group is III04–06 and III08–23. The nearest surviving
comparison is an early East District encounter worth 70 XP, assuming flight
and flag 21 for the return. Its final-level estimate ranges from 42 to 8,337
wins. This is a poor training choice for late characters. It shows why a
generic flight connection cannot by itself establish fair progression.
III02 also deserves an earned-level trace before any balance decision.

## How to read the evidence

- The audit uses the Trilogy pack order and the installed level table above
  level 60. The baseline is the level-60 handoff for Goku and each other
  fighter’s template. Gotenks uses the mean of both members’ starting XP.
  Calculations assume a living eligible leader, normal XP equipment, and
  full gains to both components on fusion kills. Reforming may be required.
- Counts round up to whole wins. The reference gap excludes all earlier
  training, carried XP and story rewards. The last-level figure starts at
  the exact previous threshold. The first course includes its scoped
  300-XP Trilogy bonus below level 65. Its separate duel is excluded.
- The search closes the mounted on-entry walking barriers and starts at the
  sign’s lower edge. It uses the native 16 × 8 footprint and connected
  floor components. Each local leg needs unconditional physical exits,
  one layout per room, the same world and region name, and an independent
  return avoiding other wall sites. A same-room placement needs a separate
  room reload cycle. The flight comparison matches the landing script’s
  ground jump to the takeoff component. The late wasteland return assumes
  flags 132, 133 and 149 to avoid replacement scenes.
- Only ordinary positive-XP placements are considered. Bosses, defeat
  callbacks, disabled spawns and scripted predicates are excluded. A
  single spawn switch belongs in the conditional tier only if it does not
  contradict the wall action. The projection assumes that reloading under
  the same condition recreates the enemy.
- Static floors and spawn records cannot demonstrate the first legal visit,
  active travel permissions, safe victory, actual respawn or a timed return.
  Scripted movement, other flags, enemies and party state can prevent a route.
  To measure real cost, record the leader’s starting XP on the actual chapter
  visit, win and reload the same placement, compare both XP awards and walk
  back to the closed sign. Keep those traces separate from these estimates.

## III01 earned recovery

Run against an unedited direct-route Snake Way save with all 141 objectives.
This example selects the newest direct run. Pass `--exe` with the path of a
native test executable to override the newest one built with `-Test`.

```powershell
$slot = Get-ChildItem checks/r1/direct*/start.sav | Sort-Object LastWriteTime -Descending | Select-Object -First 1
python -B tests/tournament_recovery.py $slot.FullName
```

The native Story observer uses isolated copies and controller inputs.
The ordinary route beat all nine trainees and won the duel. On the second
route Goku left one living trainee in 1-14. The duel still awarded 400 XP.
At level 64 with 22,304 XP the level check ran and the gate blocked movement.
Returning to 1-14 restored all four opponents. Defeating one respawn earned
525 XP and level 65. The original survivor's slot was still present when
Goku left. He opened the gate with 22,829 XP and regained control in 1-16.

| Input frame | All trainees on first visit | One missed |
| --- | ---: | ---: |
| First gate attempt | 12,536 | 12,617 |
| Level 65 earned | 11,765 | 13,177 |
| Gate opened | 12,580 | 14,080 |
| Crossed into 1-16 | 12,625 | 14,126 |
| Control returned | 12,657 | 14,158 |

The recovery took 560 input frames from the failed interaction to the award
and 1,463 from that interaction to opening. The full route took 1,500 extra
input frames to open compared with clearing every trainee the first time.
These counts include dialogue and reflect these controller inputs. A cold
replay matched all 14,158 recovery frames. This test covers III01 alone.
Keep `checks/tournament-recovery-*/results.json`, saves and traces private.

## III02 and III03 before school

The optional walking route starts after the Other World tournament. Gohan
receives lunch outside the house and walks south instead of boarding Nimbus.
Run this check with the same direct-route Snake Way save used for III01 and
the native test executable built with the Story observer.

```powershell
$slot = Get-ChildItem checks/r1/direct*/start.sav | Sort-Object LastWriteTime -Descending | Select-Object -First 1
python -B tests/earth_gates.py $slot.FullName
```

The observer played the tournament inputs and continued at 2-1. Each wall
refused Gohan on his first visit. Pressing up after the interaction left
him on the approach side. The path to 2-33 passes through 2-12, where he
used his 19 carried points for Strength and earned the first 230 XP.

| Input frame | Event | Level | XP |
| --- | --- | ---: | ---: |
| 29,890 | III03 at 2-90 refused entry | 55 | 15,345 |
| 32,179 | III02 at 2-33 refused entry | 56 | 15,575 |
| 52,320 | Reached the III03 threshold in 2-12 | 65 | 22,825 |
| 53,009 | Opened III03 after one further win | 65 | 22,915 |

All 7,570 XP came from 34 visits to 2-12. The two 70-XP opponents and
one 90-XP opponent yielded 31 full clears and three partial clears. The
totals correspond to 99 wins. A controller frame can contain two awards.
From the first refusal to opening took 23,119 input frames including the
2-33 detour. This measures the cost of this early choice. Gohan can also
earn XP by taking Nimbus and playing through school and the circus.

Gohan crossed into the clearing before Goten's event was available, left,
crossed again, and saved on the 2-8 pad. A second run from Snake Way matched
all 55,252 input frames and the manual save bytes. After a fresh Continue,
Gohan walked back through III03 in 1,730 frames. Flag 159 persisted and flag
187 stayed clear. The early branch establishes the III02 refusal only.
Keep the individual traces, saves and `checks/earth-gates-*/results.json`
private.

## First five level-80 walls during the Dragon Ball search

`python tests/earth_children.py checks/earned/bandana.sav` starts from the
ordinary West City save after receiving the radar, before collecting any
Dragon Balls or obtaining the bandana. Supply `--exe` for a specific test
binary. This branch flies to each sign before training, changes characters
at a save point, then repeats the tour after earning the required levels.

| Wall | Character | Refusal frame | Opening interaction frame | Earned level | XP at opening |
| --- | --- | ---: | ---: | ---: | ---: |
| III08 | Trunks | 1,793 | 42,688 | 80 | 94,510 |
| III09 | Trunks | 3,172 | 44,069 | 80 | 94,510 |
| III12 | Goten | 5,452 | 18,177 | 80 | 94,175 |
| III15 | Goten | 6,450 | 19,181 | 80 | 94,175 |
| III18 | Trunks | 4,284 | 45,174 | 80 | 94,510 |

The airship's first opponent in 12-2 paid 2,950 XP per win after each
return from 12-1. Goten went from level 75 and 55,825 XP to 80 after 13
wins. Trunks started at 65 and 23,710 XP and needed 24 wins. This measures
one available training route. It does not prescribe the player's route.

The III15 barrier closed on leaving and Goten opened it from the far side
at frame 19,500. The other four flags persisted. A second run matched all
47,945 input frames and the saved bytes. A fresh Continue crossed III08 in
215 frames. Keep the starting slot, traces and
`checks/earth-search-*/results.json` private.

## Nataday village after collecting six balls

Run `python tests/earth_village.py checks/earth-49gf2s7f/six93.sav` with
the private 9-1 checkpoint, optionally passing `--exe` for the test binary.
The starting save has Goten at 93 and Trunks at 102. It has flags 112,
113, 114, 116, 117 and 118. Nataday's arrival, priest and elder events
have yet to run.

That checkpoint followed the five-wall test above. Trunks obtained the
bandana from a world-map encounter **after** reaching level 80. The party
cleared Pilaf's castle, the pyramid, the airship including its timed escape,
the train, the ninja stronghold and the bandit hideout. Ten input recordings
totalling 170,210 frames reproduced all ten intermediate saves byte for
byte. To verify the lineage in `tests/earned_walls.py`, follow the West City
route and `earth_children.py` trace with the following private recordings
in order under `checks/earth-rematch-*/`, then the village test's `first`
trace. Each recording begins with the previous save.

```text
pilafpad pilaf114 pyrmid pyrboss pyr118
ship116 desertpad desert113 banditpad six93
```

The test takes the normal flight from 9-1, visits the priest in 15-33, then
speaks to the elder in 15-1. At frame 3,585 Goten interacted with III21 at
level 93 and 336,260 XP. He remained blocked. He returned to the den and
cleared 9-2 from 9-1 a total of 32 times. Each visit brought back two type
47 and two type 108 opponents, worth 7,570 XP together. Those 128 wins
earned 242,240 XP.

Goten opened III21 on his second interaction at frame 29,708, with level
100 and 578,500 XP. He entered 15-2, returned south to the village and
saved. The cold replay matched all 30,592 frames and the saved bytes. A
fresh Continue crossed the still-open gate into 15-2 in 651 frames. The
seventh ball remained uncollected throughout. Keep saves, controller
inputs, traces and `checks/earth-village-*/results.json` private.
