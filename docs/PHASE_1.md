# Phase 1 findings for the continuous campaign

**Recommendation.** Use Kame House island and its interior as the first conversion test. The original game loads both rooms, the doors lead back to one another, the indoor triggers are known, and Buu’s Fury already has the essential Goku animations. Use Future Trunks’ training scene as the second test. It exercises a different event format and an age-specific character set.

**Status.** The read-only [inventory tool](INVENTORY.md) and the initial risk assessment are complete. Both standalone Legacy openings were checked in the original games. Classic Buu’s Fury passed its native Windows regression. The two Legacy games still require conversion before they can run in the native application. Exact optional quest totals, unseen animation variants and the behavior of some script calls remain open.

## What was counted

These are aggregate measurements from a local run of [reader version 1](https://github.com/eshomali/dbz-rom-pc/commit/f8f79a38413e532538273401e4b00559669ac8e2). No game data is needed to read this report. The [input and format references](INVENTORY.md#format-references) document the revisions and table layouts used for validation.

| Measurement | Legacy I | Legacy II | Buu’s Fury |
| --- | --- | --- | --- |
| Tested standalone US input | ALGE rev 0 | ALFE rev 0 | BG3E rev 0 |
| Areas and layouts | 42 area records, each with a map | 327 area records, 336 map headers, 327 distinct links | 452 areas, 427 map records |
| Actors | 75 NPC placements, 208 enemies | 245 NPC placements, 197 walking NPCs, 666 enemies and 447 separate conditional objects | 297 indexed sprite sets, including 47 tagged as players |
| Roster and forms | 1 fighter with 3 appearance descriptors, including a prop variant | 6 party records, 22 forms and 22 associated actor IDs | 9 character records and 54 indexed forms |
| Story | 75 quest records, 25 named, 115 task references, 160 action references and 80 conversation sets | 43 journal records and 291 labelled event lists with 1,811 steps | 522 event scripts and 774 inline scripts |
| Combat | 34 enemy templates referenced by the sprite table | 109 class rows, 67 classes used by regular spawn lists and 59 enemy actor IDs | 123 enemy and 20 boss sprite sets |

**Do not add the columns to estimate game size.** Each title groups data differently. A sprite set can serve several states, and a single character can use several sets. Keep the nine unlinked Legacy II map headers in the inventory until their use is known. Give them no player-facing destination yet.

## Gameplay checks

The Legacy games ran from local inputs in a separate, headless [mGBA 0.10.5 reference build](https://github.com/mgba-emu/mgba/tree/26b7884bc25a5933960f3cdcd98bac1ae14d42e2) with fresh in-memory saves. Input came from ordinary button sequences. The check read the active area and position from the running reference game. The check used no cheats, memory writes or preloaded save states. The reference core is local QA tooling, independent of the Windows build.

| Test | Observation | Consequence for conversion |
| --- | --- | --- |
| Legacy I, island → house → island | Area 0 is 60 × 40 tiles with five NPC placements. Its door targets area 1 at (112, 128). The 30 × 20 interior has three event zones and a return door to (256, 168) in area 0. Both observed arrivals matched the table exactly. | Keep directional spawn coordinates. Test the return while holding movement to prevent an immediate warp loop. Retain separate walking, flight and projectile masks. |
| Legacy II, opening and training | The live map record pointed first to index 3, then 2, then 0. The observed zone/area pairs were 1/4, 1/3 and 1/1. The Future Trunks training scene and subsequent movement ran in the final room. The static list contains one NPC and a separate conditional object. | Preserve the opening sequence. Selecting the first numbered map would miss the preceding scenes. Validate actor movement, dialogue completion, object changes and the return of control. |
| Buu’s Fury, native Windows | The existing [Classic test](../tests/regression.py) reached Grand Kai’s Mansion, saved, loaded through both Continue paths, moved into the next area and tested combat separately. Area 1-10 has 11 objects and one save point. The save matched the baseline byte for byte. | Keep this route as the control test for the future II → III handoff. Verify stock saves after every change to campaign selection or storage. |

### Repeating the opening checks

Frame counts below are reference observations, not a requirement for the native engine. Each run starts from a fresh boot. The tests sample map changes every two frames. A pulse holds the button for five frames and releases it for fifteen, repeating over the indicated duration. Plain directions are held. `Wait` means no input.

| Game | Inputs in frames | Observed checkpoints |
| --- | --- | --- |
| I | Wait 90, pulse Start 380, pulse A 600, pulse Start 500, pulse A 1,000, Up 80, Right 36, Up 40, wait 70, Down 70 | Island at frame 2,332, house at 2,696 and island again at 2,822. End at 2,866. |
| II | Wait 90, pulse Start 380, pulse A 3,500, Up 200, pulse A 1,600, Up 110, pulse A 700, Down + Left 12, Left 5, pulse A 420, Up 160 | First three area records observed at frames 904, 1,284 and 2,000. End at 7,177. |

For I, the progress record’s current map byte is at `0x0300004C` with the preceding two 16-bit coordinates. For II, read the zone/area bytes at `0x03002080` and the record pointer at `0x03002084`. The test checked those bytes against the actual pointed-to entry. See the [Legacy I notes](https://github.com/prof64/buus-fury-decomp/blob/4c19874deb304241d9795fe1d94dda0c4229696b/re/log1/notes.md) and [Legacy II notes](https://github.com/prof64/buus-fury-decomp/blob/4c19874deb304241d9795fe1d94dda0c4229696b/re/log2/notes.md).

## Animation coverage and priorities

The [sprite audit](../tools/inventory/baseline.py) checks idle, walk, dash, three punches, guard, hit reaction, energy blast and knockout in all four directions. **29 of 47 sets tagged as players pass all ten checks.** A pass shows usable frame references. It says nothing about age, costume, hit timing, projectile origins, visual quality or whether a script switches to another sheet during combat.

| Priority | Buu sprite index or actor | Structural result | Required review |
| --- | --- | --- | --- |
| First rooms | Goku 106, 108 and 109 | 10/10 each, with transformation sequences | Check early outfit, foot position, halo eligibility and story unlocks. The separate Other World set 107 lacks a named energy blast. |
| First boss | Raditz | No direct name match | Inventory every attack, hurt and defeat pose before scheduling the rescue finale. Budget for compatible art. |
| Early party | Gohan 97 and 98 | 2/10 and 10/10 respectively | Confirm ages against each scene. A full fighting set for older Gohan cannot establish child coverage. |
| Second sample | Trunks 260 and Vegeta 270 | 10/10 each | Check appearance and equipment. Keep Future Trunks separate from Kid Trunks. Check the training scene’s Gohan independently. |
| Party expansion | Piccolo 213, Hercule 129 | 10/10 and 9/10 | Piccolo lacks a named transformation. Hercule lacks a named knockout. Test alternate animations and independent progression records. |
| Supporting cast | Android 18 007 and Krillin 157 | 2/10 each | Idle and walk pass. Review unnamed sequences, alternate sheets and missing combat animations before assigning a playable or boss role. |
| Later bosses | Nappa, Frieza’s forms, Ginyu Force, Android variants and Cell’s forms | No complete match established | Audit phase by phase. The indexed blood-cell enemy is unrelated to the Cell Games boss. |

The review order is early Goku and Raditz, Future Trunks and his training partner, age-specific Gohan, then multi-form bosses. Keep all original assets local. Resolve character and animation references by reviewed mappings before commissioning or creating replacement material.

## Encounter review and conversion blockers

### Cell Games

The complex encounter review used the original spawn and callback records, with the [boss index](https://github.com/prof64/buus-fury-decomp/blob/4c19874deb304241d9795fe1d94dda0c4229696b/re/log2/extract_bosses.py) as a cross-check. This is a static inspection. The fight has not been completed in a live reference run.

- Area 324 (14/2) has class 21, two walking NPCs, one conditional object and a defeat sequence.
- Area 325 (14/3) has seven enemy placements and six walking NPCs. Its class entries in storage order are 22, 23, 26, 26, 26, 24 and 25. The seven placements use just two actor IDs and **seven distinct defeat targets**. Storage order alone cannot establish the fight order.
- Preserve a stable placement ID, spawn condition, class, actor, AI setup and defeat callback per placement. A table keyed solely by class would merge three different class 26 outcomes. An early acceptance test should trigger the three outcomes independently and check each follow-up sequence exactly once.
- Across Legacy II, 637 enemy placements reference a script, 27 a sequence and two use another handler. Inspect the latter in areas 119 and 297 before treating every death as a quest transition.

### Legacy I progression

All 115 task references and 160 action references match the 12 task kinds and 15 action kinds identified in the pinned format reference. Their runtime behavior still needs implementation. Prioritize prerequisites, item delivery, combat outcomes, dialogue progression and XP grants. The room graph also changes during play. Four actions add warps and seven change walkability. Validating the 95 static warp triggers alone would miss these changes.

### Legacy II event coverage

The scanner reproduces the [reference event total](https://github.com/smh4004/log2-decomp/blob/30fe9d15c3bc0fd64203eb5ce9e337103de20ffd/README.md) with 792 code steps, 582 plain text steps, 401 compressed text steps, 22 formatted steps and 14 compressed formatted steps. Among 145 possible native IDs, 96 occur at 4,155 static call sites in these lists. Of those IDs, 72 have names without a guess marker, 21 have tentative meanings covering 549 call sites, and three unnamed IDs account for seven sites. Naming is separate from support in the Windows runtime.

| Unnamed ID | Event list file offset and one-based step | Next check |
| --- | --- | --- |
| 82 | `0x3D21F0` step 7, `0x3DBDD4` steps 3 and 27, `0x3DF720` step 18 twice | The [handler](https://github.com/smh4004/log2-decomp/blob/30fe9d15c3bc0fd64203eb5ce9e337103de20ffd/src/code_0800A784/sub_0800AA58.c) sets a bit in a character record. Observe party, form and menu state before assigning a meaning. |
| 123 | `0x3B6564` step 1 | Identify the object field set to 1 by [the routine at 0x0800AEE4](https://github.com/smh4004/log2-decomp/blob/30fe9d15c3bc0fd64203eb5ce9e337103de20ffd/asm/code_0800A784.s) and trace what consumes it. |
| 137 | `0x3E24A0` step 8 | Check how the [actor-related handler](https://github.com/smh4004/log2-decomp/blob/30fe9d15c3bc0fd64203eb5ce9e337103de20ffd/src/code_08008564/sub_0800A3A2.c) queues work and when control returns. |

One additional sequence at file offset `0x3B8140` has two incoming references, 26 structurally valid steps and 146 call sites. The [reference symbol list](https://github.com/smh4004/log2-decomp/blob/30fe9d15c3bc0fd64203eb5ce9e337103de20ffd/data/rodata_083ACB0C.s) has no corresponding start label. Keep this candidate separate until a trace establishes how it is used. Also classify the 348, 81 and 22 entries counted by the area lists at offsets `+0x18`, `+0x1C` and `+0x20`. Never discard an unresolved operation silently.

## Optional objectives

The current evidence supports a review list. **An exact count of skippable objectives remains unverified.** An XP reward can change later access indirectly, and journal categories do not establish which objectives are mandatory.

| Game | Counted candidates | Verification needed |
| --- | --- | --- |
| I | Six records only grant XP and have no explicit downstream quest dependency. IDs 6 and 26 are named. IDs 12–15 are conversation-driven records. | Compare an ordinary route with the [all-quest route](https://www.speedrun.com/dbzlog/guides/w4e25). Verify the egg and Snake Way objectives separately from incidental conversation rewards. |
| II | 43 journal records have 86 condition references across groups of 29, 5 and 9. Check the Golden Capsule and missing Namek objectives at journal indices 37 and 38, the Cooler encounter in area 172 and the three sparring opponents in area 175. | Trace the unlocks and the [Namek return route](https://almarsguides.com/retro/walkthroughs/gba/games/dragonballzthelegacyofgoku2/walkthroughs/nameklocations/). Preserve the distinction between a collectible chain, a gate and its reward. Include the character trophies and bonus ending in the completionist run. |

## Decision for the next phase

Proceed with the [M2 save and campaign foundation](TRILOGY_PLAN.md#delivery-order) on synthetic rooms. It can be tested independently of unfinished content research. Keep a separate record for each fighter, timeline, room variant, quest, encounter placement and one-time reward. Before converting whole chapters, resolve every mandatory script operation in the two sample routes, confirm portraits and action coverage, and compare optional and main-story runs. Keep the Classic save regression as a release check.
