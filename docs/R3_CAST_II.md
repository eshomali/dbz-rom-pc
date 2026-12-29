# R3 · Legacy II field objects

The [source field test](../tests/source_cast_two.py) runs the original US game in a private mGBA process. It plays the training route from reset to the first flight. It then restores that approach repeatedly, staging the destination and the relevant flags, leader, XP or carried items in temporary RAM. No generated observations are installed in a campaign. A staged visit can include a deliberately impossible combination of flags.

## Observed in the original runtime

Across 327 areas, 1,024 loads compare entries in the live actor and control arrays with source records. The observer checks the fixed or walking actor's template pointer, an opponent's combat callback record, an auxiliary object's source pointer or a trigger's rectangle and handler. Triggers on the same rectangle also have to match their command, script or destination. An earlier rectangle-only comparison included an unrelated direct exit in area 103. Checking the destination record resolved it.

| Type | Placements | Active observations | Absent observations |
| --- | ---: | ---: | ---: |
| Fixed NPC | 245 | 763 | 698 |
| Walking NPC | 197 | 636 | 334 |
| Enemy | 666 | 1,697 | 248 |
| Conditional control | 447 | 1,301 | 884 |
| Auxiliary object | 348 | 1,093 | 181 |
| **Total** | **1,903** | **5,490** | **2,345** |

All 598 variable placements were seen both present and absent. Another 1,266 have a constant enabling condition. The remaining 39 are disabled on entry by their original condition. The observer requires their absence on load. A script could still introduce an actor later.

The cases include the 19 display-linked level tests at the minimum, one level below and, where attainable, one level above. Equality at the original minimum matters. Opcode 14 accepts equality and opcode 13 compares strictly above the encoded lower bound. An additional 18 cases send an automatic layout request for nine areas with story flag 68 clear and set. All nine selected the earlier and later layouts correctly. The observer found all 18 earlier and 20 later direct exit records, including the two additional entrances.

## Windows comparison

The [Windows visits](R2_II_FIRST.md) cover the guided maps and connecting fields. The [R3 story checks](R3.md) compare the live marker to the objective, leader and roster before confirmation, after it and after a legal return. The Windows campaign uses guided encounters and the Journal. It does not instantiate the entire original ambient cast and control array. A source record passing this test establishes its original spawn condition. It cannot establish that every character has a matching Windows model, behavior, animation or conversation. The 81 source pickups belong to the separate item inventory.

Run this from the project root with the original US image, installed packs and a local mGBA core. The optional `--details` output contains private structural observations.

```powershell
python -B -m tests.source_cast_two $legacyII
```
