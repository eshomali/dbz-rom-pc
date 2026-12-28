# Phase 8D · Story order and party changes

Open **Play Trilogy.exe → Trilogy** with the existing [Legacy I](PHASE_6.md#install-once) and [Legacy II](PHASE_7.md#local-installation) packs. The updated engine reads the installed maps directly. [Local travel](PHASE_8C.md) and [era art](PHASE_8B.md) remain optional.

## What changes in play

- **River Town.** Rescue the girl and finish the toy boat, bouquet and cat errands. Deliver the flowers to the boy by the river after the rescue. The guided route takes you to any missing errands automatically. The crater crossing, collision changes and Flight destination wait for the hand-ins. The three paths keep their original rewards. The spirit guide, three robber encounters and healing tank also use corrected locations.
- **Other World and the body swap.** During the first trip through Other World, local exits and Revisit keep the player in that chapter. The swap shuts off detours until Goku gets his body back. Objective and Rest remain available.
- **The Androids.** Goku appears for the homecoming. Gohan then takes the lead. Piccolo becomes available after the West City meeting, Vegeta after the cargo delivery and Future Trunks after the southern rendezvous. Gohan protects Goku when the virus strikes. Goku's recovery and his return to the selectable party are separate events.
- **After chamber training.** Goku joins as a regular fighter. Meet Dende, follow the seven signals and bring the balls back to the Lookout. The guided order is fixed. Six objectives use the pickup coordinates as anchors, adjusted for clear ground. Tao holds the fourth ball on the forest road. His fight moved from the early road visit to the hunt. Five more fields support objectives and saves. Two previously served as connecting rooms in the optional travel pack.
- **Cell Games.** Goku leads at the gate and in the opening duel. Gohan takes over for the handoff, breakthrough and final battle. Detours close during the Games. Goku stays unavailable after the sacrifice until Other World. The farewell explains Trunks' revival and Goku's decision. Trunks resolves his future before the third game begins.
- **Buu’s Fury.** Only Goku can lead the initial Other World party. The seven-year transition brings the Earth party back into play. Replaying Elder training can no longer grant the permanent stat increase twice. Classic keeps its original grant behavior.

The original Games entrance checks for Goku at level 40 with flag 195 clear. Here the hunt requires Goku for the Tao fight, which uses the existing level-40 catch-up. The save check enforces that floor after the fight. The guided sequence controls first entry. This does not establish a natural level-40 XP curve or reproduce the original gate script. [Phase 8E](PHASE_8E.md) adds the switches between Cell’s opponents.

The sixth Legacy II slot belongs to the **bonus route**. Each of four trophy events checks for completion and the other three trophies. The ending also checks for all four trophies. This phase keeps the five story fighters. Hercule's playable bonus and ending remain open for the optional-content pass.

## Review the evidence locally

From the repository root, supply the two standalone US revision 0 images. The optional third argument verifies the third image's identity. The separate third-game check uses the installed base scripts.

~~~powershell
python -B -m tools.audit.story ".\input\Legacy I.gba" ".\input\Legacy II.gba" ".\input\Buu's Fury.gba"
python -B tests/third_audit.py
~~~

Open the printed local `index.html`. Search for `q21`, `ii.dende`, `ii.ball.4`, `games` or `bonus`. Each expandable row shows the references behind its classification. The accompanying `story.json` retains the numeric evidence. The report uses static references and editorial groupings. Dialogue playback, exact condition timing and runtime branch reachability require separate tests.

| Evidence | Findings |
| --- | --- |
| [Legacy I](../tools/audit/story_first.py) | 83 objectives linked or classified against 75 quests, 115 tasks and 160 actions. 69 quests have related steps, including all 25 named quests. Six remain unmapped. |
| Conversation and scene tables | 80 sets with 988 entries, including 685 spoken entries and 303 branch entries. 127 entries have no traced caller. Seven sets lack a traced caller altogether. Two of 22 scenes lack a quest link. These gaps do not prove the content is unused. |
| Prerequisites | Of 24 explicit dependencies, 13 have earlier anchors and eight share a confirmation. Three cross from the errand paths to the crater. The static route reader flags them for review. The runtime checks those hand-ins together. |
| [Legacy II](../tools/audit/story_second.py) | 83 objectives. Seven match source pickup areas, 39 have adapted journal associations and 37 fall outside the journal. Both conditions for each of the 43 records were decoded, including 99 flag reads and eight item-count reads. 13 journal topics remain unmatched, including the original inventory-based Radar check. The guided request records a story event. |
| [Third game](../tests/third_audit.py) | 522 events and 774 inline scripts, 46 save triggers, 26 character-level gates. The permanent stat call follows the level grant and precedes flag 132 in event 455. The other stat call is temporary. |

The report contains 419 rows, with 91 prompts for review. These include intentional adaptations, merged confirmations and untraced references. They are not a count of confirmed gameplay bugs.

## Save compatibility

The nine new objectives use unused marker numbers after the original 157. Existing room IDs and the original expansion fingerprint stay stable. A save in a newly promoted field includes a digest of that field’s six installed inputs. Older slots at the Cell Games or beyond continue with their actual history, without synthetic pickups, forced backtracking or extra XP. Older Android-era saves keep the old party rules until they finish chamber training. Existing slots past River Town can continue without doing the new mandatory errands retroactively.

Keep local input files, converted packs, reports and test saves out of Git.

## Reproduce the Windows checks

Use the installed local packs. Replace the sample directory names below with the ones printed by the native run. The two Legacy input files come from the same Legacy II test directory. The last command uses the directory containing the third test's Earth and cleared slots.

~~~powershell
pwsh -NoProfile -File .\Build-Windows.ps1 -Test -TestLegacyOne -TestLegacyTwo -TestLegacyThree
python -B -m unittest discover -s tests -p "test_*.py"
python -B tests/legacy_one.py checks/legacy-run-N/buttons.txt
python -B tests/legacy_two.py checks/legacy-run-N/second.txt
python -B tests/travel.py checks/legacy-run-N/second.txt
python -B tests/regression.py
python -B tests/legacy_three.py checks/third-run-T-N
~~~

The [archived save test](../tests/story_slots.py) takes two additional paths under `checks`, one pre-update save at the Circuit Shack with `ii.mayor` active and one on the Lookout with `ii.depart` active. It copies them to isolated profiles, continues through the launcher, saves again and checks the history, fingerprint and previous generation.

The Phase 8D Legacy run covered **166 objectives and 55 fights**. The [current combat checks](PHASE_8E.md) supersede these recordings. The first recording includes Future Trunks' training, so the recordings contain 84 and 82 completions, while the source comparison groups them as 83 and 83. The input generator can retry a knockout from the exact encounter snapshot with different attack timings. The separate Windows processes replay only the final inputs from the beginning of each recording. They use no test snapshots. The shorter run skips ten optional paths and reaches Snake Way with 141 completed objectives.

The Windows build passed 58 standard Rust tests and the three campaign tests. The Python suite passed 44 unit tests. The native tests checked 123 Legacy I links and 325 Legacy II links across a network with 124 connecting rooms. Three links refused the current leader. These checks place the party near individual exits.

In separate Windows processes, the 58,500-input first recording produced the save used by the 54,972-input second recording. The second recording also passed with an older save. The two archived saves retained all 96 and 157 quest records respectively, including each active objective. Both launcher and title-screen Continue worked for the Earth and postgame saves. A partially finished revisit survived a reload and paid the correct reward. Classic passed its own battle, save and reload checks.

The [third game test](../engine/crates/wf-native/src/third_test.rs) stages individual scenes, boss outcomes and the ending. It calls the normal defeat handlers at the four stages of Vegeta’s duel. After the duel it checks that flag 73 is set and 74 is clear. It uses the normal fade to place Vegeta at the passage in 8-16 and presses A. The interaction starts event 342, sets flag 74 and brings him to the next boss in 8-71. The test skips the walk from the duel to the passage. The ending trigger rolled credits and returned to the title in both Classic and Trilogy.

A continuous playthrough of the third game, exhaustive conversation and branch testing, and natural XP checks at every door remain open. Phase 9 stays on hold.
