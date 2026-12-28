# Phase 8C · Local travel

You can now walk from Kame Island into Kame House, save indoors, reload and walk back to the beach. The route to the landing site opens when you finish the magazine hunt and speak to Roshi again. In West City, finish the meeting with Bulma before trying the Circuit Shack or the east street.

## Setup

Build the [Windows engine](../README.md#build-on-windows-x64) and install [Legacy I](PHASE_6.md#install-once) and [Legacy II](PHASE_7.md#local-installation). Legacy I reads the existing installed maps and quest records. For Legacy II travel, use the same standalone US revision 0 input you used for the second campaign. Adjust the example input path as needed.

~~~powershell
.\bin\wf-legacy.exe --campaign-travel ".\input\Legacy II.gba" .\userdata\content
& ".\Play Trilogy.exe"
~~~

This optional conversion adds a private `legacy-travel` folder to `userdata/content`. It leaves the original packs, [era artwork](PHASE_8B.md) and save fingerprints intact. The old guided route still works without the travel pack. A malformed or incompatible travel pack stops loading with an error. Reinstall it from the supported input. Keep the generated files and your saves local.

## Controls

| Action | Default keyboard |
|---|---|
| Use the nearest marked door, edge or short flight | **X** beside a blue door. A gold lock shows the missing requirement. |
| Choose the door over a nearby objective or save pad | Hold **S** and press **X**. On a controller use the right shoulder with the action button. |
| Finish a Legacy I task and walk to the next room | Use **S+X** on the dialogue or victory screen when the walk prompt appears. **X** alone keeps the usual guided movement. |
| Recover your bearings or reach another region | **Backspace → Objective → X**. Flight also has Rest / save, Revisit and the available party controls. |

Door use only changes the room and position. It cannot win a battle, complete a task or start the next era. Combat, victory prompts and active menus take precedence. An interior with a save pad supports the usual manual save. A connecting street has no pad. Its Flight menu uses the objective's room as a base, or Kame Island after the credits without an active objective. Entering a passage leaves both the manual save and the last recovery checkpoint intact.

## What the engine connects

### Legacy I

The [first game reader](../engine/crates/wf-core/src/legacy/travel/first.rs) binds 95 original zones, three quest-added exits and nine scene crossings to the 42 original fields. The fourth added exit has an inverted rectangle. The fruit quest's direct warp provides the same destination. Scenes use explicit interaction at the task or actor, with progression checks.

Seven changes to collision are applied from completed quests on each room load. [Eight short flights](../engine/crates/wf-core/src/legacy/travel/hops.rs) add 16 directions between separated walkable areas in Mountain Pass, HFIL, Ruined Village and Port Cabin. These are fixed crossings with grounded endpoints. The source flight masks were checked along the segments. The 8C baseline had **123 directed interactions**, including same-room warps and returns. The [R2 update](R2_I.md) adds four more short flights and their returns for a total of 131.

### Legacy II

The [local importer](../engine/crates/wf-cli/src/bin/wf-legacy/legacy_travel.rs) reads 586 direct exits and 69 conditional records. The [runtime selection](../engine/crates/wf-core/src/legacy/travel/passages.rs) yields **325 directed exits** and **126 additional connecting maps**. These maps provide terrain, collision and exits. Their original NPCs, combat encounters, events and treasure are outside this pass.

- Only reciprocal links reachable from the guided present-day fields are eligible. Each passage requires access to its nearest guided room. Ties require both neighborhoods. The four West City shops open after the meeting. Future maps retain their separate guided timeline.
- The engine checks a 16 by 8 pixel footprint and a neighboring step before placing a marker or arrival. Long edges retain the crossing lane within a continuous strip of safe ground.
- The conditional links, ambiguous labels, unresolved clear flags, disconnected groups and one-way routes remain closed. In particular, the original 323 → 324 Games gate is outside this selection. Its story route remains guided.
- The pairs 55 ↔ 58, 66 ↔ 96, 117 ↔ 118, 186 ↔ 187, 211 ↔ 212 and 230 ↔ 232 lead to disconnected walk areas. Only the north opening between 50 and 55 is used. Two inaccessible thresholds in 101 are omitted in favor of the walkable route to 98.
- The travel pack also corrects layer offsets, scrolling or alpha blending in 217 converted map descriptions. The engine loads the relevant subset. The editable source pack and its old preview images stay unchanged. The [R2 layer update](R2_LAYERS.md) adds the repeating screens, including the later layout. Put local edits in `legacy-travel-overrides`. Existing `legacy-two-overrides` map edits have priority.

| Local crossing | Required leader and level |
|---|---|
| 55 → 56 | Goku 35 |
| 98 → 107 | Future Trunks 50 |
| 173 → 174 | Piccolo 50 |
| 184 → 196 | Gohan 15 |
| 317 → 318 | Goku 40 |

These requirements apply to those local doors. The guided route can independently reach destinations on the far side of some gates. Piccolo's level 50 and Trunks' availability need a balance and timeline review. The current guided progression may leave optional doors inaccessible. This pass keeps the source requirements and makes no changes to XP or roster availability. See the [baseline inventory](PHASE_8A.md) and [remaining milestones](TRILOGY_PLAN.md#delivery-order).

## Windows results

The guided runs completed 84 Legacy I objectives and 73 Legacy II objectives. The cleared-slot probe checked all 448 directed interactions. The test leader crossed 445 and was refused at three character gates. The controller replay verified both access states at the landing site and Circuit Shack, including a trip into passage 66 and back with the same street position. The old training slot also loaded without the optional pack.

## Reproduce the checks

Use the installed local content and default overrides. All test profiles belong under `checks`. The full controller replay requires the optional travel pack.

~~~powershell
pwsh -NoProfile -File .\Build-Windows.ps1 -Test -TestLegacyOne -TestLegacyTwo -TestLegacyThree
$run = Get-ChildItem .\checks\legacy-run-*\second.txt | Sort-Object LastWriteTime -Descending | Select-Object -First 1
python -B tests/travel.py $run.FullName
python -B tests/legacy_one.py (Join-Path $run.DirectoryName 'buttons.txt')
python -B tests/legacy_two.py $run.FullName
$third = Get-ChildItem .\checks\third-run-*\clear.sav | Sort-Object LastWriteTime -Descending | Select-Object -First 1
python -B tests/legacy_three.py $third.DirectoryName
python -B tests/regression.py
~~~

- [Windows process tests](../tests/travel.py) use controller inputs from a fresh start and a completed Legacy I test slot. They cover both Kame House reload paths, quest confirmation in place, the landing lock, a West City street, checkpoint preservation and the Circuit Shack lock, save and return.
- [Engine probes](../engine/crates/wf-native/src/legacy_test/travel.rs) use copies of the cleared test world. They round-trip the 96 persistent rooms through the slot codec and check rejection of temporary passage IDs. They place a walker at each threshold, press the action buttons and check the resulting fade, room, position, collision and journal or blocked interaction. A separate local collision search checked that each selected Legacy II region has a route back to a guided room with its gates open.
- The staged probes skip the walk to each threshold. The [third campaign event tests](PHASE_8.md#verification-on-windows) also use staging. Full controller walks in every region, per-fighter balance, remaining original scripts and an uninterrupted run from the island to credits are still open.
