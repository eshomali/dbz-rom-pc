# One continuous Dragon Ball Z campaign on Windows

**Design proposal for the [Windows baseline](https://github.com/eshomali/dbz-rom-pc/commit/fb0ad42b07c737977c075a88fd8a7100ae9a47c4).** Buu’s Fury, a connected guided adaptation of both Legacy games and two short Legacy samples are playable today. M0 is the tested Windows baseline. [M1 findings](PHASE_1.md) cover the verified inventory, live opening checks and remaining uncertainties. [M2](PHASE_2.md) adds a development-only campaign and isolated saves. [M3](PHASE_3.md) implements shared progression, party changes, equipment, skill gates and quests in that test campaign. [M4](PHASE_4.md) connects Kame Island, Kame House and a training quest. [M5](PHASE_5.md) takes the same slot through two staged finales into the opening of Buu’s Fury. [M6](PHASE_6.md) adds an independent playable journey from Kame Island through Frieza to Future Trunks. The route adapts quests and combat, with Flight travel in place of the original door scripts. [M7](PHASE_7.md) continues the same slot through the Androids, Cell Games and Trunks’ future into the opening of Buu’s Fury. [M8](PHASE_8.md) extends the connected slot to the native story, credits and postgame revisits. The [three tested routes](PHASE_8H_EXTRAS.md) reached credits and returned to West City. [M8A](PHASE_8A.md) inventories the remaining content work. [M8B](PHASE_8B.md) adds private era artwork and combat checks for the guided route. [M8C](PHASE_8C.md) adds field travel to Legacy I and selected regions of II, with Flight available between disconnected regions. [M8D](PHASE_8D.md) reviews both stories, corrects the River Town and party gates and adds the seven-ball hunt. [M8E](PHASE_8E.md) adds multiple combat styles, rounds and automatic handoffs. [M8F](PHASE_8F.md) replaces encounter boosts on new saves with earned XP and checks playable doors and purchases. [R1–R9](READINESS.md) and [M8H](PHASE_8H.md) led to the [M9 Windows release candidate](PHASE_9.md). Distribution is on hold.

**Recommendation.** Keep one editable Rust engine. Use the two Legacy projects as references for local data import. Build an early Earth route and a short Future Trunks section, then test the same save in Other World before converting the rest of either adventure.

## What the player should experience

Select **Trilogy → New Game** once. Open the story at Kame House, follow the story through the Saiyans, Namek, the Androids and Cell, then enter the existing Other World adventure and play through Kid Buu. At both boundaries the player keeps the same save slot, controls, earned character builds, equipment, money, journal and options. A time jump can change the world or the available party. It must never send the player back to a title screen or silently start a fresh save.

Use the native Rust Buu’s Fury engine for every playable frame. Give the earlier chapters its movement, dash, facing, guard, collision, melee timing, energy, skills, transformations, equipment, save pads and menus. Use its animation sets wherever they fit the character and era. Rebuild the earlier adventures as campaign data for this single engine. Keep **Classic** as a separately selectable, unchanged Buu’s Fury campaign with its own existing saves.

**First playable target.** Start on an early Earth map, speak to an NPC, fight a regular enemy, reach a save pad, close the Windows process and resume through either menu. Spend a stat point and change equipment. A second, small developer test should cross both era boundaries with that edited character record. Prove this before committing to all the maps and artwork.

### How to read this plan

- [Player journey](#player-journey) defines the required chapters and what happens between them.
- [Engineering decisions](#engineering-decisions) maps existing code to the proposed changes.
- [Content conversion](#content-conversion) and [art and animation](#art-and-animation) define the repeatable work for each location and character.
- [Progression and combat](#progression-and-combat) and [save continuity](#save-continuity) define the rules that span the three games.
- [Delivery order](#delivery-order) and [release checks](#release-checks) turn the proposal into independently testable changes.

## Player journey

This is a production breakdown. Capture the actual room, event, quest, collectible and optional boss inventory from each supported local input during M1. Trace the opening, every mandatory beat and the postgame in order. Reconcile the inventory against these groups before calling an era complete.

| Group | Campaign section | What must work in the common engine |
| --- | --- | --- |
| I.1 | Kame House, the rescue and Raditz | Teach movement, punching, guard and energy use in play. Establish the first quest, a field route, a blue save pad and an encounter with a story-driven outcome. |
| I.2 | Other World, Snake Way and King Kai | Switch Goku to his first afterlife appearance without creating a second character. Unlock training rewards through events. Keep the early and later visits to these locations separate. |
| I.3 | Return to Earth, Nappa and Vegeta | Restore the living form at the right event. Test consecutive encounters, recovery and irreversible story outcomes without losing the player’s build. |
| I.4 | Namek, the Ginyu Force and Frieza | Rework traversal and set pieces for the shared controls. Handle transformations and any temporary body or party changes as explicit states. Gate the first Super Saiyan unlock by story. |
| II.1 | Future Trunks, the return of Frieza and Goku’s return | Play the future opening as its own timeline. Give the returning characters their existing records. Keep Goku unavailable while the story follows other characters. |
| II.2 | Earth missions, training and the Androids | Introduce the larger selectable party and character-specific routes. Support timed story absences, progression gates, shops and quest returns. |
| II.3 | Cell’s forms, training and the Cell Games | Script absorptions and phase changes, unlock forms at their story beats and hand control to Gohan for the finale. Preserve Goku’s build through his sacrifice. |
| II.4 | Future resolution and optional objectives | Complete the future storyline with its own world state. Retain collectibles, optional fights and character rewards in the journal. Leave a route back to unfinished content. |
| III.1 | Other World tournament and the seven-year jump | Start at a safe Buu’s Fury entry point with halo Goku. Show the time jump once, then switch to the older Gohan while preserving his record. |
| III.2 | School, the tournament, Babidi and Majin Vegeta | Use Buu’s Fury’s existing events. Audit scripted grants, joins and level gates against the carried party. Test forced switches and late arrivals. |
| III.3 | Majin Buu, fusion, the final battle and postgame | Preserve the existing fusion and absorption rules. Finish the main story before the campaign credits. Support a single endgame save and a journal spanning all three eras. |

### Crossing from I into II

1. After the last required Namek event, settle the reward once, record Frieza’s defeat, retain Goku’s earned transformation and close only the objectives the story actually resolves.
2. Create a visible recovery checkpoint associated with the current slot. Transition directly to the future prologue. Keep that timeline’s NPCs, world changes and quest flags separate from present-day Earth.
3. Use a distinct Future Trunks record. Move into the present-day story through the intended character handoffs. Restore Goku’s record when he returns, including his chosen stat distribution. Make skills learned during his absence available at the appropriate event.
4. Test reloading immediately before the finale, on entry to the future and after Goku returns. Check that money, consumables, optional quest history and rewards differ only by the documented events.

### Crossing from II into III

1. Record the result of the Cell Games, Gohan’s accomplishments, Goku’s death and the future epilogue independently. Preserve the earned records for all unavailable fighters.
2. Trace a clean Classic run through the Buu’s Fury introduction. Inventory the required world flags, active quests, spawn, available skills, initial party and callbacks at the first safe controllable point. Store the **rules** for reaching that state. Never ship a captured save.
3. Run a short campaign introduction with only the required setup. Skip any recap already played. Bind the carried Goku record to the halo appearance. Do not call Classic New Game or Quick Start. Verify that the first NPC, warp, save pad and mandatory fight still work.
4. At the time jump, change appearances, world variants and party availability. Older Gohan retains the earlier Gohan’s progression. Kid Trunks has a distinct identity from Future Trunks. Register Goten and other new arrivals exactly once.
5. Compare the resulting mandatory Buu event flags and reachable exits to an independent Classic run. Compare the carried inventory, journal and character data to the pre-transition Trilogy save. These are two different checks.

### Revisiting earlier areas

Keep one world map with era-specific location variants. A return visit to a destroyed or changed area uses a journal revisit at a safe hub once its chapter is cleared. Restore the present-day return point when leaving. Let the player finish eligible side quests and collect missed unique items. Do not resurrect bosses into the current timeline, grant one-time rewards twice or let an old cutscene rewrite current party availability. Warn before a point of no return until the revisit route is available.

## Engineering decisions

### Which sources to use

| Role | Source | Use |
| --- | --- | --- |
| Engine and PC application | [This repository’s Rust workspace](../engine), based on [prof64’s engine snapshot](https://github.com/prof64/buus-fury-decomp/tree/4c19874deb304241d9795fe1d94dda0c4229696b/engine) | Own the simulation, render loop, launcher, controls, content loading, combat and saves here. Pin upstream updates and review them against the Classic tests. |
| Legacy I reference | [smh4004/log1-decomp at 12be804](https://github.com/smh4004/log1-decomp/tree/12be8041e6a193029183dc0a8a32e587bf15d4e1/tools/assets) | Study its area, map, graphics, dialogue, quest and table readers. Compare against [prof64’s first-game research](https://github.com/prof64/buus-fury-decomp/blob/4c19874deb304241d9795fe1d94dda0c4229696b/re/log1/notes.md). Expect to author many event and interaction rules explicitly. |
| Legacy II reference | [smh4004/log2-decomp at 30fe9d1](https://github.com/smh4004/log2-decomp/tree/30fe9d15c3bc0fd64203eb5ce9e337103de20ffd/tools/assets) | Study [event and script tools](https://github.com/smh4004/log2-decomp/tree/30fe9d15c3bc0fd64203eb5ce9e337103de20ffd/tools/scripts), [native calls](https://github.com/smh4004/log2-decomp/blob/30fe9d15c3bc0fd64203eb5ce9e337103de20ffd/config/script_natives.txt) and [prof64’s second-game research](https://github.com/prof64/buus-fury-decomp/blob/4c19874deb304241d9795fe1d94dda0c4229696b/re/log2/notes.md). Use one scripted area to measure how much can be automated. |

Treat the earlier repositories as format references. Write separate import adapters with explicit provenance. Review terms before incorporating any third-party implementation. Keep one executable and one simulation. Neither earlier project needs to be built or launched by the player.

### Where the engine needs work

| Current behavior | Proposed change |
| --- | --- |
| [ROM verification](../engine/crates/wf-rom/src/lib.rs) and [extraction](../engine/crates/wf-extract/src/lib.rs) are Buu-specific. [wf-import](../engine/crates/wf-import/src/lib.rs) handles captured state and supplies the story host. | Identify the title and exact supported revision before decoding. Route earlier inputs to new offline readers. Never feed them through Buu’s address tables. |
| The [desktop shell](../engine/crates/wf-native/src/main.rs) checks the base extractor version and loads base plus selected mods. [Packs](../engine/crates/wf-content/src/lib.rs) can overlay files and JSON. | Add a required campaign pack set with an exact manifest. Classic loads the existing base. Trilogy adds the two converted packs and a shared rules pack. Apply optional user mods last. Disabling mods must leave required campaign data present. |
| [Launcher Quick Start](../engine/crates/wf-app/src/launcher.rs) plays the stock introduction invisibly. [Title New Game](../engine/crates/wf-core/src/menu/title.rs) creates a new Story and queues the opening event. | Introduce a single campaign selection and start descriptor shared by both menus. Trilogy uses a clean initial party, early Earth spawn and first quest. Each Continue restores the selected slot and its content version. Hide Quick Start in Trilogy until it has an explicit safe target. |
| [Field data](../engine/crates/wf-core/src/fieldcontent.rs) uses numeric world/area pairs and string map keys. [Story](../engine/crates/wf-core/src/story.rs) begins with nine character slots, 40 quest entries and a growable flag array. | Reserve the stock IDs. Map stable campaign keys to numeric runtime IDs where needed. Maintain a separate persistent journal and flag set, with explicit translation into the stock script state. Audit every indexed menu, roster and inventory consumer. |
| [StorySim](../engine/crates/wf-app/src/story.rs) dispatches field callbacks to [StoryHost](../engine/crates/wf-import/src/host.rs). | Route converted events through the existing callbacks and [Rhai runtime](../engine/crates/wf-script-rhai/src). Keep branching, quest rewards and party changes deterministic. Change the host only for a missing operation with a focused test. |

Keep a small campaign definition outside the platform layer. It specifies the opening, chapter graph, area variants, actor bindings, level curve, unlocks and allowed transitions. The core owns the mutable campaign state. The desktop shell selects installed content and persists slots. The renderer reads poses and map data. Combat code should not branch on the source game of a map.

## Content conversion

**Player setup target.** Let the Windows launcher identify each locally supplied game, show its support status, and import it once. Classic must still work with Buu’s Fury alone. Enable the full Trilogy start only when all three inputs and the required supplements validate. Report exactly which input, revision or dependency is missing. The [read-only inventory](INVENTORY.md) recognizes both standalone US inputs. Full conversion is still required. After a successful installation, normal play should use the local packs without asking for the original files again.

1. **Inventory.** For each title, record the verified revision, reader version, data schema, source record keys, decoded counts and unresolved items. Compare a small outdoor area, an indoor map and a scripted encounter against local gameplay. Test truncated and unsupported files before any write.
2. **Normalize.** Decode into a common editable intermediate format for maps, tiles, layers, collisions, exits, actors, triggers, event conditions, dialogue references, encounters, items and rewards. Retain source coordinates and origins. Distinguish pixel, tile and engine coordinate units.
3. **Assign identities.** Give objects permanent keys such as `l1.earth.kame.exterior`, `l2.future.trunks` and `shared.actor.goku`. Preserve stock numeric IDs. Maintain an append-only mapping for new numeric IDs, tombstone removed IDs and test that adding an alphabetically earlier key cannot renumber an old save. Check filename collisions on case-insensitive Windows volumes.
4. **Translate events.** Map talk, walk, fight, grant, set flag, switch party, warp and resume into a small set of typed commands. For II, classify native calls as supported, requiring an authored replacement, or unresolved. For I, pair trigger locations and quest data with observed outcomes. Fail the build on an unknown mandatory command. Give every cutscene a defined exit and cancel policy.
5. **Adapt rooms.** Emit the engine’s map definitions and `world/areas/<world>-<area>.json` records. Check feet against collision, door direction, camera bounds, terrain, elevation, flight boundaries, spawn safety and the space required by Buu’s dash and melee reach. Rebuild cramped routes where a faithful tile conversion becomes unplayable. Preserve the original objective and destination.
6. **Compose.** Keep generated data under local storage. Apply reviewed corrections by stable key after each import. JSON merge patches replace arrays, so merge keyed records before emitting ordered arrays. Detect competing edits, missing references and override drift. Do not hand-edit generated base files.
7. **Validate and activate.** Extend [mod validation](../engine/crates/wf-app/src/modcheck.rs) with dependency, path, event, sprite and reachability checks. Build in a new versioned directory, verify its fingerprint, then switch the active manifest. A failed import leaves the previous installation usable. Retain compatible versions while a save depends on them.

**Definition of a finished room.** It can be entered from every advertised exit, left under each valid quest state and re-entered after a restart. Collision, interactions, encounter resets, quest changes, foreground occlusion, save placement and return routes have been checked. Record the result per room. Localized text and audio cues resolve from the player’s local resources. Any unsupported cue is listed for review.

### Editing on PC

Keep generated files, authored changes and personal mods separate. A developer should be able to change an encounter or spawn, validate a single chapter and relaunch at a test checkpoint without rebuilding Rust or editing a ROM. List active content versions and mod conflicts in the launcher. Record simulation-affecting changes in save compatibility checks. A cosmetic replacement should not invalidate character progress.

## Art and animation

**Default to the Buu’s Fury look.** For every actor, record the era, age, outfit, form, role, directions, action, frame timing, movement origin, effect origin, portrait, hit region and local source. Classify each row as exact reuse, corrected mapping, new compatible art needed or unverified. Measure coverage by required actions in the chapter. A named sprite directory does not prove that the character can fight.

| Case | Proposed handling | Acceptance test |
| --- | --- | --- |
| Goku | The tested Buu’s Fury pack has normal, Other World, halo and Super Saiyan variants. Share one progression record and select appearances from story state. | Death, revival, transformation, arrival in Other World and reload all choose the correct visuals and available skills. |
| Gohan, Vegeta and Piccolo | Review each available set against its era. Preserve Gohan’s growth across ages. Give playable Piccolo an independent record even if a stock NPC can supply some poses. | Compare child, teenage and adult scale, stance and portrait. Verify no shared inventory, XP or form state between distinct fighters. |
| Trunks | Verify the available set by age and moves. Give Future Trunks and Kid Trunks separate records, visuals and skill lists. | Unlocking or equipping one never changes the other. A switch between future and present preserves both. |
| Raditz, Nappa, Frieza’s forms, the Androids and Cell’s forms | Inventory every phase early. The stock names alone do not establish full coverage. Budget separately for missing sprites, transformations, attack effects and unusual body sizes. | Each phase has readable wind-up, impact, hurt, recovery and defeat states. Reload at a legal checkpoint restores the correct phase or restarts the intended encounter. |

Reference compatible assets in the local Buu pack by ID. For missing coverage, inspect user-supplied material for usable poses, then budget for original or otherwise authorized artwork consistent with the common palette, scale, outlines and shading. Mark placeholders as development-only. Keep local art, game text, audio and extracted packs out of the public repository.

Use the same animation clock and hit timing as the [player controller](../engine/crates/wf-core/src/player.rs). Verify idle, walk, dash, punch chain, guard, energy attack, knockback, defeat, flight and transformation where applicable. Compare foot placement, contact frames, projectile origins, shadows and foreground overlap at native size and integer Windows scaling. A larger sprite may need a new collision profile. Do not alter attack timing to hide missing frames.

## Progression and combat

### One leveling curve

The [campaign curve](PHASE_3.md#xp-and-growth) separates Classic's level-50 floor from the Trilogy level-1 start. Level calculation, active and fusion XP grants, scripted level floors, the HUD and menus use the loaded campaign's scale. The early growth budget is provisional.

**First balancing hypothesis.** Keep Classic at 50–200. Give Trilogy its own 1–200 curve. Start with the following tuning bands, which are targets for playtesting, never resets or required levels.

| Portion | Target range for the active fighter | Design intent |
| --- | --- | --- |
| Earth through the Saiyan battle | 1–15 | Learn the basic combat loop. An unoptimized build can complete mandatory fights. |
| Namek through Frieza | 15–30 | Add flight, energy management and the first earned transformation. |
| Trunks through the Androids | 30–45 | Rotate fighters without requiring repetitive training for a mandatory character. |
| Cell Games and the handoff | 45–60 | Bring Goku near the verified Classic opening level of 60. Check each other fighter against their own first mandatory encounter. |
| Buu’s Fury and postgame | Around 60–200 | Keep the existing late-game encounter progression wherever it tests well. Preserve the 200 cap. |

- Introduce one curve interface for XP at a level, level from XP, next threshold, stat growth and caps. Audit [shop restrictions](../engine/crates/wf-core/src/menu/shop.rs), [script operations](../engine/crates/wf-script-core/src/natives.rs), drops, join records, status displays and gates. Leave [standalone battle presets](../engine/crates/wf-core/src/battle.rs) on Classic rules.
- Build the early stat budget backwards from per-character reference HP, EP and attack/defense at the Buu handoff. Use smaller early growth and a scheduled pool of spendable points. Preserve each allocation. Above the join point, use the stock threshold differences with a continuous total and the familiar three-point cadence. Test monotonic XP, levels 1, 49, 50, 59, 60, 199 and 200, multi-level rewards and overflow.
- Keep XP per fighter. Grant a documented catch-up award once at a mandatory return if a fighter is below that encounter’s minimum viable band. Never downgrade an overleveled fighter. Simulate a main-story-only run, a normal side-quest run and a completionist run before tuning gates.
- Keep a shared wallet, inventory and equipment ownership. Normalize duplicates by function. A chapter can retire a quest key with a journal entry. If a fighter leaves, make their gear recoverable. Audit the [stock inventory](../engine/crates/wf-core/src/story.rs) limits, including 250 equipment entries. Give overflow a safe storage path and never silently drop a unique item.
- Track **learned**, **available in this scene** and **currently equipped** separately. Gate Instant Transmission, Super Saiyan stages and fusion by events and eligible partners. Forced transformations and temporary losses expire at a declared event. A restored loadout must contain only valid moves.
- Use the same [damage calculation](../engine/crates/wf-core/src/damage.rs), guard, recovery and hit detection throughout. Translate early enemies into Buu-compatible attacks and AI. Keep signature boss behavior through scripts, phase transitions and explicit win conditions. Tune HP, damage, telegraphs and rewards against measured fight duration, resource use and deaths. Test a low-damage build for unwinnable fights.

## Save continuity

Classic currently has three [Postcard story slots](../engine/crates/wf-core/src/menu/save.rs) with world, area, variant, position and story data. The [Windows storage code](../engine/crates/wf-native/src/storage.rs) now validates reads, keeps backups, reports errors and acknowledges a generation after all changed files finish. See [save recovery](../README.md#save-recovery-on-windows).

1. **Separate the modes.** Leave Classic slot paths and bytes readable as they are. Store three independent Trilogy slots under `userdata/saves/trilogy/`. Label each by campaign, chapter, location, character, level and play time. Keep shared controls and display settings independent of story slots. No automatic conversion of Classic or GBA saves.
2. **Define a versioned envelope.** Store schema and content versions, campaign ID, registry version, simulation mod fingerprint, active chapter and timeline, safe spawn, story payload, roster bindings, unlocked forms, inventory, quest states, one-time rewards, revisits, transition history and integrity check. Make each value authoritative in one place. Resolve numeric IDs from stable keys on load.
3. **Save only at safe points.** Synchronize the active fighter back to the persistent record. Finish pending callbacks, resolve rewards, validate the destination, then write a complete candidate. Retain blue pads for manual saves. Use a separate rolling recovery checkpoint around a boundary so a manual slot survives.
4. **Handle failures visibly.** Flush a temporary file in the same directory, validate it, then use a Windows-safe replacement with a last-known-good backup. Record a generation as saved after successful persistence. Distinguish empty, inaccessible, damaged and incompatible slots. Allow retry or backup restoration. Do not overwrite an unreadable slot.
5. **Make transitions repeatable.** Assign a permanent transition ID and an expected source chapter. Commit destination, grants and transition marker together in the new checkpoint. Repeating the same transition must do nothing. After interruption, resume from the last valid before-or-after checkpoint. Never combine partial state from two versions.
6. **Keep older data testable.** Migrate a copy and retain the original until verification succeeds. Reject unknown future schemas safely. Bind [snapshots](../engine/crates/wf-core/src/snapshot.rs), [story state](../engine/crates/wf-app/src/story.rs) and [replays](../engine/crates/wf-replay/src) to compatible rules and include campaign state in deterministic checks. Disable incompatible playback with an explanation.

## Delivery order

The player sees I → II → III. Development should first prove that one small area from each earlier game can run inside the Windows engine, then prove that the same save can reach III. Expand the campaign in story order once those risks are understood.

| Milestone | Work in this iteration | Evidence required to advance |
| --- | --- | --- |
| M0 · Windows baseline | **Available.** Build, local import, launcher, controls and isolated regression tests. | A fresh clone builds and imports locally. The first save reloads from both menus. Movement resumes and battle damage works. This covers the opening and a separate battle. The [standalone Classic playthrough](PHASE_9.md#standalone-classic) later reached credits and continued in West City. |
| M1 · Inventory and risk assessment | [Initial assessment complete](PHASE_1.md). Verified three standalone US inputs, counted records, checked both openings and Classic gameplay, audited sprite coverage and inspected the Cell Games encounter data. | [Review the blockers](PHASE_1.md#encounter-review-and-conversion-blockers). Exact optional-objective totals and some event semantics require additional playthroughs before full conversion. |
| [M2 · Campaign and saves](PHASE_2.md) | Implemented an opt-in two-room fixture, stable room IDs, safe writes, versioned records and isolated slots. | Start a synthetic fixture with separate campaign data. Save and relaunch from both menus. Simulate an interrupted write, permission failure, missing pack and older schema. The three Classic slot hashes remain unchanged. |
| [M3 · Shared rules](PHASE_3.md) | Implemented levels 1–200, stable fighter records, equipment transfer, learned skills, temporary party locks and a quest ledger in Trilogy Lab. | Automated tests cover level boundaries, growth budgets, character absences, separate Trunks identities, one-time reward guards and a full bag. |
| [M4 · Two playable samples](PHASE_4.md) | Legacy Trials runs two original quests on three converted maps with Buu animations, combat, NPCs, doors, collision, stat changes, equipment and save pads. | Both [input routes](../tests/trials.py) exercise the island, required switches and return. The [converter check](../tests/conversion.py) verifies local overrides survive. Physical controller validation is still open. |
| [M5 · Both transitions](PHASE_5.md) | Era Test stages two finales. The engine transfers the party to Future Trunks and later restores Goku on Snake Way. | One slot crossed both boundaries. Repeated triggers, interrupted writes and recovery passed. The opening matched eight Classic milestones. Goku saved at the mansion, defeated the cave guard, returned and reloaded at level 61. |
| M6 · Legacy I | Complete one chapter group at a time, from I.1 through I.4. Replace test routes with the full quest chain. | Finish the Frieza encounter from a new campaign, including side paths and return visits, and arrive in II without a title screen. |
| M7 · Legacy II | Complete II.1 through II.4, party-specific gates, alternate timelines and optional content. | Play through the Cell Games and future resolution with the M6 save. Reach III with the right roster, world and rewards. |
| M8 · Buu integration | Audit every forced join, level check, one-time grant and required cutscene through the ending. Finish revisits and postgame. | One ordinary save reaches the credits from I. A completionist save can return for all deferred objectives. Check the ending independently in Classic. |
| [M8A · Content audit](PHASE_8A.md) | Compare source records, original packs and authored route bindings. | Reproduce the static inventory, identify confirmed gaps and keep uncertain records open for playtesting. |
| [M8B · Art and animation](PHASE_8B.md) | Guided appearances, portraits and directional combat checks are in place. Adapted poses still need review. | Review each required actor, form, direction, hit region, pose, portrait and effect in play. |
| M8C · World travel | [Local doors, interiors, collision and return paths](PHASE_8C.md) added. Several original links remain closed. | Finish controller walks and reloads in each region, including the deferred links. |
| M8D · Story | [Guided story and party checks](PHASE_8D.md) cover the two Legacy routes and selected native events. | Trace outstanding dialogue and journal branches and verify transitions during the continuous playthrough. |
| [M8E · Combat](PHASE_8E.md) | The 56 guided fights use nine behavior profiles across 64 rounds. | Check opponent-specific moves, timing and difficulty with human play during balance and full-route testing. |
| [M8F · Balance](PHASE_8F.md) | New guided saves earn XP through combat and training. Tested both routes, shop prices, equipment, five Legacy II doors and 26 staged native checks. | Resolve 14 unmounted Legacy II conditions. Verify later native gate arrivals and difficulty during continuous play. |
| M8G · Optional content | [Guided Journal, side paths and gallery checks](PHASE_8G.md) | 13 paths, 52 Journal steps and 40 unique displays checked. Natural exhibit acquisition and free-roam coverage remain open. |
| Before M8H | [Resolve the outstanding issues](PRE_8H_REPAIR_PLAN.md) and [verify each door](PRE_8H_GATES.csv). | Close the repair and evidence checklist on one tested revision before beginning the three complete runs. |
| [M8H · Full validation](PHASE_8H.md) | Play main-only, mixed and completionist routes with ordinary inputs and timing monitoring. | Reach credits and postgame without staged events, resolve blockers and rerun Classic independently. |
| [M9 · Windows release candidate](PHASE_9.md) | Portable offline installation, upgrade and rollback, controls, display, pause, recovery, performance, mod diagnostics and documentation. | Fresh and upgraded profiles passed automated Windows checks. The [hands-on review](PHASE_9.md#hands-on-review) remains open before distribution. |

### First implementation changes

Each numbered change should be tested and pushed independently. Keep the Trilogy menu unavailable in normal builds until there is a playable route.

1. **Inventory implemented.** The [read-only command](INVENTORY.md) identifies local inputs and counts verified records. [Synthetic tests](../tests/test_inventory.py) cover wrong titles, malformed data and duplicate inputs. Keep art and dialogue out of reports.
2. **Storage hardening implemented.** [Windows tests](../engine/crates/wf-native/src/storage/tests.rs) exercise successful replacement, locked files, simulated disk-full, invalid bytes and interrupted replacement. The Classic regression checks both Continue routes.
3. **Campaign identity implemented.** The [descriptor](../examples/trilogy-lab/campaign.json) selects two room bindings. The [Windows regression](../tests/campaign.py) exercises both menus, required content checks, three independent slots, migration and recovery.
4. **Shared rules implemented.** The [lab route](PHASE_3.md#try-the-handoff) tests two fighters, one outfit, XP, one-time payouts and completed objectives across restarts. Actual timeline transfers and encounter tuning depend on playable samples.
5. **Two samples implemented.** The [route guide](PHASE_4.md#play-legacy-trials) covers three rooms and a reversible test connection. The two end-of-era transfers are the next milestone. Track conversion effort by room, scripted location, multi-phase boss and missing animation set before estimating a release date.

## Release checks

| Risk | Required check |
| --- | --- |
| Regressions in the existing game | Run the [Windows build](../Build-Windows.ps1) with `-Test`, [automated story and battle route](../tests/regression.py) and [visible window test](../tests/Window-Test.ps1) with an isolated profile. Retain a fresh-clone build. Record a separate full Classic run. |
| A disconnected quest or trapped player | Validate reachable mandatory objectives, exits, usable party members and prerequisites. Run new-game-to-credits playthroughs without developer warps. Check optional paths and defeated bosses after revisits. |
| Lost or duplicated progress | Compare a deliberately customized character, gear, cash, key items, quest ledger and time before and after each transition. Test every slot, two Continue paths, game over, interrupted writes, backups, migration and a failed import. |
| Broken artwork or combat | Require complete reviewed action coverage for every mandatory actor. Test all directions, movement, transformed hitboxes, attack contact, effects, ranged obstacles, boss phases and controls after cutscenes. |
| Windows friction | Test keyboard rebinding, gamepad disconnect/reconnect, focus loss, pause, fullscreen, different DPI settings and integer scaling. Preserve the 3:2 playfield. Check frame pacing at normal speed, audio continuity, loading time and memory over long sessions against the same machine’s Classic run. |
| Incompatible content | Test clean launch, optional mods off, bad load order, conflicting overrides, absent input, mismatched pack versions and restoration of the last working pack set. Provide a clear recovery message before touching a save. |
| Private data in a public build | Public tests use synthetic fixtures and button inputs. Run real game tests locally. Check staged filenames and diffs for private data, assets, generated packs, binaries and captures. Verify the pushed commit on GitHub. |

### Scope and cadence

The first release targets a single-player native Windows campaign. Keep existing battle and network modes on their current rules. Defer campaign multiplayer, arbitrary GBA save import and further platform ports until the story can be completed reliably. Revisit scope only after the two samples and both save crossings work.

Use the [repository workflow](../AGENTS.md) for each completed change. Include a short description of the player-visible change, tests run, remaining limitations and any content or save migration. Commit and push each verified iteration to `origin/main`. Keep the build playable and hide incomplete campaign features behind an explicit development setting.
