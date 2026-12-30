# Phase 9 · Windows release candidate

[Trilogy plan](TRILOGY_PLAN.md#release-checks) · [Gameplay baseline](PHASE_8H_EXTRAS.md) · [Player guide](../tools/windows/guide.txt)

The portable build runs Classic and Trilogy on Windows x64. Distribution remains on hold. The repository contains the source, setup instructions and tests. Each installation uses the player's own game files.

## Play from a local package

1. Extract the entire ZIP into a new writable folder. Keep `bin`, both launchers and **Trilogy Setup.exe** together. No administrator access, Python or build tools are required to play.
2. Open **Trilogy Setup.exe**. Choose the three standalone US games together or one at a time with **Browse**. You can also drop the files onto the executable. Setup identifies the [supported revisions](INVENTORY.md) by contents. It rejects compilation cartridges and conflicting selections.
3. Close any running games or converters. Select **Install Trilogy** and wait for **Ready to play**. Setup imports the five packs, conversations and field notes, then checks both games in temporary profiles. This works offline. You can keep the originals somewhere else for future repairs.
4. Open **Play Trilogy.exe → Trilogy → New adventure**. Save on a blue pad with **X**. Select **Continue 1**, **Continue 2** or **Continue 3** on the next launch. For Classic, open **Play Buu's Fury.exe → Story → Title screen**. Its three slots are separate.

Trilogy is a guided adaptation of both Legacy chapters leading into the native Buu’s Fury story. See [travel and quest controls](../README.md) and the [postgame guide](R7.md).

| During play | Action |
| --- | --- |
| Arrows, X, Z, A, S | Move, interact or punch, use skill, change skill, guard |
| Enter, Backspace | Start and Select. Backspace opens Flight in earlier chapters. |
| Esc, Shift+Esc | Pause or resume, return to the launcher |
| F1, F11 | Change between Classic and wide views, toggle fullscreen |
| F5 | Select an action with the arrows, press Enter, then press the new key. Esc leaves the controls page. |

After switching windows, release held controls, return to the window and resume. After reconnecting a gamepad, let the stick and buttons return to neutral.

## Upgrade and recover

Keep your old installation intact. Close both games and any converters, extract the new package elsewhere and copy your **userdata** folder into it. This carries over saves, preferences, bindings, mods and imported packs. Use **Check files** first. Reimport only if needed. A new content generation needs additional free space.

- **Install Trilogy** imports into a separate folder, carries forward user overrides and mods and checks each primary save and options file. Validity of the current slots is distinct from the health of individual backup generations. The [save report](R8.md) lists those separately. Put personal edits in override folders. Reimport replaces generated pack files.
- **Restore previous** checks the most recently archived content, including its overrides and mods, then swaps the entire set. The current set is archived under `userdata/pack-backups`. Player slots and preferences stay in place. This button expects a complete compatible Trilogy set. For an older Classic-only installation, keep using the original folder.
- **After an interruption**, reopen Setup. It restores the original content if the replacement never became active, or finishes archiving the old set if the new one is already active. The packaged launchers block content swaps while playing. Close direct engine sessions and converters yourself.
- **Incompatible save** means you should first restore matching pack versions and override files. Back up the saves folder before using a recovery prompt. Trilogy lives under `userdata/saves/legacy-one`. Classic lives under `userdata/saves`. [Save recovery](../README.md) covers the manual commands and previous generations.
- **Mod conflict** messages name the layer to correct. Keep `l1_*` maps in Legacy I and `l2_*` maps in Legacy II. Travel corrections can still load below your Legacy II overrides. Setup respects Classic's disabled mod list. It keeps disabled folders for later use.
- **Diagnostics** go to `setup.log` and launcher logs. Keep the entire installed folder private. Never repackage it to share an update.

Finish any interrupted installation first. Run these diagnostics from the extracted folder. The mod checker without a list checks every installed Classic mod, including disabled folders.

```powershell
.\bin\buus-fury.exe --headless --data .\userdata --content .\userdata\content --save-report
.\bin\buus-fury.exe --headless --data .\userdata --content .\userdata\content --campaign legacy-one --save-report
.\bin\buus-fury.exe --headless --data .\userdata --content .\userdata\content --modcheck
```

## Build a local package

Use the [Windows build prerequisites](../README.md#build-on-windows-x64) plus 64-bit CPython 3.13 with Tcl/Tk 8.6. Run from the repository root. Choose a new package name each time. The [builder](../tools/windows/package.py) refuses to replace existing installations.

```powershell
pwsh -NoProfile -File .\Build-Windows.ps1 -Test
python -I -m venv .tools\phase9
.\.tools\phase9\Scripts\python.exe -I -m pip install --only-binary=:all: pyinstaller==6.16.0
.\.tools\phase9\Scripts\python.exe -B -m tools.windows.package "Trilogy Windows"
```

The output folder and ZIP appear under `dist`. Each archive contains six executables, four notices, the player guide and `SHA256.json`. The builder verifies membership and hashes before publishing locally. The hashes allow file comparisons. The package is unsigned.

For unattended setup use `Trilogy Setup.exe --install <file> <file> <file>`, `--check`, `--restore` or `--recover`. Wait for the process to finish and check its exit code and `setup.log`. The last two commands change content. Installing never requires sending a file to a service.

## Release checks

Two bugs reproduced on the earlier player are fixed. A broken layer order could let a restore replace a slot that Continue could not open. The new build validates campaign layers before reporting or restoring a slot. A map placed in the wrong campaign could silently shadow another era. The new build identifies the conflicting path and expected layer. The supported Legacy II travel and player override order still works.

### Windows installation and upgrade

- The [review player source](https://github.com/eshomali/dbz-rom-pc/commit/b728e60e5454fcdfb7e89d5d3dda2270be464100) passed 140 active Rust tests in both the primary and separate local checkouts, now including the renderer. The default build skips 20 opt-in cases with separate fixture or desktop requirements. The Python suite passed 446 discovered tests and four additional native checks. No physical second computer or clean Windows VM was used.
- The installed player, both launchers and converters matched the build used in the gameplay runs. The final install matched all **12,599** content files from the tested install by relative path and SHA-256. A separate clone produced the same 12 archive member names. Build hashes can differ across checkouts.
- The [file-picker test](../tests/phase9_picker.py) opened Browse, selected one file, cancelled without losing the selection, then selected the other two together. It used keyboard input and targeted mouse messages on a private desktop. Setup installed the content, launched Trilogy and passed a new-game pad save and Continue. The ZIP test also supplied the games directly to Setup at launch.
- The final ZIP installed into a new folder with spaces in its name. Missing files, duplicates and concurrent play were rejected. A deliberately incompatible override blocked replacement before the previous content or save changed. An enabled example mod and a disabled invalid mod survived upgrade. A prior Classic mansion save and Trilogy postgame slot opened after reimport and again after previous-pack restoration and interrupted-swap recovery. The Classic character walked out of the mansion. Save bytes, timestamps, settings and bindings were checked before resuming play.
- The [mod tests](../tests/phase9_mods.py) checked broken dependencies, wrong versions, missing packs, cross-era paths and four save commands. One early cold run exceeded a shared 180-second test timeout during concurrent file copying. The verifier now checks the empty slot report on the first mount separately. The same installation then passed the gameplay checks. This does not establish a cold-start guarantee on other machines.
- All six development launchers passed the separate pause and resume test. Packaged Trilogy persisted the F5 change from Enter to V for Start over a restart. Reset restored every default. Four menu captures matched byte for byte. The [Classic regression](../tests/regression.py) passed both Continue paths and battle damage. The [window test](../tests/Window-Test.ps1) passed on private desktops. The clean clone matched all 139 stock captures, four state logs and the story save.

### Trilogy gameplay

On Windows, automated controller inputs played three independent profiles at accelerated speed. Each route began empty, reached credits, saved in West City and continued. Each recorded state and manual save matched the [previously verified runs](PHASE_8H_EXTRAS.md). This comparison used the expanded 406-room route. The route-specific 8H branches for purchases and Scouter targets were separate prior checks.

| Route | Input frames | Matching saves | Matching samples | Slowest observed first sample | Largest observed interval after startup |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct | 2,701,091 | 13 | 2,996 | 10.589 s | 1.138 s |
| Mixed | 2,867,736 | 15 | 3,180 | 7.172 s | 0.857 s |
| Completionist | 6,382,214 | 36 | 7,072 | 13.983 s | 6.616 s |

The monitor checks for progress every 900 simulated frames or at the end of a shorter segment. All 64 segments produced timing records. The stricter monitor rechecked the recorded intervals against the 120-second startup limit and the 10-second limit after startup, including process exit. These runs overlapped other work. The figures measure the wait for new output during accelerated gameplay. Normal-speed presentation is measured separately.

### Standalone Classic

The packaged Windows player finished **1,785,600** frames in a single launch. It started with no save, collected all seven Dragon Balls, defeated Kid Buu, saved in West City, played the credits and returned to the title. An independent observer ran the same controls from the beginning. All **2,976** sampled locations and simulation ticks agreed. Both final manual saves were byte-identical. A fresh Continue loaded West City (4-1) with the clear flag set and left the slot unchanged.

During a heavily loaded run, the monitor recorded a 12.635-second gap but accepted the next write before checking the deadline. The [shared monitor](../tests/phase8h.py) now checks elapsed time before accepting new output or exit. A [synthetic test](../tests/test_phase8h.py) covers late startup, late progress and late exit.

The full repeat on the installed review build took 338.355 seconds at accelerated speed. The first sample arrived after 5.254 seconds. The longest observed interval between samples was 2.540 seconds. The 600-frame samples captured credits from frame 1,777,800 through 1,785,000 and the returned title at 1,785,600. The same West City save loaded correctly after restarting. Both screenshots were checked.

The [Classic verifier](../tests/phase9_classic.py) starts both engines at the title in empty profiles. Its default input tests the first manual save. A full verification takes a private uninterrupted recording from title through credits with a final West City save. During route development, the tester could revisit earlier attempts. The final verification accepts only button presses and durations. It never restores a bookmark or stages an ending.

```powershell
python -B tests/phase9_classic.py "dist/Trilogy Windows"
python -B tests/phase9_classic.py "dist/Trilogy Windows" $privateRecording
python -B tests/phase9_classic.py "dist/Trilogy Windows" --review $privateRunFolder
```

### Frame pacing and first dialogue

Windows now schedules redraws from the simulation clock. The window still processes input and resize events while waiting. Fast-forward, rewind and slow play use the same speed settings as the simulation. The renderer caches soft-reset images and looks up each portrait by index. It walks the pack directories only if a portrait needs a filename fallback. Mod overrides keep their previous priority. The two bulk import tools run at below-normal priority when launched by Setup.

The [pacing test](../tests/phase9_pacing.py) measures successful software presentations in the running game. It moves the player, counts game ticks separately and checks the manual save after closing. The audio probe counts active buffers and nonfinite or out-of-range levels in the game mixer, then sends silence to the device. It stores no audio. Timing logs use a bounded queue and a separate writer. The test rejects missing rows, a stopped clock or a frame gap above 50 ms. These are observed intervals on this PC. They do not measure the monitor's scanout or the sound at the speakers.

| Reproduction | Before | After |
| --- | ---: | ---: |
| Trilogy with the diagnostics reader stalled for two seconds | 1,000.029 ms | 19.096 ms |
| Trilogy with a second installation importing three games, 50 seconds | 91.229 ms | 25.222 ms |
| Classic mansion exit and first dialogue | 77.812 and 73.914 ms | 20.223 and 19.673 ms |

The first two rows compare the original package and the review player. Process CPU time for the 12-second slow-reader sample fell from 10.844 to 1.141 seconds. This stall required opt-in logging. During the separate installation test, the original build recorded seven gaps over 50 ms. The review build recorded 2,998 presentations, one gap over 25 ms and none over 34 ms. The probe counted 5,019 active audio buffers and zero invalid levels. A busy system can slow setup considerably because importers yield to other work.

The third row isolates a separate first-dialogue hitch discovered after the initial pacing fix. The pictured character matched the earlier capture pixel for pixel. The review build kept the filename fallback used by mods without a readable indexed portrait.

### Normal-speed Windows checks

The private desktop runs used isolated copies of the Classic mansion and Trilogy postgame saves. The [focus test](../tests/phase9_focus.py) transferred Windows keyboard focus to another window and back in windowed and fullscreen play. Because the test desktop stays hidden, it supplied nonclient activation messages for the window frame. All four transfers preserved the exact paused frame. Stale holds and repeats cleared, and fresh presses worked after deliberate resume. Both games traversed three 100% displays in both views and completed 12 fullscreen cycles. The instrumented build also handled 96, 120, 144 and 192 DPI notifications in both views.

In a separate clock test Classic followed half, normal, double and fourfold speed. Trilogy stayed at normal speed throughout those key presses, as intended for its local campaign. Timing in the table below includes 20 pause transitions per game, measured separately from field play.

| Measurement | Classic | Trilogy |
| --- | ---: | ---: |
| First presentation | 4.560 s | 3.603 s |
| Field sample | 90.043 s | 90.042 s |
| Presentations / game steps | 5,378 / 5,378 | 5,378 / 5,378 |
| Presentations per second | 59.73 | 59.73 |
| Frame interval, 99th percentile | 18.192 ms | 18.088 ms |
| Longest frame interval | 20.784 ms | 20.619 ms |
| Longest audio callback gap | 12.048 ms | 13.290 ms |
| Longest measured pause response | 17.213 ms | 17.026 ms |

The previous build's longest measured pause responses were 1.568 ms and 3.305 ms. Scheduling the next redraw at a game tick can now take about one frame for the pause menu to appear. Ordinary field sampling on the previous build peaked at 18.565 ms and 19.822 ms. The large improvements were in the reproducible stalls above. These short runs on one PC cannot guarantee a maximum frame time under arbitrary system load. See the [earlier readiness review](READINESS.md) for longer-session evidence.

### Repeating the checks

The Windows integration tests require local imports and Python with Pillow. Supply three private paths in `$one`, `$two` and `$buu` from the same directory for multiple selection. Use a Classic mansion slot from an earlier regression in `$mansion` and an earned Trilogy West City postgame slot in `$trilogy`. Keep both copies under `checks`. The [package test](../tests/phase9_windows.py) extracts a new disposable folder on each run. Use the installed package for the [controls test](../tests/phase9_controls.py). The concurrent import test extracts a separate copy. Keep ordinary timing runs separate from that stress test.

```powershell
python -B -m unittest discover -s tests -p test_phase9_setup.py
python -B tests/regression.py
python -B tests/campaign.py
python -B tests/r9_launchers.py
python -B tests/phase9_mods.py
python -B tests/phase9_windows.py "dist/Trilogy Windows.zip" $one $two $buu --old-slot $trilogy --classic-slot $mansion
python -B tests/phase9_controls.py "dist/Trilogy Windows"
python -B tests/phase9_picker.py "dist/Trilogy Windows.zip" $one $two $buu
python -B tests/phase9_focus.py "dist/Trilogy Windows" --classic $mansion --trilogy $trilogy
python -B tests/phase9_pacing.py "dist/Trilogy Windows" $mansion --classic --mansion --probe --seconds 10
python -B tests/phase9_pacing.py "dist/Trilogy Windows" $mansion --classic --clocks --probe --slow-reader
python -B tests/phase9_pacing.py "dist/Trilogy Windows" $trilogy --clocks --probe --slow-reader
python -B tests/phase9_pacing.py "dist/Trilogy Windows" $trilogy --probe --seconds 50 --during-install "dist/Trilogy Windows.zip" $one $two $buu
python -B tests/r9_windows.py --classic $mansion --trilogy $trilogy --seconds 90 --stock --dpi
```

### Music during the Windows review

The first review player opened its audio device only after a selection. Direct Story starts then played the placeholder title's cue, and the Legacy rooms had no replacement music. Trilogy now uses one stream from the launcher through play. The intro continues through slot selection and **Title screen**. New adventure and Continue switch to the destination's music. **Shift+Esc** returns to the launcher and its intro.

Both Legacy chapters use [regional selections](../engine/crates/wf-core/src/legacy/music.rs) from the locally installed Buu’s Fury sound bank. Shared landmarks use the Buu’s Fury area selection where available. Other places use similar terrain. Adjacent rooms with the same music keep it playing. The third chapter retains its existing area and script selections.

The [Windows music check](../tests/phase9_music.py) uses isolated profiles and measures the applied song ID, start count and active buffers before sending silence to the device. Use earned saves under `checks` for West City in the third chapter and optionally the Legacy II sky platform and Legacy I landing site.

```powershell
python -B tests/phase9_music.py "dist/Trilogy Windows Review" $westCity --legacy-two $skyPlatform --landing $landingSite
```

All four cases passed from both the launcher and the in-game title, including a fresh start on Kame Island. A separate 145,916-frame input run reached the Legacy II sky platform with 148 completed objectives and a byte-identical save. All seven intro starts matched the independently observed returns to the title after defeats. Each retry restored the regional cue. The longer campaign and timing measurements above describe the earlier review build.

### Hands-on review

1. Open **Play Trilogy.exe**. Listen for music before pressing a key. Choose **Trilogy → New adventure** or **Continue**. Check that the intro gives way to the area's music. Check whether you can read the prompts from your normal distance. Watch movement, attack contact and the first conversation. Listen for missing effects, crackle or a jump in volume across rooms and on resume.
2. Try one unfamiliar fight before reading a strategy guide. Note the opponent, level, equipment, result and any cue that made it difficult to tell when to attack or recover.
3. Hold a direction and press **Alt+Tab**. Release it outside the game. Return and confirm the field stays paused until you resume. Movement should require a fresh press. Repeat in fullscreen. If using a controller, confirm movement after reconnecting and returning the stick to neutral.
4. Save on a blue pad, close the game, then **Continue** in the same slot. Check the objective, location and equipment. To try setup with a physical mouse, use a separate fresh extraction of the ZIP.

Controller reconnection was confirmed by the owner on an earlier build. Physical Alt+Tab, listening, comfort with the controls, art in motion and first-attempt combat still need a person. All three available displays used 100% scaling. A physical transfer between monitors at **different** scales remains unverified. The candidate has no public binary release.
