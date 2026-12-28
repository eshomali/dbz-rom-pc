# Phase 8 · Buu’s Fury and the postgame

Open **Play Trilogy.exe → Trilogy**. Start on Kame Island or use an existing Trilogy slot. After the final Legacy II handoff, play the installed Buu’s Fury story from Snake Way. Stock town, overworld, combat, level gates and story scripts take over here. You no longer need the Legacy objective bar. **Play Buu's Fury.exe** still opens Classic and uses independent saves.

## Returning to earlier quests

1. Finish the Kid Buu story. Free travel opens before the credits. You can use the West City save pad now or return there after the ending.
2. At that pad, with a regular party member, press **Backspace** (Select). **X** still opens the ordinary pad interaction. The return trip starts on Kame Island with your current fighter.
3. Press **Backspace** again, select **Side trip**, use **Left / Right** to choose an unfinished path from either Legacy campaign and press **X**. Select **Objective** for the next marker. **Revisit** opens the earlier map list. **Rest / save** returns you to a blue pad.
4. Choose **Return → West City** to go back. A partial path keeps its completed steps. Pick it again to resume at the first unfinished step. Once all 13 paths are done the list is empty. Main story events stay complete. The Journal includes both the earlier tasks and native goals.

## Save behavior

- The first story credits write the active Trilogy slot at West City's save pad. The regular backup preserves the previous manual save. The credits finish and return to the title. Use **Continue** to resume. Viewing the credits in Options has no story effect.
- A chapter change after Snake Way makes a new recovery checkpoint eligible. The game waits until the player is in control on a regular pad. It stores the checkpoint separately from manual saves. For backup and checkpoint commands see [Phase 7](PHASE_7.md).
- Existing Trilogy saves retain schema 3, the original room names and their installed pack bindings. Only the original pad locations and the Snake Way crossing accept native field saves. Shared ship maps resolve the appropriate object list for each area and variant.
- Legacy I and II are guided adaptations. The Buu’s Fury campaign uses your installed local game. No original game content, saved games, captures or binaries belong in this repository.

## Integration details

The [party bridge](../engine/crates/wf-core/src/legacy/third.rs) uses the same fighter records across the seven-year jump. Gohan keeps his level, points and learned skills. Kid Trunks and Goten enter at their native levels on the Trilogy XP curve. Vegeta keeps his existing record with a one-time minimum of level 75. The native scripts handle temporary removals, guest characters and fusion. Future Trunks uses separate in-memory forms so that Kid Trunks’ scripted transformations never write back to the time traveller. The disk format keeps the original IDs.

The [script audit](../tests/third_audit.py) checks the installed US event index, inline calls, target links, character level gates, save pads and key event ordering. Its local report lists script IDs, calls, links and flags. Call counts can catch changes to the source data. They cannot prove that a particular branch is reachable or a grant is correctly guarded in every playthrough. The native content still governs item rewards and shops.

## Verification on Windows

Use a local install with all three packs. The build runs the Rust library and storage tests. The opt-in event test creates its own profile under `checks`, follows a direct route through Legacy I and II and prints the path to its fixtures. To run it against an existing test save instead, set `WF_THIRD_TEST_SLOT` to a private pre-tournament Trilogy fixture. The full deferred-path test expects a direct run with all side quests untouched.

```powershell
python -B tests/third_audit.py
pwsh -NoProfile -File .\Build-Windows.ps1 -Test -TestLegacyThree
$fixture = Get-ChildItem .\checks -Directory -Filter 'third-run-*' |
    Where-Object { (Test-Path -LiteralPath (Join-Path $_.FullName 'clear.sav')) -and
                   (Test-Path -LiteralPath (Join-Path $_.FullName 'earth.sav')) } |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
python -B tests/legacy_three.py $fixture.FullName
python -B tests/regression.py
```

| Check | Coverage |
| --- | --- |
| [Installed content](../tests/third_audit.py) | 522 events, 774 inline scripts, 452 areas, 26 character-specific gate calls, 44 regular save triggers and two special ones |
| [Event test](../engine/crates/wf-native/src/third_test.rs) | Real native time jump, late arrivals, the Gotenks button sequence, duplicate training, Vegito, separation, free travel, lobby trigger, full credits and title return in Trilogy and an independent Classic ending fixture |
| [Deferred paths](../engine/crates/wf-native/src/legacy_test.rs) | 122 main tasks through the crossing, then all 13 paths with six field fights and 157 completed tasks in total |
| [Windows processes](../tests/legacy_three.py) | Both Continue paths, manual saving on Earth, backup integrity, a saved Kame Island visit, return to West City and resuming a partially finished quest with one reward |

**Remaining release check.** The test drives Legacy I and II with buttons. In III it starts selected events directly and positions the player in the lobby before walking into the ending. It also checks the save codec with a fixture at every pad. This leaves ordinary progression between scenes, all level requirements, the complete boss battles and a continuous new-game-to-credits run to verify by playing. Keep a backup before using a valued slot.
