# Before Phase 8H · Repair and verification plan

**Hold 8H and Phase 9.** Baseline [648dcf6](https://github.com/eshomali/dbz-rom-pc/commit/648dcf6e90aaef394ea054d707d52646ef68e6d2) includes [8G](PHASE_8G.md). The three comprehensive playthroughs have not started. [R1](R1.md) verified the tournament route and produced the [inventory and trace list](R1_INVENTORY.md). [R2 field repairs](R2.md) have Windows checks for all three eras. [R3 story repairs](R3.md) have passed the guided Windows routes, controller replays and targeted comparisons with the original games. Keep a working Windows build available throughout.

**Goal.** A player can follow the story, explore, earn upgrades, save and return in one campaign. The right people, skills, costumes, opponents, exits and consequences appear at the right time. All eras share the native Buu’s Fury combat and visual language. Keep Classic independently playable.

## What changed since the warnings

This review reconciles earlier player-facing reports with the phase guides, installed content, code and 8G test results. An imported record, a visible sprite, an input-driven interaction and a completed quest each require their own evidence.

| Earlier concern | Current finding | Remaining work |
| --- | --- | --- |
| Native launch, dependency on a ROM and saves | Windows runs from editable imported packs. Classic opening, combat, manual save and both Continue paths passed. The lab, samples and era tests remain isolated. | Fresh installation, historical saves, Classic parity and hardware checks in R1, R8 and R9. |
| 157 objectives, 55 fights, automatic levels | The guided campaign has **166 objectives, 56 fights and 64 rounds**. 141 objectives lead to Snake Way on the direct branch. Three River Town errands are required, leaving ten deferred paths. New slots earn ordinary combat XP. | Confirm every source objective against a playable outcome. Measure recruits, old-save floors and crossing adjustments separately. |
| Missing I warps and disconnected II fields | The field tests checked **131** Legacy I crossings and **677** Legacy II thresholds. The cleared II save linked **655** crossings across **296** rooms. | Both [II campaign routes](R2_II_FIRST.md) reached all 310 Windows rooms, including the 250 temporary rooms. Check continuity in 8H. |
| Wrong bodies, frozen attacks, generic enemies | [8B](PHASE_8B.md) separates Future and Kid Trunks, changes Gohan’s outfits, shows the body swap and mallet and replaces four early soldier stand-ins. [8E](PHASE_8E.md) adds nine behavior profiles and encounter stages. | Era art is optional. Borrowed poses, fallback packs, contact geometry, boss behavior and missing actors need review. |
| Hunt, trophies and postgame | The 52 original Journal receipts sit alongside 166 quests. Both II and postgame routes finished the Journal. Field visits and guided visits use the same awards. | [R7](R7.md) adds guest travel, eight ring fights, the city finale and a collection of all 40 exhibits after the credits. |
| UI, museum and reserve failures | 8G repaired hidden overlays on padless fields, computed display dialogue, duplicate donations and the last gallery flag. A pre-training level-44 Vegeta reached exactly 50 through three rounds and three capped practice wins. | Keep those regressions. Test other old rosters, edited packs and ordinary acquisition. |
| Buu’s Fury continuity | Crossing, selected native events, fusion, credits and postgame work in targeted tests. R1 now reaches playable Gohan on Earth through ordinary tournament victories. | Prove the remaining intervening gameplay. Keep the R1 replay as a regression. |

## Completion standard

R1 is **verified** for the specified slice and inventory. R2 has [field and gate evidence](R2.md#scope-of-the-evidence). All 26 native wall stages have [earned controller crossings](R2_EARNED.md). The replays use ordinary save branches and cover the postgame. Both Legacy II routes have [first-visit and gate evidence](R2_II_FIRST.md) for 22 signs, with earned XP and controller returns. See [R3 evidence and limits](R3.md#scope-of-the-results) for the distinction between automatic input, staged comparisons and original game behavior. The individual R4 through R7 sections track their own evidence. [R8 save and recovery checks](R8.md) are **verified** on Windows. R9 remains **open**. Split by region or actor family. Commit and push each verified change to `main`. Record the tested commit, pack versions, save generation, route, flags, level, expected behavior, result and regression test. Keep inputs, derived artwork, captures and saves private. Publish synthetic tests and button scripts. Preserve the first failing input and compare the previous good build before changing a test.

Use **blocked**, **implemented**, **verified** or **intentional adaptation** per issue. An intentional change needs a source comparison, a gameplay reason, a test for equivalent consequences and a note in the guide. An unexplained omission stays open. Require human visual review for artwork and controls.

### R1 · Recover a trustworthy replay and inventory

**Verified.** [Results and commands](R1.md) cover the clock mismatch, fixed and adaptive inputs, pad reload, Classic comparison and exact scope. The [inventory](R1_INVENTORY.md) assigns the remaining evidence requests to later repairs.

**First deliverable.** Record the journey from the last good Snake Way save through the tournament to the next controllable scene. Use the [Windows harness](../tests/legacy_two.py) and a matching Classic reference. Keep the campaign’s carried records. Log each input edge, map variant, position, active script node, menu, RNG state, party, XP, collision and fade. Compare at the first differing frame. Check inputs during fades, load lag, script context and changes in collision or rewards before extending delays. Fix the cause or replace stale inputs with a recorded reason.

- Make waits depend on observable states with deadlines and diagnostics. Retain a fixed-input replay for determinism. Run twice from cold launch and once after a pad reload. Require matching transitions and outcomes with no event injection, scripted kills, edited stats or repositioning.
- Reconcile the [inventory](INVENTORY.md), [8A audit](PHASE_8A.md), [story links](PHASE_8D.md), combat, travel, optional and live pack data by game, source ID, variant and story state. The refreshed audit has 14,403 records. It still reports old I warp gaps, base sprite warnings and an unmatched bonus label. Track each active overlay separately.
- Classify every record as playable, intentionally adapted, alternate, unused with evidence, or unresolved. Include repeatable content. Never silently succeed on unknown operations. Assign each reachable unknown a trace or route test. Reconcile all 91 story-review prompts.

**Pass when** the tournament slice is reproducible, the audit identifies actual overrides and each discrepancy has a reproducible case or a specific trace to collect.

### R2 · Rebuild exploration and restricted doors

Use the [travel runtime](../engine/crates/wf-core/src/legacy/travel) and [importer](../engine/crates/wf-cli/src/bin/wf-legacy/legacy_travel.rs). Build a graph of walkable ground per chapter, leader, form and persistent map variant. Verify arrival lane, facing, camera, 16 × 8 ground clearance, escape and a legal save or return. Keep Flight convenient. First visits, hand-ins and restricted areas must share prerequisites across walking, Flight, Revisit and Journal travel.

1. **I.** Walk all 42 fields, 95 zones, three added exits, nine scene crossings and twelve short flights (eight baseline and four for isolated objects) in both directions where applicable. Verify the inverted fourth rectangle against the fruit quest’s direct warp. Retest seven collision edits and locked returns around the crater, Other World and body swap. Resolve the 47 event records, 112 obstacles, 208 HP zones and 12 messages in the baseline. Test destructibles and healing after re-entry.
2. **II.** The [field checks](R2_II.md) reconcile all 327 source areas, the nine secondary headers, 586 direct exits and 69 conditional records. Both [controller itineraries](R2_II_FIRST.md) reached 60 guided and 250 temporary rooms, covering 309 distinct source areas. Seventeen source-only scenes and the Flight representation have separate checks. Story dispatch and actors remain with R3 and later repairs.
3. **III.** Trace the 950 transitions and shared variants across 452 areas and 427 layouts. Observe trigger `4-22.0.0` and regions `8-17.0.1` and `14-6.0.1` in both flag states. Check breakables, ships, flight and transformed or fused leaders.

The [48-row gate register](PRE_8H_GATES.csv) covers 19 original II predicates, the separately confirmed Hercule condition, two labels resolved in R2 and all 26 III wall checks. The reference levels are starting points. The register preserves the 14 originally unconnected cases in the baseline column. See [the projected level windows](R2_LEVELS.md) and [the observed first visits](R2_II_FIRST.md).

| Fighter | Missing II source areas with reference levels | Existing local checks |
| --- | --- | --- |
| Gohan | 8 (2), 205 (25), 272 and 288 (50) | 184 (15) |
| Piccolo | 97 (10), 211 (30), 268 (25) | 173 (50) |
| Vegeta | 13 (30), 230 (50), 310 (30) | None |
| Future Trunks | 250 (30) | 98 (50) |
| Goku | 28 (35), 217 and 323 (40) | 55 (35), 317 (40) |

For every row test the wrong fighter, absent or reserve fighter, level −1, exact level, +1, both sides of prerequisites, displayed requirement, action, collision, reverse passage, reload, later saga and postgame. Include all 13 native sites with changing stages. Check that the five temporary cases close appropriately. Test wall 20-4 with flag 163 both ways. Protect its own flag 186. Resolve the two display-only entries before creating restrictions.

**Pass when** each real gate has a legal approach and exit, an available fighter and an earned route to its level. Record earliest arrival and the cost of training for each branch. When a threshold is always met at recruitment, explicitly make it a character or story check or retune a meaningful challenge and update the sign. Avoid a mandatory dependency on an unavailable fighter, a missed one-time reward or a map behind its own gate.

### R3 · Restore story logic, actors and consequences

[Current R3 results](R3.md) track the original work list below against R1. Both Windows routes covered every objective, the Journal, story restrictions and reloads. Controller branches reached the native credits and title twice. The [Legacy I review](R3_I.md) classifies the 95 remaining entries without a playable caller and checks all 20 linked scenes. [Original I](R3_CAST_I.md) and [original II](R3_CAST_II.md) have separate placement checks. The [Journal](R3_II.md) covers all 43 topic pairs. Both original II callers reached the [shared ending](R3_EVENTS.md). See [Buu’s Fury](R3_NATIVE.md) for carry and recovery. Full visual matching, every incidental conversation and all possible uses of each original event handler remain outside the verified results. The controller branches do not count as 8H.

**I.** Reconcile 75 quests, 115 tasks and 160 actions in the [first-game audit](../tools/audit/story_first.py). Start with q12–15, q71 and q74, then trace XP-only q06 and q26 for actual skippability. Inspect all 24 dependencies, especially merged hand-ins. Trace the 127 conversation entries without callers among 988 entries in 80 sets. Start with sets 05, 06, 32, 33, 34, 71 and 72 and scenes 01 and 13. Link actor, conversation branch, camera, reward and follow-up. Reconcile the original 75 NPC and 208 enemy positions. Test before, during, after and on return.

**II.** Compare all 43 journal topics with their actual activation and completion conditions. The [story audit](../tools/audit/story_second.py) reports 13 unmatched topics. Cross-link 37 and 38 to 8G, then verify the other eleven individually.

| Journal indices | Investigation |
| --- | --- |
| 05, 06, 10 | Bulma’s workshop, Roshi at Capsule Corp and the Lookout rendezvous. Check speaker and order. |
| 22, 23, 25 | Mayor’s key, village rescue and parade access. Confirm who opens each path and whether it stays open. |
| 28, 29 | School book and Radar. Reconcile the current story event with inventory possession and verify all seven Dragon Ball states. |
| 39, 41, 42 | Roshi’s training, industrial espionage and fishing. Check overlap with existing sparring, lost plans and bait before adding rewards. |

Trace 291 known event lists, 1,811 steps, eight candidates and 121 additional references including four unreadable starts. Keep the 26-step sequence at `0x3B8140` separate until a caller is witnessed. Review [the native operation list](PHASE_1.md#encounter-review-and-conversion-blockers), including 21 tentative meanings and IDs 82, 123 and 137. Reconcile 442 fixed and walking NPCs, 447 conditional objects and 348 auxiliary objects. Prioritize anything that changes control, party, doors or outcomes. Bind arrivals and exits to the right variant. Preserve dialogue and scenes privately through the local import process.

**Timeline tests.** Walk Raditz and revival, Ginyu’s swap and recovery, Namek’s conclusion, the first Future Trunks visit, Goku’s return and illness, Cell’s absorptions, the Games, Gohan’s awakening, sacrifice, the future epilogue, seven-year jump, fusions, separation and postgame. Test the wrong leader, skipping dialogue, leaving and returning, saving before and after, skill lockouts and restoration. Kid Trunks must never overwrite Future Trunks. Preserve Gohan’s points and Goku’s remembered loadout. Compare native party and story flags with the equivalent Classic scene while allowing documented carried records.

**Pass when** the player can reach the next scene, identify the objective, resume from a save and see the correct persistent outcome in each branch. No dead, absent, sick or future-only character may appear or be selectable outside a supported story state.

### R4 · Finish sprites, animation and visual consistency

The [final motion review](R4_FINISH.md) records gameplay results, campaign exclusions and transparent frames. The [revision 3 follow-up](R4_CLOSEOUT.md) preserves the original baseline. [Earlier results](R4.md) cover revision 2. The [private inventory](R4_INVENTORY.md) separates route observations, staged poses and human review. The original scope below refers to revision 1.

The [art pack](PHASE_8B.md) has 71 sheets and ten portraits. The 2,304 directional tracks and 8,284 steps passed structural checks. That leaves a visual and animation review. **New sprite frames are planned wherever an approved local pose cannot convey the action.** Keep source sheets, working files and new character art in the private art workspace. Publish converter logic, asset contracts and synthetic checks only.

1. **Build a shot list.** Inventory all 109 I and 154 II source sprite references, the six II fighter records and 22 forms, and 297 III sheets and 54 forms. Cross-reference actual drawing in the field, encounters, cutscenes, portraits, menus and saves. Include every NPC and costume encountered during R2 and R3. Resolve dynamic guest form 45 separately from Hercule’s form 47. Record missing, borrowed, shared and approved frames. Test the installed pack and the fallback separately.
2. **Fix identity first.** Review child, adolescent, armored, transformed and adult Gohan, the mentor, Future Trunks’s jacket and armor, the shared pairs among 13 entries with 11 distinct looks, and Kid Trunks. Check the Ginyu swap, mallet, halo, soldiers, convoy robot, gravity wolf, Nest Rescue, Raditz, Nappa, Frieza’s forms, Cell’s forms and Juniors. Check Hercule in the ring and city, with a matching portrait, level and silhouette. Remove any younger-Trunks placeholder still visible in the main campaign.
3. **Create missing poses.** Replace the twelve adapted lunges first. Active sheet IDs are 1004, 1009, 1010, 1014, 1015, 1047, 1054, 1057, 1060, 1068, 1070 and 1071. Review all 58 adapted guards, the 46 source strikes, player ready stance and derived walk, breathing and recovery frames. Draw distinct anticipation, contact, follow-through and recovery where needed, then hit, knockdown, guard, charge, ranged release, flight and transformation poses by role. Match the installed Buu’s Fury proportions, palette, directional lighting, outlines, foot anchors, shadows and timing. Review asymmetric clothing and weapons independently in both directions.
4. **Integrate and inspect.** Extend the [art converter](../engine/crates/wf-cli/src/bin/legacy_art) and [runtime bindings](../engine/crates/wf-core/src/legacy/art.rs). Generate contact sheets and short private clips at native scale and integer multiples. Compare four directions while stationary, turning, moving, dashing, fighting, changing form and crossing tight doors. Overlay feet, hurt regions, attack reach, attachments, projectile origins and impact frames. Inspect the mallet swing and halo while turning, large animals against walls and the first frame after reload. Adjust collision or routing where the shared footprint causes clipping.

**Pass when** every required actor, form and action has an approved visual reference, including newly added content. No wrong-era fallback, sliding feet, floating weapon, idle attack, invisible guard, clipped body, misplaced effect or stale portrait. Rerun [art checks](../tests/era_art.py), the [contact probes](../engine/crates/wf-native/src/legacy_test/art.rs) and affected combat replays after any timing change. Preserve original failures for comparison.

### R5 · Restore encounter behavior, combat readability and retry

**R5 verified on Windows.** The [results and reproduction steps](R5.md) cover all 64 guided phases with both art settings, 56 Buu’s Fury combat windows and [836 live field placements](R5_FIELDS.md). The [native ledger](R5_LEDGER.md) accounts for the 71 boss definitions and identifies eleven without an observed activation. [Original comparisons](R5_COMPARISON.md) document staged references and intentional adaptations. This closes the five R5 follow-ups. R6 and the continuous 8H runs remain separate.

Use [encounter evidence](../tools/audit/encounters.py), [combat tactics](../engine/crates/wf-core/src/legacy/combat/tactics.rs) and [input tests](../engine/crates/wf-native/src/legacy_test/combat.rs). Compare the I enemy templates and 18 boss records, 666 II enemy placements and 109 classes, then 1,559 III placements, 150 definitions and 71 boss records. Classify repeated and conditional appearances separately. Cover ordinary roaming enemies, sight lines, aggression, collision, respawns and drops on connector maps.

- The original nine unmatched II boss placements have narrowed to 29 linked placements and the transit record 297.0. Trace it between 296 and 298. Restore its transition and camera behavior if required. Test Gero’s two legal orders, the extra no-XP No. 19 defense, No. 17, Trunks against Cell, all Juniors, both sides of the sacrifice and Cooler. Preserve leader, health, transformation and XP ownership across rounds.
- Author a behavior sheet per boss. Specify movement, range, attack cues, interrupt windows, guard and projectile responses, phase transitions, hazards, vulnerability, health bar, reward and defeat callback. Prioritize Vegeta, Ginyu, all four Frieza stages, Androids and each Cell form. Compare against local reference play. Keep native combat rules and remove generic actions where they obscure the fight’s identity.
- Run every mandatory native boss segment through actual combat. Test melee, ranged, blocking, a wall, bad spacing, low energy, simultaneous hits, defeat and retry on each phase. Record state before and after save, leader changes and battle exit.

**Pass when** damage corresponds to visible contact, attacks have counterplay, bosses cannot become unreachable, normal controls return, and each intended reward pays the right character exactly once. A failed attempt must not keep rewards or skip a phase.

### R6 · Balance progression, equipment and the economy

**R6 verified on Windows.** [One fresh profile](R6_CAMPAIGN.md) reached the credits and completed all 166 earlier objectives and 52 Journal claims. The [delayed controller](R6_FIRST.md), [Goten alternatives](R6_GOTEN.md), [lower-level ending](R6_LEAN.md) and [four item exclusions](R6_ITEMS.md#availability) supplement the [balance tests](R6.md). The human first attempt is deferred to the end of development by the owner. The wider 8H matrix remains separate.

Re-run [balance measurements](../tools/audit/balance.py) for every tuning batch. The 8G baseline covers 332 visits and 128 rounds. It uses free rests and replays successful timings. The extra Journal branch restores its snapshot, so the existing curves exclude those bonuses.

| Warning from the current runs | Change and confirmation |
| --- | --- |
| The full route left 1 HP after second-form Frieza and 2 after `ii.cliff`. Direct Vegeta left 2 HP and final Frieza left 14. | Repeat with different approach times and guard habits. Test attack cues, recovery windows and checkpoint distance first. Compare damage and retry distributions before reducing damage. |
| Final Cell dealt 66 of 87 HP on the full route and 6 of 87 on the direct route. 16 full and 14 direct-branch rounds dealt zero damage. | Reproduce the spread with matching gear, stats and opening distances. Check stun loops, projectile avoidance, no-contact enemies and narrow-map exploits. Keep earned clean wins. |
| First III wall opened at 22,829 XP against 22,825 required in a staged trace. | Walk from the crossing with no Journal rewards. Try all nine training opponents, one missed, optional XP and defeat. Confirm a repeatable, clearly marked recovery before the wall and normal awards after 65. |
| One transferable outfit and free rests can hide build or resource problems. | Test strength, power, endurance, mixed and unspent points. Compare no food, normal consumption and no free rest. Review all 83 native items and 162 equipment definitions for availability, effects, level, price, resale and overflow. Include compatible equipment choices in earlier eras. |

Use the original provisional bands as comparison ranges, never automatic boosts. Raditz 1–5, King Kai 5–10, Saiyans 10–15, Namek and Ginyu 15–23, Frieza 23–30, Future Trunks 30–35, Androids 35–45, Cell 45–60, Other World 60–70, Saiyaman and tournament 65–80, Babidi and Majin Vegeta 80–110, Buu and fusion 110–145, final battles 145–175 and postgame 175–200.

**Sampling.** Run at least five independent input timings per high-risk fight and build. Review near-death wins, repeated losses, inactivity and major time differences. Measure XP before any floor, combat time, HP and EP, errors, retry time, money, healing and purchases. Include both early and deferred Journal play, the additional 1,500 team XP, nine Gohan points and 1,000 Z. Test a full bag, short funds, capped wallets, duplicate payouts, resale loops, a missed boss drop, abandoned training and older underleveled reserves.

**Pass when** every mandatory segment is winnable on a fresh main-only build without an undocumented level gift, forced purchase, inaccessible grind or exact-frame input. An ordinary build must have useful alternatives. Completionist rewards should help without bypassing intended story or boss phases. Document each threshold and economy adjustment with before-and-after evidence.

### R7 · Complete side content and the postgame

[R7 Windows results and controls](R7.md) cover the [234 Legacy I pickups](R7_FIRST.md), [Legacy II item routes](R7_SECOND.md), [two gallery orders](R7_MUSEUM.md) and [Buu's Fury chapter and epilogue checks](R7_NATIVE.md). The checks use isolated Windows profiles, controller replays and targeted branches. The full trilogy playthroughs remain in 8H. The human first-attempt review remains deferred to the end of development.

- **I.** Bind the 234 pickup candidates and 29 referenced items to live interaction, placement variants, dialogue and collection state. Distinguish repeatable resources from unique rewards. Check all seven side chains, including the mandatory town errands. Resolve the egg, Snake Way and conversation XP questions by skipping and returning.
- **II.** Trace the 81 candidate pickups and 50 definitions. Connect the 25 capsule awards, seven rescues and four trophy routes to NPCs and physical locations. Reconcile all 52 guided stops, including the nine adapted positions. Test out-of-order trades, partial rescues at six and seven, the ship, visiting New Namek, Cooler, all sparring opponents, every trophy as the last one and the level-50 finale. Resolve the original missable NPC, source stat items and differing trophy join cases. Replace drill-only coverage with playable ring encounters, guest actions, travel and the ending scene. Keep drill access as training where useful. Decide whether to retain independent New Namek access after testing old and new quest orders. Protect every old receipt.
- **III.** For all 40 exhibits, start at the real preceding quest, shop, map pickup or enemy spawn. Obtain and display each without granting the item directly. Test money short by one, exact payment, failed and successful drops, repeats and a mid-chain reload. Exercise both gallery orders, the identical item-70 triggers, both lessons and completion flags. Compare upgraded and newly imported scripts. Verify remaining secrets, quests, equipment, permanent map changes and chapter-specific access after credits.

**Pass when** each reward has an acquisition trace, hand-in, persistent consequence and duplicate/reload test. Count unique outcomes separately from placements. Prove that deferrable content remains completable after the ending and clearly identify any intentional point of no return before it occurs.

### R8 · Protect saves, crossings and recovery

[R8 Windows evidence](R8.md) records the [three recovery choices](R8_STORAGE.md), [write failure tests](R8_MEDIA.md), [party and inventory checks](R8_BRIDGE.md) and [148 save locations](R8_PADS.md). Controller branches from earned saves now cover all 46 native approaches. Each passed a fresh launcher Continue and title Continue on the release. The uninterrupted campaign remains in 8H.

Use the [storage tests](../engine/crates/wf-native/src/storage/tests.rs), [slot codec](../engine/crates/wf-native/src/lab.rs), [party bridge](../engine/crates/wf-core/src/legacy/third.rs) and [historical slot tests](../tests/story_slots.py). Maintain untouched originals. Use only disposable copies under the test directory.

1. Create three slots with deliberately different equipment, stat allocation, learned ranks, selected skills, cash, inventory, quest prefixes and elapsed time. Compare before and after both crossings, the time jump, temporary party changes, fusion, death, revival and credits. Validate every persistent room and the 44 regular and two special native triggers. Reconcile the static audit’s 43 save-point objects against the live trigger list by area and variant. Reject saves during unsafe transitions, fights and temporary outings.
2. Exercise launcher and title Continue, manual saves, game over, retry, crossing checkpoints, partially finished side trips, first story credits, Options credits and returning through West City twice. Test interrupted writes, locked or full media, stale files of differing generations, truncated data, a corrupt backup and an incompatible pack. Validate every file independently. A per-file replacement can leave generations out of sync. Show the recovery choice and preserve the prior readable slot.
3. Migrate fixture schemas 1 and 2 where supported and current schema 3. Include the 96- and 157-record archives, pre-hunt and pre-training saves, postgame reserves and active Journal receipts. Preserve historical outcomes without inserting unearned rewards. Test removed and reordered content, unknown schemas, Classic corruption blind spots and semantic damage even after a checksum is recomputed. Check actual asset compatibility beyond the descriptor fingerprint. Reject incompatible replays with a clear explanation.

**Pass when** legal progress survives both reload paths and fault recovery, one slot cannot change another, the inventory overflow queue preserves order, gear does not duplicate, elapsed time never rewinds on a successful save, and Classic and Trilogy stay independent.

### R9 · Windows readiness before the long runs

[R9 Windows evidence](R9.md) covers the fresh checkout and upgrade, interrupted imports, two museum formats, the six launchers, minimum-size prompts, physical DualSense reconnection and the paired Classic and Trilogy measurements. It distinguishes per-window DPI tests and audio callback timing from physical monitor switching and listening. The uninterrupted runs still require the separate readiness decision below.

Build from a fresh checkout using [the Windows script](../Build-Windows.ps1). Stage new imports separately. Test no optional packs, full packs, overrides, missing or wrong input, invalid load order, stale versions, interrupted conversion and restoration. Confirm play without the source media after import. Verify the existing museum compatibility path and mount the fresh pack whose script extraction produced 77 and 47 viewer nodes. Test each launcher, menus, credits and fallback messaging.

- Use [the window test](../tests/Window-Test.ps1) and a physical gamepad. Check keyboard mapping, disconnect and reconnect, focus loss, pause, alt-tab, fullscreen, resize, integer scaling, 3:2 and wide views at different DPI settings. Check audio continuity, input latency, frame pacing, long-session memory and loading against the same machine’s Classic baseline. Capture the smallest supported viewport for Flight, all Journal pages, padless passages, prompts, drill timing and ending text. Require readable prompts, no hidden actions or stuck inputs and a safe recovery after losing focus.
- Confirm the Phase 4 preview’s `base` directory is a junction into installed content. Earlier cleanup was blocked. It still exists locally and has no gameplay dependency. Exclude it from packages, recursive cleanup and test discovery. If retired, validate the link and target, detach only the junction and verify the target is unchanged. Never recursively remove the linked data.
- Keep launchers, local profiles, generated packs, art, reports and captures out of Git. Review staged names and diffs and verify the pushed revision. Keep distribution, unrelated battle/network changes, arbitrary GBA saves and additional platforms outside this repair cycle.

**Pass when** a clean install and an upgrade both preserve working content, controls and saves. Fix any issue that could invalidate long-run evidence before 8H. Installer polish remains in Phase 9.

## Execution order and the decision to begin 8H

| Order | Deliverable | Evidence needed before advancing |
| --- | --- | --- |
| 1 | R1 plus initial R4 inventory and R8 backups | Reproducible tournament segment, stable reference profiles and a list of active asset gaps |
| 2 | R2 and R3 by region, then R4 and R5 within that region | Walk in, trigger, fight, talk, save and return. Review each era’s art and persistent outcomes before moving on. |
| 3 | R7 completion with R6 retuning | Every optional chain has a real path. Rerun level and economy comparisons after changing encounters or rewards. |
| 4 | R8 and R9 on the same frozen revision | Recovery, current and older packs, hardware and visual evidence. Repeat every changed route and Classic independently. |
| 5 | Readiness review | No progression, wrong-identity, missing mandatory art, lost-progress or crash defects. Every register row has a result and evidence. Any remaining artistic or mechanical adaptation has an explicit disposition. |

**8H remains a separate decision.** Once the above checks pass, reserve three independent clean slots. Run the shortest story route, an ordinary mixed route with exploration and equipment, and a completionist route through every classified quest, trophy, collectible, optional boss, secret and postgame return. Start each on Kame Island and use normal controls through Kid Buu, credits and West City. No event injection, manual warps, edited saves, artificial victories or stitching independent fixtures into a run. Save and reload through supported menus. Keep an uninterrupted control run and separate recovery branches. Record actual deaths and retries. Verify Classic separately.

Stop on divergence, preserve the failing state, fix it, retest the smallest reproducer and replay the affected route from a clean start on the candidate build. Publish only the test summary, source and approved fixtures. Phase 9 stays on hold until all routes and regressions pass.
