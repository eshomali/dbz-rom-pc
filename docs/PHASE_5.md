# Phase 5 · One slot through three eras

Open **Play Era Test.exe → Era Test → New route**. Use the arrow keys to choose a row and Enter to confirm. Choose **Continue 1** on your next visit if you used the first slot. You can also load from the title screen.

This short Windows route connects the two [Phase 4 samples](PHASE_4.md) to the playable opening of Buu’s Fury. It stages the outcomes on Namek and at the end of the Cell story. You play the island, the training sequence and the Other World opening. The full earlier campaigns are scheduled for [M6 and M7](TRILOGY_PLAN.md#delivery-order).

## Play the route

Build the [Windows launchers](../README.md#build-on-windows-x64), import your own base game and [convert the two Legacy inputs](PHASE_4.md#convert-the-local-maps) once. If Legacy Trials already runs on this build, the same installed content works here. Use Classic for a full Buu’s Fury playthrough. Legacy Trials still lets you revisit the sample maps.

1. **Kame Island.** Face Roshi on the right and press **X**. Go slightly north, then east. Face the beach opponent and use **Z**. Close the level messages with **X**. Talk to Bulma if you want to finish the optional advice quest. Press **Enter** to customize Goku. The [sample controls](PHASE_4.md#island-and-house) describe spending a point and taking off his shirt.
2. **First crossing.** Walk north to Kame House under the gold arrow. Inside, use **X** on the blue **SAVE** pad on the left. Go right to the gold **II** marker and press **X**. Future Trunks takes over in the training area. The checkpoint notice shows the current slot after a successful write.
3. **Training.** Save northwest of the starting position. Talk to Gohan on the left, then press **X** at **SWAP** on the right. Win the spar to the north as Gohan, switch back and report to Gohan as Trunks. Use **HOME** to return to the island as Goku.
4. **Second crossing.** Go back into the house. Save on the left again. Press **X** at the gold **III** marker. You take control of Goku with his halo on Snake Way, without a new game or a title screen.
5. **Other World.** Follow the path east and speak to the characters along the way. Complete the opening objective in Yemma’s office and continue to Grand Kai’s Mansion. Save at the blue pad near the south exit. The tested route continues outside to the east, wins the fight by the cave, and returns to this pad to save and reload again.

The mansion is the last supported manual save location for this preview. Later Buu chapters, forced party changes and postgame saves still need the M8 work. Use a separate Classic slot for those chapters. The test uses the existing Trunks animations for young Future Trunks and keeps his record separate from Kid Trunks.

## What carries forward

| Event | Active fighter | Example wallet | Persistent changes |
| --- | --- | ---: | --- |
| Beach clear | Goku | 10 | 30 XP, level 3, a point to spend |
| I to II | Future Trunks | 50 | Goku and Future Trunks reach at least level 30. Goku retains his transformation unlock. |
| Training report and return | Goku | 70 | Gohan retains sparring XP. Goku gains his return skill. |
| II to III | Goku with halo | 170 | Goku reaches at least 60, Gohan at least 55. The opening uses Goku’s three Classic skills. His transformation stays learned. |
| Cave guard defeated and mansion revisited | Goku with halo | 185 | The test collected 15 Zeni on the way and saved at level 61 with 19,000 XP. |

The wallet totals follow the test inputs. The two boundary awards are 40 and 100 Zeni. Play time, supplies, equipment, spent points, inactive fighters, learned moves and the journal stay with the slot. The Other World opening initializes its own local script registers, map flags and callbacks. The level curve uses the installed game’s XP increments after level 60.

## Recover a crossing

Era Test has three slots under `userdata/saves/era-test/`. A normal Continue reads a manual slot. Crossing writes a separate `slot1.sav.checkpoint` for slot 1, with the preceding crossing in `slot1.sav.checkpoint.bak`. Walking through a doorway or pressing **SWAP** leaves the checkpoint alone. A failed write offers a retry.

To resume **at the latest crossing**, close the game, back up the save folder and run the following command in PowerShell from the repository root. Substitute your slot number for `1`.

```powershell
.\bin\buus-fury.exe --campaign era-test --data .\userdata --content .\userdata\content --recover-slot 1
```

This replaces the manual slot with the validated checkpoint. The previous manual file is retained as `slot1.sav.before-restore-*` if different. Open the launcher and use **Continue 1**. To restore the previous manual backup instead, use `--restore-slot 1` with the same campaign and paths. Keep the same installed maps and overrides. Changing them can invalidate the content fingerprint.

## Verify on Windows

```powershell
pwsh -NoProfile -File .\Build-Windows.ps1 -Test
python -B tests/regression.py
python -B tests/eras.py
```

The [route test](../tests/eras.py) uses fresh profiles under `checks/`. Its two deliberate Windows sharing violations deny the final rename after the temporary file and backup have been written. It checks both previous files, retries each crossing, compares repeated results and restores each checkpoint in a new process. It also rejects an incomplete finale with a valid checksum and checks the level 61 threshold. The playable route follows button inputs. Only the failure and validation cases prepare files directly.

The [Classic comparison](../tests/regression.py) measures the party, position, skills, script state and eight changes in map, flags or triggers from Snake Way through the mansion. It permits differences in money and earned stats. The combat test then checks the cave victory event, the return to the mansion, the second manual save, the untouched crossing checkpoint and a fresh process reload.

For the visible [Windows launcher test](../tests/Window-Test.ps1), use the newest successful run from this build. It copies both pre-crossing backups into an isolated test profile and checks the two slot numbers independently. Let the test windows finish.

```powershell
$run = Get-ChildItem .\checks -Directory -Filter 'eras-*' |
    Where-Object { Test-Path (Join-Path $_.FullName 'result.json') } |
    Sort-Object Name -Descending | Select-Object -First 1
if (!$run) { throw 'Run tests/eras.py first.' }
pwsh -NoProfile -File .\tests\Window-Test.ps1 -EraTest $run.Name -RunName ("era-" + (Get-Date -Format yyyyMMddHHmmss))
```

## Where to edit

- [Era rules](../engine/crates/wf-core/src/eras.rs) control prerequisites, level floors, skills, rewards, party changes and entry into Other World. They prepare a candidate party and random stream before updating the live story.
- [Era Test](../engine/crates/wf-core/src/era_test.rs) supplies the staged finale outcomes and validates the supported rooms. Future chapters should earn these events as part of their own quests.
- [Native campaign records](../engine/crates/wf-native/src/lab.rs) bind saves to the campaign and installed content. [Windows storage](../engine/crates/wf-native/src/storage.rs) writes and recovers checkpoints independently of manual saves.

Keep game files, converted content, screenshots, test reports and saves local.
