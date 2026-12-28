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
