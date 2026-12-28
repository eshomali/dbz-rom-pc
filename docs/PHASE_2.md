# Phase 2 · Windows campaign and saves

Trilogy Lab exercises a two-room route in the Windows story engine. The [campaign descriptor](../examples/trilogy-lab/campaign.json) references two small maps in your locally installed base. It supplies fresh room definitions, exits and save points. Neither Legacy story has been installed. The real timeline handoffs, playable samples and balancing are later [milestones](TRILOGY_PLAN.md#delivery-order).

## Try the route

[Build and import Classic](../README.md#build-on-windows-x64) once. Double-click **Play Trilogy Lab.exe** in the project folder. **Play Buu's Fury.exe** keeps launching Classic. For a terminal launch, use the following command from the checkout root.

```powershell
.\bin\buus-fury.exe --window --data .\userdata --campaign trilogy-lab
```

1. Choose **Trilogy Lab → Quick start** for the first empty slot, or **Trilogy Lab → Title screen → Single Player** to select a slot. Full slots can be managed through the title. Classic stays the default when no campaign is specified.
2. Start in **Home** at level 1 with one piece of body gear equipped and one additional point of strength. The [Phase 3 rules](PHASE_3.md) add campaign stats, XP, skills and Journal entries. These rooms have no enemies.
3. Press **X** inside the blue brackets to save. Dismiss the confirmation with **X**. Walk **right** to control Gohan at Away and **left** to return as Goku. Each direction awards money once, 10 on departure and 20 on return. Revisits preserve the total.
4. Close the game. Try both **Continue 1** on the launcher and **Title screen → Single Player → Game 1**. Use the matching number for a different slot.

The [field definitions](../engine/crates/wf-core/src/lab.rs) build two new areas in a private copy of the loaded world. They use its player controls, collisions, exit transitions and save event. The [native adapter](../engine/crates/wf-native/src/lab.rs) starts the same title simulation for both entry points. Its lab-specific New Game branch bypasses the Classic prologue. The development mode excludes mods, hot reload, link play, recordings and save states. It shares desktop display settings and key bindings.

## Files and recovery

| Under `userdata/saves/` | Purpose |
| --- | --- |
| `slot1.sav` through `slot3.sav`, `options.sav` | Classic story and options in their original formats |
| `trilogy/slot1.sav` through `trilogy/slot3.sav` | Independent manual saves with a versioned JSON record |
| `trilogy/options.sav` | In-game options for the lab |
| `trilogy/slot1.sav.checkpoint` | Latest completed crossing for slot 1, separate from the manual save |
| `*.bak`, `*.lock`, `*.before-restore-*` | Previous version, process lock and archived file from an explicit restore |

The [storage layer](../engine/crates/wf-native/src/storage.rs) validates a slot before use. It writes and syncs a new file beside the destination, checks its contents and uses a same-directory rename. Replacement is per file. A failure can leave one file newer than another. Automatic retries skip files already committed. Keep external backups, especially before restoring a slot or changing the campaign.

Continue always opens the manual slot. To recover **one** slot, close the game and back up the directory first. Use the first command for the last completed crossing or the second for the previous manual version. Substitute 2 or 3 as needed.

```powershell
.\bin\buus-fury.exe --data .\userdata --campaign trilogy-lab --recover-slot 1
.\bin\buus-fury.exe --data .\userdata --campaign trilogy-lab --restore-slot 1
```

A restore checks the candidate and archives a different current file before replacement. No crossing checkpoint exists until a crossing finishes. There is no automatic Classic or cartridge save migration. [Classic recovery](../README.md#save-recovery-on-windows) uses the same writer.

## Format and compatibility

Schema 3 adds the [party and quest ledger](PHASE_3.md#save-compatibility) to the schema 2 format. Both versions use stable campaign, chapter, leader and room keys, a safe position, story payload, one-time crossing history, content and registry versions, and a checksum. The room key maps to a runtime area. History is checked against the ledger in schema 3 and the original flags in schema 2. The fingerprint covers the descriptor, identified base version, extractor and no-mods setting. It does not hash every local asset. The checksum detects accidental damage and supplies no authentication.

The reader maps schema 1's numeric area to the current key and upgrades older character records in memory. The next manual save writes schema 3 and keeps the prior file as a backup. Unknown schemas, inconsistent records and incompatible packs stop loading. If experimenting with `--campaign-pack`, use a fresh `--data` directory and point `--content` at the installed content folder. A changed descriptor invalidates the old fingerprint.

## Verification

```powershell
pwsh -NoProfile -File .\Build-Windows.ps1 -Test
python -B tests/regression.py
python -B tests/campaign.py
pwsh -NoProfile -File .\tests\Window-Test.ps1 -TrilogyLab -RunName ("lab-" + (Get-Date -Format yyyyMMddHHmmss))
```

The [storage tests](../engine/crates/wf-native/src/storage/tests.rs) cover locks, invalid bytes, interrupted replacement, permission and disk-full errors, retry and recovery. The [campaign regression](../tests/campaign.py) creates three distinct Classic saves and checks their SHA-256 hashes during a series of separate Windows processes. It exercises both menus, quick start, three Trilogy slots, repeated crossings, checkpoint and backup recovery, migration and incompatible inputs. The [window test](../tests/Window-Test.ps1) opens the dedicated launcher twice with a disposable profile, checks the two crossing checkpoints and verifies the manual save survives the restart. Test artifacts stay under the ignored `checks/` directory.
