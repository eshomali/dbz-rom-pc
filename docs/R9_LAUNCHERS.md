# R9 Windows launcher checks

The Windows release with engine SHA-256 prefix `936f5dade2138d35` passed all six launcher routes, seven error dialogs, both first-use prompts, Classic pack recovery and explicit profile startup. The six private field captures showed Snake Way in Classic, the forest save point in the lab, and Kame Island in the other four modes. All six pause headings matched and disappeared on resume. The same engine passed the separate Options credits and postgame replay below.

Run this after building the Windows executables and installing the local packs. It needs Windows, Python 3.10 or later and Pillow.

```powershell
python -B -u tests/r9_launchers.py
```

Use `--install` to point at another build tree and `--content` to select its pack source. Keep both paths local. The test creates an isolated tree under `checks/r9/launcher`, hashes the six wrappers and the engine, copies named layers, and starts each wrapper from a different working directory. It never copies the source ROM, cached ROM, saves, settings, input bindings or mods. Each process tree runs on a new Windows desktop that stays hidden. Input targets only those windows. Review the private screenshots alongside the assertions. Keep captures, logs, profiles, packs and binaries out of Git.

## Classic launcher behavior

- An explicit file argument requests an import. With no file argument, the default profile can discover a single `.gba` in `input` on first use.
- Discovery stops when there is a cached ROM, an installed base directory or an interrupted swap awaiting recovery. This protects an editable installation after the player removes the cached cartridge.
- `--mute` and `--data FOLDER` work for Classic as well as the campaign launchers. A separate Classic profile uses its own installed content and never auto-imports from the main input folder. A campaign profile still reads the shared installed packs and stores its own logs and progress.

## What to check

The [launcher test](../tests/r9_launchers.py) starts with no engine, then adds it, the lab example and the packs in stages. It checks the seven dialogs below, including the launcher's exit status. It also checks the empty Classic prompt and the error row after discovery of one invalid file. That file stays in place while the test starts the installed base without a cached cartridge, simulates interruption during replacement of the Classic pack and reopens the recovered base with an explicit profile.

| Missing or invalid input | Visible recovery information |
| --- | --- |
| Engine | Windows build script |
| Profile argument | Expected folder |
| Lab example | Missing campaign file path |
| Classic base | Import Classic first |
| Legacy samples | Samples pack path and converter |
| Legacy I | Campaign pack path and converter |
| Legacy II | Campaign II converter option |

Each launch enters the campaign menu and opens the slot screen. The test chooses New adventure in Legacy I and Trilogy, New route in Era Test and Quick start in the other three. It captures the field, pauses and resumes, then closes normally. The harness checks the window title, compares the static pause heading with Classic and checks for a muted game startup in the corresponding log. Review the actual fields and menu labels in the captures. A Windows job contains each launcher and its children, including during an unexpected test process exit.

| Executable | Expected mode |
| --- | --- |
| Play Buu's Fury | Classic with only the base installed |
| Play Trilogy Lab | Bundled lab example |
| Play Legacy Trials | Imported samples |
| Play Era Test | Staged finales |
| Play Legacy I | First campaign before installation of Legacy II |
| Play Trilogy | Combined campaign with all layers and local overrides |

## Credits and postgame

Use the [R8 visit test](../tests/r8_visits.py) with private copies of a postcredits West City save whose egg quest is untouched and a precredits Earth save. For example, with those files already under checks, run

```powershell
python -B -u tests/r8_visits.py checks/clear.sav checks/earth.sav --exe bin/buus-fury.exe
```

This is a separate headless input replay on the Windows engine. It skips the title Options credits, watches the full pause Options roll, verifies a return to the correct menus and checks unchanged saves. It then checks West City returns, a partially completed quest, both Continue paths and one 125 Zeni reward. These checks cover two Options paths. The story ending and an uninterrupted trilogy playthrough are separate work.

The private desktop tests use targeted Windows key messages. They provide no physical controller, display, audible playback or real-world input latency evidence.
