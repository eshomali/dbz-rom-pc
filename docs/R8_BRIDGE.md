# R8 party and save continuity

The two Legacy crossings and the seven-year jump use different party rules. While a fighter is away, the saved skill selection indexes that fighter's preferred loadout. On return, the engine finds the same move in the native skill list. If that move is unavailable the first skill is selected. A native script that removes an earlier skill also moves the cursor left for the story and the player, including a player temporarily offstage.

Gotenks, Vegito and Gogeta receive equipment values from their partners for combat calculations. Those values can persist in their inactive records. They no longer mark a second copy in the Trilogy shop or equipment menu. Two ordinary wearers still need two owned copies. The III save check also compares each returning or newly recruited fighter's visible move ranks and chosen ranks with the permanent roster.

## Controller replays

[The Windows observer](../tests/r8_bridge.py) reads the party and campaign record at 52 selected frames. Each run uses a new disposable profile. The observer sends controller input only and checks the original input save is unchanged. These are two fresh openings and several later windows from earned saves. They do not establish an uninterrupted playthrough.

| Route | What the observer checks |
| --- | --- |
| All 166 Legacy quests | Goku dies after Raditz, returns to life and loses access to his beam temporarily during Ginyu's body swap. The outfit moves to Future Trunks and follows the active fighter through II. Both crossings keep completed quests, learned moves, supplies and equipment. The awards add 40 Z and 100 Z. |
| 141 main quests | A KO on the body recovery mission leads to the title. Continue restores the saved party, wallet, supplies and journal. The winning attempt ends with 2 HP. The saved clock resumes from that earlier save. Time spent on the failed attempt is discarded. |
| Snake Way to Earth | One L press during the final Cell fight selects Gohan's Masenko. The preferred selection survives the bench, the crossing checkpoint and a cold Continue. At frame 26,090 of the native recording, the same skill moves from zero-based index 1 to 2. It stays selected through transformation and return. Goku retains his learned transformation while a script removes it from his live list. |
| Earlier earned III saves | Recordings 12, 13 and 19 cover Gotenks, Gogeta and Vegito, a temporary guest, the partners' return, equipment ownership and progression. Recording 999 reaches credits, the title, a saved West City epilogue and a separate cold Continue. |

The L press is added to each opening's recorded inputs at its own fight timing. The second opening is needed because the extra side quests change XP and the native combat timing. The later windows use the original independent recordings from [the R6 campaign](R6_CAMPAIGN.md).

## Three earned parties in one Windows profile

The [three-slot run](../tests/r8_slots.py) copies three earned saves into one disposable profile. It opens each through launcher Continue and makes the following changes with ordinary inputs.

| Slot | Quests | Action in play | Selected move ID after saving |
| --- | ---: | --- | ---: |
| 1 | 96 | Gohan spends a point on strength and removes his outfit on the Equip page. The item stays in the bag. | 7 |
| 2 | 141 | Goten switches to his next technique at the 9-1 save point. | 20 |
| 3 | 166 | Goku spends a point on endurance at the postgame island. | 14 |

The three active fighters differ in gear, skill ranks, selected moves, attributes and spare points. The profiles also have different money, supplies, equipment lists, quest counts and play clocks. Six separate Windows launches saved each once after the change and once again after restarting. Every write advanced time, preserved the previous bytes in the corresponding backup and left the other slots intact. The test compares the complete decoded record, allowing only the specified changes, elapsed time and the session clock offset.

Run `python -B tests/r8_slots.py $mayor "$nativeRecordings/9/start.sav" $revisit` with the older 96-quest save, the R6 recording that starts at 9-1 and the completed Journal return to Kame Island. The historical 157-quest check remains in [the archive run](../tests/r8_saves.py).

## Synthetic checks

[The native fixture](../engine/crates/wf-native/src/third_test/bridge.rs) uses three deliberately different profiles. The gloves, allocated strength, remaining points, learned ranks, selected move, cash, supplies, quest prefix and elapsed time vary. It checks both crossings with a full bag and verifies all three profiles after the desktop codec round trip. Rewriting one slot leaves both neighbors byte-identical. Releasing space three times returns item IDs 5, 8 and 5 in that order.

Separate staged cases check Gohan and Vegeta's preferred moves, repeat activation, rejection of mismatched learned ranks and double ownership, and whether fusion copies leave an actual spare free to sell. These cases deliberately set up their initial conditions. No part of this test claims that those particular inventory combinations were collected in play.

## Repeat locally

Use an installed Trilogy pack and a freshly built Windows test executable. Supply the matching private [Legacy recordings](R6_JOURNAL.md), [first-attempt controls](R6_FIRST.md) and numbered R6 observer folders containing each earned start and controller file. The runner writes below the ignored `checks/r8/bridge` directory. The separate native test creates its usual isolated third-era test folder.

~~~powershell
& $observer --ignored --exact third_test::play_third --nocapture --test-threads=1
python -B -u tests/r8_bridge.py $legacyRecordings $nativeRecordings --opening $opening --exe $observer
~~~

The runner expects the 61,307-frame and 60,202-frame Legacy recordings, the 127,768-frame first-attempt opening and the numbered R6 folders 0, 12, 13, 19 and 999. These timings describe the reference controller inputs. Changed routes need new observations before adopting different frame markers.
