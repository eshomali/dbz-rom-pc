# R4 · Buu’s Fury field actors

The starting inventory contains 426 unmatched actions on native sheets with no party form. The filter includes scripted actors, enemies, summoned body parts and aircraft. A name such as “guard” in the exported inventory identifies a track. It does not establish that a particular enemy uses it.

## Reproduction

Keep the source inventory, earned slots, input plans, screenshots and reports under the ignored checks directory. From the project root with the mounted base data, the original R4 inventory and verified earned controller traces available, run the following in fresh output directories.

~~~powershell
python -B tests/r4_native_cast.py index
python -B tests/r4_native_cast.py run
python -B tests/r4_native_cast.py encounters
python -B tests/r4_native_cast.py bosses
python -B tests/r4_native_cast.py flight --special-exe checks/r4next/actions4.exe
python -B tests/r4_native_cast.py audit --special-exe checks/r4next/actions4.exe
python -B -m unittest tests.test_r4_native_cast
~~~

The default source is checks/r4close/stable, the paired field observer is checks/r4next/actions.exe and the output is checks/r4next/cast. Use --out to keep independent passes separate. The indexer verifies each trace digest and frame count before locating controlled frames at three distances. The encounter plans test waiting, defending, melee and ki. Boss branches interrupt sustained attacks at several points to allow changes in AI state. This exposed additional Yakon, Mini-Yakon, Janemba and hand effects.

The local pass also includes individually piloted controller recordings. Their plans and starting slots stay private. Replay one from the original slot with the following command.

~~~powershell
python -B tests/r4_native_cast.py rerun --recorded checks/r4next/cast/explore/run023
~~~

| Private folder | Controller coverage |
| --- | --- |
| explore | Travel via 6-14 to Heaven, approach Dabura, visit Dr. Brief, complete the epilogue, and visit the cave, pyramid and castle |
| extra | Visit the tournament lobby, then check three dungeons during the first gate window on run018 and after the later gate on run023 |
| follow | Try additional attack distances in those dungeons and accept fishing near the tournament |
| town | Talk to the children in Hercule City and allow Dabura time to wander |
| hits, bats, hunts | Vary the timing of the first attack, interrupt the vampire after it changes form, and approach shield users and other enemies from new angles |

## Interpreting the private proof

The report assigns each original sheet and raw index one row. A route requires a positive pixel contribution and a retained image, identical across two fresh observer runs from the earned slot. The checker compares the plan’s prefix with the fixture buttons, checks the slot and observer digests, then checks the repeated observations, results and images. Only prefix lengths and controller masks enter the branch runner. A branch can take damage, lose a fight or end mid-scene. A matching draw establishes appearance alone.

* **Unbound** means the mounted III selectors do not reference the sheet. The scan includes placements, literal and resolved dynamic script references, types, the Scouter table and reviewed graphics changes in content.rs, enemy.rs and nodes.rs. A shared image does not count as the selection of a second sheet.
* **Not selected** records a narrower reason. For example, s101 makes the victims take a strike with animation ID 9. The punch belongs to a separate actor. In s456 facing and hit flashes do not select a hurt pose. Field NPC movement in fieldnpc.rs can select idle and walk. Additional poses require scene commands. The guard checks compare the Block node against the mounted AI inventory for each applicable type. The knockback guard in enemy.rs requires an existing block.
* **Hidden** requires every cel in every populated direction to be transparent. This applies to the first hand portal’s idle, the second portal’s idle and walk, and Ninja Boss raw 19. A partially transparent action does not qualify.
* **Pending** retains unresolved cases after repeated encounters. An enemy can take a hit without showing a specific alternate body or pose.

The zombie entry in list 1 slot 31 of 0-99 has its normal spawn disabled. The room has no graph edge, arrival or departure script. The checker rejects a literal warp there, a direct spawn of graphic 306 or a spawn of slot 31. Variable object spawns in s237, s262, s415, s508 and s509 use the current room. The campaign summon selectors in enemy.rs and nodes.rs do not create type 149. The unvisited template supplies no field graphic to scan.

Volleyball replaces the target body with sheet 281. Both the render path and the cel accessor in view.rs choose the first step of raw 1 facing 3. A player special can supply its positive observation independently of the cast routes.

Kamikaze skill 13 uses a projectile on sheet 148. The ghost_enter calls in shots.rs select raw 1, 19 and 2. The ShotKind::Ghost renderer in view.rs handles its own cel selection.

The [8H Scouter review](PHASE_8H_EXTRAS.md#scouter) corrected one earlier exclusion. Entry 104 **is** scannable in 18-14. The original lookup maps graphic 149 to 146 before matching Janemba’s enemy type. Entries 106 and 107 are separate hands. Their raw 1 remains transparent. Trilogy now shows their extended strike poses in the scanner and keeps the ambush hand hidden while submerged. Entries 88, 140 and 183 still lack corresponding field placements. Mega Cyborg and Super Bio Mech use fallback graphic 173 in content::resolve_enemy_gfx. A database listing alone does not make another field animation accessible.

The flight observer handles the separate world map render path. In 0-50, the ship stays still, the drone and crystal follow three-dimensional patrol segments, and the lantern follows a ring relative to the flyer. The code in fieldpatrol.rs updates coordinates, height and heading. None of those three step types starts the field walk controller. The walk exclusion is conditional on the mounted patrol callbacks and the four nodes associated with enemy type 141.

All exclusions apply to the mounted Windows III campaign. Versus modes, custom mods, cartridge-only behaviour and other campaigns are outside this check. The audit keeps positive controller evidence ahead of any static rule.
