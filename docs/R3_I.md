# R3 - Legacy I story and dialogue

The [audit](../tools/audit/r3_first.py) joins the owner's standalone US image, the installed Legacy I pack and Windows test observations. It tracks source operations separately from the Trilogy objectives that group them. Keep the source files, generated JSON and test output private.

## Import and check

With Legacy I already installed, set `$legacyI` to the local US image. Run these commands from the project root.

```powershell
python -B -m tools.audit.r3_dialogue $legacyI --install
python -B -m tools.audit.r3_dialogue $legacyI
python -B -m unittest discover -s tests -p 'test_r3_first.py'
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

The source event for q26 fires at the start of defeat. The exit checks a separate zone. The audit checks five short flights west of sprite 91 against the source collision masks and mounted field, with safe walking strips between landings. This is a geometric alternative. Cartridge input timing and flight endurance remain untested. The Windows escape has its own input and reload test.

The earlier dependency report counted an item pickup as an earlier link even when its delivery shared the reward. Comparing the last related receipt on both journeys gives 12 earlier prerequisites and 12 shared confirmations. The shared groups are q03 with q00-02, q11 with q08-10, q19 with q18, q32 with q30-31, q44 with q42-43 and q48 with q47. Both journeys finish all three q21 prerequisites before the crater. Shared receipts still need separate tests for alternate orders and partial delivery effects.

## Source calls and open questions

The source scan checks direct Thumb calls in the low code region to the dialogue reader, global selector, quest dispatcher and scene runner. An escort passes its receiver's group and entry to the selector. The follower's own group is separate. This restores six hand-ins and their possible follow-up entries in sets 04, 27, 50 and 78. It accounts for **32 of the original 127** entries. The audit distinguishes 681 entries within directly addressed spans, 212 reached through selectors or possible continuations and 95 with no confirmed route. Silent boundaries are included. A repeat pointer alone never establishes a second conversation.

| Remaining investigation | Evidence and next check |
| --- | --- |
| Sets 05, 06, 32, 33, 34, 71, 72 | 30 entries lack a root in all scanned callers. The matching room 12 and 34 enemy appearances supply no dialogue handler. Watch for indirect calls before exposing any of these entries. |
| Set 48 | Scene 20 creates a temporary sprite with this global group. A zero selector could reach entries 0-7. Confirm that the actor accepts interaction while present before linking any of the eight. |
| Sets 00, 14, 26, 37, 39, 48, 53, 66, 73, 77 | The remaining branches include alternate replies and notices. The report lists each candidate start. Eleven untraced spoken lines have exact speaker and page matches elsewhere. This does not establish their original callers. |
| Scenes 01 and 13 | Neither has a quest or zone caller in the scanned paths. The former has one audio cue. The latter focuses sprite 104, cues audio and displays a still between palette fades. No new story trigger is assumed. |

The scene audit classifies the command families of 204 operations in 22 scenes, including 26 dialogue operations. Focus targets, actor changes, stills, fades and movie headers are structural evidence. Their timing and visual playback still require separate validation. The actor report checks all 75 NPC and 208 enemy placements and their visibility conditions. Sixteen use quest flags, 13 before completion and three after. A guided marker at the matching anchor does not prove the original actor's availability before, during, after and on return. Those lifecycle checks remain separate from route and dialogue coverage.
