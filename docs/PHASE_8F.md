# Phase 8F · Earned progression

Open **Play Trilogy.exe → Trilogy**. Use a free slot to see the new curve from the island. The installed packs still work. A fight's listed target is a recommended level. New campaigns earn XP from defeated opponents and one-time objective rewards. The dialogue panel previews each training award. A team award pays the displayed amount to each recruited fighter, including reserves. The New Namek trip grants Piccolo 500 XP once. On a forced switch, the previous fighter keeps the XP for their own knockout.

## What changed

The previous completionist run needed 50 automatic increases across 64 rounds. The main route needed 46 across 58 rounds. Those counts compare the neutral state with the spawned player record and exclude recruitment and era changes. Both new routes start **every round with the XP the fighter already had**. Future Trunks joins at level 30. Gohan, Vegeta and Piccolo join at 32. Rest, Flight and reloading pay no XP. Existing campaigns retain a minimum at a fight if older rewards left the fighter short. The two era transitions retain a fallback for underleveled saves. No completed objectives are paid retroactively.

[Training and combat rewards](../engine/crates/wf-core/src/legacy/balance.rs) use the existing [Trilogy curve](../engine/crates/wf-core/src/progression/curve.rs). Growth preserves spent points. The Dragon Ball fight on the fourth stop is tuned for 48. The earlier level-40 story requirement for Goku still applies.

| Measurement | Main story | All guided objectives |
| --- | --- | --- |
| Before the final Frieza fight | Goku 27, 3,510 XP | Goku 27, 3,660 XP |
| After Frieza | Goku 30, 4,350 XP | Goku 30, 4,500 XP |
| Before the second crossing | Goku 60, 17,704 XP. Gohan 55, 15,345 XP | Goku 60, 17,854 XP. Gohan 55, 15,124 XP |
| Snake Way | 141 goals, 915 Z | 166 goals, 2,040 Z after buying one rice ball |

The full route assigns Piccolo to the highway, while the main run keeps Gohan. That explains Gohan's extra 221 XP on the shorter route. The main run finishes the 25 remaining objectives after the staged ending. Both routes use the free rest option before fights. The recorded victories require no spent stat points beyond the starting allocation and no food. Separate branches test purchases and different builds.

## Doors

Install the optional [field links](PHASE_8C.md) to walk these passages. Use **Flight → Party** to change leaders when the story permits. The five entrances retain the original level checks. Early thresholds can function mainly as party checks because Gohan joins above 15 and Goku returns above 40.

| Legacy II passage | Requirement | Observed opening on the full route |
| --- | --- | --- |
| 55 → 56 | Goku 35 | 51 on the Dragon Ball hunt |
| 98 → 107 | Future Trunks 50 | 55 after resolving his future |
| 173 → 174 | Piccolo 50 | 54 before departure |
| 184 → 196 | Gohan 15 | 50 on the hunt |
| 317 → 318 | Goku 40 | 51 on a branch taking Snow Rescue before the Games |

After the credits, Future Trunks and Piccolo can help at their doors while in reserve. The game checks the registered fighter's own level. Kid Trunks cannot substitute. Older files that exhausted a side path before reaching its threshold may still lack a training opportunity for that reserve.

The Windows test branches from playable saves, selects a legal lead through Flight, round-trips the save and stages a walker at each entrance. It checks the wrong lead, one level short, the threshold, one level above, and the reciprocal return. It also checks the confinement and future states. **Fourteen of the 19 original conditions still have no mounted passage.** The offline audit lists those separately from three display labels with no matching predicate. Area 323 has a guided story requirement and still lacks its original conditional doorway.

In Buu's Fury, the 1-15 gate needs 22,825 XP. Before tuning, the main test cleared the opening training rooms at 20,129 and needed 12 repeat defeats. In Trilogy the nine training opponents in 1-12 through 1-14 give 525 each while Goku is below 65. The duel gives 400. The new trace reaches 22,829 and opens the gate on the first clear. A subsequent regular defeat pays 225 again. Classic keeps its own rewards.

All 26 native gate checks at 13 locations use staged rooms and story states. The tests exercise the button, collision, open flag, departure, internal save data and return. Five checks are temporary. Trilogy's level-175 wall in 20-4 now follows its own flag 186, independent of the level-100 door in 8-2. Classic retains the original behavior.

## Equipment and spending

Each completed side path pays 125 Z. The first crossing pays 40, the city pays 400 and the second crossing pays 100. The first shop visit has at least 815 Z on the main route. The Flight shop excludes full stacks and shows the next affordable target when the wallet is short. The new prices prevent buying food cheaply for resale after the crossing.

| Food | Buy | Native resale at 50% | HP up to the fighter's maximum |
| --- | ---: | ---: | ---: |
| Rice ball | 125 Z | 100 Z | 40 |
| Burger | 350 Z | 300 Z | 120 |
| Steak | 1,550 Z | 1,500 Z | 600 |

The guided route has one transferable outfit granting one Endurance. Tests remove and restore it, verify both defenses, spend three points separately on Strength, Power and Endurance, switch away and back, reload the record and fight on the highway with Gohan and Piccolo. Equipment variety and the full native catalog remain outside this comparison.

## Reproduce the checks

Run from the repository root with the Legacy packs, field links and base installed. Use PowerShell 7 to save the combined test output. The report reads the test log and writes private CSV files beneath `checks`.

~~~powershell
New-Item -ItemType Directory -Force checks | Out-Null
pwsh -NoProfile -File .\Build-Windows.ps1 -Test -TestLegacyOne -TestLegacyTwo -TestLegacyThree > checks\balance.log 2>&1
if ($LASTEXITCODE) { throw "Windows tests failed" }
python -B -m tools.audit.balance checks\balance.log
python -B -m unittest discover -s tests -p "test_*.py"
python -B tests/regression.py
~~~

- **progress.csv** lists each objective visit, available leaders, wallet and five XP balances. An empty cell indicates a fighter who has yet to join. The crossing is checked for any XP change.
- **combat.csv** compares target level and incoming level with the measured XP, HP, damage, EP spent, ticks and attempts. It includes 64 full-route rounds, 58 main rounds and six later fights. The recorder tries different input timings from snapshots and keeps the winning sequence.
- **gates.csv** lists the measured Legacy II arrivals and the native tests' staged flags. The two rows for the level-175 door check both possible states of the unrelated door. A blank native arrival level means that the test set boundary values.

For the [Windows replays](PHASE_8E.md#reproduce-the-checks), use the Legacy II run's button files and the third test's fixture directory from the log. The main and full routes each needed two extra attempts. The final Frieza fight took 70 of 84 HP on the main route and 49 of 84 on the full route. The final Cell fight took 6 and 66 of 87 HP respectively. This spread warrants more playtesting with different input timings.

The native training trace uses real XP awards after staged arrivals and defeat callbacks. The other native doors use controlled levels and story states. A complete controller-only run to the credits, ordinary arrival levels at later native doors, interactions on missing field routes and broader difficulty testing remain open for [the next phases](TRILOGY_PLAN.md#delivery-order).
