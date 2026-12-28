# Phase 7 · Legacy II and the crossing to Other World

**Play Trilogy.exe → Trilogy** opens the connected campaign. Choose **Continue 1** to use an existing first slot, or **New adventure** to start on Kame Island. If you have already finished Legacy I, speak to Gohan in Future Training if his marker is still visible. When the objective bar offers **Continue II**, press **Backspace → Continue → X**. The first fight is a spar with Gohan.

The Phase 7 route ends its verification at Grand Kai’s mansion. [Phase 8](PHASE_8.md) extends the connected slot to the later Buu’s Fury chapters and postgame. The separate **Play Buu's Fury.exe** launcher still opens Classic.

## Local installation

[Build on Windows and install Classic](../README.md#build-on-windows-x64). Use your own standalone US revision 0 inputs. From the repository root, run the first command only if the [Phase 6 pack](PHASE_6.md) is missing. Replace the example input paths as needed.

~~~powershell
.\bin\wf-legacy.exe --campaign-one ".\input\Legacy I.gba" ".\input\Legacy II.gba" .\userdata\content
.\bin\wf-legacy.exe --campaign-two ".\input\Legacy II.gba" .\userdata\content
& ".\Play Trilogy.exe"
~~~

The original **Play Legacy I.exe** shortcut recognizes the installed expansion too. Both shortcuts use the same three manual slots under `userdata/saves/legacy-one/`. Classic, Era Test, Trilogy Lab and Legacy Trials remain separate. The cartridge files can stay offline after conversion.

## Flight and progression

Press **Backspace** outside combat. Use **Up / Down** to select a row, **Left / Right** to cycle choices and **X** to confirm. **Z** cancels. During battle, press **X** to punch, **Z** to use your skill, **A** to change skills and **S** to guard. **Enter** opens the menu with the journal and status points.

| Flight row | How to use it |
| --- | --- |
| Objective | Land within reach of the next marker. Press X to read the prompt and X again to accept. Victory requires defeating the field opponent. Dismiss any level messages and press X to continue. |
| Rest / save | Heal the active fighter and land at a blue pad. Press X there to save. Resting alone leaves the manual slot unchanged. |
| Side trip / Resume | Start a trip or return to the main story. Completed steps persist when you leave and return. Each finished trip pays [125 Zeni](PHASE_8F.md) once. |
| Revisit | Return to visited areas in the active timeline. The future has a separate set of destinations. |
| Party | Switch among available fighters. The active fighter carries the shared gear. Each keeps a separate build, moves, health and energy. Some scenes require a specific fighter. |
| Shop | After meeting Bulma in West City, buy a rice ball for 125 Zeni, a burger for 350 or a steak for 1,550. Only affordable items that fit in the bag appear. The shop closes in the future. |

| Chapter | What changes |
| --- | --- |
| II.1 · Two Futures | Train, defend Pepper Town, unlock Trunks’ transformation and go back in time. Defeat Frieza and deliver the medicine to bring Goku back with his original progress. |
| II.2 · Androids | Recruit Gohan, Piccolo and Vegeta. Recover Capsule Corp’s cargo and train. Vegeta unlocks Super Saiyan. Trunks rejoins in the south. Goku leaves the party while ill. |
| II.3 · Cell Games | Reunite Piccolo with Kami, confront Imperfect Cell, recover the plans and cure Goku. Cell changes after each absorption. Train Gohan, enter the tournament, take over from Goku and defeat Cell after Goku’s sacrifice. |
| II.4 · Homecoming | Return as Trunks to fight both Androids and Cell in his own time. Give the report. Finish any pending side trips and save before accepting **Leave for Other World** at the sky platform. |

The six trips cover the lost record, jungle rescue, sparring ring, controller plans, New Namek and snow rescue. Check the journal for completed steps. The trips award food, collectible records or extra points for Vegeta, Trunks, Piccolo and Gohan. You can resume unfinished Legacy II trips after Trunks returns. After departure, unfinished trips reopen on the postgame revisit.

## Crossing and recovery

Goku enters Snake Way with his halo, Kamehameha and Instant Transmission. On a new run Goku earns level 60 and Gohan earns 55 before the crossing. Older saves keep these minimums. The crossing awards 100 Zeni and retains the party records and quest history. Classic world flags begin clean. Area changes make a separate recovery checkpoint. The Snake Way checkpoint stays available as you walk to the mansion, where you can save normally.

To resume from a checkpoint, close the game, back up your saves and run this command for slot 1. Recovery validates the record and keeps a copy of a different readable manual save.

~~~powershell
.\bin\buus-fury.exe --campaign legacy-one --content .\userdata\content --data .\userdata --recover-slot 1
~~~

## Local edits

- [Route](../engine/crates/wf-core/src/legacy/second.rs) defines destinations, dialogue, event order, fight levels and excursions. [Party rules](../engine/crates/wf-core/src/legacy/journey.rs) control who can play, transformation gates, prices and rewards. Rebuild after editing Rust.
- [Conversion](../engine/crates/wf-cli/src/bin/wf-legacy.rs) indexes 327 areas, writes 326 field layouts including one blank staging scene and leaves the dedicated flight map out. The campaign visits 53 additional maps plus the existing training room. Conversion also captures 19 actor sheets and the categories of 43 journal entries.
- Keep generated files under `userdata/content/legacy-two/`. Put customized files at the matching relative paths under `userdata/content/legacy-two-overrides/`. For example, copy `maps/l2_001/map.json` there to edit the Pepper Town layout. Reimport retains the overrides. Started Legacy II saves check the installed route maps and character files. Keep a backup of the original files with each save before experimenting. Existing Legacy I saves use their original content check until you enter Legacy II.

The 58 story objectives and 15 optional steps are a guided adaptation with original short prompts and 33 combat encounters. Travel uses Flight. The game uses Buu’s Fury combat and character art, with converted art for missing opponents. Trunks uses the younger motion set. Gohan’s second stage uses the alternate Super Gohan form with increased strength and power. The route does not implement every interior, retail dialogue or music, free-roaming original scripts, or individual boss AI.

## Verification

With all three local packs installed, use PowerShell 7. The [input test](../engine/crates/wf-native/src/legacy_test.rs) plays I, serializes the handoff, restarts, plays II and checks each snapshot. The [process test](../tests/legacy_two.py) replays the captured buttons and tests recovery and the mansion. The [window test](../tests/Window-Test.ps1) works in a separate profile. To test a previous build, substitute a completed Phase 6 test slot from inside `checks` for `$slot`. The process test expects all 84 earlier objectives, including the optional trips.

The Windows release run completed 157 objectives and 55 fights across both Legacy campaigns. The second half also passed from a pre-expansion test save. A second process recovered the Snake Way checkpoint, saved in the mansion and left it through both load paths. The window test reopened the first Legacy II objective. All test profiles and captures stay local.

~~~powershell
pwsh -NoProfile -File .\Build-Windows.ps1 -Test -TestLegacyOne -TestLegacyTwo
python -B tests/regression.py
python -B tests/conversion.py ".\input\Legacy I.gba" ".\input\Legacy II.gba"
$run = Get-ChildItem .\checks\legacy-run-*\second.txt | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (!$run) { throw 'The Legacy II test has not completed.' }
$slot = Join-Path $run.DirectoryName 'saves\legacy-one\slot1.sav'
python -B tests/legacy_one.py (Join-Path $run.DirectoryName 'buttons.txt')
python -B tests/legacy_two.py $run.FullName $slot
pwsh -NoProfile -File .\tests\Window-Test.ps1 -LegacyTwo $slot -RunName ("two-" + (Get-Date -Format yyyyMMddHHmmss))
~~~
