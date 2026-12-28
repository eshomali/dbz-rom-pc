# Phase 8E · Guided combat

Open **Play Trilogy.exe → Trilogy**. The existing [Legacy I](PHASE_6.md#install-once) and [Legacy II](PHASE_7.md#local-installation) packs supply the maps and opponents. The [era art pack](PHASE_8B.md) supplies the additional directional poses used in the Windows checks. Existing installations can use the rebuilt executable without reconverting the games.

## Playing a multi-round encounter

Rest and save at a pad before approaching the objective. The counter shows the current round and total rounds. A fade repositions the fighters for a new round. When the same fighter continues, damage and energy use carry over. A new teammate joins the Junior encounters with full health and energy. Press **X** (the GBA A button) at the victory message to finish the objective. A knockout or closing the game leaves the previous save available. Continue from that save to try again from the beginning of the encounter.

The guided route still has 166 objectives. The ice shelf visit now includes a fight, bringing the total to **56 combat objectives and 64 rounds**. The table lists every fight with more than one round. A number in parentheses is an opponent class in the Legacy II placement data.

| Objective | Order | Reward and handoff |
| --- | --- | --- |
| Saiyan Plateau | Goku faces Vegeta as actor 103 and then 104. Both actors occupy the same spot. | The first knockout changes the opponent. The second grants the fight XP. The original actor change and final defeat correspond to quests 51 and 52. |
| No. 17 | Piccolo starts at the shore in area 296, then fights the two separate placements in 298. | The game skips the automatic transit through 297. The third round pays XP and Piccolo recovers on confirmation. |
| Perfect Cell | Trunks faces Cell (78) and then Cell (79) at the island ridge. | The second round pays Trunks. |
| Cell Games opening | Goku fights in 324 (21), then 325 (22). | Neither round pays XP. Confirm the handoff to Gohan in the arena. |
| Protect your friends | Gohan faces Cell (23). Piccolo, Vegeta and Future Trunks each face a different Junior (26), in order. | Each Junior pays the fighter who defeated it. Gohan returns for the breakthrough, with the renewed form and health granted at the story objective. |

Gohan fights the next two versions of Cell (24 and 25) on either side of the sacrifice. Only the final one awards XP. After the last victory, Gohan reverts and Piccolo leads the farewell. Older farewell saves can still use Gohan. Earlier in the story Piccolo takes over after the No. 19 and No. 18 fights. Trunks takes over from Vegeta after the second-form Cell fight.

## How combat works

[Combat rules](../engine/crates/wf-core/src/legacy/combat.rs) keep the same quest active from the first appearance until the last knockout. Each extra placement has a unique spawn flag and object key. A pending handoff waits for kill XP and level-up messages. Saves are rejected during combat, between rounds and while the final confirmation is pending. Phase markers are transient. The new shore map uses the per-room save binding introduced with the [seven-ball hunt](PHASE_8D.md#save-compatibility).

The nine [behavior profiles](../engine/crates/wf-core/src/legacy/combat/tactics.rs) use the native AI interpreter, movement, collision, hit reactions, guard, projectiles and damage rules. They vary pursuit speed, reaction to incoming attacks, range, windup and recovery.

| Pattern | Look for |
| --- | --- |
| Sparring and rush | A slow approach with a long opening after a miss, or a faster chase with a shorter tell. |
| Heavy and counter | The heavy holds a pose for 60 ticks before checking reach. The counter can guard against an incoming blast and try to answer at close range. |
| Skirmish and volley | Skirmishers step back after attacking. Volley opponents can fire twice with a short break between shots. |
| Duel, pressure and final | Duelists guard against attacks. Pressure fighters gain a two-hit sequence below half health. The final style combines that sequence with guards and double blasts. |

The ranged pose uses a brace before launch and a strike on release. Getting hit during the windup can interrupt the shot. These are authored adaptations using Buu’s Fury mechanics. They do not reproduce every original enemy move, script, health bar or timing. Gohan's defense against No. 19 remains an extra guided fight without XP. Both Gero fights at the ice shelf and mountain trail pay XP. The route chooses the ice shelf first, although the source flags also admit the opposite order.

## Reproduce the checks

Use the installed content in isolated profiles. Replace the directory names with the actual output from the Windows tests. Use the Legacy II test directory for both input files. The last argument of the Legacy II replay can also be a path to a completed Legacy I test save under `checks`.

~~~powershell
pwsh -NoProfile -File .\Build-Windows.ps1 -Test -TestLegacyOne -TestLegacyTwo -TestLegacyThree
python -B -m unittest discover -s tests -p "test_*.py"
python -B -m tools.audit.encounters ".\input\Legacy II.gba"
python -B tests/check_audit.py ".\input\Legacy I.gba" ".\input\Legacy II.gba" ".\input\Buu's Fury.gba"
python -B tests/legacy_one.py checks/legacy-run-N/buttons.txt
python -B tests/combat_retry.py checks/legacy-run-N/buttons.txt
python -B tests/legacy_two.py checks/legacy-run-N/second.txt
python -B tests/travel.py checks/legacy-run-N/second.txt
python -B tests/legacy_three.py checks/third-run-T-N
python -B tests/regression.py
~~~

The [encounter audit](../tools/audit/encounters.py) reads the supplied US Legacy II image locally. It checks 13 groups, 29 linked placements and one transit placement. These records cover selected bosses and event chains. The [live tests](../engine/crates/wf-native/src/legacy_test/combat.rs) record the opponent, leader, time, damage taken, energy spent, XP and attempts for each round. A separate idle probe gives each opponent time to attack. The test restores the starting simulation, including the random stream, before trying a winning button sequence. Only successful button inputs are recorded for replay from a fresh process. The [retry check](../tests/combat_retry.py) uses a real manual save, knockout and fresh launch.

## Windows results

The release build passed 60 standard Rust tests, all three campaign tests and 50 Python unit tests. A fresh process replayed Legacy I with 56,154 inputs. Its save and an older Phase 8D save each passed the same 56,043-input Legacy II replay. The replay checked 14 placements against their expected opponent, fighter and room. The manual retry preserved the original save and checkpoint. Two older slots kept all 96 and 157 quest records respectively.

| Run | Rounds | Failed attempts before wins | Rounds with no damage taken | Median ticks to defeat |
| --- | ---: | ---: | ---: | ---: |
| All objectives before Snake Way | 64 | 4 | 19 | 541.5 |
| Direct route plus postgame revisits | 64 | 3 | 14 | 587 |

The direct route reached Snake Way at 141 objectives and returned to finish ten paths after the staged ending. On this route the final Frieza fight recorded 77 damage against 84 starting HP. The last Cell fight recorded 78 against 87. These are specific controller sequences with rest stops, automatic catch-up and alternate timings after failed attempts. They identify close fights for Phase 8F. They do not establish typical player difficulty or natural levels at doors.

Classic battle, save and both load paths passed. The third-game tests staged story events and boss outcomes, rolled both endings and reopened Earth and postgame saves. A continuous island-to-credits playthrough and human controller review remain open.

Keep images, packs, saves, generated evidence and recordings local.
