# R2 · Legacy I exploration

The local Legacy I pack supplies field positions, collision and source records. The Trilogy route supplies the story state, Revisit destinations and the short flights needed to cross gaps. Run the Windows `third_test::play_third` probe with output capture disabled and no `WF_THIRD_TEST_SLOT` override to collect both the earlier story checks and the postgame field walks.

## Field rules

- The three added exits and nine scene crossings still require their guided outcomes. Quest 33's fourth exit definition has reversed horizontal limits and the same destination as its direct warp. Installation now checks that both facts hold. The fruit pickup remains the approach to the working crossing.
- The 112 obstacles are breakable once per campaign. Strike with X beside one. S+X selects a field interaction where an objective or save pad would otherwise take priority. A nearby door has priority over a breakable. The game records the field and position in the save ledger. Breaking an object restores its original walk mask, including any underlying boundary. Combat and reserved landing strips retain their previous clearance. The four visual types use small, locally drawn markers. Object groups have no verified reward meaning, so breaking one awards no XP.
- Each of the 200 valid Snake Way damage regions affects the walker once on entry to a contiguous patch. Damage stops at one HP. The mandatory approaches to the palace and summit cross damage regions. The game reserves a four-pixel margin around the route from landing to objective and around travel anchors. Four recovery regions use their signed source values up to the current maximum. Loading a field starts a fresh contact. Four more damage rectangles have reversed vertical limits and no interior. The importer rejects unexpected values or inversions.
- The first page appears when the player's full 16 × 8 footprint is inside a reading region. When **A+X Inspect** appears, hold A and press X on the default Windows keyboard (GBA L+A). Press X for each page. Z cancels without consuming the call. The separate shortcut keeps doors, breakables, save pads and objective hand-ins available in overlapping regions.

## Conversations and notices

After installing Legacy I, set `$legacyI` to the local standalone US image and run the following from the repository root.

```powershell
python -B -m tools.audit.r2_readings $legacyI --install
python -B -m tools.audit.r2_readings $legacyI
python -B -m unittest discover -s tests -p 'test_audit_r2_first.py'
```

The first command writes the private `userdata/content/legacy-one/field-notes.json` only if absent. The second independently reads the cartridge, compares every page and reports the result without printing text. The importer checks the input revision, area, zone index, trigger type, mode and bounds. Windows checks the sidecar digest and matches the original zone record before accepting any pages. Map files and save fingerprints stay unchanged. Older installations without that file use authored hints and remain unverified for source text.

The 47 event regions reference 43 distinct conversation and entry pairs. The source comparison covers 71 spoken rows from each entry to its first silent boundary, counting repeated calls. It also checks that no call is the direct condition of an `after_talk` task. The remaining 12 regions in 9, 10, 21 and 29 each point to a single string. Together these 83 inputs make 100 pages on the Windows display. Reading never advances quests, pays out a reward or opens the next map.

| Area | Conversation and entry | Source rows | Boundary and continuation | Scope |
| --- | --- | --- | --- | --- |
| Multiple | 0, various | 1–4 | Back to the same entry | 42 separate regions |
| 10 | 44, 0 | 3 | 3 → 3 | Check-in |
| 12 | 25, 10 | 2 | 12 → 12 | Spirit guide |
| 22 | 43, 29 | 3 | 32 → 32 | Battle road |
| 28 | 43, 33 | 6 | 39 → 40 | Temple. Entry 40 stays in area 40. |
| 40 | 43, 40 | 5 | 45 → 45 | Final call |

The US zone dispatcher at file offset `0x6118` checks the movement mask and full footprint. The event handler at `0x61B0` copies the entry to a temporary value before starting the conversation. The message handler at `0x61D0` reads the string pointer at record offset 16. Both call the removal routine at `0x60A0` when they finish. Area setup at `0x4F56` clears and repopulates the list. The continuation byte therefore does not permanently suppress an event or start a later conversation in another room. All 59 calls disappear after their final confirmation and return when the area reloads.

The 29 ground and 29 dual-mode calls are available on foot. Area 31's single airborne call uses the east short-flight landing at (680, 200). Trilogy adapts the original modal interruption to a nonblocking first page and explicit confirmation. The exact landing also permits inspection after walking back onto it. Free flight, original typography and exact frame timing are outside this comparison.

## Evidence and limits

The story probe checks the seven changed rectangles on disposable copies of the relevant before and after states. It checks the crater restriction, the Other World Revisit list and the lack of a body-swap escape.

The postgame probe selects each of 42 fields through Revisit and walks off and back to each pad. Each exit walk starts on a verified pad or a landing reached earlier in the same run. A cloned session follows the live walk mask with directional button presses, selects the threshold and activates it. The destination check covers the hero position, camera, facing, leader, form, 16 × 8 feet, an adjacent step, availability of Rest / save and unchanged quests. The required 131 crossings comprise 95 source zones, three added exits, nine scene crossings and both directions of twelve short flights.

Four same-field flights reconnect a riverbank in area 5 and three isolated temple ledges in area 28. They require the bridge crossing and third plant respectively. The audit checks both directions of every flight and the complete 16 × 8 path against the imported flight mask. In area 5 a separate traversal walks from the pad and breaks objects 3, 5 and 7 in sequence before launching. It lands, walks to object 17 and breaks it. The return flight is also tested from that landing. The other flights require no cleared obstacles.

The effects probe enters each of six representative health regions twice with a controlled injury. It checks exact HP and idle contact after a snapshot restore. Only active contacts add a tagged extension to Trilogy snapshots. Classic snapshots and the manual slot format stay unchanged. The probe also approaches one solid obstacle by walking, breaks it and checks clearance after a save round trip and re-entry. An additional sweep struck all 112 obstacles with input and checked the four affected walk tiles and unchanged XP after breaking and reloading. It verified all 204 active health rows on walkable, unshadowed feet. Eight damage rows also have protected feet at seven distinct positions. Four inverted rectangles have no interior. The sweep stages individual contacts on the mounted maps. It does not require walking from the start of the chapter to each tile.

`tools/audit/r2_first.py` rejects incomplete walk logs, repeated crossings, unexpected destinations and starts disconnected from the previous landings. It joins the measured rows to the active source keys. The original inventory stays intact. Postgame access does not establish every earlier story state, leader or form.

The separate inspection probe stages walkable feet inside each of the 59 regions, cancels once, then advances through every page with controller inputs. It checks unchanged quest and event ledgers, consumption after a snapshot restore and availability after map reload. Multi-row calls also exercise a manual save round trip at the pad. The audit matches each `R2 noteI` coordinate against the source rectangle, row count and installed page count. With the Legacy I story inventory supplied, it also checks the first silent boundary and continuation against every event call. A staged interaction establishes the action at the destination. Reaching the location in every earlier chapter remains a separate check.

A cardinal flood from verified pads and landings checks connectivity on the mounted walk mask for 383 contacts, including 112 strikes, 59 readings, 204 HP contacts and eight protected positions. The trace records the origin, number of eight-pixel steps and final foot position. The audit requires each route to use a previously reached origin and end at the exact position of the tested action. It rejects missing records, duplicate rows, and impossible step counts.

The terrain probe checks every obstacle and HP row against the mounted collision map. For each obstacle it searches the full strike radius for legal feet with no competing travel action. It retries neighboring obstacles as the room clears, stages a strike with S+X and checks the four underlying walk tiles immediately and after a map reload. The separate manual save check uses one obstacle in area 2.

For HP rows the probe scans every possible foot center until it has found an active contact and, for damage patches, a protected contact or exhausted that rectangle. It stages the walker at those positions with seven HP missing and verifies the clamped change and lack of repeats. The four reversed rectangles have no interior. The first HP row containing the foot center takes priority. Both the probe and audit reject active contact positions covered by an earlier row, including rows with equal damage. The audit leaves any other row without a legal contact open for review. These are staged interactions on a cleared slot. They do not prove an uninterrupted walk from a pad or the same access earlier in the story.
