# Legacy II door levels and story windows

From the repository root, set `$legacyII` to the local US cartridge file and
`$windowsLog` to the complete Windows test log containing both Trilogy routes.

```powershell
python -B -m tools.audit.r2_levels $legacyII $windowsLog
python -B -m unittest discover -s tests -p 'test_r2_levels.py'
```

Keep the generated `checks/r2-levels-*/levels.json` private. Its IDs match
[the gate register](PRE_8H_GATES.csv). Each sign is joined to a handler by
local ID. The audit checks the opening rectangle independently of the display
point, follows the separate guest trigger, and compares the source predicates
with the reference levels. It also records 69 conditional travel entries
and nine switch sources. Eight travel entries have zero condition tags.
The [field audit](R2_II.md) checks their seven city doors and one duplicate
against the source records before reporting their campaign rules.

## Reading the projections

Both Windows itineraries in the R2 field run match the baseline at `1531724`. Each row starts
**after** a guided milestone and checks the roster and XP **before** each
subsequent objective. The names below omit the `ii.` prefix. Full completes
side trips before departure. Main leaves some trips until after the credits.
Values separated by a slash give Full then Main. The curve through level 60
requires `5 * level * (level - 1)` total XP, including 12,250 for level 50.

| Signs | Guided milestone | First roster opportunity and source threshold |
| --- | --- | --- |
| Label1, II01 | home | Gohan 32 at dream. The lower sign checks Gohan alone. The upper one checks level 2. |
| II02, II03 | south | Gohan 38 at evacuate, above 15 and 25. |
| II04, II05 | shell, imperfect | Piccolo is required during the first variant. The second has Gohan at 42 at chip / cure, short by 3,534 / 3,313 XP. He meets 50 by ball.1. Both use opening flag 282. |
| II06 | city | Piccolo 33 at record / mayor, above 10. |
| II07 | ship | Piccolo 50 at cooler on Full. Main defers this trip to postgame. |
| II08 | track | Piccolo 40 / 39 at cliff, above 30. |
| II09 | union | Piccolo 42 / 41 at shell, above 25 while flag 136 is clear. |
| II10 | road | Vegeta 35 at jungle / parts, above 30. Use the present street leading to area 13. |
| II11 | track | Vegeta 41 / 39 at cliff, short by 4,002 / 4,483 XP. He clears 50 by ball.1. |
| II12 | absorb17 | Vegeta 46 / 45 at second.form, above 30 while flag 151 is clear. |
| II13 | cargo | Future Trunks 38 at evacuate, short by 4,870 XP. He clears 50 by ball.1. |
| II14, Label2 | trail | Future Trunks 40 at wake, above 30. The other display uses slot 255 at the same point and has no separate handler. |
| II15, II16 | return | Goku 32 at home, short by 840 / 990 XP. He clears 35 at dende. |
| II17, II18 | track, broadcast | Goku 50 at dende, above 40. |
| II19 | wishes | Goku 51 at games, above 40 before the sacrifice and while flag 195 is clear. |
| II20 | report | The guest trigger checks slot 5 at level 50. The guided circuit uses four trophies and five two-level gains from 40. |

The audit uses guided milestones as a model of the source switches. It
doesn't run the original scripts. The JSON retains each source minimum
even when the guided campaign uses only a character check. First eligibility
assumes the map is reachable. The [campaign field evidence](R2_II_FIRST.md)
checks the actual routes, party changes, refusals and returns. For example,
Gohan has enough XP for 205 during `ii.evacuate`, but the approach from
215 needs `ii.track` complete. Future Trunks qualifies at `ii.wake`, but
the first tested route into 250 uses the active stasis room at `ii.pod`.
The first opportunity to take both Vegeta and Goku on the cave road is
`ii.ball.1`. Separate staged checks in [R2](R2_II.md) cover saved receipts.
