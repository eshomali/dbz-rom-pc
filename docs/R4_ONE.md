# Legacy I actor review

The [private review](../tools/audit/r4_one.py) starts with the 73 actor IDs that had no dedicated sheet in revision 2. It follows all 109 actor references to their descriptor, palette and four directional pose lists. It joins the source map placements to the mounted data, quest operations, dialogue speakers, scene conversation references, guided encounters and marker addresses. A shared descriptor proves identical source graphics. It does not make two story roles interchangeable.

## Reproduce

Use the local standalone US Legacy I image and a revision 2 or 3 installation.

```powershell
python -B -m unittest tests.test_r4_one
python -B -m tools.audit.r4_one $one
python -B -m tools.audit.r4_one $one --cast checks/r3/source_cast_one.json --log checks/r4/final.log
```

The last command requires a [staged source cast report](../tests/source_cast_one.py) and a completed revision 3 Windows run covering the extended I route. Omit either option when that evidence is unavailable. Use `--art` to check a separately staged `legacy-art` folder and `--content` for a different installation. Keep outputs under `checks`. The default directory is `checks/r4/legacy-i`.

Open `index.html` to filter by actor ID, role or guided objective. The private `one.json` lists every placement by area, index, position and quest condition. It records aliases, goals, mounted targets, earlier defaults, speaker calls and any supplied run results. `prior-gaps.png` shows the 73 actors in numerical order. Each `source-NN.png` shows the original rows for one descriptor with directions down, up, left and right. The guide line marks the footprint floor. Large poses that would clip are centered and identified in the report. No extract is installed by this audit.

## Measured source coverage

All 73 references were decodable. Their 231 placements use 58 distinct appearance descriptors across the 73 IDs, with 844 directional cels in the common source tables. Across the full roster the totals are 283 placements, 83 descriptors and 1,332 directional cels. Counts include repeated poses. The review reads 19 common rows per descriptor and leaves adjacent effect tables alone. The original staged comparison observed all 283 placements over 327 disposable room loads and recorded 4,059 active appearances. It checks conditional presence, including both sides of 16 quest gates.

| Primary disposition in revision 3 | IDs | How to read the result |
| --- | ---: | --- |
| Dedicated stationary marker | 12 | Original poses added at 13 guided goals |
| Shared source descriptor | 9 | Another mounted actor uses the same source art |
| Native player | 2 | Normal and transformed Goku retain native controllers |
| Alternate marker | 4 | Native Roshi, King Kai and Krillin, plus the landing combat tutorial |
| Guided dialogue | 12 | A named speaker or encounter without a dedicated actor sheet |
| Other source speaker | 2 | Speaker links only in the source dialogue data |
| Other source placement | 23 | Includes civilian and wildlife placements outside the guided roster |
| No identified link | 9 | No placement, task, change or dialogue link in the checked tables |

The nine shared actors are 38, 39, 48, 59, 80, 81, 95, 96 and 105. The nine unlinked IDs are 25, 26, 27, 29, 32, 55, 67, 76 and 77. Unlinked records may still appear through other scripts. The primary groups are exclusive. The report retains overlapping roles. In particular the name table's 59 shares an army figure with 0, while the actual guide at the afterlife checkpoint is actor 57.

## Visible changes

The [local converter](../engine/crates/wf-cli/src/bin/legacy_art/cameos.rs) imports four resting facings per added actor. All 48 frame rectangles, anchors, pixel colors and transparency values matched an independent source decode in the staged pack. A single held pose per facing is intentional. None of these actors enters combat.

| Guided goal | Source actor | Appearance |
| --- | ---: | --- |
| `i.battle.road` | 0 | Soldier at the survivor stop |
| `i.rescue.home` | 33 | Father who opens the reunion |
| `i.city.home` | 65 | Boy's mother |
| `i.ship` | 51 | Armored Gohan, the speaker here |
| `i.rage` | 63 | Krillin in Namek armor |
| `i.detour.sail`, `i.detour.sue` | 7, 8 | Separate recipients who share one child design |
| `i.detour.lab` | 13 | Capsule worker |
| `i.detour.pet` | 106 | Elder |
| `i.detour.nest` | 82 | Mother at the nest |
| `i.detour.west` | 69 | Namekian villager |
| `i.detour.east`, `i.detour.north` | 72 | Namekian child in two rooms |

The completed revision 3 Windows route produced 30 marker draws at all 13 goals. The actor ID, room, stage and visible frame matched for each observation. Five further draws showed the spirit guide on sheet 1004. The afterlife checkpoint and revival each showed Kami on 1057 twice. These are simulation draw commands. They do not confirm final screen composition.

The spirit guide uses existing actor 4. The original squirrel at the landing location supplies a position for a combat tutorial against a native opponent. That adaptation remains explicit. The underlying art review supplies reference material for each of the 61 remaining IDs without a dedicated sheet. The reference images do not add ambient map populations, reproduce original cutscenes, or establish visual approval.
