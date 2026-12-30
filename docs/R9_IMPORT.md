# R9 Windows import and upgrade checks

The Windows game can play Classic and the guided campaign from imported content. Each conversion below used a private installation. Gameplay ran with a separate data directory, no ROM arguments, no local ROM cache there and no `WF_*` source settings. An empty content directory failed under those same conditions. The original media stayed on disk throughout.

## Recovery behavior

The [Classic importer](../engine/crates/wf-native/src/base_import.rs) locks a single content directory during extraction. The lock belongs to the process. The empty lock file can remain after exit. A second writer fails before modifying the live pack.

- A new pack is written under a unique `.base-import-*` name and its manifest is checked before publication. Incomplete directories are never selected for play.
- An existing recognized `base` moves to `.base-swap-previous` before publication. A failed second rename triggers rollback. If the process stops in that gap, the next normal launch restores the recognized previous directory before configuring the campaign.
- Successful upgrades leave previous content under `.base-previous-*`. The older `base.tmp` name is left alone. Interrupted staging data and previous versions can consume disk space and are kept for review.
- The importer refuses unknown destinations and junctions at the content root or replacement folder. Existing read-only preview mounts remain usable when current. Where supported, the importer publishes a complete local cache without overwriting an existing `rom.gba`.
- The [Legacy converter](../engine/crates/wf-cli/src/bin/wf-legacy.rs) retains prior generated layers under `.legacy-previous-*`. It keeps player edits in the separate override folders. Classic's startup recovery applies only to its own swap.

[Guided campaigns](../engine/crates/wf-native/src/campaign_layers.rs) verify the identities and format of the selected folders and reject missing dependencies, cycles and incorrect overlay priority. Legacy II travel corrections load above the original II maps and below the player's II overrides. Classic retains its ordinary mod handling.

## Windows evidence

| Check | Observed result |
| --- | --- |
| Empty directory, nonexistent file, wrong game, reversed or incomplete Legacy inputs | Refused before installing a pack. |
| Classic alone | Fresh extraction, 120 steps with no source supplied on restart, stale extractor refused without a source. |
| Legacy I alone | Started the guided game and made a manual save without II, travel or art. |
| Complete installation | Converted samples, both campaigns, travel and art. Started a new Trilogy game and saved. |
| Invalid layers | Rejected stale campaign and art revisions, invalid overlay format and identity, absent dependency, cycle and reversed travel priority. Preserved save generations. |
| Local override | A changed collision file bound a separate save. Reimporting Legacy I preserved its bytes, previous pack and Continue. Removing the override restored the original save's compatibility. |
| Interrupted Classic upgrade | A competing writer was refused. The test terminated its own extracting child after staging writes began. Continue succeeded with the old pack. |
| Interrupted swap | Reproduced the gap by moving the private old directory into the recovery position. Launch restored it automatically and Continue worked. |
| Replacement | Refused a disposable junction without changing its target. A successful reimport retained a test edit in the backup, preserved an unrelated temporary folder, and allowed Continue and another manual save. |

The native unit tests also forced a failed publish rename and checked rollback, unknown folders, invalid staging, a pending archive and cache preservation. These are filesystem and process interruption checks. They do not establish durability during a physical power loss.

## Both museum formats

The [comparison](../tests/r9_import_museum.py) mounts both complete installations. The previously installed pack has two nodes each for events `s519` and `s520`. The fresh extraction has 77 and 47 respectively. Both packs contained 522 events. The other 520 events and the inline scripts matched.

From an earned [R7 museum run](../tests/r7_museum.py), both versions replayed the final handoff (8,656 frames), café gallery (12,244) and Z gallery (6,060). The observer verified that Goku learned Fusion Dance exactly once and confirmed visits to all 25 café and 15 Z exhibits. The release executable replayed the same inputs. Both content formats produced identical observer traces, matching release state hashes and identical completed save bytes. This checks 26,960 frames per content format in each executable and reuses the earned partial save.

## Reproduce locally

Use PowerShell 7 and Python 3.12 or newer. Build first with [Build-Windows.ps1](../Build-Windows.ps1) and `-Test`. Set `$legacyOne`, `$legacyTwo` and `$classic` to the three supported local input paths in order. Use the private R7 results directory containing `result.json` for `$museum`. The second command needs a compatibility-era content root in `$installed` and the fresh `content` directory under the first command's printed installation in `$fresh`.

```powershell
python -B -u tests/r9_import.py $legacyOne $legacyTwo $classic
python -B -u tests/r9_import_museum.py $museum $fresh --installed $installed
```

Both tests pin private copies of the executables. Use `--exe` to select a release, `--converter` on the first test to select its converter and `--observer` on the second to select the corresponding native test binary. Keep generated data, profiles, input recordings and reports under ignored `checks/` paths.
