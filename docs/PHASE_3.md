# Phase 3 · Shared campaign rules

## XP and growth

The [curve](../engine/crates/wf-core/src/progression/curve.rs) is selected by the loaded campaign. Standalone battle presets, cartridge imports and Classic keep the 50–200 scale and the original per-level growth rolls. Trilogy uses levels 1–200. The active player, fusion components, scripted level floors, shop, equipment checks, Status and the HUD consult the same curve. Installing a malformed or non-increasing base table fails before play.

The first tuning pass uses a cost of `10 × current level` to advance through level 60. Later levels preserve each original XP difference. Total XP is continuous and saturates at the final threshold. Costs are provisional until the earlier encounters exist.

| Level | Cumulative Trilogy XP | Points granted so far, including creation |
| --- | ---: | ---: |
| 1 | 0 | 1 |
| 15 | 1,050 | 6 |
| 30 | 4,350 | 11 |
| 45 | 9,900 | 16 |
| 60 | 17,700 | 21 |
| 200 | 50,425,727 with the tested base | 441 |

Through level 60, HP and EP rise from roughly a third of each character's reference values to the full amounts. Speed stays fixed. Strength, power and endurance each reserve seven points from their targets. One point at creation and one at every third level supply those 21 points. An even split reaches all three reference stats. A player who specializes keeps that choice. Level changes apply only the scheduled difference to the current build. From 61 onward, each level uses the fighter's original growth rolls and grants three points.

These are per-character tuning references. The opening level of a particular Classic character can differ from 60. A fighter’s later entry in the story needs its own encounter check.

The [curve tests](../engine/crates/wf-core/src/progression/curve/tests.rs) check all 200 thresholds, progress at the cap, invalid tables, overflow, early allocations and equivalent multilevel grants. The Windows test build includes the core test suite.

## Try the handoff

Launch **Play Trilogy Lab.exe** and choose **Quick start** for an empty slot. **X** is the default confirm button. The [two-room guide](PHASE_2.md) covers saving, recovery and both Continue paths.

| Action | Who you control | First visit | Journal |
| --- | --- | --- | --- |
| Start at Home | Goku, level 1 | One starter outfit, first point spent on strength | Meet your partner |
| Walk right to Away | Gohan, level 3 | 30 XP for Gohan, 10 Zeni and a second skill | Return through the left gate |
| Walk left to Home | Goku, level 3 | Bring Goku up to level 3, 20 more Zeni and a second skill | Both goals complete |

At either destination the other fighter is temporarily away. Save on the blue marker and restart the executable. Continue restores the correct fighter. Go through the gates again to check that the same gear travels with you and the wallet stays at 30. Repeated crossings restore the correct party even after the journal is complete.

To see a custom build survive the switch, use the default keys at Away.

1. Press **A** on the field to cycle to Gohan's second skill. Press **Enter** to open Status. Press **X**, then **Right** once on strength, then **X** to accept and **Z** to exit.
2. Save with **X** on the blue marker. Restart, choose the same Continue slot, then walk left and right again.
3. Gohan should have strength 5, one unspent point and his second skill selected. Press **Enter**, then **A** to open the Journal. The arrow keys switch between active and completed goals.

## How a character persists

The [campaign rules](../engine/crates/wf-core/src/campaign.rs) map each fighter to a permanent character record. Gohan keeps the same stats on later appearances. Kid Trunks and Future Trunks have separate records. The two-room test uses the existing Goku and Gohan templates. Future Trunks and Piccolo have reserved records for later content. Neither is a selectable character here.

- Each fighter has independent XP, points, ranks and preferred skills. A required return can award a level floor once per fighter and event. Above the floor, the fighter keeps all earned XP and the event still counts as handled.
- Instant Transmission and Super Saiyan stages require a story event. Fusion Dance also requires the matching partner in the party. The pairs are Goten with Kid Trunks and Goku with Vegeta. A temporary restriction can hide it or force a form until a named event. The preferred loadout survives the restriction. If every preferred move is unavailable, the active fighter falls back to the basic skill. The lab demonstrates two event unlocks. The [rules tests](../engine/crates/wf-core/src/campaign/tests.rs) cover partner gates and forced forms. The two rooms have no playable fusion or transformation sequence.
- The shared bag includes worn gear. During a handoff, equipped items move to the incoming fighter's empty slots. If a slot is occupied, the unassigned item remains in the bag. A manually unequipped item stays off. The starter has a level-1 requirement in the lab. At 250 copies, further grants enter the save's overflow list. Opening a space admits the oldest stored item first.
- Quests can be active, complete or retired. A completed or retired key cannot start again. The Journal shows active and completed objectives. Unique gear and catch-up grants also have persistent claim records.
- The Trilogy Status screen allows a base stat up to the lower of 200 and the fighter's level plus 20. This provisional margin lets a level-3 fighter allocate points even when starting stats already exceed their level.

## Save compatibility

Schema 3 keeps the roster and quest ledger alongside the normal story data in the isolated Trilogy JSON slot. The native loader checks the leader, room, party, XP, gear and available skills before starting play. The crossing history is derived from completed goals. The same check runs for manual saves, automatic checkpoints and recovery. Classic retains the original binary format.

The first two schemas used a level-1 placeholder with Classic starting stats. Continue reconstructs earned levels and skills from prior crossings, rebases the starter's stats and preserves the original wallet, supplies, equipment and play time. Opening the slot leaves the old file in place. The next manual save backs up its original bytes and writes schema 3.

The [Windows regression](../tests/campaign.py) uses fresh profiles. It checks both menus, restarts, saves, migrations, rejected records and Classic isolation. In separate slots it spends a point, cycles a skill, visits both Journal tabs, removes the starter, puts it back on and verifies the returning fighter’s build. Run it after the [build and stock regression](PHASE_2.md#verification).

## Remaining work

This is a rules test with two existing rooms. The earlier campaigns, playable era changes and new encounters are still ahead. The [next milestone](TRILOGY_PLAN.md#delivery-order) needs one playable route from each earlier game. Balance checks against actual fights depend on those samples.
