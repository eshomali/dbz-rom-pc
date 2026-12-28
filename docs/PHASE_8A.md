# Phase 8A · Campaign content audit

**The current route reaches the third game, but Flight skips original world interactions.** The first priorities are accurate fight graphics, local travel, character gates and the missing encounter transitions. Phase 9 stays on hold.

This comparison covers the guided build at [7436be0](https://github.com/eshomali/dbz-rom-pc/commit/7436be08d61e7066c329379bb6dd238d75c5d2b6), three standalone US revision 0 inputs and the original installed packs. The audit reads existing files. It makes no changes to the game, packs or saves. The [Phase 8 test limits](PHASE_8.md#verification-on-windows) still apply.

[Phase 8B](PHASE_8B.md) adds optional artwork and live encounter checks. [Phase 8C](PHASE_8C.md) adds local travel. [Phase 8D](PHASE_8D.md) expands the original 157 steps to 166 and reconciles the guided stories with source records. [Phase 8E](PHASE_8E.md) replaces the shared melee behavior and links the missing combat stages. The figures below describe the baseline.

## Run the audit

Use Python 3.10 or newer with Pillow for the frame comparisons. Install [Classic](../README.md#build-on-windows-x64), [Legacy I](PHASE_6.md#install-once) and [Legacy II](PHASE_7.md#local-installation) first. Run these commands from the project root with the paths to your three original inputs.

~~~powershell
$games = @(".\input\Legacy I.gba", ".\input\Legacy II.gba", ".\input\Buu.gba")
python -B -m tools.audit @games
~~~

Open the printed **index.html** in a browser. Each run produces a separate folder under `checks/` with an offline viewer and `audit.json`. The default view lists the authored objectives. Select a finding or filter by game, record type and status. Clear filters before searching across categories. For example, search `ii.gravity` to compare the fight, its original position, its sprite and the associated objective. Search `323.000` in II to examine the Cell Games entrance.

The scanner verifies input fingerprints and pack source identities before reading the tables. It checks selected fields against the inputs. This does not authenticate every installed file. Mods and override folders are excluded. Use `--content` to select another installation. Keep both output files local.

| Status | What it establishes |
| --- | --- |
| Linked | A source reference is present. A position link may supply only coordinates for an authored encounter. |
| Installed | A definition or converted record exists without a direct link established by this check. |
| Gap | The particular binding or behavior described in the row is missing. An adapted scene can still exist. |
| Review | Interpretation, visual fit, availability or behavior still needs confirmation. |

The snapshot has **14,393 rows**. The JSON lists the column order under `fields` and category totals under `counts`. The stable lookup for a snapshot is game, record type and ID together. Areas, objects, definitions, scripts and references overlap. The number of rows cannot measure completion or play time.

## What is connected

| Inventory | Legacy I | Legacy II | Buu’s Fury |
| --- | --- | --- | --- |
| World | 42 areas. 38 host objectives and four are revisit destinations. | 327 areas. 54 host objectives, 272 more have layouts without objectives and one is the flight scene. Nine other map headers lack area links. | 452 areas, 427 layouts, 950 transition records. Shared object lists counted once per area. |
| People and enemies | 36 of 75 NPC and 5 of 208 enemy positions supply objective anchors. | 1 of 442 ordinary and walking NPC positions and 21 of 666 enemy positions supply anchors. 447 conditional objects tracked separately. | 339 NPC and 1,559 enemy placements. 150 enemy definitions include 71 boss records. |
| Story | 75 quest records with 115 tasks and 160 actions. 34 task positions from 19 quests supply anchors. 80 conversation sets and 22 scene entries need reconciliation. | 43 journal definitions, 291 accepted event lists, 1,811 steps. The installed journal index preserves categories. | 40 quest definitions, 522 events, 774 inline scripts. Script links do not prove that every branch runs. |
| Art | 109 source sprite entries, 32 converted sheets, 24 of those used as objective graphics. Three player appearances to review. | 154 indexed actor references, 19 converted sheets, 14 used as objective graphics. Six fighter records and 22 forms. | 297 sheets including 47 player sets. 54 form records. Guest form 45 has no fixed graphic. Verify dynamic selection. |
| Items | 234 static pickup positions have no live pickup binding. 29 item IDs appear in placement or quest references. | 50 item definitions, 81 possible pickup placements. Check each against its event and story state. | 83 item and 162 equipment definitions. All 40 exhibits have acquisition and display references. |

There are 122 main steps and 35 optional steps in the guided route, including 55 fights. The Phase 6 test counts `ii.training` as its last step. The viewer assigns it to its source area in II. This gives 83 and 74 rows instead of 84 and 73. Each objective appears once.

## Travel and level checks

These counts describe the 8A baseline. [Phase 8C](PHASE_8C.md) now uses the Legacy I zones and a subset of the Legacy II exits, including five local character and level checks.

- **I.** The [world installer](../engine/crates/wf-core/src/legacy/install.rs) places objectives, opponents and save pads. It omits 95 original warp zones. The quest tables also contain four added exits, nine scripted warps and seven collision changes. Use the related records together. For example, `q03.action04` connects the island to the landing site. Test the route before and after the relevant quest, then on reload. Revisit eligibility for 19 and 21 depends on 17. Rooms 38 and 39 use 36.
- **II.** The original area tables contain 22 candidate display entries. **19** match an object in the same area by local ID, required fighter and minimum level. Four additionally require a clear flag. The guided route does not enforce those original checks. Of the 22 labels, only area 323 currently hosts a guided objective. The conditional table also has 69 possible exits with valid destination pairs. Direction and actual traversal remain open.
- **III.** The installed campaign has **26 checks at 13 distinct area and rectangle pairs**. Ten use a flag directly and 16 use condition scripts. For example, the same location in 8-2 has Goku checks at 70 and 100 and a Gotenks check at 125. Only the active story state determines which one applies. In the report `reads` identifies referenced flags, without implying polarity or evaluation order.

### Legacy II source requirements

These are original thresholds to test against the combined progression curve. A raw transplant could make gates trivial or impossible, especially for characters who join late.

| Fighter | Source area → minimum level | Additional conditions |
| --- | --- | --- |
| Gohan | 8 → 2, 184 → 15, 205 → 25, 272 → 50, 288 → 50 | 288 needs flag 282 clear |
| Piccolo | 97 → 10, 173 → 50, 211 → 30, 268 → 25 | 268 needs flag 136 clear |
| Vegeta | 13 → 30, 230 → 50, 310 → 30 | 310 needs flag 151 clear |
| Trunks | 98 → 50, 250 → 30 | A second display at 250 has an alternate slot |
| Goku | 28 → 35, 55 → 35, 217 → 40, 317 → 40, 323 → 40 | 323 needs flag 195 clear |

Three labels lack a matched level predicate. These are the level 1 Gohan display in area 8, the level 50 Hercule display in 67 and the alternate display in 250. Area 8 has a character-only comparison for its first object. Check the other two in the original game before assigning a new restriction.

For each real entrance, record the incoming level **before** any [automatic increase](../engine/crates/wf-core/src/legacy.rs), available party, objective and flag state. Try a wrong fighter, one level below, at threshold and above. Verify departure, return, saving, reloading and later story states. The level 60 Goku handoff and the first level 65 check in III still need an ordinary XP trace.

## Work remaining by phase

| Phase | Evidence and next check |
| --- | --- |
| **8B · Art** | The 51 converted sheets use idle frames for guard. The attack frames for `ii.gravity` and `ii.dino` match idle in all directions. Nine other fights use base graphics without raw animation slot 5. Inspect actual combat and fallback animations before replacing them. Four fights use the later Majin soldier graphic. Review Future Trunks’ copied motion set, Gohan’s ages, the Ginyu swap and Goku’s training appearance. Check foot placement, contact frames, hit regions and portrait changes. |
| **8C · World** | Restore connected exits, walkable approaches, interiors and return paths. Start with the island, Kame House and the landing site. Confirm which of II’s unused layouts are accessible, mutually exclusive or staging areas. |
| **8D · Story** | Compare the 157 authored steps with the original objectives, conditions and outcomes. Trace the 80 conversation sets, journal predicates, unseen branches, returns, sacrifices and transformations. Confirm Goku’s availability at the Games and whether the sixth Legacy II character belongs in the bonus route. |
| **8E · Combat** | All 55 fights start from the same melee opponent template. Review the Saiyan Plateau transition, Cell’s phases and the timing of each defeat, reward and switch. See the encounter findings below. |
| [**8F · Balance**](PHASE_8F.md) | Earned progression was measured on the main and full routes. Five playable II doors and 26 staged native gates have boundary tests. Fourteen II conditions still lack field passages. Check later native arrivals in 8H. |
| **8G · Optional content** | Check journal 37 and 38, Golden Capsules, missing Namekians, trophies, the bonus ending, Cooler, sparring and revisit rewards. Item 17 has 26 candidate placements and a reported capacity of 25. Investigate alternatives before counting unique pickups. In III verify the 32 grants, three shops, three pickups and two drops against their exhibit displays. |
| **8H · Playthroughs** | Play main-only, normal and completionist saves from the island to the credits without directly starting events or moving the player with test code. Check postgame, every legal save and recovery path, and Classic separately. |

### Encounter findings

1. **Saiyan Plateau.** `q51.action00` changes actor 103 to 104. `q52.task00` requires defeating 104. The adapted `i.vegeta` fight uses the position of 103 and a Buu graphic. The transition is missing. These records alone do not imply two separate battles.
2. **Cell Games.** Area 324 has a linked opening opponent. Of seven placements in 325, the route targets classes 22, 25 and the first 26. Classes 23 and 24 and two additional class 26 placements have no separate anchor. Check the original activation and defeat chain before deciding how many fights to create.
3. **Other II encounters.** Five further placements lack separate anchors in 229, 296, 297, 298 and 304. Across the 13 reviewed groups this makes nine of 30 placements. The [position lookup](../engine/crates/wf-core/src/legacy/install.rs) selects the first enemy of a given class. Repeated records may be alternatives.

## Method and unresolved records

The [audit](../tools/audit/__main__.py) uses the [original inventory readers and format references](INVENTORY.md#format-references). The [route reader](../tools/audit/route.py) accepts the current Rust table syntax and stops on unsupported expressions. It reads authored labels and IDs, omitting dialogue. [Combat checks](../tools/audit/combat.py) use the class and area associations in the [Legacy II encounter analysis](https://github.com/prof64/buus-fury-decomp/blob/4c19874deb304241d9795fe1d94dda0c4229696b/re/log2/extract_bosses.py) and source activation or defeat tasks for I. They compare local frame pixels after removing transparent margins. Timing and motion in play remain untested.

- [Legacy I](../tools/audit/first.py) checks placement and quest metadata. A position cannot prove that the original interaction, reward or dialogue is implemented. Event rows in I mean event zones.
- [Legacy II](../tools/audit/second.py) keeps eight unconfirmed event candidates separate. Another 121 direct references outside the accepted lists give 522 parsable prefix steps, including four references with no readable first step. These may overlap other scripts. The area loader at `0x0800C44C` walks the eight-byte display records at area offset `+0x20`. The routine at `0x08010304` can draw the number in byte 6. The audit matches these to the `+0x18` object list and decodes the character, level comparison and optional flag check. Display data alone stays under review.
- [Buu’s Fury](../tools/audit/third.py) uses installed pack metadata and scripts. It follows the engine’s [dynamic sprite rules](../engine/crates/wf-core/src/fieldnpc.rs) and [graphics offset](../engine/crates/wf-core/src/scene.rs). The unknown trigger in 4-22 and region records in 8-17 and 14-6 need observation. A static graph cannot establish that every original behavior survived import.

### Verification

~~~powershell
python -B -m unittest discover -s tests -p "test_*.py"
python -B tests/check_audit.py @games
python -B tests/third_audit.py
python -B tests/regression.py
~~~

The first command works without game assets. The [local comparison](../tests/check_audit.py) runs in both input orders, checks that the files remain unchanged and verifies specific findings at this milestone. Update expected findings after reviewing intentional changes. The final command checks the Classic opening, saves, loads and combat in an isolated profile.
