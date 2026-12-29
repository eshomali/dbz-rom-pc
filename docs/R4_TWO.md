# R4 · Legacy II source sheets and identity checks

Use the same standalone US Legacy II image and local mGBA core as the [source opening test](../tests/source_two.py). This reads the mounted campaign and era packs and emits a new private directory under `checks/r4/reference-ii-*`. Omit `--core` for a structural run without the controller replay.

```powershell
python -B -m tools.audit.r4_two $two --core .tools/mgba_libretro.dll
python -B -m unittest discover -s tests -p 'test_r4_two.py'
python -B -m unittest discover -s tests -p 'test_r2_layers.py'
```

Open the resulting `index.html` to inspect individual source strips. Each sheet keeps a fixed anchor, original offsets, facing order and repeated holds. The accompanying `references.json` lists the record offset, compressed block, original origin, dimensions, mirror flags and atlas coordinates for every cel. No game assets, decoded dialogue or generated sheets belong in Git. The command writes no installed content or save data.

## Reference recovery

The revision 2 mounts identify 34 distinct Legacy II actors with dedicated sheets. The other 120 references now have private contact sheets. This covers all 154 entries after the three null slots in the original pointer table.

| Source reference type | Count | What the check established |
| --- | ---: | --- |
| Ordinary actor descriptors outside the installed cast | 116 | All nonempty animation rows decoded for all four facings. |
| Shared direction lists | 4 | IDs 3 through 6 point directly into row 4 of both 152 and 153. Each entry has one facing and four cels. They cannot be read as ordinary actor headers. |
| Poses including repeated holds and shared lists | 7,040 | All have visible pixels. These use 3,825 distinct frame descriptors. |
| Unmodified cels checked against the active era pack | 3,597 | Independent decoding matched all visible and transparent RGBA bytes on the tested installation. Any PNG override differences are logged separately. |

The decoder validates both ends of every 12-byte frame sequence against the available header shapes and the complete pointer index. It uses the same bounded Webfoot decoder as the map audit, with the actual width times height for these sprite blocks. It verifies mirrored tile ordering independently of the Rust conversion. A null animation row remains absent. There is no invented animation or inferred duration.

## Field and menu roles

The 120 references cover **904 original placements** across the 327 areas. These comprise 609 enemies, 199 fixed NPCs and 96 walking NPCs. The private records retain each placement's index, actor type, coordinates, condition and any enemy class, script or event reference. Room matches are listed separately from actual actor and enemy anchors. None of these 120 supply an explicit guided actor placement or enemy class anchor.

- 94 references have placements outside the guided spawn list and no fighter form.
- Six are fighter graphics. Actors 60 and 61 correspond to Goku forms 19 and 20, 104 to Piccolo form 7, and 138 through 140 to Vegeta forms 9 through 11. Actors 60 and 61 also have field placements. Windows uses its native Goku, Piccolo and Vegeta controllers and graphics in these roles. These references do not establish an exact costume match.
- Another 20 have neither a direct field placement nor a fighter form. A script could still select them.
- A total of 24 have no direct field placement, including four of the six fighter graphics.

The private index lists 28 guided cues selecting native or Legacy I art after the wolf correction. These include the native role substitutions for Bulma, Chi-Chi, King Kai, the police, shop staff, the scientist and the camp gunman. The scout uses an earlier Legacy I troop. The audit does not infer an NPC's identity just because an original actor occupies the same room. The [original cast test](R3_CAST_II.md) checks activation separately. The [paired draw report](R4_INVENTORY.md) identifies actual Windows draws. Source-only poses do not activate missing ambient enemies, prove every costume is correct or approve any substitution.

## Findings that changed the Windows presentation

**Gohan.** The cold opening uses ordinary controller inputs from reset for 43,815 frames. It reads Gohan's form byte at `0x03000EA4` when slot 0 is active. From the bedroom through the dream, the return to the mountain gate and the first landing in area 10 at frame 36,671, the form is 3, actor 57, sheet 903. By area 11 at frame 41,599, flag 8 is set and the form is 1, actor 55, sheet 901. The same state persists in area 12.

Native 73 assigns actor 55 at `0x3B8E14` slot 2 in area 10 and again at `0x3C33F8` slot 3 in area 65. The time jump at `0x3B88A0` slot 7 assigns actor 53, sheet 900. The guided campaign compresses that change into the interval after `ii.dream` and before completion of `ii.training.end`. The later time jump is a source script observation. The cold replay stops earlier.

**Wolf and spy.** The old `ii.tracks` marker selected Buu's Fury sheet 146, a human character named Jewl. Legacy II actor 146 is the wolf. The corresponding Legacy fallback is 846 and the era sheet is 1346. For `ii.gravity`, the original area 155 entry 0 is Newman, actor 111. His event at `0x3D012C` slot 5 calls native 85 with 146. Enemy entry 1, class 74, begins hidden. The defeat event at `0x3D0490` identifies Newman's industrial espionage involving research on living organisms. It sets flags 209 and 210 and awards item 41. The wolf and the scientist have separate roles. The audit checks these callbacks and a small set of terms in memory without exporting the dialogue.
