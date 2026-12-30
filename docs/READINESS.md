# R1–R9 readiness review

**8H has not started.** The automated routes below found no new blocker in progression, character selection, required art or saved progress. Keep distribution on hold. One Windows timing trial stalled under concurrent load. The [session results](#windows-session) give the scope of the retest. The separate [three-run plan](PRE_8H_REPAIR_PLAN.md#execution-order-and-the-decision-to-begin-8h) still requires fresh shortest, mixed and completionist playthroughs with ordinary controls. The tests used separate, disposable profiles.

## What was checked

The release under test came from `2754599`. Its engine SHA-256 is `d6cf9f94e1632bf0b11c6b57e24c338e6f6ecbfe21005d41ee403d30c9d94c59`. A pinned native test build (`c46bd9757b5ffb43…`) recorded intermediate game state. The additional patrol test used a separate instrumented build (`cb6aa6ba576d5517…`). This review changed verification tools, test code and documentation. The shipped game and the player’s saves stayed unchanged. The local discovery suite passed 413 tests with the two private inputs enabled, and all four native helpers passed.

| Area | Result on the Windows candidate |
| --- | --- |
| [R1 and R2](READINESS_FIELDS.md) | The tournament, missed trainee and recovery passed. Both Legacy II routes covered 310 rooms and the 22 registered signs. All 26 native wall stages opened with earned levels. An independent repeat matched the 35 controller branches. The [door register](PRE_8H_GATES.csv) distinguishes shared openings, duplicate labels, guest rules and deferred access. |
| [R3](READINESS_FIELDS.md) | Both timelines completed all 166 objectives, including 25 deferred until postgame on the direct route. Checks covered 165 title resumes, 150 returns, 15 intentional locks and 30 staged Classic comparisons. The review relates all 91 original questions to their evidence. The R3 collector now recognizes the two optional cameo actors and separates the current departure from the original save used by the long branch recordings. |
| [R4](READINESS_COMBAT.md) | Mounted and fallback draws covered all guided bodies and combat stages. The current compositor drew 28,421 frames on 489 sheets and 168 portraits. The 43 earlier framebuffer runs were rechecked for room, sheet and role. Of the 282 actions added after R4, 276 changed visible pixels. The remaining six are walk, attack and guard on two passive wildlife sheets. A short beam revealed both hurt reactions. |
| [R5](READINESS_COMBAT.md) | Confirmed 836 field placements, 64 guided losses and Continues, 56 rematches and 56 native encounter windows. Corrected the second-form Frieza guide. The new offline test compares all stage types and styles against the controller and requires each timing entry. |
| [R6](READINESS_COMBAT.md) | Across 6,080 balance trials, 5,825 wins, no timeouts and at least four wins in each ten-trial group. The delayed controller won 45 of its first 50 attempts and recovered from every loss. The player's first attempt is deferred. |
| [R7](READINESS_SAVES.md) | Verified the credits return, all 52 Journal receipts, 234 Legacy I pickup walks, both ordinary Legacy II map routes, all 30 stat prizes, 40 museum acquisitions and donations, and both flight actions. The museum test repeated the collections, reloads and flight sequences on independent branches. |
| [R8](READINESS_SAVES.md) | Checked 148 save locations and a 102-stop tour. The release reached all 46 native points from outside the room. Across 6,041,712 frames, 92 cold Continues and the original approaches produced 138 matching saves. All 12 corrupted copies were rejected. Recovery passed after real write denials and simulated disk-full failures. |
| [R9](R9.md) | Repeated the six launchers, seven error dialogs, Classic recovery and the stock new game, manual save, both Continue paths and battle. The current release also passed the [minimum viewport replay](R9_VISUAL.md) including 114 Journal selections, the practice timer, both padless passages, finale and 94,560-frame saved return. |

## Fresh-slot regression

The [R6 regression](R6_CAMPAIGN.md) played recorded button sequences into a new release profile on the installed packs. It used the campaign's own saves through process restarts. The reference recordings supply inputs only. Through the title return it took 2,850,878 frames, followed by 43,145 frames for the deferred objectives and Journal return. All 166 objectives were complete. A further save and reload preserved progress, including the 52 receipts.

The instrumented replay matched all 13 native release checkpoints and the final island save byte for byte. It accounted for 21 defeats, 22 title returns including credits, and two purchases of 1,000 Z each. Its 56 combat windows cover 35 distinct boss classes. This is a reproducible test of one route with planned restarts. It cannot establish an uninterrupted campaign or human difficulty.

## Inventory and adaptations

The [consolidated register](READINESS_REGISTER.md) reconciled 1,815 Legacy I, 5,846 Legacy II and 6,742 native keys. The original 13,921 open trace requests were a time-specific inventory. Of the 14,403 current rows, 8,315 have source-level evidence in the join. They include 5,957 story records, 1,974 combat records and 384 item, pickup and skill records. Many are covered together by a route. The other rows also include shared graphics and excluded data. The total counts inventory entries. It cannot serve as a count of independent gameplay visits.

- **Verified in the stated scope.** The field audit has 2,570 playable records, 1,046 intentional adaptations, 127 alternate records, 13 unused records with evidence and zero pending. The [gate results](PRE_8H_GATES.csv) are part of those totals.
- **Intentional adaptations.** The [first game](R3_I.md) preserves selected interactions and consequences through the shared engine. The [second](R3_II.md) uses persistent rooms, temporary connectors, the Journal and guest outings. Source references with no proven trigger, including 95 dialogue entries, remain annotated. A missing caller alone cannot justify enabling them. The [event audit](R3_EVENTS.md) explains the 48 data structures and 41 child steps excluded from execution counts.
- **Scope limits.** Boss and enemy class IDs can cover multiple encounters. An isolated render proves the compositor can draw a frame. A reused cel cannot establish a particular animation. The [availability review](R6_ITEMS.md#availability) and [fixed reward checks](R7_NATIVE.md) distinguish defined, acquirable and actually collected items. They do not assert that every random drop was rolled, equipped and reloaded. The original cartridge comparisons and the [installation and conversion tests](R9_IMPORT.md) are retained evidence from earlier runs.

## Windows session

The [two-hour Trilogy test](R9.md#consolidated-retest) passed on the installed player. It advanced 427,514 simulation frames with 121 timed guard, pause and resume cycles in one safe room. Private memory ranged from 130.58 to 130.88 MiB. The source and copied save stayed byte-identical. The test measured audio callbacks at zero in-game volume.

The first attempt timed out waiting for input after 15 minutes. It also recorded a 36.868-second gap between presentations during concurrent replay work. The retry's longest interval was 395.759 ms during the measured session. The cause of the first stall remains open. Run the 8H sessions without simultaneous large trace jobs, retain timing logs, and stop on any comparable stall. This test cannot show how memory behaves while changing maps for hours.

The subsequent [90-second comparison](R9.md#paired-90-second-comparison) recorded 59.73 presentations per second in each game. Both passed focus, pause, fullscreen and resize checks. The Classic slot remained unchanged across launcher Continue. Both layouts passed simulated scaling from 100% to 200% and back.

## Human verification

At the player's request, leave these checks for the end of development.

- Try an unfamiliar fight once. Record the build, chosen gear, result and whether attack cues and recovery were clear.
- Check the art in motion, visible controls at the intended viewing distance and audible sound while changing rooms and resuming. The automated art review recorded no human approvals.
- Change focus with physical Alt+Tab, resume deliberately and repeat with a held control. The earlier physical controller trial confirmed movement before and after reconnection. It used the earlier R9 binary. The physical trial was not repeated on this rebuild.
- All available displays report 100% scale. The synthetic DPI checks cannot establish behavior during a transfer between physical displays at different scaling. Keep that check hardware-blocked until a suitable display is available. No Windows display settings were changed.

Follow the [repair plan](PRE_8H_REPAIR_PLAN.md) if a run diverges. Preserve the failing state, repair the smallest reproducer and rerun the affected branches before the next decision. Private content, profiles, logs, reports and captures remain outside Git.
