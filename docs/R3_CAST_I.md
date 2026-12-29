# R3 · Legacy I actor placement checks

[The cartridge test](../tests/source_cast_one.py) compares the actor tables of the
owner's standalone US image with the private Legacy I pack and the live mGBA
object list. It checks the placements at room load, again one frame later and
after leaving and returning. These are staged source checks. For the separate
power-on playthroughs and Windows objective checks see [Legacy I story and
dialogue](R3_I.md).

## Reproduce

Set `$legacyI` to the local US image and run from the project root. The defaults
use `.tools/mgba_libretro.dll` and `userdata/content/legacy-one`. The optional
`--core` and `--content` arguments select another library and content root.

```powershell
python -B -m tests.source_cast_one $legacyI
```

To retain individual observations, keep the output in the ignored checks folder.

```powershell
New-Item -ItemType Directory -Force -Path checks/r3j | Out-Null
python -B -m tests.source_cast_one $legacyI --details | Set-Content -Encoding ascii checks/r3j/legacy-I-cast.json
```

## Observations

| Check | Result |
| --- | --- |
| Installed versus original placement rows | 283 across 42 areas, including 9 areas with empty placement lists |
| Initial roles | 75 NPCs and 208 enemies |
| Visibility | 267 unconditional, 13 before quest completion, 3 after |
| Local combinations of visibility and actor effects | 327 room loads, each with a matching return |
| Present and absent placement checks | 4,059 present and 544 excluded per pass |
| Live combat records | 2,849 per pass across 31 templates, including 271 observations of NPCs in combat roles |
| Sprite IDs | 84 in the placement table, 86 observed with both later transformations |

The count of 327 includes combinations that normal story order prevents.
Area 30 alone contributes 256 cases from four independent visibility bits and
four combat triggers. Rechecking the next frame and the return does not
increase the number of distinct actors or combinations.

The test runs the north-first opening for 4,271 frames from power-on and takes
an in-memory checkpoint at the house door. It first crosses the original door
into area 1. The staged copy of the same crossing must yield identical object
records. Each branch then starts from that checkpoint. A copy of the trigger
in unused work RAM at `0x02020000` supplies a destination. The test temporarily
repoints the first trigger slot and varies only the quest bits needed by that
room, keeping the two earned opening quests. It checks the initial landing
then waits one more frame for the full object list. In area 2 only 38 of 40
placements had initialized on the first frame.

For each return, a temporary trigger around the current player leads through
area 7, or 8 when testing area 7. The final room has no triggers, so its
temporary exit also needs a trigger count of one. The game then reloads the
original test room with the same quest bits. The return uses no intervening
checkpoint restore, quest edit or actor edit. The test writes only to volatile
emulator memory. The image, battery saves and native profiles remain untouched.

## What changes on entry

The expected list follows the original placement order and the flag-to-quest
lookup at `0x543988`. Each live actor must match the sprite, appearance
descriptor, exact position, conversation, entry and callback. Combat objects
also have to point back to their own actor and match the template ID and ten
field copies. The camera, player and other object handlers are checked
separately to prevent an extra or missing placement from passing as scenery.

| Area | Condition or actor change |
| --- | --- |
| 0 | q03 hides sprite 49. |
| 4 | q11 moves sprite 75 to its other placement and changes its callback and entry. |
| 9, 11 | q22 and q25 switch sprites 84 and 91 to combat. |
| 12 | q31 hides sprite 31. |
| 13 | q35 starts combat for sprite 10. q36 changes which row describes sprite 10 and switches 54 to combat. |
| 17 | q45, q46 and q47 hide sprites 86, 87 and 88 independently. |
| 23 | q49 starts combat for 73. q50 hides 73 and starts combat for 103. q51 replaces 103 with 104. |
| 30 | q56, q58, q60 and q62 start combat for 85, 12, 56 and 46. The next quest in each pair hides that actor. |
| 40 | q64 starts combat for 34. q65 and q66 change 34 to 35 and then 36, including the combat template. |
| 41 | q67 switches 37 to combat. |

For each of the 12 actions at dispatch `0x166B30`, a paired control checks
the same placed NPC with the corresponding quest bit clear and set. The actor
retains its sprite and position and gains the combat callback and a linked
battle record. A later visibility condition can independently remove it.

In area 13, rows 1 and 2 have opposite q36 predicates but the same observable
fields. Each branch has exactly one matching actor. The source predicates
identify the expected row. The live object alone cannot distinguish those
two source rows.

These checks cover initialization and return under selected quest states.
They do not establish that every state is reachable by ordinary input,
that a dialogue or battle finishes correctly, or that the Windows adaptation
renders the same scene. Dynamic scene actors, player costume changes and
frame-by-frame behavior after spawning need separate evidence.
