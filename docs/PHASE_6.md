# Phase 6 · Legacy I on Windows

Open **Play Legacy I.exe → Legacy I → New adventure**. Press **Backspace**, leave **Objective** selected and press **X**. Walk right to Roshi and press **X** to talk. Read the prompt and press **X** again to accept or **Z** to leave. A gold diamond marks an object. An arrow points to a person. The compass beside the objective gives direction and distance in pixels.

The guided campaign starts on Kame Island at level 1. Its 64 story objectives and 20 optional objectives include 22 combat encounters. Winning the final battle on Namek leads directly into the opening of Legacy II as Future Trunks. Speak to Gohan, then use the blue save point. With [Phase 7](PHASE_7.md) installed the launcher shows **Trilogy**. Use **Backspace → Continue → X** here to begin the next chapter. Without the expansion, this is the last stop.

## Install once

[Build the tools and import Buu’s Fury](../README.md#build-on-windows-x64). Close the game. Use the two standalone USA revision 0 Legacy inputs in order. Replace the example filenames with your own.

```powershell
.\bin\wf-legacy.exe --campaign-one ".\input\Legacy I.gba" ".\input\Legacy II.gba" .\userdata\content
& ".\Play Legacy I.exe"
```

The launcher reads the installed packs. It does not need the cartridges connected after conversion. Converting again retains the previous generated pack under `.legacy-previous-*` and preserves the overrides folder. The smaller [Legacy Trials conversion](PHASE_4.md) can coexist with this campaign.

## Controls and progression

| Action | Default keys |
| --- | --- |
| Walk | Arrow keys |
| Use a marker, confirm, punch | X |
| Cancel, use the selected skill | Z |
| Cycle skill, guard | A, S |
| Journal, equipment and stat points | Enter |
| Flight menu outside battle | Backspace |
| System menu | Esc |

**Flight** lets you land near the current objective. Walk the last stretch and interact to advance. Select **Rest / save** to recover health and energy at this area's blue pad. Press **X** there to save. **Side trip** and **Revisit** use Left and Right to change destinations. During an outing, **Resume** takes you back to the main quest. You can pick up an unfinished outing again. A completed outing pays [125 Zeni](PHASE_8F.md) once. Finish trips before the final Frieza battle or revisit them after the Trilogy credits.

| Chapter | Changes to the party and world |
| --- | --- |
| I.1 · The Rescue | Return three magazines, cross the mountains, rescue the child and fight Raditz. The victory changes Goku's form while preserving his record. |
| I.2 · Snake Way | Collect the three spirits, train with Bubbles and Gregory, learn Kamehameha and return to Earth. |
| I.3 · The Saiyans | Rescue the stranded boy, fight the robbers and face Nappa and Vegeta. Use the save pad between encounters. |
| I.4 · Namek | Replant the village, open the vault and battle the Ginyu Force. The body swap temporarily blocks the beam. Restore it, reach the ship and fight all four Frieza forms. The story unlocks Super Saiyan before the last fight. |
| II · Future | The existing [handoff rules](../engine/crates/wf-core/src/eras.rs) preserve Goku, register Future Trunks separately, apply the level 30 floor and award 40 Zeni once. |

Victory requires the field enemy's defeat. Dismiss any level-up messages and press **X** to continue. Encounters have minimum entry levels so the main route works without optional grinding. Spend earned points in the Status menu.

## Saves and local edits

Manual slots live in `userdata/saves/legacy-one/`. Use **Continue 1** or the title screen for the first slot. Area changes write recovery checkpoints separately. Close the game and back up the save folder before recovery. This command replaces slot 1 from its checkpoint and keeps a copy of a different readable current save.

```powershell
.\bin\buus-fury.exe --campaign legacy-one --data .\userdata --content .\userdata\content --recover-slot 1
```

Copy an asset from `userdata/content/legacy-one/` to the same relative path under `userdata/content/legacy-one-overrides/` before editing. Saves check the content fingerprint. Use a fresh profile for experiments, or restore the previous content to resume an existing slot. Keep all generated assets, personal edits, reports and saves local.

- [Route](../engine/crates/wf-core/src/legacy/route.rs) defines the objective order, short original lines, character choices and encounter levels.
- [Map setup](../engine/crates/wf-core/src/legacy/install.rs) resolves actor and quest references into walkable positions. [Journey rules](../engine/crates/wf-core/src/legacy.rs) handle controls, quest state, rewards and validation.
- [Conversion](../engine/crates/wf-cli/src/bin/wf-legacy.rs) reads all 42 Legacy I maps, 75 source quest records and the Legacy II training map. The source records include unnamed conditions and actions. The 84 playable objectives are an authored adaptation with their own progression.
- [Windows storage](../engine/crates/wf-native/src/lab.rs) checks the installed files and the campaign-specific save record.

The guided route uses Flight and story transitions for travel. Original door scripts, ambient NPC routines, random encounters, retail dialogue, music and individual boss AI are outside this implementation. Fighters share Buu’s Fury combat and selected melee behavior. The engine uses its own character art where available and local converted sheets for missing actors. Future Trunks uses the younger Trunks motion set. The Ginyu swap changes move availability and uses Goku’s normal player art.

## Verify on Windows

Run the standard build and Classic regression. The optional controller test needs the three installed packs. It follows the objectives by reading live positions and sending buttons. At each stop it serializes a snapshot, validates it through the native slot reader and checks the round trip.

```powershell
pwsh -NoProfile -File .\Build-Windows.ps1 -Test -TestLegacyOne
python -B tests/regression.py
$run = Get-ChildItem .\checks\legacy-run-*\buttons.txt | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (!$run) { throw 'The route test has not completed.' }
python -B tests/legacy_one.py $run.FullName
pwsh -NoProfile -File .\tests\Window-Test.ps1 -LegacyOne -RunName ("one-" + (Get-Date -Format yyyyMMddHHmmss))
```

The [native test](../engine/crates/wf-native/src/legacy_test.rs) saves its button inputs under `checks`. The [process test](../tests/legacy_one.py) replays them through the executable, checks the resulting slot, then loads it in a fresh process. Omit the input argument to test only the opening, two load paths and recovery. The [window test](../tests/Window-Test.ps1) starts and closes the actual launcher twice with an isolated profile.
