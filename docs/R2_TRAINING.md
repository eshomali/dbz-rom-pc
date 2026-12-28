# Buu’s Fury training before each level wall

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
