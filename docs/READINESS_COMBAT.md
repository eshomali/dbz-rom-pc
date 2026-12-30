# R4–R6 readiness review

The Windows release replays and baseline native observer runs used isolated profiles at `2754599`. The added patrol probe runs only in the test executable. The full 8H matrix remains separate.

## Correction

The retry check caught an outdated [guide](R5_GUIDED.md). Second-form Frieza uses [EarlyPressure](../engine/crates/wf-core/src/legacy/combat/tactics.rs), with an 11-tick wind-up, 30-tick recovery and 12 ticks between combo strikes. The corrected guide passed all 64 phases. A new [offline test](../tests/test_r5_retries.py) checks phase types, pattern assignments and the presence of each timing row. Gameplay and save formats are unchanged.

## Fresh Windows checks

| Check | Result |
| --- | --- |
| [Player appearances](../tests/r4_players.py) and [era art](../tests/era_art.py) | The installed revision 5 pack has 13 player sets with 11 distinct looks, 13 portraits, 59 actors, 56 patrols and 13 cameos. The player comparison checked 984 directional tracks, 52 guards and 60 mallet poses. |
| [Actor selection](../tools/audit/r4.py) | Both art modes drew the expected player at 166 objectives and opponents in all 64 phases. Installed art showed 117 markers. Fallback showed 115 because the spirit guide and nest require optional art. Of 77 [installed anchors](R4_INVENTORY.md), 67 match the source actor, seven use native art and three use another Legacy actor. |
| [Opponent geometry](../tests/r4_contacts.py) | The clean run checked 692 reloads and 236 facing combinations for 59 phases on 39 era sheets. Each body, strike, guard and projectile origin matched. All 59 showed wind-up and strike, and 28 showed charge and release. The other five phases use native sheets. |
| [Legacy I](../tests/legacy_one.py) and [Legacy II](../tests/legacy_two.py) release replays | Cleared 84 and 82 objectives with 22 and 34 encounters. Verified both crossings, XP, shopping, recovery and both Grand Kai reload paths. Sampled frames showed four Frieza forms, transformed Goku and the Junior sequence in order with Gohan, Piccolo, Vegeta and Trunks. |
| [Defeat and recovery](../tests/r5_retry.py) | The observer lost and continued once in each of 64 phases and won 56 rematches. Winning inputs and the Legacy I save stayed byte-identical. Both [Gero routes](R5_GERO.md) finished with Piccolo and the same party XP. The [Plateau run](../tests/combat_retry.py) also passed a release save, knockout and fresh-process retry. |
| [Balance](../tools/audit/r6_balance.py) | The full route won 2,905 of 3,040 trials. The direct route with deferred encounters won 2,920 of 3,040. Each of 608 phase and build combinations had at least four wins in ten, including at least two without guard. Second-form Frieza yielded 86 wins in 100. Across both routes, 53 wins ended at 1–5 HP, 1,588 took no damage and no fight timed out. |
| [Delayed controller](../tests/r6_first.py) | The release and observer replayed 127,768 input frames to Other World. The controller won 45 of 50 encounters on its first try and recovered from all five losses. The human first attempt remains deferred to the end of development. |
| [Item audit](../tools/audit/r6_items.py) | 83 supplies and 162 equipment records include 237 source links, four empty slot entries and [four exclusions](R6_ITEMS.md#availability). All icons passed. This checks definitions and sources, without establishing collection of every drop. |

## The 57 sheets added after R4

All 432 earlier sheets retained their hashes and animation tables. The current atlas has 489 sheets and 3,028 actions. The additional 282 are five actions each on 56 [field sheets](R5_FIELDS.md), plus idle and movement for No. 16 during the [island escape](../engine/crates/wf-core/src/legacy/combat/island.rs).

**276 of the 282 actions changed the framebuffer during play.** The six remaining slots are pursuit, attack and guard on the two passive wildlife sheets. The coverage test fails for any other missing action.

- The [field check](../tests/r5_field_sites.py) verified all 836 placements. Independent approaches activated 832 types. Controller replays covered 43, including four early opponents and four additional replacements in II rooms 38, 39, 40 and 322. All 56 new patrol sheets had live enemies. They serve 786 placements, 177 in I and 609 in II. The other 50 placements reuse five older sheets.
- The 56 patrol sheets use 30 distinct RGBA images. Some poses reuse artwork, but frame indices within each sheet unambiguously identify the action. We never credited a second sheet for sharing a picture.
- The first pass found 257 distinct patrol draws. Four early opponents died before reacting to a hit and eleven guards never blocked. Returning before training and varying attack timing raised this to 270. From known arrivals the probe walked into contact, cloned each active encounter and used controller inputs. It never set HP, poses or attack outcomes. Each run allowed up to three contacts per sheet, 39 input patterns per contact and 360 ticks per pattern.
- All 270 draws changed visible pixels, including 56 idle actions, 54 walks, 54 attacks, 54 guards and 52 hurt reactions. Using an in-memory copy of the native renderer we checked the world hash and enemy draw, rendered the full frame, removed only that draw, then restored it. Removing it changed 33 to 2,500 pixels. Restoring it reproduced the original frame exactly. We allowed at most 64 comparisons per action in each run.
- The [two opening replays](../tests/r5_early_patrols.py) reached ledges inaccessible from the probe's save pad. Goku took separate approaches from the boat detour. Enemies 1758 and 1757 survived hits and visibly reacted on sheets 1101 and 1080. The [framebuffer observer](../engine/crates/wf-native/src/replay_test/pixels.rs) also checked ten earned-save branches and the first 36,500 frames of Legacy II. No. 16 stood at frame 34,659 and moved at 34,765 on sheet 1208.
- Both **one-HP wildlife hurt reactions** are reachable. After revival, level 10 Goku flew from the snowy pass to room 2 and approached types 1656 and 1629 from the left. We switched to Kamehameha and held the button for 25 frames. A [first-level beam](../engine/crates/wf-core/src/player.rs) can deal [fractional damage](../engine/crates/wf-core/src/damage.rs). Both targets retained 688 of 1,024 internal HP units. Frames 54 through 56 of the hurt action changed 40 pixels on sheet 1090 and 48 to 57 on 1097. A long beam killed the target before the reaction was visible.
- The [field settings](../engine/crates/wf-core/src/legacy/roaming.rs) give 62 wildlife placements one HP and no drops. Their [enemy update](../engine/crates/wf-core/src/enemy.rs) advances animation and returns before pursuit, attack or block. The [hit handler](../engine/crates/wf-core/src/nodes.rs) still runs independently. Both idles and both reactions are required by the coverage check.
- The 15 replays showed 50 actions with changed pixels. Of these, 44 overlapped the 270 probe results. Two island actions and four additional hurt reactions brought the combined count to 276. This measures at least one visible frame per action. It does not establish every facing, animation transition or enemy outcome at every location.

## Earlier evidence and limits

- The earlier [animation review](R4_FINISH.md) classified 1,052 gaps. It found 432 visible actions across tested modes, 286 on unassigned sheets, 330 with no campaign action and four transparent slots. Two hide the ambush hand and two were inactive. Draw and collision probes cannot certify every transition or artistic choice.
- We rechecked the [native ledger](R5_LEDGER.md) against 35 archived recordings covering 5,081,582 frames, plus supplemental and museum evidence. It reconciled 56 combat windows, 71 definitions, 175 placements and 72 handler targets. Sixty definitions have live evidence. Eleven have no observed activation. Some branches required staged tests.

## Repeat locally

Use the [R6 commands](R6.md#repeating-the-measurements) for a clean `play_legacy_two` and `play_third` with `WF_R6_FIGHTS=1`. Run [Gero and retry checks](R5.md#reproduction) separately because branching adds duplicate phase records. The [ledger commands](R5_LEDGER.md#reproduction) require the private native recordings.

The opt-in [field pose probe](../engine/crates/wf-native/src/legacy_test/travel/r2_first/patrol_art.rs) and [coverage check](../tests/r5_patrol_poses.py) require the local revision 5 art and [field census](R5_FIELDS.md#reproduce-locally). Use PowerShell 7 in the configured Windows Rust environment at the repository root with `CARGO_TARGET_DIR` pointing to `.cache/target`. Choose a fresh directory under `checks` for `$out`. Set `$shots` to the current visual inventory. If the earned proof folders already exist, reuse their paths in `$proof` and skip `r5_fields.py`.

```powershell
New-Item -ItemType Directory -Path $out
cargo test --manifest-path engine/Cargo.toml --locked --release -p wf-native --bin buus-fury
$observer = (Get-ChildItem .cache/target/release -Filter 'buus_fury-*.exe' -Recurse |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
$env:WF_R5_FIELD_AUDIT = '1'
$env:WF_R5_PATROL_POSES = '1'
try {
    & $observer play_legacy_two --ignored --nocapture *> "$out/starter.log"
    & $observer play_third --ignored --nocapture *> "$out/poses.log"
} finally {
    Remove-Item Env:WF_R5_FIELD_AUDIT, Env:WF_R5_PATROL_POSES
}
$id = (Select-String 'Legacy II: .*legacy-run-(\d+)' "$out/starter.log").Matches.Groups[1].Value
$opening = "checks/legacy-run-$id"
$fields = python -B tests/r5_fields.py $opening --log "$out/starter.log" --exe $observer
$proof = Join-Path $fields[0] 'proof'
python -B tests/r5_early_patrols.py $opening "$out/starter.log" "$out/visible" --exe $observer --proof $proof
python -B tests/r5_field_sites.py "$out/poses.log" checks/r5/sources/census.json --logs "$out/starter.log" --traces "$out/visible" --out "$out/live.json" --require-live
python -B tests/r5_patrol_poses.py "$out/poses.log" "$out/starter.log" $shots "$out/live.json" "$out/visible"
```

Use the two local Legacy images, Buu’s Fury image and native test executable for `$one`, `$two`, `$buu` and `$observer`. Set `$full` and `$fallback` to the completed `play_legacy_two` logs. For fallback, point `WF_LEGACY_TEST_CONTENT` at a separate content root without `legacy-art` for that run only. Set `$run` to the directory printed by the installed Legacy II run.

```powershell
python -B -m unittest discover -s tests -p 'test_r[456]*.py'
python -B tests/era_art.py
python -B -m tests.r4_players $two
python -B -m tools.audit.r4 $one $two --log $full --fallback-log $fallback --require-routes --out checks/readiness/combat/pair
python -B -m tests.r4_contacts checks/readiness/combat/pair/shots.json $full
python -B tests/legacy_one.py "$run/buttons.txt"
python -B tests/combat_retry.py "$run/buttons.txt"
python -B tests/legacy_two.py "$run/second.txt"
python -B tests/r6_first.py --exe $observer
python -B -m tools.audit.r6_items $buu --out checks/readiness/combat/items.json
```
