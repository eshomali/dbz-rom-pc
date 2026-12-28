# Phase 4 · Legacy field samples

## Convert the local maps

[Build the Windows tools and import Classic](../README.md#build-on-windows-x64). The [converter](../engine/crates/wf-cli/src/bin/wf-legacy.rs) accepts the two unmodified standalone USA revision 0 cartridges listed in the [inventory](INVENTORY.md#format-references). Supply the inputs in order. Close the game before replacing a generated pack.

```powershell
$first = '.\input\Legacy I.gba'
$second = '.\input\Legacy II.gba'
.\bin\wf-legacy.exe $first $second .\userdata\content
python -B tests/conversion.py $first $second
```

Substitute your own file locations. The tool reads the inputs once per import. It writes a private pack under `userdata/content/legacy-samples`. Repeating the conversion preserves the previous folder as a sibling named `.legacy-previous-*`. The [conversion test](../tests/conversion.py) uses a temporary pack under `checks/`, checks both inputs before and after, tests a reversed pair and verifies a local edit survives a second conversion.

| Folder in the pack | Source | Converted data |
| --- | --- | --- |
| `maps/legacy_island` | Legacy I area 0 | 60 × 40 tiles, five source actor records and an entrance |
| `maps/legacy_house` | Legacy I area 1 | 30 × 20 tiles, three interaction zones and a return door |
| `maps/legacy_training` | Legacy II area 0, zone 1 area 1 | 48 × 96 tiles, animated grass, spawn point, NPC and event references |

Each folder has a Tiled map, a tileset, an indexed atlas, a full-map preview, a collision grid and source placement metadata. Source coordinates are pixels. The walk and projectile masks use eight-pixel cells. Legacy I also retains a separate flight mask for later work. The upper portion of the training layout is empty in the source and outside the walkable area. The converter does not import dialogue, music or an executable script engine.

## Keep your edits

Copy the file you want to edit into the same relative path in `userdata/content/legacy-overrides/`. For example, copy `maps/legacy_island/map.json` into that folder's `maps/legacy_island/`. Keep the map IDs and dimensions. The converter never replaces files in the overrides folder. Keep both generated packs and personal changes local.

## Play Legacy Trials

After conversion, launch **Play Legacy Trials.exe** in the project root. Select **Legacy Trials → Quick start** to use the first free slot. Choose **Continue 1**, **Continue 2** or **Continue 3** for an existing save. **Title screen** also has the usual New Game and Continue menu. All three maps run in the native Windows field engine. The converted packs and the installed Classic base are sufficient for play.

| Action | Keyboard | Default controller |
| --- | --- | --- |
| Navigate the launcher and confirm | Arrows, Enter | D-pad, bottom face button |
| Walk | Arrows | D-pad or left stick |
| Talk, read, save, punch or confirm in the game | X | Right face button |
| Fire the selected skill or go back | Z | Bottom face button |
| Open Status | Enter | Start |
| Turn menu pages | A and S | Left and right shoulders |

The controller confirmation button changes when you enter the game. On an Xbox layout, press **A** in the launcher and **B** to interact in the field.

### Island and house

1. As Goku, face Roshi just to the right and press **X**. Follow the gold objective along the bottom. Krillin and Bulma offer hints.
2. Walk a little north to clear the other characters, head east and use **Z** facing the opponent. Dismiss both level-up messages. The encounter awards 30 XP and 10 Zeni.
3. The blue save area is west of the beach chair. Walk below the chair, then north to **SAVE**. Press **X**, wait for confirmation and close the window. Reopen through either menu.
4. Press **Enter** for Status. Use **X**, Right and **X** to spend a point on Strength. Go two pages right with **S** for Equip. The starter shirt can be removed or equipped again. Return to the field and save to keep your edits.
5. Approach the house from the left of the rock below the porch. Walk north under the gold arrow. The south door leads outside. There is a second save area inside to the left. Press **X** by **NOTE** to start the second trial. The note will wait until the beach is clear.

### Training

1. As Future Trunks, face Gohan on the left, speak to him and use the gold **SWAP** area on the right.
2. As Gohan, head north and defeat the sparring opponent. The blue save area is northwest of the starting point. You can close and resume here too.
3. Use **SWAP** again. As Trunks, report back to Gohan for 20 Zeni. Use **HOME** to return to the island as Goku. Save again to keep all seven objectives. Open Status and turn one page left for the Journal.

### What carries over

Each fighter keeps their own stats, XP and skills. The active fighter takes the worn outfit and shares the inventory. Training starts both fighters at level 30 once, using separate records for Future Trunks and Kid Trunks. Returning restores Goku's own level. The [route rules and dialogue](../engine/crates/wf-core/src/samples.rs) are original exercises. The imported layouts, movement masks, door data and selected NPC positions come from the two local Legacy inputs. The installed Buu’s Fury pack supplies the character motion sets, combat, menus and opponent. Future Trunks currently uses the younger Trunks artwork. These trials cover three locations. Full stories, era-specific animation work, final encounter balance and the permanent chapter transitions remain on the [roadmap](TRILOGY_PLAN.md#delivery-order).

Each manual slot and its crossing checkpoint live under `userdata/saves/legacy-trials/`. The checkpoint tracks room changes. Use a blue pad to save progress within a room, including character switches and stat edits. Classic and Trilogy Lab keep their own slots. The sample save checks the installed content fingerprint, including the selected map overrides. Back up your trial saves and the matching overrides together before editing. To experiment, use a separate data folder.

```powershell
& '.\Play Legacy Trials.exe' --data '.\checks\my-trial-profile'
```

## Verify the two trials

```powershell
python -B tests/trials.py
pwsh -NoProfile -File .\tests\Window-Test.ps1 -LegacyTrials -RunName ("trials-" + (Get-Date -Format yyyyMMddHHmmss))
```

The [route test](../tests/trials.py) plays from a fresh island through the spar, report and return with keyboard codes and again with simulated controller buttons. It checks the two loading menus in separate processes, outfit, stat spending, quest gates, XP and rewards. Input examples include `KeyX@3` and `Pad.East@3` for a three-frame press through the local bindings. The visible [Windows test](../tests/Window-Test.ps1) drives the actual launcher with keyboard messages, saves and restarts. Leave both test windows alone. Neither test exercises physical controller hardware. All captures, logs and test saves stay under `checks/` locally.
