# R7 · Legacy II pickups and Journal locations

The [source audit](../tools/audit/r7_second.py) resolved all **81 pickup
records, 50 item definitions and 52 original Windows Journal stops** against
the supported US Legacy II image and the local maps. The counts describe
different things. Only 59 pickup records are distinct fixed positions with
their own award event. Four share collection flags and 18 start hidden.

This is static evidence. The audit follows addresses, predicates, inventory
calls and installed collision. It cannot tell whether a player has collected
an item. See the separate [Windows Journal test](../tests/r7_journal.py) for
controller inputs and save checks.

## Pickups and stat changes

| ALFE placement | Count | Interpretation |
| --- | ---: | --- |
| Stat items at fixed positions | 26 | Each pickup event writes its own flag. Two more events in trigger zones complete the range 244–271. |
| Field capsules | 22 | A distinct collection flag per event. Three NPC awards complete the set of 25. |
| Alternate capsule records | 4 | The callbacks return immediately. Each position shares the verified award's flag. |
| Dragon Balls | 6 | Items 29–31 and 33–35. Class 44 gives the fourth in area 46. |
| Study book | 1 | Item 37 sets flag 4 in area 20. |
| Trophies | 4 | Items 46–49 write separate guest prerequisites. |
| Hidden fish records | 16 | Initialized at the origin with a false placement condition. |
| Hidden stat records | 2 | Enemy callbacks in areas 172 and 322 reference these by room slot. |

The [item audit](../tools/audit/r7_second_items.py) checks the flags,
conditions and handlers in the original image. The private
`stat-locations.csv` gives the 26 positions and two trigger midpoints in
flag order. In area 103 trigger 5 awards item 2 and sets 265. In area 119
trigger 1 awards item 9 and sets 263. Both use step 1 to give the item and
step 3 to save the flag. Flag 243 is a shared explanation.

| Attribute | +1 item | +3 item | +5 item | Fixed awards including triggers |
| --- | ---: | ---: | ---: | ---: |
| Strength | 2 | 3 | 4 | 12 |
| Power | 5 | 6 | 7 | 7 |
| Endurance | 8 | 9 | 10 | 9 |

The three source use routines add the selected amount in units of 1/256
and clamp the attribute to 100. These values describe use of the item.
Receipt of the item alone does not change the attribute. The Windows
sparring prizes use the [R6 progression rules](R6_JOURNAL.md), with
flexible points and party XP. The other source stat pickups are a
location register. This audit adds no Windows stat awards.

### Enemy drop references

The 117 enemy placements with a call to native 127 use five shared
callbacks. The function at `0xABD6` passes an index to `0xC718`,
which checks the local pickup count and reads the room's array. A zero
operand means slot zero. Resolving this indirection found the following.

- 111 placements address a fish record in 15 rooms.
- Cooler in 172 addresses item 7. Enemy class 11 in 322 addresses item
  4, whose pickup event writes 190. These are both +5 items.
- In room 102, class 9 uses slot 0, the capsule for 224. The fish
  record is slot 2. In room 316 three class 10 placements target slot
  0 in an empty array. Neither case contributes an additional fish or
  a new capsule identity to the audit.

Native 87 has a separate direct fish drop site. A contact in area 265
checks item 43 and removes three at a time. Counting a static call does
not establish that its branch ran or that a player took the drop.

## Coverage of the 50 definitions

The audit checks the 56-byte records at `0x6ADE24`, including capacities,
field and use callbacks, then joins the [R3 event graph](R3_EVENTS.md).
It covers 376 event lists and 477 inline programs. There are 77 item
count calls, 37 direct grants, 20 single and two counted removals,
179 calls to native 87, 14 to 92 and five to 127. Multiple NPCs, enemies
or switch placements can share one call.

| IDs | Family |
| --- | --- |
| 0–1 | Restoration and the completed capsule collection |
| 2–10 | Three stat families in three sizes |
| 11–16 | Health and energy restoration |
| 17–21 | Capsule count, music, food, newspaper and recovery |
| 22–28 | Scouter chain, access cards and rescue group |
| 29–35 | Seven Dragon Balls |
| 36–41 | Keys, book, rune and access cards |
| 42–45 | Autograph, fish, bait and radar |
| 46–49 | Four trophies |

Three definitions have no pickup or literal inventory reference in the
checked programs. Item 25 is a second part definition. The scouter chain
uses 24. Item 28 has capacity seven, while the rescue script counts seven
flags. Item 38 is a rune. They remain distinct in the private report.
These findings do not exclude a direct engine reference outside the
checked calls.

## Original 52 stops

The [Journal table](../engine/crates/wf-core/src/legacy/optional.rs) has
43 matching source anchors and nine adaptations in 40 rooms. The
32 later Memories outings have [separate evidence](R3_II.md).

| Receipt | ALFE contact and area | Result |
| --- | --- | --- |
| 206, 1 | Actor 41 in 149 | Same interaction at two positions on opposite sides of flag 151. Count exactly 25 before removal and award item 1. |
| 33, 218 | Actors 72 and 22 in 65 | Receive the autograph and exchange it for one capsule. |
| 134, 56, 219 | Actor 99 in 279 and actor 101 in 80 | Request bait, get it, then return to the angler. |
| 221 | Actor 86 in 120 | Source appearance requires both 221 and 196 clear. The Windows Journal keeps the visit available after the ending to prevent a permanent miss. |
| Other 22 of 218–242 | Physical item 17 records | The four alternate → award area pairs are 273 → 275 for 225, 179 → 190 for 227, 308 → 310 for 234 and 271 → 286 for 235. |
| 211, 298 | Actor 111 in 145 and 166 | Start and review are distinct contacts using the same event. The count has separate branches for six and seven. |
| 291–297 | Actor 95 in 261, 89, 96, 55, 311, 213 and 30 | Each rescue has a matching conditional passenger in 169 until flag 299. |
| 302, 303, 305, 306 | Areas 292, 174, 110 and 232 | Gohan, Piccolo, Future Trunks and Vegeta each have a level-50 path. |

The original ship in 169 needs 298 set and 300 clear. It moves to 170
and sets 299 and 300. The return checks 300 and leads back to 169.
An area 166 script clears 300. The audit verifies doors both ways
between 166 and 169 and along 170 → 171 → 172 → 173 → 174. This places
Cooler on the route to Piccolo's trophy. The Windows guided trip has
its own ordering rules.

### The nine adaptations

| Receipt | Source or adaptation |
| --- | --- |
| 212 | Yamcha, class 106, sprite 156, sheet 1356. The source awards item 6, +3 power. |
| 213 | Krillin, class 64, sprite 76, sheet 1276. The source awards item 3, +3 strength. |
| 214 | Tien, class 98, sprite 121, sheet 1321. The source awards item 9, +3 endurance. |
| 400–404 | Five Windows guest bouts at the ring, with local receipt numbers. |
| 196 | The adapted finale in area 67. The declared position (432, 984) is inside the original scene trigger. Collision places the accessible marker at (432, 1016) inside the level-50 gate. |

All three original ring entries use zone (104, 232)–(161, 289).
The Windows marker uses the waiting actor at (128, 136). The original
opponent spawns at (128, 140). The audit joins the source profile,
speaker, class, sprite and [Windows match](../engine/crates/wf-app/src/story/ring.rs).

The four trophy sources and the Cell victory script each test the other
four prerequisites. All five invoke 79 and 80 on guest slot 5. When
item 48 is last, the Trunks callback omits the intervening call to
98 with arguments 5 and 40. The function caps its target at 50 and
skips its updates when the current value already meets the target.
The Windows guest uses one progression rule for all trophy orders.

Collision is a separate check from matching source anchors. The audit
mirrors the [landing search](../engine/crates/wf-core/src/legacy/install.rs)
on installed walk grids. It adjusts 40 of the 52 declared markers.
Stops 220 and 237 use a 56-pixel approach. The other 50 use 72 pixels.
The private report retains both the requested position and the safe one.

## Reproduce

Use the supported standalone US image, installed maps and era artwork.
From the repository root set `WF_R7_ALFE` to the private image path.

~~~powershell
python -B -m tools.audit.r7_second $env:WF_R7_ALFE
python -B -m unittest -v tests.test_r7_second
~~~

The command writes a fresh `report.json` and `stat-locations.csv` under
the ignored `checks/r7/` folder. The [tests](../tests/test_r7_second.py)
include five synthetic checks and one image-backed test. The latter
skips when the environment variable is absent.
