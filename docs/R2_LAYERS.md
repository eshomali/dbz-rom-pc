# Legacy II field layers

## Updating the maps

After rebuilding the Windows tools, set `$legacyII` to the standalone US
cartridge file used in [Phase 8C](PHASE_8C.md#setup). The first command
replaces the generated travel pack. The audit reads installed packs and
writes a fresh private report under `checks/`.

```powershell
.\bin\wf-legacy.exe --campaign-travel $legacyII .\userdata\content
python -B -m tools.audit.r2_layers $legacyII --require-wrap --preview 0 6 7 154 217
python -B -m unittest discover -s tests -p 'test_r2_layers.py'
```

Area 0 uses `maps/legacy_training/` to keep the original save key. The
older travel pack corrected only `maps/l2_000/map.json`. On the unedited
installation these two layouts shared identical indexed atlases and
collision files. The correction changes 3,945 BG3 cells and 1,469 BG2 cells.

The converter writes the training map under the original name unless an
edit exists in `legacy-one-overrides/maps/legacy_training/`. For new edits
use `legacy-travel-overrides/maps/legacy_training/` or the higher-priority
`legacy-two-overrides/maps/legacy_training/`. Reimport travel after adding
or removing an earlier-pack edit. Only the map description is aliased.
The training atlas, placements and collision use their own winning files.

## Checking the result

Open `layers.json` and the numbered HTML files in the printed directory.
The old `preview.png` files are static snapshots. The HTML pages sample the
winning map, tileset and indexed atlas. Selecting area 7 generates both
`007.html` and `007_late.html`. Move the camera to both limits and scrub the
frame slider to check movement across the edges of a repeating layer.
Regenerate after edits and keep these files local. Tiles stay at their
initial frame. The preview omits actors and script changes.

- On an unedited installation expect **326 primary fields, nine alternate
  layouts and 47 repeating backgrounds**. Area 176 has a separate flight
  renderer. A complete import has an empty `reimport` list.
- Of the primary fields, 217 need an ordinary scroll or alpha correction.
  Another 32 need only a repeating layer, for 249 numbered overlays.
  The training alias and nine alternate layouts are counted separately.
- The primary fields include 126 shifted origins or rates, including
  16 with parallax. With repeating layers present, 164 fields use alpha
  blending. These groups overlap on 58 fields.
- An independent Webfoot decoder checks 3,794,192 ordinary cells in the
  primary fields and 172,878 in alternate layouts. This includes 563,078
  primary cells beyond the old overlap check. It also checks every cell
  in all 47 repeating screens, including both flip bits.
- The audit checks camera limits, collision dimensions, tile indices,
  blend targets and weights, rates, origins and signed per-frame motion.
  `map_matches` compares the winning description with the generated one.
  `owners` lists active files. The strict option fails on a missing
  repeating screen, missing alternate layout or an override in an affected
  field. The report is written before the strict check. Omit the option
  when reviewing intentional edits.

## Repeating backgrounds

The US source uses factory `0x4fcd` for 46 backgrounds in 43 primary fields
and one in area 7's alternate layout. Area 6 uses four. Each record points
to one compressed 32 × 32 tile screen. The converter preserves the whole
screen even on a 240-pixel-wide map. Its period is 256 pixels on each axis.

The cartridge's update routine at offset `0x4f76` uses the same camera rate
on both axes. It adds the origin, shake and signed velocity times the frame
counter before shifting by 10. The [native scroll calculation](../engine/crates/wf-content/src/map.rs)
and [renderer](../engine/crates/wf-render/src/lib.rs) support that behavior.
A failed screen decode or an invalid tile index aborts staging before the
prior travel pack is replaced.

## Windows verification

A private mGBA harness ran the original update routine from an in-memory
copy of the verified US source. All **2,256 register comparisons** passed
across 47 layers, two camera positions, 12 frame indices and two shake
offsets. The frame samples included 0, 1, 255, 256 and 999,999.

A separate native renderer probe loaded the converted maps and isolated
each repeating layer. At both camera limits and frames 0, 1, 60 and 255,
the probes compared mGBA's indexed output and the native pixels with an
independent sample of the decoded grid and installed atlas. All **376
frames** agreed at 240 × 160, covering 14,438,400 pixel positions and
4,358,552 transparent samples. The alternate area 7 assets were mounted
under a private test alias. Tile animation was held at its first frame.
These checks establish individual layer sampling and motion. Scene
composition with moving actors and scripted blend changes still needs
chronological playthrough review.
