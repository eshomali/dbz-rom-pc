# R7 · Legacy I items and side trips

The US image has **234 field actors at 232 positions in 22 rooms**. In disposable cartridge sessions, 210 pickups worked directly and 23 more worked after breaking cover. The last actor, an herb in room 14, remained behind its obstacle. All 234 matched the imported placement records.

The Windows campaign reads all 234 placements from the local import. Hold **S** and press **Z** (controller **R+B**) in a regular Legacy I field to open the satchel. Up and Down select a nearby pickup or a carried supply. **X** (A) confirms and **Z** (B) closes. Stand near the colored marker and use **S+X** to break cover before taking a hidden item. A separate satchel command keeps normal doors, quest confirmations and save pads accessible.

The three herbs share six spaces. An herb restores one quarter of maximum HP. A Senzu Bean restores full HP and occupies one of three spaces. At full health the bag stays intact. A full stack leaves a field pickup available. Flight orbs restore 5, 10 or 20 EP in this engine. The satchel uses the Trilogy save ledger and leaves Classic inventory and shop quantities alone. An older slot starts with an empty satchel. Completed objectives keep their receipts and do not pay again.

Taking an item hides it for the visit, including after a same-room reload. Flight orbs can also recharge after 900 campaign frames. Returning from another room replenishes supplies. Broken cover stays gone. In room 14, Windows deliberately allows the obstacle strike and the herb pickup. The cartridge control below could not remove that obstacle.

## Reproduce the checks

Set `$legacyI` to the standalone US image. Set `$log` to one complete passing Windows run with Full, Direct and the postgame returns. The check passed against the R6 stock campaign log and the new R7 Windows gameplay log. Omitting `--log` gives no Windows credit. The audit requires the locally imported content folder. The cartridge runs use the local mGBA libretro core and accept `--core`.

```powershell
python -B -m unittest tests.test_r7_first tests.test_r7_forage
python -B -m tools.audit.r7_first $legacyI --log $log
python -B -m tests.r7_first_source $legacyI
python -B -m tests.source_one $legacyI
python -B -m tests.source_optional_one $legacyI
python -B -m tests.source_quests_one $legacyI
```

The [item audit](../tools/audit/r7_first.py) and [cartridge test](../tests/r7_first_source.py) print counts by default. Keep `--details` results private. The item audit joins each field row to its room, local index and obstacle index. A separate quest list records the related Windows objective and its hand-in. The cartridge report adds the direction, initial distance, blast attempts and interaction attempts for each accepted pickup.

## Windows pickup sweep

Use a release test executable for `$observer` and an isolated copy of an earned Direct West City slot under `checks` for `$earnedWestCity`. The [runner](../tests/r7_forage.py) makes its own additional copy. The fresh branch covers all scripted consumables.

```powershell
python -B -m tests.r7_forage $observer $earnedWestCity --fresh
```

All **234 Windows pickups** passed through directional movement, the satchel and confirmation, with the correct variant and unchanged quest receipts and XP. Each trial starts from a separate copy of a room at a reached pad or door landing. The travel probe covers 42 pads and 143 exits. Its obstacle probes place the player at collision-checked strike positions and use the actual strike command. This is a set of isolated approaches, separate from the uninterrupted story playthrough. All 24 covered items remained hidden until the obstacle strikes. The two stacks both required their top refill before the lower item.

The import supplies the coordinates. The Windows footprint needs two adjacent walkable cells. From the pads and landings, 203 rows are within reach at the original coordinates. The other 31 move to the nearest free bank, allowing one pixel of walking tolerance. The Python check independently decodes the collision grids, recalculates every destination, checks each approach against the observed pads and door arrivals and requires an actual strike for every covered item.

Six cases round-trip the open menu through a snapshot, then the closed state through the slot codec, including the room 14 herb and both lower stack entries. Return visits to room 2 fill both stacks through collection. The tests verify refusal at capacity, use and retry. Injury and depleted EP are controlled in disposable branches to check the exact healing amounts and all three refills. The fresh campaign reaches three herbs and three beans, exercising the final bean at capacity. A pre-satchel Direct save instead receives the deferred laboratory bean after returning from West City.

The startup check boots Classic and a fresh Trilogy profile. For the latter, the observer removes all 42 pickup tables from a private in-memory copy to simulate an older template. The campaign still starts and has no field supplies. A partial table set or a changed item census fails installation. The test leaves the on-disk import and save identity untouched.

## Cartridge field behavior

| Legacy I ID | Rows | Collected | Original effect |
| --- | ---: | ---: | --- |
| 11, 12, 13 | 30, 38, 26 | 30, 37, 26 | Three herb graphics and one pickup message. Shared limit six. Use restores one quarter of maximum HP rounded down, capped at maximum. |
| 19 | 6 | 6 | Senzu Bean. Limit three. Use restores full HP. |
| 31, 32, 33 | 23, 70, 41 | 23, 70, 41 | Three flight refills of 5, 10 and 20, capped at the gauge maximum. No inventory entry or item message. |

The US room table at file offset `0x1CA09C` leads to the static item and obstacle lists. The room loader builds their actors at calls `0x2074` and `0x2094`. The descriptor table at `0x5C224C` has 24-byte entries. Fields at +12 and +16 select pickup and use. The popup table starts at `0x5C2FB8`. Calls at `0xD0AC` and `0x4A80` share the capacity test at `0x926` for field pickups and scripted grants. Both healing handlers reject use at full health. The healing fractions, shared herb cap and three distinct flight amounts come from code inspection.

The [staged test](../tests/r7_first_source.py) plays from power-on to the first house door. For each trial it restores that point, redirects the volatile door trigger and changes its landing coordinates. It leaves inventory, level, HP, XP and quest state alone. The cartridge loads the room. Buttons turn the player, fire B when needed and interact with A. The test checks the exact source actor and the corresponding inventory change and popup or countdown. It also checks unchanged XP. This tests the interaction at each location. It does not demonstrate walking to each location in order.

- Two positions have two actors. Room 30 index 13 gives flight before index 3 gives a bean. Room 31 index 7 gives flight before index 1 gives an herb. Collapsing either pair by coordinates loses a reward.
- Twenty-four positions share obstacle coordinates. For 23 of them B blasts removed the cover and A collected the item. The US B dispatcher at `0x2F12` rejects rooms 13 and 14. The remaining room 14 test confirmed the obstacle and herb both survived B and close A. This is a blocked control case. No claim is made about every possible alternate technique.
- Re-entering room 2 restored its ordinary supplies. Repeating the same herb reached six. Starting with two earned beans, the next bean reached three. Both full-bag attempts showed the matching refusal and left the actor in place.
- For each flight variant, R and directional movement spent three units, landing and collecting restored the starter gauge from three to six, and the actor stayed inactive through 900 more ticks. It became available one update later with the player clear of its footprint. The second pickup worked with a full gauge. These tests cover the capped starter effect.

## All 29 referenced IDs

The field rows use seven IDs. The remaining 22 IDs are unique quest objects. Twenty-one have a spawn task. The first capsule comes from an award. The audit checks the source task and action arguments against the import, all eight delivery dialogue references against the objective index, and the active Rust route anchors. IDs 8–10, 17 and 20 have descriptors but no placement, quest spawn or grant in this inventory. Exit references 34–37 are scenery. They are excluded.

| IDs | Source | Windows representation |
| --- | --- | --- |
| 0–4 | q17 flowers, q18 group delivery | Five pickups and one Sue hand-in. The original also accepts a single flower. |
| 5–7 | q07 stones, q08–10 placement slots | Three pickups and the bridge crossing with optional individual placement receipts. |
| 14–16 | q53 saplings and three placement slots | Three ordered tree and planting pairs. |
| 18 | q33 fruit | A story interaction with a popup, no permanent bag increment. |
| 21, 22 | q41 award, q42 delivery, q43 pickup and delivery | City rescue, loose capsule and laboratory confirmation with individual receipts. |
| 23–25 | q54 relics, q55 seals | Three relic objectives and three seal objectives. |
| 26, 27 | q06 egg, q16 toy boat | Separate pickup and return objectives for each. |
| 28–30 | q00–02 magazines | Three pickups and a combined return with individual receipts. |

The eight scripted grants are four beans (q00, q01, q39, q43), three herbs (q02, q11, q38) and capsule 21 (q41). On Windows, the island hand-in awards one herb and two beans, the bridge awards one herb, revival awards one of each, and the laboratory awards one bean. The city rescue records the first capsule once through its existing story receipt. Each confirmation previews the available capacity. A full stack skips excess gifts and the story still progresses. Neither a repeat visit nor using a supply reopens the hand-in.

## Side trips and XP

The existing [Windows receipt checks](R3_I.md) cover all 83 Legacy I objectives on both timelines. The R7 audit also checks all 20 steps of the seven side chains, their order and a single 125 Z payment at the end of each chain. Toy boat, Flowers for Sue and Missing cat finish before the crater on both timelines. Nest rescue, Lost capsules, Shelter check and Evacuation complete during Full and return in Direct postgame.

| Case | Cartridge evidence | Windows evidence |
| --- | --- | --- |
| Egg | Leaving and returning with the egg pays 350 XP once. | Pickup gives zero. Early and postgame returns each pay 5 XP once on their respective journeys. |
| Tien, Chiaotzu, Yamcha, Puar | First meetings give 500 XP each. Four cold runs cover the opening, with staged checks of both later meeting orders. | Four first meetings give 7 XP each. Reload checks cover the unpaid and confirmed states. The warning and lesson grant zero. |
| Snake Way | The escape reaches q73 without the fight payment. The separate combat control uses staged high XP and verifies q26 gives 3,500 XP once. | Fighting pays 50 XP. Escape pays zero immediately and adds the 50 at the fruit event. Both branches converge after the fruit. |

The earlier [delivery controls](R3_DELIVERY_I.md) describe alternate hand-in orders.
