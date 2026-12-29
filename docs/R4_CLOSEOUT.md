# R4 gameplay and visual evidence

The [motion follow-up](R4_MOTIONS.md) reconciles the 1,052 unmatched actions below. This page preserves the original baseline.

**Keep R5 on hold.** The guided campaign has a visual check for every required player, marker and opponent binding in the two art modes. Unseen actions, the visual quality of derived poses and full start-to-finish coverage remain separate questions. The [original criteria](PRE_8H_REPAIR_PLAN.md) require more than a successful build.

## What changed in play

- The [Legacy I review](R4_ONE.md) recovered private references for all 73 previously unconverted IDs. Twelve actors now have dedicated sheets at 13 meetings. The spirit guide and the nest have visible markers. The afterlife checkpoint and revival use Kami. Restored markers get pointers above their heads.
- The [Legacy II review](R4_TWO.md) recovered all 120 remaining references. The highlands trail now leads to a wolf in both art modes. The lab distinguishes the spy from the wolf. Gohan wears the appropriate early armor through training, and changes outfits with progress. The opening still compresses the original travel and costume sequence.
- The North Hut arrival title and a cyan passage icon covered a child. The upper travel hint also covered characters on South Island and in the Highlands. The guided renderer now picks a clear title position, shifts the hint horizontally and leaves the resident visible when a distant doorway overlaps it. The nearby passage prompt still takes priority. Door activation, collision, pad position and save state are unchanged.
- The [17 dynamic script references](R4_SCRIPTS.md) now have a source location, resolved selection and observed execution. Controller replays hit 15 sites, including repeated failed dances followed by success and the companion's return after travel. Two missing-partner branches required deliberate removal of the partner in disposable tests. Both restored the missing actor. No ordinary route established that those two faults occur naturally.

The revision 3 pack has 84 sheets, 13 portraits and 10,280 animation steps. Its 182 installed files matched the staged import byte for byte. Both older packs and the optional no-art configuration loaded. The two older packs lack the newly restored cast. The basic fallback has fewer appearances.

## Windows checks

The installed Windows executable matched the packaged release binary. Its SHA-256 is `684406a855407cfeec56c8023eccaf64f066395fe7a20c105c112093652ecd0f`. The native build completed 90 checks. The Python suite completed 288. The earned III framebuffer runs used the build before the guided-only interface patch. The final executable repeated the packaged story tests, and the final native test build repeated the affected Legacy rooms and both transformations.

| Check | Observation |
| --- | --- |
| Legacy I and II | 84 and 82 objectives, 22 and 34 fights. The extended routes used 61,198 and 58,490 controller frames. With art removed the same campaigns completed in 59,811 and 68,150 frames. |
| Story bindings | All 166 player bindings, 117 markers and 64 opponent stages with the pack. All 166 player bindings, 115 markers and 64 opponent stages without it. Each has a guided draw and an independent on-screen match for its sheet, role and room. A room match can serve more than one story step. |
| Player appearances | All 13 Legacy II player sheets appeared. Two extra branches used earned pad saves, reloaded, selected Super Saiyan, transformed and entered combat. They reached 916 beside Vegeta and 914 against Cell. Each 738-frame branch passed twice. The source pairs 913/915 and 914/916 share pixels. |
| Combat and reload probes | 236 direction checks for 39 era opponent sheets across 59 stages. All 59 demonstrated anticipation and melee. 28 demonstrated charge and release. Five other stages use native art. 870 first-draw comparisons covered 155 room and sheet pairs. Five turn cases exercised clone worlds. |
| Buu's Fury | All 35 earned controller branches matched the saved reference traces and final slots over 5,081,582 frames. They include overlapping paths and game states through the ending and postgame. The two additional controller branches took 113,960 and 2,042 frames. |
| Packaged game | The stock game, both Legacy routes, Earth, the partial quest and reward, cleared III slot and revisit passed in private Windows profiles. A prior Journal save reached all 84 receipts and kept them at Snake Way before the guided overlay adjustment. |
| Motion clips | The seven combat sequences cover 1,804 sampled frames. The local viewer passed playback, single stepping, both sizes and a 390-pixel-wide layout. |
| Isolated renderer | The renderer drew all 25,037 cels, including the three deliberately transparent states, and checked the 168 portraits through the menu compositor. Independent atlas comparisons include the reflected variant. There are 2,746 motions, 10,984 directional tracks and 36,204 steps. |

### What the screenshots show

The comparison matched 3,638 player and actor observations by campaign, tick, appearance, pose, controller and facing. 57 gained visible pixels and none lost pixels. The character at North Hut went from 23 changed pixels to 230, matching East Hut. The wolf went from 265 to 324. The guide went from 212 to 315. All 75 sampled mallet poses had an intact halo with one to four rows of clearance.

The 43 compared controller runs total 5,446,709 frames, including branches and repeated segments. They produced 50,949 positive draw measurements across 347 sheets and 8,222 distinct cels. Dialog comparisons included 119 face IDs. Stage records and action coverage answer different questions.

| Directional cel matches by motion | Motions |
| --- | ---: |
| Every distinct directional cel matched a gameplay sample | 363 |
| Some matched | 1,331 |
| Isolated render only | 1,052 |

The 1,052 include 454 on wholly unsampled sheets and 598 on sheets with other motions in play. All sheets with guided objective assignments have at least one directional sample. Nine extra era sheets (1014, 1015, 1071, 1078, 1253, 1272, 1303, 1328 and 1337) have no such assignment. The other sheets without matching motions are nine Legacy alternates and 67 base sheets. Replaying a different action with the same pixels cannot prove a particular move fired. The review therefore leaves all 2,914 editorial decisions unset. Prioritize unsampled combat actions on active actors, remaining conditional appearances and visual timing before declaring R4 complete.

### Reading a measured draw

The [test observer](../engine/crates/wf-native/src/replay_test/pixels.rs) skips transitions. It draws a live controller frame, removes one object from the render view, redraws without advancing the simulation and counts the changed pixels. The recorded screenshot is the original frame. A dialog comparison also includes changes to layout when the portrait is removed. The sample can show partial occlusion. A changed-pixel count can be lower than the opaque area of a sprite because underlying pixels can have the same color.

The [offline inventory](R4_INVENTORY.md) links matching directional cels to private screenshots. Match keys include sheet, cel, direction and reflection. A single cel may occur in several actions. This establishes visual presence, without inferring which action was running. The **No gameplay sample** and **Unsampled motions** filters expose the gaps.

The [readiness join](../tools/audit/r4_register.py) preserves the historical 738 unresolved rows and 51 alternate sheets. The combined 789 entries include 263 source actors, 79 forms, six fighters, 28 props, nine character slots, 348 native or alternate sheets and 56 fight records. The report distinguishes actor references from mounted art, alternate forms, shared cels and role matches. No review mark is assigned automatically.

## Repeat on private data

Use [the Windows build and art commands](R4.md#repeat-the-checks) with the local input files. Keep test logs, saves, extracted art, screenshots, reviews and recordings inside private output folders. The optional proof steps below use new output names. Select the release test binary built with the same content, the extended run folder and a completed earned-wall report.

~~~powershell
python -B tests/r4_replay.py --exe $test --earned $earned --out checks/replay-iii
python -B tests/r4_script_variants.py --exe $test --earned $earned --out checks/branches
python -B tests/r4_transform.py $extended --exe $test --out checks/transforms
python -B tests/r4_replay.py --exe $test --buttons "$extended/buttons.txt" --out checks/baseline/one
python -B tests/r4_replay.py --exe $test --buttons "$extended/second.txt" --slot "$extended/saves/legacy-one/slot1.sav" --out checks/baseline/two
python -B tests/r4_replay.py --exe $test --buttons "$extended/buttons.txt" --compare checks/baseline/one --out checks/current/one
python -B tests/r4_replay.py --exe $test --buttons "$extended/second.txt" --slot "$extended/saves/legacy-one/slot1.sav" --compare checks/baseline/two --out checks/current/two
$env:WF_REPLAY_DIR = (New-Item -ItemType Directory checks/isolated).FullName
& $test --ignored --exact replay_test::atlas::render_all --nocapture
Remove-Item Env:WF_REPLAY_DIR
~~~

Repeat the comparison with the corresponding no-art fixtures and `--content` pointing to a separate no-art content root. For each extra III branch use its buttons, starting slot and `--compare` against the first capture. Only the compared outputs belong under the folders passed to `--pixels`. The earlier [script checks](R4_SCRIPTS.md) explain how to capture the two staged dispatches. Keep the installed and fallback draw logs separate. Run [readiness](../tools/audit/readiness.py) against the same mounted layers.

~~~powershell
python -B -m tools.audit.r4 $one $two --log $installed --fallback-log $fallbackI --fallback-log $fallbackII --require-routes --require-rooms --readiness $ready --atlas checks/isolated/atlas.jsonl --pixels checks/current --pixels checks/noart --pixels checks/transforms/verified --pixels checks/replay-iii --pixels checks/extra-iii --script-log checks/replay-iii --script-log checks/extra-iii --script-log $installed
python -B -m tests.r4_contacts checks/r4/inventory/shots.json $installed
python -B tests/r4_motion.py $main $extended
python -B -m unittest discover -s tests -p 'test_*.py'
~~~

The [visibility regression](../tests/r4_visibility.py) needs the original pre-fix captures and a current pair with the same traces plus the chamber and Cell reloads. Keep that comparison separate from repeated runs of a single build.

~~~powershell
python -B tests/r4_visibility.py $before checks/current --transforms checks/transforms/verified
~~~
