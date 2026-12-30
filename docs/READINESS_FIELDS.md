# R1–R3 readiness review

Reviewed the installed Windows campaign from revision `2754599` with private profiles and the mounted packs. The packaged game ran the release checks. Its matching native test build drove the longer controller traces and branch probes. [8H](PRE_8H_REPAIR_PLAN.md) still needs its own continuous playthroughs.

## What passed on this build

- **[R1 tournament](R1.md).** The current 141-objective departure produced the same 26,658 input frames on adaptive and fixed runs. Goku opened III01 at level 65 and 22,829 XP. The mansion Continue and Classic runs also won both bouts and reached controllable Gohan on Earth. Missing one trainee triggered a denial at level 64 and 22,304 XP. A respawn earned 525 XP. The player crossed 1,509 inputs after the refused attempt. Both recovery runs matched.
- **[Legacy I travel](R2_I.md).** Walks from 42 Revisit pads covered 143 passages and short flights. The field checks reached 112 obstacles, 204 active health contacts, eight protected points and 59 readings compared with the installed source pages. Four reversed health rectangles have no interior.
- **[Legacy II first visits](R2_II_FIRST.md).** Both routes reached 310 Windows rooms representing 309 source areas, including separate street and future versions of area 7. Full visited all 310 before departure. Main visited 288 before departure and 22 later. At the recorded objectives, campaign copies tested 40 Full and 35 Main approaches with 17 and 13 expected refusals. All 22 first-visit records on each route matched their previous R2 observations. The [level check](R2_LEVELS.md) confirmed 19 earned windows on Full and 18 on Main. Main defers II07 to postgame. II04 shares the opening at 288, Label2 repeats II14, and II20 belongs to the guest circuit.
- **[Legacy II return trips](R2.md).** The cleared route walked 656 crossings in 296 rooms and used 16 local controls. Comparing origins, trigger positions and destinations with the earlier R2 evidence retained all 655 crossings and 15 controls. The additions were a southbound hop in area 49 and an interaction in 138. The separate 681-link threshold probe recorded nine denials for its starting leader.
- **[Native travel](R2_III.md).** The 1,678 initial probes and 216 follow-ups accounted for all 950 source transitions. Of those, 734 cleared on the initial survey and 210 passed tailored probes, including 12 scripted waypoints. Three records belong to an isolated layout, two are disabled and one is covered by exits selected by flags. These six were excluded from playable counts. All 26 wall stages also passed the separate checkpoint returns.
- **[Native walls](R2_EARNED.md).** The original 35 controller branches reproduced 5,081,582 frames, 138 pad-save records and 33 starts from earlier earned saves. All 25 stages after III01 matched the published location, required level, achieved level, XP, run and crossing frame. The 20 refused attempts and eight reverse reopenings also matched. An III08 attempt turned aside after opening the wall. It stays excluded from the two verified crossings.
- **[Story and consequences](R3.md).** Full completed 166 objectives. Main completed 141 before the jump and 25 afterward. The observer checked 165 before-and-after Continue cases, 150 room returns, 15 story locks and 20 delivery orders. The source join covered all 91 review questions, six optional meetings, 56 dialogue phases, 43 Journal topics and 84 outing checks. Thirty staged native checkpoints matched Classic on leader, party and flags. The [credits route](R3_NATIVE.md) reproduced 24,319 inputs twice, including 7,520 credit frames. The packaged game loaded the epilogue from both the launcher and the title screen.

## What changed in the review

The original story collector rejected two new observations. R4 supplied the nest and spirit guide actors at objectives whose earlier icons were empty. The collector now requires their exact sheet IDs when the road encounter uses the cameo set. It still verifies the original markers on the earlier set. The newer direct departure also has six extra pack events, different reserve HP and EP and a different frame count. The collector compares the observed slots with the two expected digests and rejects unrelated slots. The long III recordings remain pinned to the original handoff. They demonstrate old-save compatibility. The tournament and recovery runs use the current departure.

The [gate register](PRE_8H_GATES.csv) still describes 22 adapted Legacy II signs and 26 earned native stages. A shared switch, deferred trip or actor restriction is an explicit rule. The first-visit runs branch from real campaign snapshots. Boundary and alternate-state probes intentionally isolate prerequisites. These results do not measure a first-time player's grind or establish an uninterrupted three-era run.

The [source comparison](R3.md#repeat-the-original-comparisons) rechecked 12 earlier private reports against the current inputs and observations. The original runtime probes were not repeated. The [95 unmatched Legacy I dialogue entries](R3_I.md) retain the documented caller or interaction limitations. None received new gameplay credit. [Legacy II's event graph](R3_EVENTS.md) is a source inventory. Only the observed branches have runtime coverage.

## Reproduce privately

Follow [R2's survey and branch setup](R2.md#reproduce-locally) and collect passing Windows runs of `play_legacy_one`, `play_legacy_two` and `play_third` with the same observer. Use [R3's commands](R3.md) for the tournament, missed trainee, original parent-ordered controller branches, credits and source join. Set `$tournament` and `$recovery` to the two private folders printed by their tests. The final gate check also requires both fresh first-visit routes. With the variables from those instructions, run the following in PowerShell.

```powershell
python -B -m unittest discover -s tests -p 'test_r3*.py'
python -B -m tools.audit.readiness @games --run $log --r2 --require-earned `
    --tournament "$tournament/results.json" --recovery "$recovery/results.json" `
    --earned "$proof/earned.json" --observer $observer
```
