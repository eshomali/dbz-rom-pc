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

- A separate local clone built and packaged [the candidate source](https://github.com/eshomali/dbz-rom-pc/commit/ea1fc12a5eaff15f6a3d80dee209791ade383ded). Both builds passed 126 active tests. Twenty opt-in cases were skipped by the standard build. The Python suite passed 445 discovered tests and four additional native-check tests. No physical second computer or clean Windows VM was used.
- The installed player, both launchers and converters matched the build used in the gameplay runs. The final install matched all **12,599** content files from the tested install by relative path and SHA-256. A separate clone produced the same 12 archive member names. Build hashes can differ across checkouts.
- The packaged Windows setup window recognized three game files passed at launch. Keyboard navigation activated Install Trilogy and a second launch opened the game from Play Trilogy. Command-line setup and the source UI also completed imports. This automation used a private desktop. The interactive Browse dialog and physical mouse use remain hands-on checks.
- The final ZIP installed into a new folder with spaces in its name. Missing files, duplicates and concurrent play were rejected. A deliberately incompatible override blocked replacement before the previous content or save changed. An enabled example mod and a disabled invalid mod survived upgrade. A prior Classic mansion save and Trilogy postgame slot opened after reimport and again after previous-pack restoration and interrupted-swap recovery. The Classic character walked out of the mansion. Save bytes, timestamps, settings and bindings were checked before resuming play.
- The [mod tests](../tests/phase9_mods.py) checked broken dependencies, wrong versions, missing packs, cross-era paths and four save commands. One early cold run exceeded a shared 180-second test timeout during concurrent file copying. The verifier now checks the empty slot report on the first mount separately. The same installation then passed the gameplay checks. This does not establish a cold-start guarantee on other machines.
- All six development launchers passed the separate pause and resume test. Packaged Trilogy persisted the F5 change from Enter to V for Start over a restart. Reset restored every default. Four menu captures matched byte for byte. The [Classic regression](../tests/regression.py) passed both Continue paths and battle damage. The [window test](../tests/Window-Test.ps1) passed on private desktops. The clean clone matched all 139 stock captures, four state logs and the story save.

### Trilogy gameplay

On Windows, automated controller inputs played three independent profiles at accelerated speed. Each route began empty, reached credits, saved in West City and continued. Each recorded state and manual save matched the [previously verified runs](PHASE_8H_EXTRAS.md). This comparison used the expanded 406-room route. The route-specific 8H branches for purchases and Scouter targets were separate prior checks.

| Route | Input frames | Matching saves | Matching samples | Slowest observed first sample | Largest observed interval after startup |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct | 2,701,091 | 13 | 2,996 | 6.044 s | 0.914 s |
| Mixed | 2,867,736 | 15 | 3,180 | 6.085 s | 1.054 s |
| Completionist | 6,382,214 | 36 | 7,072 | 8.659 s | 2.511 s |

The 900-frame monitor used the existing 120-second startup and 10-second active-play limits. One short direct return segment completed between polls. Its on-disk sample and save matched. These measurements include process startup and simulation. They are distinct from normal-speed frame presentation.

### Standalone Classic

The packaged Windows player finished **1,785,600** frames in a single launch. It started with no save, collected all seven Dragon Balls, defeated Kid Buu, saved in West City, played the credits and returned to the title. An independent observer ran the same controls from the beginning. All **2,976** sampled locations and simulation ticks agreed. Both final manual saves were byte-identical. A fresh Continue loaded West City (4-1) with the clear flag set and left the slot unchanged.

The first sample arrived after 3.937 seconds. The longest observed interval between samples was 0.674 seconds. Accelerated replay took 238.008 seconds. The 600-frame samples captured the credits from frame 1,777,800 through 1,785,000 and the returned title at 1,785,600. Screenshots confirmed both screens. These are sample times.

The [Classic verifier](../tests/phase9_classic.py) starts both engines at the title in empty profiles. Its default input tests the first manual save. A full verification takes a private uninterrupted recording from title through credits with a final West City save. During route development, the tester could revisit earlier attempts. The final verification accepts only button presses and durations. It never restores a bookmark or stages an ending.

```powershell
python -B tests/phase9_classic.py "dist/Trilogy Windows"
python -B tests/phase9_classic.py "dist/Trilogy Windows" $privateRecording
python -B tests/phase9_classic.py "dist/Trilogy Windows" --review $privateRunFolder
```

### Normal-speed Windows checks

The final pair of private desktop runs used isolated copies of the Classic mansion and Trilogy postgame saves. The additional installation jobs had finished. The controls test sent window messages to exercise focus loss, held input cancellation, deliberate resume and 20 pause transitions per game. Geometry checks covered both views and fullscreen. The instrumented build handled 96, 120, 144 and 192 DPI notifications in both views.

| Measurement | Classic | Trilogy |
| --- | ---: | ---: |
| First presentation | 4.583 s | 3.629 s |
| Field sample | 90.059 s | 90.042 s |
| Presentations per second | 59.73 | 59.73 |
| Frame interval, 99th percentile | 17.328 ms | 17.259 ms |
| Longest frame interval | 18.565 ms | 19.822 ms |
| Longest audio callback gap | 13.503 ms | 18.224 ms |
| Longest measured pause response | 1.568 ms | 3.305 ms |

Concurrent work can still affect pacing. During another pair that overlapped other jobs including a content import, the longest Trilogy frame took 115.867 ms. The player continued and audio callbacks remained active. Close setup and finish imports before comparing play performance. These measurements cover one computer and short field samples. See the [earlier readiness review](READINESS.md) for separate longer-session evidence.

### Repeating the checks

The Windows integration tests require local imports and Python with Pillow. Supply three private paths in `$one`, `$two` and `$buu`. Use a Classic mansion slot from an earlier regression in `$mansion` and an earlier earned Trilogy slot in `$trilogy`. Keep both copies under `checks`. The [package test](../tests/phase9_windows.py) extracts a new disposable folder on each run. Use the installed package for the [controls test](../tests/phase9_controls.py).

```powershell
python -B -m unittest discover -s tests -p test_phase9_setup.py
python -B tests/regression.py
python -B tests/campaign.py
python -B tests/r9_launchers.py
python -B tests/phase9_mods.py
python -B tests/phase9_windows.py "dist/Trilogy Windows.zip" $one $two $buu --old-slot $trilogy --classic-slot $mansion
python -B tests/phase9_controls.py "dist/Trilogy Windows"
python -B tests/r9_windows.py --classic $mansion --trilogy $trilogy --seconds 90 --stock --dpi
```

### Hands-on review

The owner previously confirmed controller movement before and after reconnecting. The end-of-development review still needs a human first combat attempt, art in motion, listening, visible control guidance, the setup file picker and physical Alt+Tab. A physical window transfer between displays with different scales is unverified because all available displays used 100%. The candidate has no public binary release.
