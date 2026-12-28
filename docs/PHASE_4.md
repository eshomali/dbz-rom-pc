# Phase 4 · Legacy field samples

## Convert the local maps

[Build the Windows tools and import Classic](../README.md#build-on-windows-x64). The [converter](../engine/crates/wf-cli/src/bin/wf-legacy.rs) accepts the two unmodified standalone USA revision 0 cartridges listed in the [inventory](INVENTORY.md#format-references). Supply the inputs in order. Close the game before replacing a generated pack.

```powershell
$first = '.\input\Legacy I.gba'
$second = '.\input\Legacy II.gba'
.\bin\wf-legacy.exe $first $second .\userdata\content
python -B tests/conversion.py $first $second
```

Substitute your own file locations. The tool reads the inputs once per import. It writes a private pack under `userdata/content/legacy-samples`. Repeating the conversion preserves the previous folder as a sibling named `.legacy-previous-*`. The [conversion test](../tests/conversion.py) uses a temporary pack under `checks/`, checks both inputs before and after, tests a reversed pair and verifies a local edit survives a second conversion.

| Folder in the pack | Source | Converted data |
| --- | --- | --- |
| `maps/legacy_island` | Legacy I area 0 | 60 × 40 tiles, five source actor records and an entrance |
| `maps/legacy_house` | Legacy I area 1 | 30 × 20 tiles, three interaction zones and a return door |
| `maps/legacy_training` | Legacy II area 0, zone 1 area 1 | 48 × 96 tiles, animated grass, spawn point, NPC and event references |

Each folder has a Tiled map, a tileset, an indexed atlas, a full-map preview, a collision grid and source placement metadata. Source coordinates are pixels. The walk and projectile masks use eight-pixel cells. Legacy I also retains a separate flight mask for later work. The upper portion of the training layout is empty in the source and outside the walkable area. The converter does not import dialogue, music or an executable script engine.

## Keep your edits

Copy the file you want to edit into the same relative path in `userdata/content/legacy-overrides/`. For example, copy `maps/legacy_island/map.json` into that folder's `maps/legacy_island/`. Keep the map IDs and dimensions. The converter never replaces files in the overrides folder. Keep both generated packs and personal changes local.
