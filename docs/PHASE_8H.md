# Phase 8H · Three Windows playthroughs

[Trilogy plan](TRILOGY_PLAN.md) · [R1–R9 baseline](READINESS.md) · [Original acceptance criteria](PRE_8H_REPAIR_PLAN.md#execution-order-and-the-decision-to-begin-8h)

The corrected Windows player finished **three independent campaigns** from empty profiles. All three reached the credits, returned to West City and saved there again. [The HFIL pickup repair](#lost-equipment-in-hfil) is included. Phase 9 remains on hold.

| Campaign | Input frames | Completed Legacy objectives | Defeats and retries | Matching save files |
| --- | ---: | ---: | ---: | ---: |
| Direct story | 2,701,091 | 141 | 26 | 13 |
| Mixed exploration and gear | 2,867,736 | 149 | 29 | 15 |
| Completionist | 6,285,182 | 166 | 32 | 35 |

The direct route includes the 131 entries tagged as main and the ten [River Town steps](PHASE_8D.md) for the boat, flowers and cat. These ten are filed under side paths. The mixed route adds eight objectives across three more chains and uses the gloves and tabi before the last Legacy II pad.

The full run finishes the remaining 17 objectives after credits. Its save holds 83 objectives in each earlier game, comprising 131 main entries and 35 entries across 13 side paths. Of the 114 Journal entries, 52 are outings, 32 are Memories and 30 are stat pickups.

The original postgame save contains the 271 checked script flags and marks 371 of 410 map screens. The Scouter was upgraded, with no individual enemy scans recorded on that route. The [8H follow-up](PHASE_8H_EXTRAS.md) reports the expanded continuous route, branches for individual scans and purchases, and the revised Windows launch timings. The tables here preserve the original measurements.

## Timing on the corrected Windows build

| Campaign | Active samples | Player time including launches | Slowest first sample | Longest interval between sample writes | Slowest observed simulation step |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct | 2,996 | 404.7 s | 66.132 s | 2.110 s | 377.071 ms |
| Mixed | 3,180 | 493.4 s | 68.564 s | 3.025 s | 823.146 ms |
| Completionist | 6,965 | 953.8 s | 35.155 s | 2.276 s | 171.575 ms |

At [the engine's nominal rate](../engine/crates/wf-view/src/lib.rs) those 11,854,009 inputs would span about 55.1 hours. The measured durations above are sums of accelerated player processes, with some overlap between runs. The observer uses a separate clock. The longest final write to process exit took 3.838 seconds. Console summaries originally included a small amount of post-exit parsing in that gap. The [timing check](../tests/phase8h_verify.py) now separates these intervals using the retained time series.

The two first-sample delays above one minute occurred during overlapping work. With the other game runs stopped, replaying those two launches one at a time took **12.725 s** and **8.146 s** to first progress. Both produced byte-identical saves. This is a loading outlier worth tracking. The retest does not identify the cause. No active-play ten-second timeout occurred.

The installed player SHA-256 was `b5324d4595b2a970008bb0055b5f03b5bb2c6d656d42b7baae0aa20a4efc79a7`. The independent observer was `d7ec9f7f5a6434cf057762515c5c9f5bf879dce8234e09bf0ec869fa201dd710`. The Windows build and enabled Rust tests passed, including the three new edge-drop tests. Discovery ran 421 Python tests plus four separate checks. The [Classic regression](../tests/regression.py) passed the campaign, battle, save and two load paths on an isolated profile.

## What the runs measure

Each run begins with Quick Start on Kame Island and a different empty profile. The Windows player executes controller inputs in the real campaign with mods disabled. It writes a normal save, leaves through the system menu and restarts at the launcher for Continue. This includes a manual save on the last Legacy II pad before departure. Every run plays through Kid Buu and credits, returns to West City and saves there again after a fresh Continue.

A separate [native observer](../engine/crates/wf-native/src/replay_test/phase8h.rs) repeats each entire route in one process. It starts with its own empty profile, goes through the same menus, reopens its own saves and only reads each reference save **after** playing that segment. It compares the complete file byte for byte. A mismatch ends the test. No event injection, state restoration, supplied victories or travel outside the game's controls enter a campaign.

The runs use accelerated headless Windows gameplay. Input frames include retries and time spent in menus. The engine's saved clock can roll back on Continue. Neither measure estimates how long a new player would take. The direct route follows the required objectives and omits two optional training loops near the ending. It makes no claim to a world-record time or a mathematically shortest input sequence.

## Lost equipment in HFIL

On the first completionist run, an enemy dropped equipment 79 off the top of 18-3. The icon settled at (27, −10) across a disconnected shelf. Walking around through the adjacent room cleared the drop. The item was repeatable and the route eventually obtained another copy, but the first drop was lost.

[The repair](../engine/crates/wf-core/src/fieldobj.rs) checks a dropped item once, when its flight ends. If the centre lands outside the map during Trilogy field play, the item settles by the active player and still requires the ordinary interaction. Classic, link play, coins, placed items and drops with visible centres keep their original handling. The check addresses off-map landings. It does not move in-bounds pickups across terrain.

A targeted replay of the earned postgame trip reproduced the old landing at input 824,071. On the revised player the boot settled at (62, 99). The observed health, energy and random state were unchanged. Waiting 75 inputs earned nothing. Pressing A granted exactly one copy and a second interaction could not duplicate it. Leaving the item alone preserved the original 1,776,185-input recipe trip and its exact final save. The full completionist campaign was also replayed from a new slot on the revised player.

## Scope of completion

- **Legacy I and II** — The longer opening records six conversations before Raditz, with four experience awards. It buys the training gloves and tabi and uses equipment during the campaign. The 28 additional XP changed when Goku gained levels 64, 69 and 70. The route accounts for the earlier level-ups through ordinary combat and movement. The party also makes all three optional announcements before the tournament. An extra save and Continue after the detour keeps the whole journey on one profile.
- **Postgame** — The Journal total consists of 113 reward receipts plus the separately recorded guard encounter in area 322. The Journal includes the trophies, guest fights and stat items. The [completion checks](../tests/phase8h_complete.py) also cover the 112 obstacle removals, 25 patrol events, 19 field interactions, satchel refills and fishing records.
- **Buu's Fury** — Both galleries receive all 40 exhibits and both fusion partners learn the skill. The gear checks distinguish 18 fixed events for 17 IDs, including both awards of 141. The postgame conversation at event 208 supplies the alternate route to the earlier chest reward. The inventory trace checks each of the ten laundry and three prototype exchanges through payment, departure and receipt. The return trips include the Lazarus Crystal chest, miner, rock passages, island landing and hidden shop.
- **Counting rules** — A scan of the installed event and inline scripts found 321 distinct literal flag writes and 50 also cleared by a literal call. The 271 remaining flags are an extra completion check. These counts exclude dynamically computed flags, map discovery and individual Scouter scans. Completion covers permanent classified rewards and activities. It does not mean buying every repeatable shop item, farming every possible drop or visiting each spawn of a renewable consumable. The run fights Princess Snake. The mutually exclusive escape is covered separately in [R7](R7_FIRST.md).

### Additional controller checks

All 26 Buu's Fury level-wall stages were crossed on the completionist profile. A second pass from the earned saves examined 42 approaches in 11 segments. It confirmed 27 forward crossings, six return openings, five level refusals and three fighter refusals. One repeat approach to III08 left the lane after the wall opened. It was excluded from the crossing count. An earlier crossing of that wall had succeeded. At III07, Vegeta crossed twice at level 155 with 120 required.

The final gallery checks examined all 40 pickups and all 40 hand-ins. The last pickup came at segment frame 229,354 and the last donation at 246,159. Both the gallery check and the 11 wall segments ended with the exact corresponding campaign saves. These focused repeats used copies of earned saves and never became inputs to a campaign.

An independent audit compared the completed Legacy objectives and field receipts by ID, including all 112 breakable locations. The guard granted five stat points. The other stat awards added 22 power and 55 unspent points. The final satchel held six herbs, three beans and three fish.

### Recovery and prior evidence

Two separate recovery rehearsals used the game's crossing checkpoint, including the Continue into Snake Way. On the earlier build, 12 direct and 14 mixed saves after the crossing agreed with the corresponding manual-save runs apart from clock fields and checksums. The revised direct and mixed runs reproduced all 28 manual saves byte for byte. No recovery rehearsal contributed a save to the three campaigns.

The owner's first-attempt combat review, visible controls, art in motion, listening and physical focus switching remain deferred. All available displays reported 100% scaling during the [prior Windows review](READINESS.md#human-verification). Physical mixed-scale transfer remains untested. Phase 9 and distribution stay on hold.

## Verification method

The [release runner](../tests/phase8h.py) checks the executable hash, controller hashes, slot continuity, normal menu exits and periodic game samples. It watches progress at most every 900 input frames, polling the output file about ten times per second. The first-sample allowance is 120 seconds for process startup and loading. Subsequent gaps of ten seconds stop the run. A very short segment can exit between polls. Its final game sample and save are still checked.

The [verifier](../tests/phase8h_verify.py) checks cumulative frames, objective continuity, the Kid Buu clear before credits and the subsequent return to the title. A zero-HP actor recreated on the title map counts once with the defeat that caused the return. Every defeat and the credits must each have their own title return. The observer times every simulation step including the save writer. It fails if a step takes ten seconds. Its timing excludes presentation and sound.

These tests separate **playing the campaign** from [visible-window pacing](READINESS.md#windows-session). No simultaneous full-frame trace jobs are needed. The earlier long presentation gap remains a separate observation. A successful accelerated run cannot establish display cadence, audible quality or a human first attempt.

## Running the checks locally

Install your own content and build the release and native test executable with `pwsh -NoProfile -File .\Build-Windows.ps1 -Test`. Keep private route files under `checks`. For each of `main`, `mixed` and `full`, use a JSON object with a `route` string and ordered `legs` array. Each leg supplies a unique lowercase `name`, a private `input` text file relative to `checks`, the `sha256` of the trimmed ASCII inputs, `frames`, expected save `room`, completed `quests` count and `credits` boolean. Optional `claims`, `zenie` and `levels` add assertions. The plan supplies controls and expectations only. Point `$plan` to it, `$run` to the new directory printed by the player run and `$observer` to the matching native test executable.

```powershell
python -B -m unittest discover -s tests -p test_phase8h.py
python -B tests/phase8h.py $plan
python -B tests/phase8h_verify.py $run --exe $observer
python -B tests/phase8h_verify.py $run --review-only
python -B tests/regression.py
```

Review mode reads the archived buttons and saves, the timing summary and successful observer output. It does not play the game again. Keep content, input recordings, screenshots, profiles, binaries and detailed reports local. The public tests include synthetic cases for missed receipts, broken branches, false retry counts and incomplete exchanges.
