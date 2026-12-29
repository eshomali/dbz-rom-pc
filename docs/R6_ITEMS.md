# R6 · Items, equipment and trade

The [private audit](../tools/audit/r6_items.py) compares a supported US Buu’s Fury cartridge with the installed base definitions. It verifies prices and script addresses, all 38 item effect bytecode sequences, each equipment record, signed modifiers, XP multipliers, conditional effects and the use scripts. The detailed 245-row report stays in `checks/`.

## Availability

| Definitions | Linked acquisition | No grant found | Empty slot |
| --- | ---: | ---: | ---: |
| Supplies and story items | 81 | 2 | 0 |
| Body | 43 | 0 | 1 |
| Hands | 31 | 1 | 1 |
| Feet | 34 | 0 | 1 |
| Accessories | 48 | 1 | 1 |
| Total | 237 | 4 | 4 |

Each linked record has a placed pickup, a mapped shop, a script reachable in the reference graph from a placed object or an enemy drop source. Conditions, story timing and random rolls still apply. The graph starts at map object callbacks and placed enemies, follows script calls, and accounts for indirect grants. It excludes the four unequipped slot markers. Supplies 22 and 38 and equipment 66 and 135 have no linked acquisition in this search. Keep those definitions available to custom packs. There is insufficient evidence to label them obtainable through ordinary play.

For all 71 equipment branches in event 496, the audit enumerated the possible integer rolls in source order at the loot levels of placed enemies. Every branch can be the first match with an empty bag. Six placed enemy types also pass special gear IDs to event 497. The script includes chance and ownership checks even for these IDs. Neither result guarantees a drop. This is a source audit, separate from collecting each item in a campaign.

## Balance and prices

- Native gear requires levels 50–175. Thirteen definitions change XP and fifteen have scripted stat or combat effects. The audit checks the full set condition on gear 40, the 5% HP condition on 153 and the units for regeneration, thorns and critical chance. Effects tied to other events are flagged separately.
- The [Trilogy gear choices](../engine/crates/wf-core/src/legacy/gear.rs) use the starter body item 1, hand item 48 and foot item 82 at level 1. Both optional pieces add one point of defense against each damage type. Gloves add one strength and footwear adds one speed. After Gregory, one piece is free. The other costs 100 Z once the Legacy II city store opens. Each piece sells for 25 Z. The three Flight foods cost 125, 350 and 1,550 Z and sell for 100, 300 and 1,500 Z.
- The eight mapped shops contain 179 entries across their conditional menus. Five accept sales at 50%. A positive price uses integer division, zero excludes a definition and a negative price gives a fixed return. Seventeen cheap equipment definitions round to a zero return. All 58 story items are excluded from resale. Three mapped store entries have stock one.
- The audit compares list prices, both 10% discounts and the combined 20% discount with resale. No mapped offer pays back more than the purchase cost. Event 36 contains 13 such offers but has no linked shop trigger. Activating that event would require a price review. The separate 5,500 Z trader in event 179 is checked independently.

## Repairs and evidence

[Shop confirmation](../engine/crates/wf-core/src/menu/shop.rs) now checks quantity against the entire cost, stock, free copies, remaining space and wallet headroom. Invalid orders leave balances, stock and ownership unchanged. The same checks limit the quantity selector. A supply stack holds 255 and the equipment bag holds 250. A purchase cannot silently discard overflow. A sale protects equipped copies and frees space for stored Trilogy gear. Ordinary rewards saturate at the unsigned 32-bit wallet limit. Shop and status screens display unsigned balances.

The [Trilogy script corrections](../engine/crates/wf-app/src/story/economy.rs) change the equipped straw branch on the ten drinks to replenish energy. Classic preserves the original HP write. The trader declines a full stack and can handle a balance above the signed integer limit. Four native wallet changes use signed deltas against the unsigned wallet. These edits happen in memory for Trilogy. Overrides retain their own handlers.

The [native tests](../engine/crates/wf-native/src/third_test/economy.rs) start from the playable opening after the prologue and restore an isolated simulation between cases. They stage stock, missing health and energy, accessory ownership and wallet boundaries. They run the real pause menu, inventory selection, confirmation and item handlers. All 23 usable supplies passed with the accessory owned and worn in both modes, for 92 checks. That includes eleven foods, ten drinks, one timed boost and one full restore. The remaining non-story entries have no direct use script. Four scripted trader cases and five shop button cases passed. The fixtures do not demonstrate natural acquisition, uninterrupted progression or manual play.

The [extractor](../engine/crates/wf-extract/src/misc.rs) and [field sheet](../engine/crates/wf-extract/src/field_gfx.rs) now preserve non-square source dimensions. Older imports skipped supply 9 at 32×16 and supplies 35 and 36 at 16×8. A private in-memory overlay restored all three, verified nontransparent field and menu pixels, loaded the correct menu dimensions and preserved the other 242 icon and field-frame images pixel for pixel. Fresh extraction uses this fix. The overlay test writes no game assets or saves.

## Optional repair for earlier imports

Close the game, build the updated Windows tools and set `WF_R6_GBA` to the same standalone US image used for the import. The [repair utility](../tools/repair_item_icons.py) uses Python 3.10+ and Pillow. Run the first command to preview. The second writes the changes only if every check passes.

```powershell
python -B -m tools.repair_item_icons $env:WF_R6_GBA
python -B -m tools.repair_item_icons $env:WF_R6_GBA --apply
```

Only the two verified stock imports of the tested US revision are eligible. The tool checks every file under `userdata/content/base` and refuses customized or unknown versions. It extracts into a private temporary directory, compares the 242 existing menu files and field images, then verifies the exact proposed pack. A completed repair adds three PNGs and updates the menu index, field sheet, frame index, file list and item count. Save identifiers, scripts, overrides and profiles stay unchanged. Repeating the repair makes no further changes.

Keep the printed `checks/icon-backup-…` folder private. Set `WF_ICON_BACKUP` to that folder to reverse a completed repair with `python -B -m tools.repair_item_icons $env:WF_R6_GBA --restore $env:WF_ICON_BACKUP --apply`. Each file is replaced separately. Handled failures roll back, but a power interruption can leave a partial pack that requires manual recovery from the backup.

On isolated copies, both repairs produced the expected 9,291 files. Restore returned all 9,288 originals byte for byte. The newer repaired import matched a fresh full extraction. The earlier one retained its three original script differences. A Windows regression saved in the earlier unmodified import, then continued from both menus in the repaired copy, moved to the next area and finished the combat check without changing the save.

## Repeat the checks

Run at the repository root with the installed packs. Set `WF_R6_GBA` to your own supported standalone US image and choose a new private report filename per run.

```powershell
python -B -m unittest tests.test_r6_items tests.test_repair_item_icons
python -B -m tools.audit.r6_items $env:WF_R6_GBA --out checks/r6/items-local.json
cargo test --manifest-path engine/Cargo.toml -p wf-core menu::shop::tests
cargo test --manifest-path engine/Cargo.toml -p wf-app story::economy::tests
cargo test --manifest-path engine/Cargo.toml -p wf-native --release third_test::economy:: -- --ignored --nocapture --test-threads 1
```

Six synthetic item checks cover discount arithmetic, unreviewed expressions, a profitable loop, signed resale, impossible first rolls, incorrect gear stats and levels, altered consumption and the effect conversions. Six repair tests cover target restrictions, unknown or modified input, backups, rollback, repeat runs and restoration. The four core shop tests additionally exercise full bags, changed stock, malformed orders, duplicate worn gear, storage recovery and the extreme signed and unsigned amounts. The application test compares Classic, Trilogy and overridden script behavior.
