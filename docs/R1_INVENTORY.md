# R1 · Original Trilogy inventory and open cases

This is the historical R1 baseline. For the later evidence use the [consolidated register](READINESS_REGISTER.md) and the [current field checks](READINESS_FIELDS.md). An original trace request is a question to reconcile with those results.

The [repair plan](PRE_8H_REPAIR_PLAN.md) calls for comparing the installation with the
[8A inventory](PHASE_8A.md), [story links](PHASE_8D.md) and [door register](PRE_8H_GATES.csv).
From the repository root with the three local source paths in `$games`, run

```powershell
python -B -m tools.audit.readiness @games
python -B -m tools.audit.readiness @games --run $windowsLog
python -B -m tools.audit.readiness @games --run $windowsLog --tournament $results
python -B -m unittest discover -s tests -p "test_*.py"
```

The second command attaches a Windows log from both routes, the two Journal runs and
the door probes. The third also attaches [R1 results](R1.md) to the specific walked
gate in 1-15. This command alone leaves 25 native gates with staged evidence. Use the [earned replay](R2_EARNED.md) for those stages. Past measurements
cannot validate an edited pack.
Use the installed Trilogy content and Pillow for the art inspection.
The output folder under `checks/readiness-*` is private. Open `index.html` locally to search
source IDs, filter by repair package and read each requested trace. Keep
`historical.json` for the unchanged audit and `readiness.json` for the active bindings,
evidence and outstanding work. The story and layer views overlap the inventory.

## Results with the 8G reference log

The baseline is [3e1568f](https://github.com/eshomali/dbz-rom-pc/commit/3e1568f688ee18297bf2e15561b1c3677b04c78e).
All nine content layers were present. No custom replacement files were installed.
The resolver follows native launcher order from base through the two era packs,
travel, art and each override directory. It checks campaign data overrides separately
from graphics and map priority. Optional packs can change which bindings win.

| Source | Playable in stated scope | Intentionally adapted | Alternate | Unused with evidence | Unresolved |
| --- | ---: | ---: | ---: | ---: | ---: |
| Legacy I | 178 | 19 | 33 | 0 | 1,585 |
| Legacy II | 88 | 66 | 23 | 9 | 5,660 |
| Buu’s Fury | 66 | 0 | 0 | 0 | 6,676 |
| All 14,403 records | 332 | 85 | 56 | 9 | 13,921 |

“Playable” covers the interaction described in the evidence column. For example, the
26 native door probes began near the door, and the 40 exhibit tests began with items.
The 13,921 open evidence requests include individual script calls, data definitions,
repeat visits and visual checks. Many may cover the same gameplay interaction.

- **Travel.** The old first-game gaps include 95 mounted zones, three additional exits,
  nine scene crossings, eight paired flights and seven collision changes. The inverted
  rectangle has a separate destination binding. The report identifies the 123 directed
  interactions and keeps approach and return tests open. II has 217 corrected map
  descriptions, 325 directed connections, 124 connecting rooms and 52 Journal stops.
  All 655 source travel records have a binding or an exclusion reason.
- **Doors.** Five II thresholds have local tests. Fourteen predicates still lack a
  mounted threshold and two labels need predicate evidence. The bonus label has a
  separate guest adaptation tied to the Hercule circuit. Its physical gate remains open.
- **Art and combat.** The active review resolves the selected sheet for each guided
  objective and all 64 rounds. It counts 71 sheets, 2,304 tracks and 8,284 steps.
  The 58 guard adaptations and 12 lunges need animation and contact checks.
  The historical fallback warnings remain available for comparison. Matching a sheet ID
  provides no visual approval.
- **Story.** All 91 prompts have a specific next check. The log supports 38 guided steps
  and three River Town requirements. Three Journal cases have documented adaptations.
  The 47 open cases span eight prerequisites, six quests, 21 conversation sets with
  127 untraced entries, two scenes and ten Journal topics. The report links uncertain
  native calls to their source steps and callers. A name alone cannot prove execution.

Use the evidence and requested trace together. For each reproduction keep the pack
revision, location, story state, inputs, result before and after reload and any mismatch.
Review a new category, missing source key, unsupported native index or incomplete
measurement before accepting a new baseline. Keep generated files, cart data,
traces, saves and captures out of Git.
