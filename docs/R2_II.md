# R2 · Legacy II field routes and map changes

The 32 travel records that needed follow-up now have three outcomes. Thirty
have a separate working crossing. One shares a threshold with a direct exit.
One would cross timelines outside the story and stays unavailable as a field
shortcut. The [readiness check](R2.md) compares all 32 original row IDs with
the installed graph and the Windows run.

## Map selection

The original inventory counted only the first pointer in each area's scene
list. Reading the count at offset 2 and the full list at offset 44 resolves
all 336 layout headers across 327 areas. Areas 7, 8, 9, 11, 12, 13, 15, 19
and 103 each have two layouts. The flight map at 176 remains separate from
the walking maps.

All nine selectors read flag 68. The training event in area 7 requires flag
66 and an unset flag 68, then sets 68 in step eight. The Windows campaign
uses completion of `ii.training.end` for the same change. The earlier map
stays active during the future sequence. The game keeps its stable room and
save identifiers and switches the map, atlas and collision together. On an
older installation without those maps it falls back to the original art.
Reimport the travel pack to enable the nine `l2_NNN_late` maps. The R2
readiness check requires the updated installation.

The second layouts have 20 direct exit records. Eighteen repeat primary
records exactly. Area 7 adds a door to 16 and a wider east door to 8. The
upper part of the east opening reaches the second arrival, while the lower
part retains the sliding edge. Both changes are gated by the time skip.

The walk and projectile masks change only in 103. The original exit records
still refer to the southern row at y=984. The later ground ends at y=824.
The Windows version moves the 103 ↔ 104 crossing to that row on the late
map and checks the entire 16 × 8 landing footprint. The return and the
northern exit both remain reachable from there.

## Passage decisions

| Source areas | Player-facing behavior |
| --- | --- |
| 1 → 19 | The two Pepper Town visits retain the guided time travel sequence. Neither offers this shortcut or a trip to Gohan's house. |
| 7 ↔ 16 | The second layout supplies the missing entrance. Walk back out through 16's original exit. |
| 10 ↔ 11 | Both directions use the foot of the steps at y=144. The source doorway at the top sat on four isolated walkable footprints. Players still pass the Gohan gate in 8 first. |
| 13 → 22, 28 → 31 | Take Vegeta through the road. At the cave, pick Goku from Party. In a temporary II room, the change keeps the same footprint. Rest still returns to a save pad. |
| 52 ↔ 57 | An added path from 54 and back opens after `ii.return`. |
| 64 and 68 | Seven original entrances open after `ii.city`. The two apartment stairways in 78 and 86 have short steps across the blocked rows in both directions. |
| 103 → 102 | Travel record 220 exactly repeats direct record 218 on both layouts. The player sees one exit. |
| 142, 143 and 144 | After `ii.evacuate`, use the added path between 141 and 142. A short link joins 143 to 144, whose existing exit returns to 142. |
| 167 | After `ii.gero`, an added entrance from 165 leads to the existing one-way exits to 145 and 149. |
| 298 ↔ 299 | A short flight after `ii.absorb17` connects the island to the scripted flight chain while Vegeta’s wall in 310 is still present. No early access to the ball in 306. |
| 299 ↔ 300 ↔ 301 ↔ 305 and 309 ↔ 312 | After `ii.absorb17`, use the island flight pads in either direction. These eight flights are separate from the 655 walking records. |
| 315 | A short flight joins the south bank by the Highlands pad to the north bank leading to 317. It requires `ii.broadcast`. |

The native area-object loop calls the condition routine at image offset
`0x3f06` from `0xc332`. A zero condition returns true. The seven West City
doors each have a matching return, surrounding interaction bounds and the
same script call types. The eighth zero-tagged walking exit is the repeated
edge in 103. Flight uses a separate object type. The converter and audit
keep these distinctions. The campaign's city milestone and added paths are
intentional adaptations. They award no quest credit.

## Island flights and remaining scenes

The four pairs of island pads have a movement call, a scene transfer and
a second movement call. The intermediate transfer can place the character
offscreen. Each campaign link uses the final position inside the return
pad. The source check compares all eight script destinations with Windows
arrivals. These branches return through their existing shore. They do not
provide a way past the story battles.

The inventory also has 17 layouts reached by source scene calls with no
ordinary door record. These are areas 2, 3, 5, 6, 21, 53, 69–76, 168,
297 and 303. Their installed maps and source scene destinations are checked
individually. The report classifies them as alternate scenes. R2 makes no
claim that their original events or actors play in the campaign. Event
dispatch and encounter behavior need separate review.

## Shared trophy gate

The early visit to area 272 requires Piccolo. Gohan cannot qualify there
during that visit. Areas 272 and 288 share opening flag 282. Bring Gohan
at level 50 to the later entrance in 288. The gate test checks the opening
after saving at a legal pad and loading, including its effect in 272.
The postgame route walks 288 → 289 → 290 → 291 → 292 and back through 288.
The earlier variant stays out of that return path.

## Reading the checks

The mounted graph uses 653 of the 655 primary travel records. The Windows
test stages 677 thresholds separately from the walks. Starting with 56
Revisit pads, it reaches 296 rooms with 655 distinct button crossings and
15 local actions. Each new walk starts at a pad, a prior arrival or a local
action. This test uses a cleared campaign and cloned states. Story checks
separately test access on either side of each milestone and load all nine
layouts before and after training. The uninterrupted campaign belongs to
[8H](PRE_8H_REPAIR_PLAN.md). The [first-visit checks](R2_II_FIRST.md)
independently walk from earned campaign pads on both itineraries.

Each of the 327 primary area records and its map header has the same
evidence category. The nine secondary headers are checked separately.

| Primary areas | Evidence |
| --- | --- |
| 60 guided | Matching room numbers and measured visits for all 83 objectives. A detour with the same objective active does not count. |
| 239 additional walked | The room was the origin or destination of a recorded walk. This count excludes guided rooms. |
| 10 earlier layouts | Both campaigns reached them from an earned pad. The selector checks below also stage the last approach. |
| 17 scripted | A verified scene call and installed layout. See the scope of the script checks above. |
| 1 Flight | Area 176 has 14 flight objects and 13 script controls. The campaign uses its Flight menu. All 250 temporary rooms were tested for a safe return to a save pad. |

Area 7 has both a guided time machine and a separate present-day street.
The table counts that source area once, under the guided category.

## Earlier layouts

The ten earlier rooms cannot be selected after the credits. Each row below
identifies the selector, the tested approach and the milestone that changes
the destination. The tests use cloned states to walk the final approach,
activate the door, check the landing footprint and confirm a usable return
marker. The separate controller itineraries record pad-to-room paths
for all ten before the replacement conditions take effect.

| Original flag | Earlier approach | Tested during | After the change |
| --- | --- | --- | --- |
| 129 | 67 → 131, 134 → 135, 135 → 136 | `ii.gravity` | `ii.union` redirects the outside entrances to 122, 123 and 124. The link between 135 and 136 is internal. |
| 77 | 145 → 164 | `ii.gravity` | `ii.gero` selects 166. |
| 113 | 243 → 245 and 246 → 247 | `ii.trail` | Completing `ii.trail` selects 253 and 252. The approach opens after `ii.cliff`, so the original branches are available during the chase. |
| 126 | 218 → 248 | `ii.wake` | `ii.pod` selects 249. |
| 138 and 140 | 255 → 256, then 256 or 258 → 257 | `ii.blueprints` | The blueprint hand-in selects 258 from 255 and 259 from either basement entrance. |
| 136 | 271 → 272 and 285 → 284 | `ii.imperfect` | Completing `ii.imperfect` selects 288 and 287. The trophy return from 289 goes to 288. |

The original scripts set 138 in area 256 and 140 in area 257. The earlier
campaign mapping closed 255 → 256 when the basement first became available.
The corrected route keeps the earlier rooms available during the blueprint
objective. The test checks the lock before that objective and starts at the
pad in 256. It follows 256 → 255 → 256 → 257 → 258 → 257 → 258 → 255 without
resetting position or advancing the objective, then checks the replacement
doors after the hand-in. The dream test separately walks the one-way door
from 8 to 14 before the route changes to 9.

Use the commands in [R2](R2.md). The private readiness report stores the
source checks and the list of walked follow-up rows under `fields.variants`,
and records individual walks and origins under `fields.second`. Each primary
area and layout records the matched evidence under `field_proof`.
