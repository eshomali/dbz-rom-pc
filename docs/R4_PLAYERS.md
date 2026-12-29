# R4 player appearances

Use a local, freshly imported campaign art pack and the standalone US Legacy II image. Run the [player check](../tests/r4_players.py) from the repository root.

```powershell
python -B -m tests.r4_players $legacyII
```

Use `--content` for an alternate content root. To compare a separate staged art pack with the installed base and Legacy II sprites, pass `--art` pointing to that staged `legacy-art` directory. Keep generated content, overrides and diagnostic sheets private.

Add `--opening` to run the [cold Legacy II route](../tests/source_two.py) with the local mGBA core. The 43,815-frame route observes the original active form at 11 checkpoints. The training flight uses form 18. Gohan uses form 3 in the bedroom, duel, awakening and return through the mountain gate. The hill and wilderness checks use form 1. These measurements are from ordinary button input without staging. The guided Windows campaign condenses the intervening travel. It uses 903 in the dream, 901 after waking through training and 900 afterward, with separate advanced story looks. This preserves the training outfit in the condensed route. See the [source comparison](R4_TWO.md).

## Identity and status

The [importer](../engine/crates/wf-cli/src/bin/legacy_art/portraits.rs) reads each face from the third byte of its original form record, subtracting the eight reserved slots. The [menu tests](../engine/crates/wf-core/src/menu/party_art.rs) check the resulting IDs independently. The prior mapping gave the two Trunks jackets the same long-haired portrait, showed a dark-haired child for Super Saiyan Gohan and interchanged several outfits.

| Sheet | Local source form | Face | Appearance |
| --- | --- | --- | --- |
| 900 | 0 | 48 | Gohan in a scarf |
| 901 | 1 | 50 | Gohan after the dream until training ends |
| 902 | 2 | 51 | Gohan in combat armor |
| 903 | 3 | 52 | Gohan in green |
| 904 | 4 | 53 | Gohan's second transformation |
| 905 | 5 | 54 | Super Saiyan Gohan |
| 912 | 12 | 90 | Future Trunks in his jacket with sword |
| 913 and 915 | 13 and 15 | 92 | Long-haired Trunks in armor |
| 914 and 916 | 14 and 16 | 93 | Transformed Trunks in armor |
| 917 | 17 | 94 | Transformed Trunks in his jacket |
| 918 | 18 | 95 | Younger Future Trunks during the prologue |

The two armor pairs have identical source graphics. The test requires those exact two pairs and eleven distinct pixel sets. Both sets of form records remain available. The other portraits are 56 for the mallet drill and 91 for compatibility with prior imports. Status retains Goku's identity while Ginyu's body is visible. Kid Trunks keeps his own later-era artwork.

With an older 8B pack, the status screen uses the matching figure if a new portrait is unavailable. Without campaign art, the field, status, party figures and save list can use the basic Legacy II actors 753 and 828. Their idle poses match sheets 900 and 912 respectively in all four directions. They lack the outfit and transformation changes. The I-only installation does not contain either actor. If the figure is missing, Status leaves the portrait empty.

## Stance and attachments

The [player converter](../engine/crates/wf-cli/src/bin/legacy_art/players.rs) appends four guarded poses to each player atlas. Each uses that outfit's own directional wind-up or extended-hand cel. The torso drops two pixels and the lower legs retain their floor line. From the side Gohan raises his palms, while Trunks keeps his forearms together and widens his stance. The original frame coordinates and timing stay fixed. Old PNG overrides may need extra rows for the new poses.

The ordinary halo position intersected the raised mallet. The field, party and save figures now place its lower edge at least one pixel above the highest visible part of the held mallet or swing. Attack offsets follow the displayed cel. The swap and mallet melee sequences show preparation, contact, follow-through and recovery on the existing four-step player clock.

The staged pack comparison passed for 13 forms, 11 distinct sets, 13 portraits, 984 directional controller tracks, 52 guards and 60 player-accessible mallet poses. The test compares the original source references, actual pixel footprints and attachment geometry. It does not play a route or certify every blended effect, door crossing or human judgment of the artwork.

## Menu and palette checks

The [native probes](../engine/crates/wf-native/src/legacy_test/art/menus.rs) use the guided route at Gregory, training, Frieza and the pass. They check the current character's actual Status image command, including the 64 by 64 crop, and the visible figure at the expected position on a save list. The save check serializes a copy through the slot codec and reloads it in memory. The mallet checks include the halo's rendered position.

The native Switch Character page only offers the original eight slots. The guided route uses its own Party action, which includes Future Trunks. The probes render the native switch figures for Gregory and the pass only. These are disposable screen probes (`R4 draw`, `probe=true`), separate from controller navigation. The `status` row records a portrait number. The `menu` and `save` rows record sheet and frame numbers.

Field colors are retained. [Menu drawing and hit flashes](../engine/crates/wf-render/src/legacy_palette.rs) now recognize three older actor sheets used when the art layer is absent. An exact palette lookup reduced Ginyu, Gohan and Future Trunks to two, one and one colors across their respective atlases. Nearest opaque palette matching preserved 11, 25 and 27 colors in a private comparison. All 72 staged player and actor IDs, including mentor 1254, matched the era palette rules. Those counts compare palette mappings, without measuring final display output or blended effects.

The combined route produced all ten expected draws in the staged Windows check. The four Status commands used faces 56, 95, 90 and 54 in order. The corresponding decoded save slots displayed sheets 1053, 918, 912 and 905 on frame 8. The two switch figures used frame 2. A separate local check compared all 13 exported portrait images against their source indices and palettes.
