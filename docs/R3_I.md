# R3 - Legacy I story and dialogue

The [audit](../tools/audit/r3_first.py) joins the owner's standalone US image, the installed Legacy I pack and Windows test observations. It tracks source operations separately from the Trilogy objectives that group them. Keep the source files, generated JSON and test output private.

## Import and check

With Legacy I already installed, set `$legacyI` to the local US image. Run these commands from the project root.

```powershell
python -B -m tools.audit.r3_dialogue $legacyI --install
python -B -m tools.audit.r3_dialogue $legacyI
python -B -m unittest discover -s tests -p 'test_r3_first*.py'
```

The [importer](../tools/audit/r3_dialogue.py) checks the image against the installed pack. It verifies existing files before creating missing ones and refuses to overwrite different content. The default destination is `userdata/content/legacy-one`. Pass `--content` to use a different content root. These private files preserve the existing save and map identities.

| File | Contents |
| --- | --- |
| `dialogue.json` | 80 sets, 988 entries, 882 display pages. Speaker 255 is a silent boundary. |
| `dialogue-index.json` | Ordered calls for 47 objectives and six meetings. Separate arrays select approach and completion pages. |
| `dialogue-ending.json` | Six additional pages from the standalone ending command in scene 21. |

To reproduce the evidence, capture a passing Windows test run with the full and direct journeys, including the deferred side trips. Set `$log` to that log file. A preceding standalone I run is excluded. The example writes only a summary to the console.

```powershell
python -B -c "from pathlib import Path; import sys; from tools.inventory.rom import read_image; from tools.audit.r3_first import audit; print(audit(read_image(Path(sys.argv[1]))[2], Path('userdata/content'), Path(sys.argv[2]).read_text(encoding='utf-8-sig').splitlines())['summary'])" $legacyI $log
```

R2 logs can supply an earlier baseline. They cannot earn R3 dialogue, escape or skill credit. An intermediate build with only the first two files has four completion pages on the last objective. The current build requires ten when the ending file is present. All 56 indexed objective phases together then contain 361 pages. The six separate meetings also include a native confirmation page each.

## What the comparison checks

Each of the 75 quest records, 115 task bits and 160 ordered actions is checked against the local image. Each action keeps its arguments and dispatch references. A completion listener only consumes a conversation event. The importer independently checks the owning actor in the same room. The Windows comparison checks all 83 Legacy I objectives on both journeys, matching active and completed receipts, save probes, starting XP, ending XP and objective order.

| Source | Test and consequence |
| --- | --- |
| q12 to q15 | Tien and Chiaotzu in room 4, Yamcha and Puar in room 5. Each first conversation can give 7 Trilogy XP. The cancellation and reload probes check the unclaimed and paid states. |
| q71 and q74 | The lesson is in the upper crossing of room 6. The warning is on the riverbank in room 4. The lesson also has a story fallback at the crater. Tests check when the flash is usable, its EP cost and its lockout while Goku lacks his normal moves. |
| q06 | The egg delivery gives 5 XP plus the adapted side-trip payment. Full returns it early. Direct leaves it for postgame. |
| q25, q26 and q73 | Conversation, fight reward and escape are distinct. The fight gives 50 XP. Escaping gives no immediate XP. The alternate training catches up at the fruit event. The audit checks the saved escape flag and both XP trajectories. |

The source event for q26 fires at the start of defeat. The exit checks a separate zone. The audit checks five short flights west of sprite 91 against the source collision masks and mounted field, with safe walking strips between landings. The five-flight line is a geometric check. A separate cartridge test below completes the escape with two flights and no damage. The Windows escape has its own input and reload test.

The earlier dependency report counted an item pickup as an earlier link even when its delivery shared the reward. Comparing the last related receipt on both journeys gives 12 earlier prerequisites and 12 shared confirmations. The shared groups are q03 with q00-02, q11 with q08-10, q19 with q18, q32 with q30-31, q44 with q42-43 and q48 with q47. Both journeys finish all three q21 prerequisites before the crater. Two q03 orders have cold input checks. The staged quest checks below cover both q32 orders. The [other delivery checks](R3_DELIVERY_I.md) cover q11, q19, q44 and q48 in disposable sessions.

## Source dispatch

The [dispatcher check](../tools/audit/r3_first_dispatch.py) examines direct Thumb calls in the US code region and looks across the whole image for references to the corresponding entry points, command classes and scene arrays. It accounts for 526 distinct records in 46 classes, including the quest tasks, quest actions, zone conversations and scene instructions. The actor and follower constructors have separate call checks.

Six escort hand-ins use the receiver's selector. Reading the follower separately accounts for **32 of the original 127** unmatched entries in sets 04, 27, 50 and 78. The result is 681 entries in directly addressed spans, 212 reached through selector writes or possible continuations and 95 outside this closure. Silent boundaries count as entries. The report keeps those 95 marked untraced and gives each one a reason in `source_search` and the conversation's `review`.

| Records | Finding |
| --- | --- |
| 30 entries in sets 05, 06, 32, 33, 34, 71, 72 | No caller, selector write or usable placement supplies the group. The room 12 and 34 enemy appearances do not have dialogue handlers. |
| 57 entries in sets 00, 14, 26, 37, 39, 48, 53, 66, 73, 77 | Other branches use the same groups. No observed selector or continuation reaches these entries. A repeated text address alone cannot establish the branch. |
| Eight entries in set 48 | Scene 20 creates sprite 63 at operation 2. Its potential first branch assumes selector zero. The scene replaces interaction with a no-op and dismisses the sprite at operation 10, before field control returns. The historical `candidate_entries` field retains eight for comparison. None earned conversation credit. |

The scene runner receives a fixed byte from 19 quest commands and a single exit-zone command for scene 02. Neither scene 01 nor 13 has an incoming selector in those commands. Their command arrays and individual records have no extra literal references. The only operation in scene 01 is cue 24, also used in opening scene 00. All five operations in scene 13 match operations 50, 51, 53, 54 and 55 of scene 12, which q52 invokes. They dismiss sprite 104, play cue 24 and surround still 4 with fades. Scene 12 also plays conversation 47 at entry 41 between the cue and the first fade. Neither dormant scene needs a new player trigger on this evidence.

The scene dismissal operation at `0xCC03` uses the actor update table at `0x12110`. It removes the actor from the scene list and disables its interaction callback. The earlier quest inventory label `remove_actor` refers to a different operation. That operation converts an existing actor to a hostile template. The audit retains the raw label for installed pack compatibility.

## Cartridge input checks

Use the matching image and a local mGBA libretro core. The [input test](../tests/source_one.py) uses the read-only [cartridge driver](../tools/audit/cartridge.py). Pass `--core` if the library is outside the default local tools directory. The optional `--details` output is private and includes frame and camera observations.

```powershell
python -B -m tests.source_one $legacyI
```

Each route begins at power-on. The test presses buttons and inspects the running game without loading a snapshot, writing memory, or jumping to an area. It matches the live dialogue dispatcher arguments, advanced cursor and renderer pointer for every displayed line. It checks the speaker's portrait side and records the room, camera and frame interval. This distinguishes the alternate branches in sets 14 and 73 even when individual lines share a text address.

| Route | Observed result |
| --- | --- |
| North first | q00, q01, q02 complete in that order. Each delivery changes the receipt after its own conversation. q03 pays 350 original XP after the third. Chiaotzu then Tien each pay 500 original XP in room 4 before the bridge, followed by a repeat for zero XP. |
| East first | The first two hand-ins reverse. Conversation 66 starts at 13 before 11. q03 still pays 350 once. Returning to Roshi afterward starts at 35. |
| Reminder | Speaking to Roshi twice before a pickup uses 66 at 0 then 8. A north hand-in uses 11 and a follow-up uses 37. The other two books remain outstanding. No XP or scene is granted. |
| River | Collecting two bridge pieces changes their task bits independently. Entering the riverbank trigger sets q74 and starts conversation 00 at 105 without paying XP. |

In scene 00 the test follows the active scene pointer, four conversation opcodes, the two palette flashes and the three actor dismissals. Sprite 49 loses its normal interaction. Sprites 84 and 78 spawn with interaction already suppressed. All three leave the live roster before field control returns. The camera moves right eight pixels per frame for nine or ten frames depending on the route, then back one pixel per frame for eight frames. On the two forest runs, the island exit activates scene 02. Two 64-frame fades surround the still and the camera stays fixed during that sequence.

These are checks of the original image and these button timings. They do not establish every possible indirect call, a continuous original playthrough or visual matching of the adapted Windows scenes. Together the two cold scenes and the 18 staged scenes below cover all 20 linked IDs. The later hand-ins have staged comparisons. Their camera and speaker traces have no equivalent cold playthrough. The separate Windows audit checks all 75 NPC and 208 enemy placements and their visibility conditions. Sixteen use quest flags, 13 before completion and three after.

## Staged quests and gates

See the [optional quest checks](R3_OPTIONAL_I.md) for the egg delivery, both orders of the room 5 meetings and the flight lesson.

Run the [quest test](../tests/source_quests_one.py) using the same original image and core.

```powershell
python -B -m tests.source_quests_one $legacyI
```

The test stages temporary warp triggers from the house approach. The flight and escort routes keep the original task bits, quests, inventory, enemy HP and player stats. Use `--details` only for private inspection.

**q24, q25, q26 and q73.** The first warp lands beside the room 10 exit. From there, only buttons advance the escape. Walking right triggers q24 and the normal entrance to room 11 at (200, 1584). The route walks west of sprite 91 and uses the right shoulder button to fly north twice. Each flight covers 56 pixels in 28 movement frames. The player lands at Y768, walks to Y752 and lands again at Y696. The exit at (376, 592) sets q73 and plays 00 at 103 and a still before arrival in room 12 at (248, 72). The player retains 105 HP and zero XP. Neither q25 nor q26 fires.

A separate branch from the same approach talks to sprite 91 instead. Conversation 67 at 0 sets q25 and the actor changes to its hostile callback. No q26 flag or XP is awarded by talking. This branch stops before defeat.

**Separate q26 combat control.** A fresh copy of the house snapshot uses the [delivery test](R3_DELIVERY_I.md) setup. This control alone stages the player's XP at 500,000 before an ordinary q18 delivery pays 400 XP. Another warp places the fighter beside sprite 91. The conversation again sets only q25. The next attack takes the enemy from 3,000 HP to zero. The test checks q26 on the ninth frame of the attack, before the 3,500 XP reward arrives. A staged re-entry finds the same hostile sprite back at 3,000 HP. Defeating it again leaves the total at 503,900 XP. The re-entry says nothing about whether a player could return here on the normal route.

**q27 to q32.** The test stages short trips within room 12 between pickups, deliveries and the guide. The cartridge keeps the active follower across each trip. The test compares the live conversation selector, speaker, timing, task bits, quest bits, XP and follower state. It plays q27 to q29 in both directions, meeting the guide first on one run and last on the other.

* Sprites 92, 93 and 94 each select a different branch of conversation 04 at the same receiver. Each hand-in pays 500 XP and advances its own selector. The third also starts 04 at 15 through q30. Total payout is 1,500 XP in both orders.
* Conversation 26 at 0 sets q31. The guide leaves and 00 at 99 starts 66 frames after the initial exchange ends. The parent task advances at the end of the follow-up.
* After either q30 or q31 alone, the test reloads the room on a temporary fork. Holding down for 40 frames after the zone conversation stops at X528, Y728. Once both are complete and q32 is set, the same input crosses the full barrier to Y759.

These are original interactions with staged travel. They do not establish continuous access from the earlier campaign, normal encounter difficulty or exact presentation on Windows.

## Staged scene comparisons

Run the [disposable scene test](../tests/source_scenes_one.py) separately from the cold routes.

```powershell
python -B -m tests.source_scenes_one $legacyI
```

The test starts the original game, reaches the house entrance by pressing buttons and keeps one temporary snapshot in memory. It then stages each remaining linked scene in its source area using the [cast harness](../tests/source_cast_one.py). It changes the destination, selected quest flags and a temporary copy of the scene trigger in volatile GBA memory. This isolates presentation from the quest, combat and movement requirements for reaching the scene. No campaign file is opened or changed.

Scene 08 inherits the guide created by scene 07. Scene 12 needs a special setup because a fresh load after q51 hides the fighter. The test loads the earlier placement, assigns the actor ID produced by the source q51 conversion and sets q52 to avoid recursively triggering defeat. It does not verify the transformation or battle. For scene 20 the test watches sprite 63 on every frame, including the noninteractive callback at spawn and the dismissal before control returns.

The test matches the live scene pointer, command position and dispatcher return site for dialogue, stills, movies and the standalone ending message. It leaves the two movies playing without skip input. It follows the scene loop through its final command because temporary returns to field mode also occur between commands. The second pass must reproduce the camera positions and their change frames, line timing, speakers, mode transitions and observed callbacks. Use `--details` only for private inspection.

Each pass spans 39,466 frames across the other 18 linked scenes. Their arrays contain 172 commands. The measured presentation events include 22 dialogue calls with 60 spoken lines, 11 stills, two movies and one standalone ending message. The camera changes 4,123 times across scenes 03, 07, 08, 12 and 20. The check compares the total dialogue ticks for each scene and the last camera change against this baseline. Timings depend on the controlled start and input cadence.

This covers the source scene runner under controlled starting conditions. It does not certify the original approach path, combat outcomes, the appearance of each rendered frame or Windows presentation fidelity. Scenes 01 and 13 are omitted because the source dispatcher has no caller for either.
