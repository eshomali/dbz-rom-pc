# R5 · Gero’s chase

After the **North Pass** victory, press **X** for Ice Shelf first, or hold **A** and press **X** for Mountain Trail first. The controller equivalents are A and L + A. Follow the next objective to fight him at the other location. Both victories are required before the lab.

## Source evidence and adaptation

The [encounter audit](../tools/audit/encounters.py) reads the verified local Legacy II image. The earlier fight in 195 is separate. The pass encounter at 215.1 has no scripted XP award. The 229.3 and 242.1 callbacks check each other’s flags (88 and 89), set their own and each reference a 7,000 XP source award. These are static script references. The native campaign uses its own XP curve and offers the route choice on its existing victory panel.

The [quest order](../engine/crates/wf-core/src/legacy/chase.rs) follows the two saved quest statuses. No quest ID, save index or new story flag records the choice. The ordinary prefix check still requires both fights. Flight, side-trip return, the training preview, Journal eligibility, travel selectors and the lab gate consult the same progress. A previous ice-first save stays valid.

## Controller checks

Run from the project root with the locally imported packs.

```powershell
$env:WF_R5_GERO = '1'
try { .\Build-Windows.ps1 -TestLegacyTwo *> checks\r5-guided.log } finally { Remove-Item Env:WF_R5_GERO }
$source = (Select-String 'Legacy II: .*legacy-run-(\d+)' checks\r5-guided.log).Matches.Groups[1].Value
python tests/r5_gero.py "checks/legacy-run-$source"
python tests/r5_patrols.py "checks/legacy-run-$source" --log checks/r5-guided.log
```

The [native test](../engine/crates/wf-native/src/legacy_test/gero.rs) branches at the earned pass, wins all three fights with gameplay controls on each path, and checks the room, active objective, leader and five XP balances. At four pads on each path it encodes the real state, boots a separate Continue session and compares the ledger, first body drawn, roster and earnings. It then restores the main playthrough. Combat input search can retry a losing attempt.

[Independent replay](../tests/r5_gero.py) starts each route in a fresh process with the earned Legacy I handoff save. It plays the winning controls without snapshots, confirms the live enemy order, saves at the lab using the pad, checks the quest receipts, and continues from the resulting file. The initial release-mode observer run with revision 3 art gave these results.

| Order after North Pass | Observed enemy types including the pass | Frames to lab after Rest |
| --- | --- | ---: |
| Ice Shelf, Mountain Trail | 607 → 608 → 609 | 27,846 |
| Mountain Trail, Ice Shelf | 607 → 609 → 608 | 27,186 |

Both routes kept Piccolo in control. His XP moved from 7,870 to 7,997 after the first ambush and to 8,514 after the second. The pass paid zero, each ambush paid 127, and the five fighters each received 390 once after both wins. The team ended at 7,955 / 7,906 / 8,638 / 8,150 / 8,514 in Goku, Gohan, Vegeta, Future Trunks, Piccolo order. The 240 × 160 captures showed both destinations, each opening line and the lab’s next objective. These are focused native tests with free rests, separate from a continuous trilogy run or a cartridge playthrough.

## Two field encounters

With the optional era sheets installed, approach either location on foot. Both encounters use the ordinary melee, hit and drop systems. They do not start a boss fight or award quest credit.

| Area and object | Imported placement | Private art | Controller run |
| --- | --- | --- | --- |
| I · Temple Path 28.1 | 208, 512 · actor 41 | 1041 | Goku 1,295 → 1,315 XP, 750 → 765 Z |
| II · Passage 129.5 | 200, 200 · class 17, actor 146 | 1346 | Piccolo 5,719 → 5,739 XP, 1,315 → 1,355 Z |

On the full route the first starts from the west relic pad. For the second, revisit West Highway from Warlord Camp, then walk through 135 and 136. [Activation](../engine/crates/wf-core/src/legacy/roaming.rs) requires 24–88 pixels of separation, room for the enemy’s feet and a clear line across both the walk and projectile masks. It only enables player attacks on the current visit. A map load resets the contact and restores the destination’s normal controls. The enemy’s native controller engages at 72 pixels. The 20 XP base and 38 HP are campaign tuning choices. Coins follow the stock drop script and can vary.

[Patrol tests](../tests/r5_patrols.py) replay the earned prefixes, save through the pads and walk from Continue. They check each actor against the imported placement, melee damage, coin pickup, one XP award to the active fighter, no immediate respawn and unchanged quest progress after saving again. A second Continue verifies respawn, a damaging skill and Flight back to safety. At Temple Path, Goku waited 160 ticks behind scenery about 63 pixels from the spawn without waking the guard. The clear approach activated it. With `--fallback` pointing at private content without the optional art, both paths remained clear.

These two placements are the scope of the original field test. [Revision 5 field encounters](R5_FIELDS.md) covers the expanded map set, conditional spawns, save behavior and remaining differences from the cartridges. The guided run uses short flights and can finish without either encounter.

## Optional encounter art

Revision 4 of `wf-legacy --campaign-art` adds the noncombat witness for Legacy II 297. The importer reads actor 8 into sprite 1208 with its own two idle and four movement frames per direction. It adds no attacks or combat awards. The native validator accepts revisions 1–5 and a missing optional pack. The staged comparison against revision 3 found all 181 existing asset files byte-identical. Only the manifest revision and two new files differed. `python tests/era_art.py` checks the actor, source rows, facing, frame geometry and transparency. Keep converted sheets and replay evidence private.
