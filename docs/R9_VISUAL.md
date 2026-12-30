# R9 · Smallest viewport

The Windows release candidate passed the native 240 × 160 framebuffer checks below. The Future Training Flight footer on the previous release extended past the right edge and cut off the end of **Z Back**. At six pixels per character its 38 characters needed 228 pixels in a 200-pixel space. The [shortened footer](../engine/crates/wf-app/src/legacy.rs) now uses 180 pixels and keeps all four controls. The same controller sequence opened the recap, advanced it, changed scenes and returned through Flight.

The tested candidate had SHA-256 `936f5dade2138d35e13294b6bd2dfd3ea34fe711ccb973070d59252c8bc7f011` on the R9 working tree based on `09f3c68`. The earlier executable began with `c90d8e8a64e9`. Both earned starts used Legacy One save schema 3, content 1 and registry 1. Each run used a separate profile with installed packs and mods disabled. The source saves and executable retained their hashes.

## Reviewed frames

| Replay | Evidence at 1× |
| --- | --- |
| Future Training | Frame 208 displayed the full footer. Frames 216–232 displayed next, scene and back controls. Frame 240 returned to Flight. |
| Sky Platform, flag 10341 | Flight and all eight Journal tabs passed. The run selected 114 entries in groups of 30, 9, 3, 10, 13, 9, 10 and 30. Tab titles, selected markers, counters and footer controls matched the font. Selected titles and travel or lock hints had space before the edge and counter. The active and completed lists in the native pause Journal were visually checked at frames 344 and 424. |
| Ring 1, flag 10341 | Fight, practice and cancel were visible before and after practice. The timer shrank through 120 frames, timed out and restarted. The second attempt stepped through left, right and confirm. The highlight, stop action, key colors and countdown width passed on all 168 active frames. Cancel returned to the platform. |
| West City, flag 10295 | Entered padless passage 066, opened Flight there, closed it and took the indicated return. The shared save and door prompt and the independent return prompt were legible. |
| Island pursuit, flags 10100, 10102 and 10520 | The pursuit action was visible on padless passage 297 at frame 34960. The recorded route continued through the chase. |
| Journal finale, flag 10341 | The alternate trophy footer exposed the Hercule excursion. The level 50 guest label, all three speech panels and their Next prompts were readable. The Finish action and 500 Z reward were visible at frame 93560. The 94,560-frame run saved back at the platform with 52 Journal receipts. |

These checks used controller inputs and the release renderer. They cover the named scenes and two distinct padless passages. They do not measure physical controls, OS display scaling, latency or human readability at a particular viewing distance. Story credits are a separate launcher and campaign check.

## Repeat

Run [the replay check](../tests/r9_visual.py) from the repository root with Pillow installed. The private Legacy run directory must contain the earned Future Training `saves/legacy-one/slot1.sav` and the matching `journal.txt` and `second.txt` button recordings. Supply a second earned II departure before Journal collection. Keep both inputs under `checks`. The expected recording SHA-256 prefixes are `93afe55aee62` for Journal and `99de6edcabd4` for the second route. The timestamps are specific to those inputs.

```powershell
python -B -u tests/r9_visual.py $LegacyRun $DepartureSave --exe $WindowsCandidate
```

Omit `--exe` to use the installed Windows build. Inspect the private PNGs under the printed `checks/r9/visual` directory, especially the two native pause pages. The script reads actual foreground glyph pixels, counts frames and checks the saved result. Native pause graphics and overall scene composition require visual review. Keep recordings, profiles and captures local.
