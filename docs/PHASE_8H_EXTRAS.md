# Phase 8H follow-up · Windows gameplay

[Original runs](PHASE_8H.md) · [R1–R9 review](READINESS.md)

The updated Windows player finished all three campaigns from empty profiles. The expanded route kept **406 map screens** on one save. Separate gameplay branches verified **219 Scouter records** and **180 repeatable listings**. The tables below distinguish inaccessible entries from player actions. No rooms, scans, inventory or currency were granted by editing saves.

## Three timed campaigns

| Route | Input frames | Defeats | Matching saves | Sum of player process times | Slowest first sample | Largest interval between writes | Slowest observer step |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Direct | 2,701,091 | 26 | 13 | 155.991 s | 4.993 s | 0.2013 s | 29.114 ms |
| Mixed | 2,867,736 | 29 | 15 | 145.990 s | 4.568 s | 0.2146 s | 34.890 ms |
| Completionist | 6,382,214 | 32 | 36 | 347.797 s | 4.927 s | 0.2010 s | 116.999 ms |

These are accelerated controller runs in the native Windows player with isolated saves. Each starts at Kame Island, reaches credits, returns to West City and saves. The runs overlap in wall time. Their 11,951,041 input frames do not measure human playtime. A separate [native observer](../tests/phase8h_verify.py) replayed the controls and compared each save byte for byte. The campaign monitor used the original 900-frame sample interval, 120-second startup allowance and ten-second active-play limit. In 63 launches the monitor saw the first sample while the player was running. The 871-frame return trip finished between polls in 2.719 seconds. Its on-disk sample, game exit and save were verified. A separate replay polling every 2 ms measured 2.693 s to its first sample and matched its state and save.

The original 28 direct and mixed saves were unchanged. The expanded campaign retained 166 completed Legacy objectives, all 40 donated exhibits, the Gogeta unlock and all 271 checked script flags. All 64 saves and 13,248 sampled game states and images matched the preceding expanded run after the last Scouter change.

The Windows player SHA-256 was `f665e9455c4aa99f64875bbb796e128d629d09967db532ed600cdf1ab8c4fd49`. The test executable was `f5b547ec696d037bedaa9750bdcbd4310c05374f8eb918de0f792586b0d8fa00`.

## Windows launch timing

The [first campaigns](PHASE_8H.md#timing-on-the-corrected-windows-build) had two delays over a minute during concurrent work. The [new loader](../engine/crates/wf-native/src/startup.rs) indexes file names once per base mount, avoiding repeated failed lookups for optional patches, deletion markers and derived files. The non-development Trilogy launcher passes its packs and parsed base data into Story for that boot. The player still reads file contents and reloads the save. There is no persistent cache. Set `WF_STARTUP_TIMING=1` to log stage durations.

On the updated campaigns, direct segment `iii-14` took 4.759 s to the first sample and mixed segment `iii-12` took 3.019 s. The earlier observations were 66.132 s and 68.564 s respectively. These runs had different background loads. The paired comparison below used identical saved starts and inputs with alternating build order after other gameplay jobs stopped.

| Continue workload | Original median | Updated median | Original maximum | Updated maximum |
| --- | ---: | ---: | ---: | ---: |
| One process at a time | 7.132 s | 2.416 s | 7.339 s | 2.717 s |
| Two at once | 8.743 s | 2.618 s | 8.746 s | 2.819 s |

Each cell summarizes six launches per build and workload. Concurrent tests launched the two different segments together three times per build. All 24 processes reproduced their expected game states, 1,800 sampled images and all 24 saves. Each time includes loading and the first 900 inputs. The original minute-long outliers did not recur. The measurements establish an improvement on this machine without isolating every cause of those earlier delays.

The final private-desktop test used Continue on a copy of the 406-room save. The first presentation arrived at 3.785 s. After focus and geometry tests, 5,379 presentations in 90.059 s averaged 59.73 per second. The 99th percentile interval was 17.759 ms and the maximum was 19.137 ms. The independent campaign observer was running during this session. An earlier stress run during compilation and concurrent play on the preceding build averaged 55.21 per second and had a 385.981 ms interval. Timing under heavy load remains variable.

## Map discovery

The [map checker](../tests/phase8h_maps.py) joined the 410 entries in the discovery register to the drawable map rectangles and checked the visit flags on disk. These were the 39 missing from the [first completionist route](PHASE_8H.md).

| Count | Where | Evidence |
| ---: | --- | --- |
| 4 | 6-8, 6-10, 6-11, 6-12 | Walked the extra chamber rooms during training, resumed sparring and progressed the story. |
| 31 | Postgame exploration | A 94,255-frame trip from West City returned to the same save point. Each additional screen had an observation with player control. |
| 3 | 7-4, 20-8, 20-9 | Saw all three load during scripted sequences with control locked and no player actor. |
| 1 | 19-6 | The installed area graph has no entry to this room. It has no objects or script entry. Visiting the apparent door in 19-5 leads to 0-94 and back. |

The 31 postgame screens were 3-16, 3-18, 4-22, 5-2, 5-3, 6-3, 6-4, 6-15, 10-7 through 10-11, 10-19, 10-22 through 10-24, 10-29, 11-12, 13-37 through 13-40, 14-7 through 14-9, 14-21, 15-4 through 15-6 and 15-21.

The apparent north exit in 7-3 begins at y=32 and ends at y=40. The player stopped at y=64. A later approach encountered the guard. The only incoming connections to 20-8 and 20-9 are from each other. The checker inspects the relevant script calls so a new warp prompts another review.

The expanded campaign combined the training detour and postgame trip in order, kept all earlier map bits and finished with **406 registered rooms in one profile**. After a cold Continue and another save, the 406 flags, wallet, inventory and progress were intact. The three cinematic loads count separately. We found no gameplay route to 19-6 and left its flag clear.

## Scouter

In Trilogy, open the map with Select and use L for the Scouter. Hold a direction at the grid edge to scroll toward live targets elsewhere in the room. Press A over the target. Only the [scanner view and its selection boxes](../engine/crates/wf-core/src/menu/scouter.rs) move. The world camera stays put.

- The extra reach brought the Human, Mayor and Videl entries (94, 137 and 215) into range before a scene in 3-3.
- Two scripted opponents retain a different sprite at the end of their scenes. Gotenks (74) and Vegeta (210) now use a fallback specific to their sprite and enemy type. An exact database match still wins.
- Janemba (104) was already scannable in 18-14. His strike hand (106) needed a separate actor lookup. Both it and the ambush hand (107) used transparent idle art. The scanner uses their existing strike poses, including on the database page. Classic and field animations retain their original behavior.
- Entry 107 exposed a gap in the original check. Its flag and stats were correct while the sprite grid stayed empty. Replaying the earlier approach with the hand submerged now gives no unlock. Scanning the visible strike succeeds. Both hands remained visible 384 frames later.

The [observer](../engine/crates/wf-native/src/replay_test/scans.rs) tries ordinary controls from played prefixes and restores the prefix between attempts. A hit requires the selected record, HP, detail page and flag to agree. The [Windows check](../tests/phase8h_scans.py) then uses fresh processes, copies of earned saves with no scans and complete controller inputs. Each branch must unlock exactly the requested record. The 219 successful replays used 20,985,777 input frames in total. The final frame must contain pixels beyond the empty grid colors and a visible name. An optional missing portrait in the upper right is separate from the actor sprite.

**219 of 232 records** passed on separate branches. These cover 148 of 154 name IDs and 146 of 152 distinct labels. They were never merged into a single save. As a persistence check, the Scientist scan (170) survived a save, process restart, Continue and a trip to the Computer Room. The terminal detail frame matched the observer pixel for pixel.

### Remaining database records

These are zero-based database indices for the installed content. None counted as a successful scan.

| Count | Indices | Finding |
| ---: | --- | --- |
| 5 | 8, 21, 51, 111, 200 | The reviewed Babidi, Chiaotzu, Gohan, Kibitoshin and Tien forms appeared under script control. For example, the menu was locked during the type-4 Babidi scene. The subsequent fights use different records. |
| 4 | 17, 88, 140, 183 | No matching field placement or summon for this Broly form, Human graphic, Mega Cyborg or Super Bio Mech. The Broly encounter uses another type. |
| 3 | 127, 186, 231 | Unused spawn slots. The fight in 8-71 skips slot 2. The Super Buu and Zombie templates in 0-99 stay disabled. |
| 1 | 81 | Exact duplicate of Gunman 80. The field lookup selects the first row. |

## Purchases

The [shop check](../tests/phase8h_shops.py) distinguishes vendors, early and late stock, item type and item ID. All **180 repeatable listings** were bought at least twice on the same wallet per listing. The three limited exhibits were bought once each. The 183 listings comprise 179 regular shop entries, one 5,500 Z crystal trade and three Legacy II foods. The [unique training gear](../engine/crates/wf-core/src/legacy/gear.rs) has permanent receipts and was covered separately in the mixed run.

The 24 routes include an earned money run of 672,773 frames. The receipts cover 365 sales and 1,924,558 Z across branches, including two extra story purchases. Each receipt checks price, exact debit and the change to supplies or equipment. Repeats in native shops required reopening the store. The saved and reloaded inventory and wallet had to match, and the Windows player had to reproduce each planned save.

**Big Mouth** was the exception that required a gameplay change. Before the crossing the available 3,065 Z falls 35 Z short of two 1,550 Z steaks. The old postgame menu had dropped the shop. After clearing the story, revisit Big Mouth in Legacy II and use Shop at the bottom of the [Flight menu](../engine/crates/wf-core/src/legacy.rs). Return and Journal keep their positions. No rewards or prices changed. In one visit, two purchases took the wallet from 59,042 to 57,492 to 55,942 Z and the stock from two to four. The player returned to West City and saved.

Six supplemental routes covered the neighboring stores, all three foods twice in a visit and the two discount tiers. The 69 eligible prices reflected 10% and 20% discounts. The 22 black market listings held their fixed prices at the higher tier. The supplemental routes included 26 discounted and four fixed-price purchases across the two discount checks.

## Rechecking locally

Use the [original build and campaign instructions](PHASE_8H.md#running-the-checks-locally) and a Python environment with Pillow. All paths below point to private files under `checks`. The earlier completionist run supplies the earned source saves. The expanded run includes the revised training segment and the extra West City trip.

```powershell
python -B -m unittest discover -s tests -p "test_phase8h*.py"
python -B tests/phase8h_maps.py $earlierFull $mapEvidence --continuous $expandedFull
python -B tests/phase8h_scans.py $earlierFull $scanPlan --jobs 3
python -B tests/phase8h_scans.py --review $scanBatch $handBatch
python -B tests/phase8h_shops.py $earlierFull $shopEvidence
python -B tests/phase8h_launch.py $earlierDirect $earlierMixed --baseline $earlierPlayer --pairs 3 --overlaps 3
python -B tests/r9_windows.py --trilogy $postgameSlot --seconds 90
```

- The map evidence folder holds the named room observations, branch inputs and reference saves. Use `--review` with an existing map replay folder to audit it without starting the game.
- A scan plan is an array of objects with `index`, `source`, `buttons` and the button file's `sha256`. Run one or more plans, then give review mode all output folders together. The final check used 218 targets plus the separately retested ambush. Use the two output folders as `$scanBatch` and `$handBatch`.
- Shop evidence contains `branches.json` ordered by save dependencies. Each entry points to the `source`, `buttons` and `result`. Keep each branch's `evidence.json` receipts with its buttons. `--review-only` checks these records without the Windows replay.
- The [launch comparison](../tests/phase8h_launch.py) replays the original direct and mixed segments. The [desktop check](../tests/r9_windows.py) uses an isolated desktop and a copy of the slot. Do not run a full trace in parallel with a measurement intended to represent an idle machine.

The repository contains checkers and synthetic tests. Private controller recordings, saves, extracted assets, captures, executables and measurements stay local.

## Remaining hands-on checks

The owner deferred a first attempt at combat, art in motion, listening, visible controls and physical focus switching until the end of development. All connected displays reported 100% scaling in the [Windows review](READINESS.md#human-verification). A real transfer between different display scales remains untested. [Phase 9](PHASE_9.md) is underway. Distribution remains on hold.
