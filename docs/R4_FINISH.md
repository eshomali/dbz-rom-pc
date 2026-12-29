# R4 animation results

**The 78 open actions and four transparent slots are accounted for. R5 has not started.** A check covers one sprite sheet and raw action number. It establishes where that action appears or why the reviewed campaign skips it. It does not certify every direction, every transition, all other game modes or a continuous playthrough.

## What appeared in play

| Evidence for the 78 | Count | How it was checked |
| --- | ---: | --- |
| Story | 49 | Replayed normal saves with alternate controller sequences, including the postgame |
| Launcher Battle | 12 | Native fights with the launcher's actual roster, gauges and rules |
| Command-line Battle | 4 | Native fights using the command-line settings |
| Balanced Dojo | 2 | Local two-player match using stock fighters and match rules |
| Story with test inventory | 2 | Actual donations, lesson, dance and flight after supplying the missing exhibits in an isolated copy of a save |
| No Story trigger | 9 | Encounter replays plus script, character and AI checks |
| **Total** | **78** | **69 visible, nine campaign exclusions** |

The review gives priority to a Story observation if another mode showed the same move. The [first cast checks](R4_CAST_A.md), [later cast checks](R4_CAST_B.md) and [roster routes](R4_ROSTER_FINISH.md) document individual runs before combining evidence. Examples include the Lich collapsing and recovering, the two shield changes, and both powered Gotenks forms at the ledge. One [level-up route](../tests/r4_fusion_level.py) skips the last training rotation so the level changes during the Janemba fight while fusion is still active.

* The [Dojo test](../engine/crates/wf-native/src/replay_test/dojo.rs) uses the two local controller streams on the same simulation as a link match. Player one picked Uub. His dash and ki blast changed 270 and 306 pixels at ticks 147 and 158. A win at tick 1,842 ran through the round ending without selecting victory. Uub's guard also appeared as an AI opponent in a separate Battle. No network service was involved.
* Gogeta's takeoff and banking on sheet 93, actions 15 and 17, require a separate qualification. The [test helper](../engine/crates/wf-native/src/third_test/exhibits.rs) filled missing entries in the 40-item collection on a copy of an earned postgame save. It checked the save round trip and left locations, flags and lessons alone. The player visited both curators, donated the items, learned the skill, completed the dance and flew. This verifies the animations in play. Collecting all 40 exhibits from scratch remains unverified.

## Nine campaign exclusions

These conclusions apply to the installed campaign. A missing screenshot alone never establishes that an action is unused. Changes to the scripts, form rules, artwork or AI can change the results. Keep the original art.

| Sheet | Raw | Why Story skips it |
| --- | --- | --- |
| 77, 248 | 10 | Shielded soldiers process the hit on the protected graphic. A recoil requires a different sheet. |
| 143 | 19 | The multipart boss sends the strike to the hand types. The body part uses other actions. |
| 228, 229, 235 | 2 | These enemies stand between attacks. The lunge moves them while retaining the attack cel. |
| 105, 274 | 17 | The powered forms revert on departure. The other world-map entrances use different characters or forms. |
| 264 | 14 | The ending scene does not request Uub's victory pose. The separate Dojo win did not use it either. |

## Four transparent slots

The [blank-frame audit](../tools/audit/r4_transparency.py) checks the installed graphics, directions and referenced cels. For an active blank state it compares the native image with and without that same entity. For an inactive slot it checks the controller and a visible attack from the same encounter.

| Sheet | Raw | Observation |
| --- | --- | --- |
| 142 | 1, 2 | The ambush hand was invisible while waiting and after sinking. Both frames changed zero pixels. The same hand struck visibly between them. |
| 141 | 1 | The portal starts directly with action 19 or 20. Both directions appeared. |
| 192 | 19 | The ninja uses action 20 to throw stars. Teleportation uses a separate effect. No command selected the empty slot. |

No replacement art was needed for these four slots. Adding an idle sprite to the hidden ambush would reveal the attack early.

## Fixes and reconciliation

* **Dabura could stall in a Forest battle.** The scripted destination lay in blocked terrain. The [movement fix](../engine/crates/wf-core/src/nodes.rs) switches to a reachable corner for an invalid target in the affected battle mode. With identical inputs he now advances from state 123 to 124 at tick 1,319. The old run stayed stuck for more than 7,000 ticks. The Demon World comparison retained the same transitions and outcome. Field scripting and the launcher's arena rules stay unchanged.
* **A powered knockout can outlast the form record.** Trunks reverted at zero health while his powered sheet still drew the reaction. A check based only on the form number had also excluded six valid knockdowns. All six appeared on sheets 109, 110, 115, 273, 274 and 276, raw 18. The corrected check joins the same actor across the HP drop and requires a visible draw on that exact tick. The first frames changed 237 to 322 pixels. These six are outside the 78.

The [historical review](R4_MOTIONS.md) started with 1,052 gaps. The current totals are **432 visible** (357 earlier, 69 above, six corrected), **286** on 44 sheets with no campaign assignment, **330** with no matching campaign action (321 earlier and nine above), and **four** transparent slots. The 432 include the two inventory-assisted flights. The earlier static classifications were retained except for the corrected knockdowns.

## Local verification

The final batch covers 73 controller plans and 71 alternate branches, totaling 2,226,898 simulation ticks per pass. The Windows observers compared controller results, selected actions and captured frames across two plays and a further confirmation. A visible sample must match the selected action, facing, cel and reflection. Removing only that sprite must change pixels in the 240 by 160 image. The game continues from controller input with no change to its simulation.

Four Forest fights were also repeated in the Crater to clear the foliage. Five glide captures now include a later frame with the entire fighter on screen. The [additional checks](../tests/r4_retakes.py) retain the first frame for comparison and use the same earned saves and controller prefixes for the glides.

Open `checks/r4finish/review/index.html` for the 82 requested entries, `corrections.html` for the six additional knockdowns or `all.html` for all 1,052 rows. Search by character or sheet, filter by result and open the frame links. All captures, input saves, reports and binaries stay private.

Run the following from the repository root with the archived local evidence. The [audit](../tools/audit/r4_finish.py) checks the baseline digest and fails for missing actions, changed witnesses or unresolved classifications. The executable paths refer to the local test builds used for these captures.

~~~powershell
python -B -m tools.audit.r4_finish --exe checks/r4next/actions9.exe --dojo-exe checks/r4next/dojo3.exe
python -B -m unittest discover -s tests -p 'test_*.py'
~~~

For a fresh set of comparisons, use a separate copy of the private run tree with the original plans and no confirmation, Dojo or visibility output folders. The runners create new folders to preserve previous evidence. The [match inputs](../tests/r4_matches.py), [museum setup](../tests/r4_museum.py), [Gotenks checks](../tests/r4_gotenks.py) and [transparent controls](../tests/r4_sentinels.py) describe how those original plans were produced.

~~~powershell
python -B tests/r4_confirm.py checks/r4finish --exe checks/r4next/actions9.exe --jobs 3
python -B tests/r4_confirm.py checks/r4finish --exe checks/r4next/actions9.exe --knockdowns
python -B tests/r4_dojo.py checks/r4finish/dojo --exe checks/r4next/dojo3.exe
python -B tests/r4_retakes.py checks/r4finish/visibility --exe checks/r4next/actions9.exe
~~~
