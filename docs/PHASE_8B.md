# Phase 8B · Era artwork and combat animation

The optional Windows art pack gives the guided campaign younger Gohan and Future Trunks appearances, two temporary bodies for Goku and new opponent animations. The Buu’s Fury engine still drives player movement, strikes, transformations and skill timing. **This is a first pass for the guided route.** The artwork mixes all three local games. Many actors have adapted poses and some still need a consistent redraw.

## Install and inspect

**R5 update.** The importer now builds revision 5 with 141 sheets and 13 portraits. It includes the 12 [Legacy I characters](R4_ONE.md) added in revision 3, No. 16 from revision 4 and 56 new [field sheets](R5_FIELDS.md). See the [player and portrait checks](R4_PLAYERS.md) for the playable forms. Older packs still load with their previous encounter coverage. The early 8B measurements below describe the original release of this feature. Close the game before importing. Keep custom PNGs in `legacy-art-overrides` at the size of the new source atlas. The importer stops before the swap if it encounters a size mismatch. Back up older custom work separately and reapply it to the new layout.

Install [Classic](../README.md#build-on-windows-x64), [Legacy I](PHASE_6.md#install-once) and [Legacy II](PHASE_7.md#local-installation). Close the game. From PowerShell in the project root, substitute the paths to the two original US revision 0 inputs.

~~~powershell
pwsh -NoProfile -File .\Build-Windows.ps1 -Test
.\bin\wf-legacy.exe --campaign-art ".\input\Legacy I.gba" ".\input\Legacy II.gba" .\userdata\content
python -B tests/era_art.py
python -B -m tools.era_review
~~~

Open **Play Trilogy.exe → Trilogy**. Both new and existing slots work. The last two commands are optional inspection tools. Use Python 3.10 or newer with Pillow for the [pixel checks](../tests/era_art.py). Open the generated **checks/era-review.html** locally. Choose a sheet and action, step through the poses or play them at reduced speed. The viewer shows all four directions together. Try 918 for young Trunks, 1053 for the mallet and 1327 for the dinosaur. The hash in the page address selects the sheet.

- The viewer reads local images. Regenerate it after switching packs or changing override files. Keep the page, images, generated data, test profiles and original inputs private.
- Copy a sheet or portrait from `userdata/content/legacy-art/` into the same relative path under `userdata/content/legacy-art-overrides/`. Edit that PNG, retaining frame layout, dimensions, palette and transparency. For example, the prologue uses `sprites/918_era_player_018/sheet.png`. Restart the game. Change action mappings in the [converter](../engine/crates/wf-cli/src/bin/legacy_art) and rebuild for timing or pose changes.
- The importer verifies both inputs and stages a new pack before replacement. It retains the previous generated folder and preserves local overrides. The loader checks the manifest, expected sheet and portrait paths, sprite numbers and override file types. It does not authenticate custom pixels.
- To turn this layer off, close the game and move the `legacy-art` folder outside the content directory. This restores the earlier graphics and encounter behavior. Reinstall or put the folder back to enable it again. The original Legacy packs and their save fingerprints stay intact. Classic, the trials and native III fields keep their own art.

## What changed

| Area | Behavior |
| --- | --- |
| Players | 13 Legacy II form entries, 11 distinct visual sets. Two pairs of armored Trunks forms share source graphics. The spare Gohan armor sheet is available for inspection. Gohan changes for the dream, chamber, Super Saiyan and second stage. Trunks changes from the prologue to the jacket and chamber outfits. Kid Trunks keeps his original forms. |
| Training and swap | After Bubbles, Goku carries the mallet through Gregory’s drill. After Ginyu, the player draws Ginyu’s body until the recovery fight ends. The status page retains Goku’s identity during the swap. The underlying move restrictions are unchanged. |
| Opponents | 36 Legacy I and 22 Legacy II actor sets cover the original 51 conversions and seven additions. The [bindings](../engine/crates/wf-core/src/legacy/art.rs) select matching markers and live enemies. Four early Majin soldiers become earlier armored troops. The convoy uses a patrol robot chosen for the role. The gravity drive retains the source wolf. |
| Contact | The 58 actor sets supply idle, movement, strike, guard and impact in each direction. Raw slot 5 starts at contact and returns to idle in 16 ticks under the melee controller. The dinosaur and wolf use source animation row 6. Opponents use signed directional body rectangles translated with their graphics. Map movement keeps the guided 16 × 8 footprint, including for big animals. |
| Menus and effects | Ten locally converted portraits, party and save-list figures, labels for the cloned forms and a palette fallback for menu art and hit flashes. The main field draws original colors. The player keeps the stock halo attachment. |

The [8A inventory](PHASE_8A.md) intentionally describes the original packs. Its graphic warnings remain reproducible with the additional pack installed. Use the 8B checks for the active artwork. Changing an enemy’s strike recovery or hit region can change how a fight plays out. Generate fresh button recordings when switching art versions.

## What the tests establish

~~~powershell
pwsh -NoProfile -File .\Build-Windows.ps1 -Test -TestLegacyOne -TestLegacyTwo -TestLegacyThree
python -B tests/era_art.py
$run = Get-ChildItem .\checks\legacy-run-*\second.txt | Sort-Object LastWriteTime -Descending | Select-Object -First 1
python -B tests/legacy_one.py (Join-Path $run.DirectoryName 'buttons.txt')
python -B tests/legacy_two.py $run.FullName
$third = Get-ChildItem .\checks\third-run-*\clear.sav | Sort-Object LastWriteTime -Descending | Select-Object -First 1
python -B tests/legacy_three.py $third.DirectoryName
python -B tests/regression.py
~~~

- The Windows pass checked **2,304 directional action tracks and 8,284 steps** for readable frames, in-bounds anchors and distinct poses. The guarded, attacking and hurt opponents start with different visible pixels from idle. Pixel differences alone cannot establish anatomical correctness.
- The [playthrough](../engine/crates/wf-native/src/legacy_test.rs) completed 84 objectives and 22 fights in I, reloaded the handoff, completed 73 objectives and 33 fights in II and entered Snake Way. The direct run completed 122 mandatory tasks. After staged III events, it returned to all 13 deferred paths.
- At each approach the test checks the drawn player sheet. At each fight [separate copies of the live world](../engine/crates/wf-native/src/legacy_test/art.rs) check near and far contact rectangles, first rendered strike frame and return to idle in all four directions. These 220 probes do not alter the input run or prove every possible edge of contact.
- Fresh Windows processes loaded an older I handoff, recovered the II checkpoint, saved in III and reopened older Earth and postgame saves. The partial revisit rewarded once. Classic passed opening, combat, saving and both loads independently.

## Open review

All 58 actor guards use adapted braces. Of these actors, 46 have source strikes and 12 use adapted lunges. Some movement, recovery and breathing frames are derived. The player guard borrows a ready stance. A borrowed phase or pose appears in the converter metadata. The viewer shows actor adaptations for each displayed step.

Still review large fighters in confined spaces, the mallet arc and halo during fast turns, the prologue mentor, transformations and effect alignment throughout play. The original campaign includes more actors, interactions and costumes than this guided route. Further visual review and the [8C–8H checks](TRILOGY_PLAN.md#delivery-order) remain before release. The III event and credits tests use staging as detailed in [Phase 8](PHASE_8.md#verification-on-windows). No continuous island-to-credits run is claimed.
