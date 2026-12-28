# Legacy II field layers

## Updating the training map

Area 0 uses `maps/legacy_training/` to keep the original campaign room key.
The older travel pack corrected only `maps/l2_000/map.json`. On the unedited
local installation these two layouts shared identical indexed atlases and
collision files. The correction changes 3,945 BG3 cells and 1,469 BG2 cells.

After rebuilding the Windows tools, use the same standalone US cartridge
file as in [Phase 8C](PHASE_8C.md#setup). Set `$legacyII` to its local path.
The first command replaces the generated travel pack. The second only reads
installed packs and writes a fresh private report under `checks/`.

```powershell
.\bin\wf-legacy.exe --campaign-travel $legacyII .\userdata\content
python -B -m tools.audit.r2_layers $legacyII --preview 0 6 154 217
python -B -m unittest discover -s tests -p 'test_r2_layers.py'
```

The converter keeps all 217 numbered corrections. It also writes the training
map under the campaign's original name unless a map edit already exists in
`legacy-one-overrides/maps/legacy_training/`. For new training edits use
`legacy-travel-overrides/maps/legacy_training/` or the higher-priority
`legacy-two-overrides/maps/legacy_training/`. If an earlier-pack edit is
added or removed later, reimport travel so the alias follows that change.
Only the map description is aliased. The training atlas, placements and
collision continue to load from their own winning files.

## Checking the result

Open `layers.json` and the numbered HTML files in the printed directory.
The original `preview.png` files are static snapshots of the unedited
source pack. The HTML pages instead sample the winning map, tileset and
indexed atlas at the time of the audit. Move both sliders to inspect the
limits of the camera. Regenerate the pages after edits. Keep them local.

- On a standard installation expect 326 matching field descriptions and
  an empty `reimport` list. The older installation tested before reimport
  had 325 matches and reported area 0. The dedicated flight screen at 176
  has no ordinary field layout.
- The source audit finds 126 layouts with a shifted origin or rate, including
  16 with parallax. It finds 140 with background alpha. The groups overlap
  on 49 layouts. Area 154 exercises parallax and blending together.
- The audit checks camera bounds and collision dimensions, tile indices,
  blend targets and weights, scroll rates and sub-tile offsets. It checks
  all 3,231,114 cells shared by the original and translated exports.
  The remaining 563,078 cells of the 3,794,192 total are on newly exposed
  edges. Their indices fit the atlas. The audit does not independently
  decompress their source tiles.
- A custom map may legitimately differ from the converter. `map_matches`
  compares tile data, priority, transforms and blend metadata. `owners`
  identifies the active files. Unsupported formats such as compressed
  custom layers or alternate atlas paths stop the audit.

The preview shows the initial tile frame at 240 × 160 with indexed
transparency, tile flips, background priority and the default alpha math.
It omits live animation, actors and script changes. All 46 special scrolling
backgrounds in 43 areas remain outside the chunked converter. The report
lists them by BG number and the preview warns about their absence. Area 6
uses four special backgrounds and therefore shows only the backdrop.
Comparing these effects with live game footage remains open.
