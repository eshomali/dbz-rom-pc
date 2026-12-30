# DBZ ROM PC

A native Windows workspace for the Rust engine behind **Buu’s Fury**. The long-term goal is one continuous campaign spanning **The Legacy of Goku**, **The Legacy of Goku II** and **Buu’s Fury**, with one set of controls, combat rules and character animations.

**Playable today** — the standalone Buu’s Fury campaign, local battles and a guided journey through Legacy I and II into Buu’s Fury. The connected slot now supports the native story, credits and postgame revisits. Three automated playthroughs reached credits and saved again in West City. The project contains source code, build metadata, a mod example and scripted test inputs. Users supply the game locally.

**[Set up Trilogy on Windows](docs/PHASE_9.md)** · Open **Trilogy Setup.exe** in a local Windows package, choose your own three standalone US games and select **Install Trilogy**. Open **Play Trilogy.exe → Trilogy → New adventure**. The [local packaging steps](docs/PHASE_9.md#build-a-local-package) start from this source tree. Distribution remains on hold.

[**Read the continuous campaign plan**](docs/TRILOGY_PLAN.md) · [Chapter order](docs/TRILOGY_PLAN.md#player-journey) · [Progression](docs/TRILOGY_PLAN.md#progression-and-combat) · [Delivery milestones](docs/TRILOGY_PLAN.md#delivery-order)

**Phase 1** — [Read the inventory and conversion risks](docs/PHASE_1.md) or [run the offline inventory tool](docs/INVENTORY.md) against your own standalone US games. The tool reads metadata for planning. It does not install either Legacy campaign.

**Phase 2** — After importing Classic, double-click **Play Trilogy Lab.exe**. [Trilogy Lab](docs/PHASE_2.md) lets you test a level-1 start, two linked rooms, manual saves, crossing checkpoints and three independent slots. It uses the Windows story engine and your installed base. The two rooms are a development fixture.

**Phase 3** — [Shared progression and party rules](docs/PHASE_3.md) are active in Trilogy Lab. Walk right to play as Gohan and left to return as Goku. Each fighter keeps their own XP and skills. Check the Journal for progress and the Status page to spend points.

**Phase 4** — [Convert both Legacy inputs](docs/PHASE_4.md) and open **Play Legacy Trials.exe → Legacy Trials → Quick start**. Talk to Roshi on Kame Island, clear the beach and enter Kame House. The note leads to a training quest for Future Trunks and Gohan. The samples use Buu’s Fury movement and combat with independent saves.

**Phase 5** — Open **Play Era Test.exe → Era Test → New route** after the Phase 4 conversion. [Play both crossings in one slot](docs/PHASE_5.md). The gold **II** and **III** markers in Kame House stage the unfinished finales. Keep your build through training, Snake Way, the mansion save and the fight at the cave. Era Test uses its own manual saves and recovery checkpoints.

**Phase 6** — [Install the Legacy I campaign](docs/PHASE_6.md) with `wf-legacy --campaign-one`, then open **Play Legacy I.exe → Legacy I → New adventure**. Use **Backspace → Objective → X** to fly near Roshi. The guided adaptation connects the island, Snake Way, the Saiyans and Namek to Future Trunks’ training area. It uses its own saves.

**Phase 7** — [Add the Legacy II pack](docs/PHASE_7.md) with `wf-legacy --campaign-two`. Open **Play Trilogy.exe → Trilogy**. Continue your Legacy I slot or start on Kame Island. At the end of Future Trunks’ training, press **Backspace → Continue → X**. Play as five fighters across the Androids and Cell Games chapters, return to the future and cross into Snake Way.

**Phase 8** — [Continue through Buu’s Fury](docs/PHASE_8.md) using the same Trilogy slot. Once free travel opens after Kid Buu, press **Backspace** at the West City save pad to revisit unfinished Legacy quests. The first story credits save the slot there.

**Phase 8A** — [Audit campaign content](docs/PHASE_8A.md) against the three original inputs. The private offline report links source placements to guided objectives, checks fight graphics and distinguishes original level requirements from unverified labels. World travel, art, story and full playthrough checks remain open.

**Phase 8B** — [Install era-specific artwork](docs/PHASE_8B.md) with `wf-legacy --campaign-art`. The guided campaign can use distinct Future Trunks and Gohan appearances, matching portraits and directional enemy attacks. Revision 5 includes 141 sheets and 13 portraits. Some poses are adaptations.

**Phase 8C** — [Walk through Legacy doors and interiors](docs/PHASE_8C.md). Use **X** at a door, or **S+X** where a save point or objective overlaps it. Install the optional Legacy II connections with `wf-legacy --campaign-travel`. Flight remains available throughout the guided campaign.

**Phase 8D** — [Review the story and party rules](docs/PHASE_8D.md). Help River Town before heading to the crater. After the time chamber, collect all seven Dragon Balls for Dende and enter the Games with Goku. Older slots already at the Games or beyond keep their history. The local story report compares all 166 guided objectives with the two Legacy games.

**Phase 8E** — [Play the revised fights](docs/PHASE_8E.md). Watch the round indicator for Vegeta’s second form, No. 17’s pursuit, Trunks’ duel with Cell and the Cell Games. Fighters switch automatically during the Junior encounters. Save at a pad before starting a fight.

**Phase 8F** — [Check earned levels and doors](docs/PHASE_8F.md). New Trilogy saves earn combat and training XP. Objectives show individual and team bonuses. The guide covers the five playable Legacy II level gates, reserve help after the credits, shop prices and the first level-65 door in Buu’s Fury.

**Phase 8G** — [Open the Journal](docs/PHASE_8G.md) in Legacy II or on a postgame revisit with **Backspace → Up → X**. Track 25 Golden Capsules, seven rescues, three sparring rounds and four trophies. Hercule has a guest circuit and a level-50 finale. The guide explains adapted content and how to save partial progress.

**R1–R9 readiness** — [Read the consolidated Windows review](docs/READINESS.md) for the campaign, field, combat, collection and recovery results, the limits of automated testing and the remaining hands-on checks.

**Phase 8H** — [Follow the three timed Windows playthroughs](docs/PHASE_8H.md) from a fresh start on Kame Island through credits and the return to West City. The [follow-up checks](docs/PHASE_8H_EXTRAS.md) cover room discovery, Scouter targets, purchases and Windows loading. These checks use automated gameplay.

**Phase 9** — The [Windows candidate](docs/PHASE_9.md) passed automated installation, upgrade, rollback and controls checks. Windows now waits for the next game tick and loads indexed portraits without scanning the installation. See [measured frame times](docs/PHASE_9.md#frame-pacing-and-first-dialogue), [Trilogy](docs/PHASE_9.md#trilogy-gameplay) and [Classic](docs/PHASE_9.md#standalone-classic) results, and the [hands-on checklist](docs/PHASE_9.md#hands-on-review).

**R1** — [Replay the Other World tournament](docs/R1.md) · [Inspect the original inventory](docs/R1_INVENTORY.md). Two cold campaign runs, a mansion Continue and Classic reached playable Gohan on Earth. See the [repair plan](docs/PRE_8H_REPAIR_PLAN.md) and [door register](docs/PRE_8H_GATES.csv).

**R2** — [Explore fields and restricted doors](docs/R2.md). Press X at a marker, S+X for travel near a pad or objective, or A+X to inspect a Legacy I reading region. [Legacy II](docs/R2_II.md) adds switches, short flights, 250 connecting rooms and nine later layouts. The [first-visit checks](docs/R2_II_FIRST.md) reached all 309 playable source areas and checked all 22 signs on both routes. Use Party inside a connecting room to change fighters in place. The [native audit](docs/R2_III.md) accounts for all 950 transition records. [Controller runs](docs/R2_EARNED.md) crossed all 26 native wall stages with earned levels. They include the two Gotenks gates and both final-wall orders. The continuous playthroughs remain on hold.

**R3** — [Follow the story changes and verification](docs/R3.md). Before Raditz, open Flight with **Backspace** and choose **Meet**. Hold **A** and tap **Backspace** to use Solar Flare once learned. [Install the optional conversations](docs/R3_I.md#import-and-check) to read with **A** at supported Legacy I prompts. Use the arrow keys at a group hand-in to deliver one item at a time. Legacy II now has 84 Journal outings, including 32 memories. Completing Roshi’s lessons unlocks charged attacks during II.

**R4** — [Review the character and combat changes](docs/R4.md). Reimport the optional artwork for the [restored actors](docs/R4_ONE.md), training mentor, corrected portraits and directional cues. Existing saves and both older artwork revisions still load. [Inspect the local inventory](docs/R4_INVENTORY.md) or play the [private gameplay clips](docs/R4.md#private-playback). The [final animation review](docs/R4_FINISH.md) accounts for all 1,052 motion checks. The [museum route](docs/R4_MUSEUM.md) earned and donated all 40 exhibits, checked the displays after reload and verified both Gogeta flight actions in Story.

**R5** — [Combat and retry results](docs/R5.md) cover all 64 guided rounds and 56 native combat windows. [Visible hit and guard cues](docs/R5_IMPACTS.md) help show where attacks land. Reimport the [optional artwork](docs/PHASE_8B.md#install-and-inspect) for No. 16 and [field encounters](docs/R5_FIELDS.md). Hold the left shoulder while moving to avoid starting a new encounter.

**R6** — After Gregory, open Flight with **Backspace** and choose **Gear**. Gloves add strength and tabi add speed. Both improve defense. The first piece is free and the other costs 100 Z once the Legacy II city shop opens. See [balance checks](docs/R6.md), [Journal rewards](docs/R6_JOURNAL.md) and [level 65 recovery](docs/R6_TRAINING.md).

If your older import shows blank item icons, follow the [repair instructions](docs/R6_ITEMS.md#optional-repair-for-earlier-imports).

**[Side quests and the postgame](docs/R7.md)**. Use **S + Z** for the field satchel in Legacy I and II. In II, **A + Z** talks to a nearby quest giver or inspects a collection item. **A + S** applies a nearby stat capsule to the leader. To choose who receives a stat bonus, use **Backspace → Up → X** and select the last Journal page. On the Trophies page, four trophies unlock **S + X** to explore as Hercule. At a ring marker, **X** starts the fight and **A + X** starts practice. Confirm a win with **X** and save back on the campaign pad.

For help later in the game, see [Goten’s castle and airship routes](docs/R6_GOTEN.md) and [finishing without the last two training loops](docs/R6_LEAN.md). The [Windows campaign report](docs/R6_CAMPAIGN.md) covers levels, spending, retries and rewards from New Game through credits and the return to Kame Island.

## Build on Windows x64

Install PowerShell 7, stable Rust for `x86_64-pc-windows-msvc` and the Visual Studio C++ desktop build tools with a Windows SDK. Rust 1.101.0 was used for the Windows build. The build also recognizes a local Rust installation in `.tools\rust\bin`. Run from the repository root.

```powershell
pwsh -NoProfile -File .\Build-Windows.ps1 -Test
```

The script builds with the checked-in Cargo lockfile, runs the frontend, simulation, importer, conversion and native tests and installs the executables locally. Close the game and let any imports finish before rebuilding. Omit `-Test` for a build only. ROM-dependent unit checks require `WF_ROM` to point to your own compatible file. The gameplay regression uses the installed content.

## Start the game

1. Double-click **Play Buu's Fury.exe**. Press **O** or drop your own supported US Buu’s Fury game file onto the prompt. The launcher also recognizes a single `.gba` in `input` before first import.
2. The engine checks the file against the [accepted versions](engine/crates/wf-rom/src/lib.rs) and imports the content locally. Interactive import can retain a local copy for later extraction. Once a current base pack exists, the engine can load it directly.
3. Choose **Story → Title Screen** for a new game. Save at a blue pad with **X**. Return through **Story → Continue 1**, or the appropriate slot.

| Controls | Action |
| --- | --- |
| Arrow keys / double-tap | Move / dash |
| X / Z | Interact or punch / use skill |
| A / S | Cycle skill / guard |
| Enter / Backspace | Start / Select |
| Esc / Shift+Esc | System menu / launcher |
| F1 / F11 | Change view / fullscreen |
| F5 in play | Rebind keyboard controls |

Local play pauses when you switch windows. Release the controls, return to the game and select **Resume** or press **Esc**. After reconnecting a controller, let the stick and buttons return to neutral before moving.

An installed Classic pack takes precedence over automatic discovery in `input`. Explicit imports keep the previous recognized pack in a local backup folder. See [Windows readiness](docs/R9.md) for recovery, controls and performance results.

## Save recovery on Windows

Classic uses three story files in `userdata/saves`. Trilogy uses `userdata/saves/legacy-one`. The desktop game verifies a temporary file, backs up the previous version as `.bak` and replaces each changed file separately. Leave the small `.lock` files in place. Windows releases the locks when the process closes. A failed save offers a retry and is retried on exit. Leaving without saving discards the pending changes.

When a slot or its options are unreadable, the launcher offers the valid recovery copies in turn. Choose **No** to skip a copy or **Cancel** to leave the files alone. For manual recovery, close the game and copy the saves folder somewhere safe first. Inspect the [R8 save report](docs/R8_STORAGE.md) for the affected campaign. Run a restore only after checking the file and elapsed time. For Classic, replace `1` with `2`, `3` or `options` as needed.

```powershell
.\bin\buus-fury.exe --data .\userdata --save-report
.\bin\buus-fury.exe --data .\userdata --campaign legacy-one --save-report
.\bin\buus-fury.exe --data .\userdata --restore-slot 1
```

Restoring preserves a different current file as `.before-restore-*`. The first save has no previous version. The [R8 Windows build](docs/R8.md) reads older Classic saves and adds a checksum on the next write. Earlier builds cannot read the new wrapper. Keep an independent copy of older saves, especially before switching builds or editing game data.

In the Buu's Fury portion of Trilogy, Continue gives you about half a second to react after the screen clears. Stay still on the saved spot to use that protection. Moving or attacking exposes you to incoming hits. [Save point checks](docs/R8_PADS.md) cover both Continue paths.

## Where to make changes

| Location | Role |
| --- | --- |
| [engine](engine) | Editable Rust workspace. Start with [simulation](engine/crates/wf-core/src), [application](engine/crates/wf-app/src) or [desktop shell](engine/crates/wf-native/src). |
| [tools/play.rs](tools/play.rs) | Separate Classic, Trilogy Lab, Legacy Trials and Era Test launchers with project-local storage. |
| `userdata/content/base` | Imported reference files. Re-importing replaces the base. |
| `userdata/content/mods` | Installed mod folders. Each mod can override data, art and scripts independently. |
| `userdata/saves` | Personal story slots. Back up the entire directory before experiments. |
| [examples/trilogy-lab](examples/trilogy-lab) | Opt-in test campaign. Its manual slots and checkpoints live in `userdata/saves/trilogy/`. |
| [Legacy II](docs/PHASE_7.md#local-edits) | Files in `userdata/content/legacy-two/`, overrides in `userdata/content/legacy-two-overrides/` and the same `userdata/saves/legacy-one/` slots. |
| [Legacy I](docs/PHASE_6.md#saves-and-local-edits) | Private campaign files in `userdata/content/legacy-one/`, overrides in `userdata/content/legacy-one-overrides/` and saves in `userdata/saves/legacy-one/`. |
| [Legacy Trials](docs/PHASE_4.md#keep-your-edits) | Private converted files in `userdata/content/legacy-samples/`, overrides in `userdata/content/legacy-overrides/` and saves in `userdata/saves/legacy-trials/`. |
| [examples/starter-stats](examples/starter-stats) | Optional JSON example. Sets Goku’s starting END to 30. Copy this folder into the mods directory to enable it. |

Validate the example without installing it.

```powershell
.\bin\buus-fury.exe --data .\userdata --modcheck .\examples\starter-stats
```

Read the [upstream mod guide](https://github.com/prof64/buus-fury-decomp/blob/4c19874deb304241d9795fe1d94dda0c4229696b/engine/docs/modding.md) for pack formats and the [content specification](https://github.com/prof64/buus-fury-decomp/blob/4c19874deb304241d9795fe1d94dda0c4229696b/engine/CONTENT.md) for records and map data.

## Verify gameplay

With a locally installed base pack and Python 3.10 or later, run the automated regression. It selects New Game, follows the opening route to Grand Kai’s Mansion, saves, exits, continues through both menus in fresh processes and checks movement and combat. The second command checks RPG progression, skill selection, gear transfers, campaign isolation, recovery and migration. The last two exercise Classic and the lab launcher in visible Windows sessions. Leave the test windows alone while each runs. All tests use isolated profiles under `checks` and disable mods.

```powershell
python -B tests/regression.py
python -B tests/campaign.py
pwsh -NoProfile -File .\tests\Window-Test.ps1 -RunName ("window-" + (Get-Date -Format yyyyMMddHHmmss))
pwsh -NoProfile -File .\tests\Window-Test.ps1 -TrilogyLab -RunName ("lab-" + (Get-Date -Format yyyyMMddHHmmss))
```

After converting the earlier games, run the [Legacy Trials checks](docs/PHASE_4.md#verify-the-two-trials) for both routes, keyboard and simulated gamepad inputs, save continuity and the native launcher.

Run the [Phase 5 checks](docs/PHASE_5.md#verify-on-windows) to compare Other World with Classic, interrupt and recover both crossings, verify the cave fight and reload the same slot.

The [Phase 6 playthrough](docs/PHASE_6.md#verify-on-windows) checks the adventure from a new save through Frieza and the handoff to Future Trunks.

[Phase 7](docs/PHASE_7.md#verification) checks Legacy II, the Cell Games and the Snake Way handoff. [Phase 8](docs/PHASE_8.md#verification-on-windows) checks native story events, the ending and postgame travel.

[Phase 8B](docs/PHASE_8B.md#what-the-tests-establish) checks frames, in-game sprite selection, attack contact and recovery.

## Source and attribution

The [Rust workspace](engine/Cargo.toml) is a Windows-focused source snapshot of [prof64/buus-fury-decomp at 4c19874](https://github.com/prof64/buus-fury-decomp/tree/4c19874deb304241d9795fe1d94dda0c4229696b/engine). The upstream crates declare the [MIT license](engine/LICENSE). The snapshot includes required source annotations and tables. It omits the upstream research datasets, site, packaging, media fixtures and independent integration-test tree. Local changes add a second verified US input version, Windows build tooling, the launcher and regression tests.

Keep ROMs, extracted content, saves and captures private. The engine license covers its source code. Game assets and names belong to their respective owners.
