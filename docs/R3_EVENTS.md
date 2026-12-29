# R3 · Legacy II event and object evidence

[The audit](../tools/audit/r3_events.py) reads the verified ALFE image, installed area metadata, travel pack and native observations. It returns private metadata to the R3 report. It never exports dialogue, decodes graphics or executes the cartridge. Addresses are file offsets unless marked as RAM. Slot indexes are zero-based. The event numbers in prose count from one.

## Corrections to the initial scan

The [original scan](PHASE_1.md#encounter-review-and-conversion-blockers) counted 291 pointer runs, 1,811 numbered entries and 4,155 apparent calls. The report preserves those totals. The handler for map-state lookup at `0x41A6` walks a 68-entry directory whose address and count come from `0x6F6D8C`. It reads each record's count at +20, then a list of per-map records at +24. Forty-one apparent event lists have their **only** aligned incoming pointer in that directory. Their first pointers address compressed blocks. Reading the size and header as code produced 41 spurious steps and 14 apparent calls to operation 0. The corrected prefix has **250 lists, 1,770 steps and 4,141 calls**.

Six of the seven unreferenced candidates are fields at +36 in item records. The seventh is the first chunk pointer of the fourth background in area 53. All seven have compressed block headers. The remaining candidate is kept separate below.

| Root group | Roots | Prefix steps | Steps from indexed traversal | Static native sites |
| --- | ---: | ---: | ---: | ---: |
| Corrected initial runs | 250 | 1,770 | 2,013 | 4,386 |
| Additional direct area references | 121 | 522 | 1,193 | 1,449 |
| Additional defeat callbacks | 4 | 83 | 89 | 455 |
| Unlabelled sequence | 1 | 26 | 26 | 146 |

The older report's four unreadable starts did not reproduce. **All 121 direct references have a readable first entry.** Four pickups in areas 179, 271, 273 and 308 use a separate immediate-return handler at `0xFFC0`, so their payloads are excluded from the list reader. Four further lists in areas 229, 242, 302 and 325 came from enemy defeat callbacks omitted by that earlier prefix check. They all decode. These two sets of four are independent.

## Following an interaction

The dispatcher at `0xB558` indexes a table with a halfword cursor. A value below 65,536 finishes the interaction and can supply the next starting cursor. The dispatcher otherwise installs the step header's halfword before calling its handler. At `0xB1D2`, code returning exactly one stack word can replace that cursor. A zero inside the table therefore need not end the entire list. **89** of the 250 corrected roots have additional indexed steps.

The audit starts at cursor zero, follows possible resumptions, explores both branch outcomes and carries small bounded random indexes through addition and multiplication. Uncertain operands remain null. It refuses an unresolved cursor. This over-approximates control flow. Neither a conditional path nor an observed Windows objective establishes that the original event ran. Eight additional typed entries inside the spans lack an edge from cursor zero and appear separately under `detached`. The auditor records the exact offsets of aligned references, including six code literals, source object slots and the five redirects. All observed calls have stable source offsets. Inlined scripts are counted once per starting address.

The type-5 handler at `0xB494` switches the list and resets the cursor. Two such entries target **0x3B8140**. Area 67 conditional object 9 points to `0x3C4E98`, step 30. Area 261 fixed NPC 4 points to `0x3DD044`, step 89. Both preceding code steps contain a write to flag 196. The static report retains the candidate as its own group. The separate staged experiments below verify both live dispatches.

## Operations

The audit verifies all 145 table slots and indexes calls with the [native reference used in phase 1](PHASE_1.md#encounter-review-and-conversion-blockers). The original 21 tentative IDs account for 549 sites. The following review distinguishes observed handler behavior from proposed gameplay names.

| IDs | Direct evidence | Remaining uncertainty |
| --- | --- | --- |
| 29, 30 | Broadcast message 4 with payload 2n+1 or 2n | Which recipient changes a particular object |
| 45, 78 | Palette copy to object memory, layer adjustment via 0x62C0 | Intended visual reset and priority |
| 54, 60, 89 | Queue movement, a wait candidate or a two-actor command | Flight, hit detection and exact destination |
| 80, 81 | Set or clear character flag mask 2. The live party changes in areas 65, 263 and 266 are recorded below. | Menu eligibility in every scene |
| 85, 90 | Attach the same controller with default or explicit parameters. The area 14 encounter ran through victory. | How each parameter affects other opponents |
| 86, 88 | State bit 1 and a spawned object, or message 16 | HUD behavior and which enemies disappear |
| 93, 94, 95 | Shared effect queue with centered and offset explosions in the area 248 sequence, separate actor reaction | Which damage responses apply to other actors |
| 96, 99, 100 | Two-actor or coordinate commands | Projectile and impact timing |
| 97 | Both observed endings return to the title screen | Other callers |
| 126 | Reads the current form descriptor’s low bit. The area 302 sequence changes four base forms and skips the change on transformed arrivals. | Reversion in other contexts |

The three previously unnamed operations have seven prefix sites and six more in the larger graph. The audit checks handlers, static arguments and multiplicity.

* **82** sets mask 32 in a character record at offset +20. The six calls cover slots 0 through 4 with slot 3 twice. The additional call in area 283 targets Piccolo. No ability name is inferred from this bit.
* **123** writes one to map state +12. Operation 122 clears the same word. Four more writes occur in the event shared by areas 247 and 253. The paired controls below establish effects on melee and energy attacks.
* **137** queues a timed command for an actor. The routine at 0x1D7DC decrements the timer and updates a position using facing after eight ticks. The defeat sequences in areas 287 and 325 pass actors 28 and 0 respectively, each with duration 140.

## Area evidence and limits

All 245 fixed NPCs, 197 walkers and 666 enemies match installed location, role and sprite metadata. The training room belongs to the first pack. Area 176 uses flight. Three fixed NPCs have null interaction pointers. The nine alternate layouts share their area's actor descriptors. The [variant checks](../tools/audit/r2_variants.py) verify the flag-68 selector, retained exits and two extra entrances. All 69 conditional doors match the travel pack's source, rectangle, condition, destination, arrival and landing. The other 378 conditional entries include 154 sequences, 179 inline controls, 14 flight entries, 30 save controls and one modal control. There are 348 auxiliary objects including 340 inline actions, three lists and five immediate returns. Nineteen of 22 displays match a local level predicate.

The 30 save controls use factory `0x10AC7`. The virtual handler at `0x109EC` tests the party, branches through a choice path, and calls `0x4030` to store the current area, position and slot state. It also passes `0x3B6428` to the event constructor. Twenty-nine placements are unconditional. The one in area 252 requires flags 114, 115 and 116 all clear. The first step of `0x3B6564` and step 28 of `0x3D8528` both contain clears for those flags. The private report records every source pad and its condition. This does not establish a corresponding playable Windows save pad in each location. The separate modal control in area 150 invokes `0x19204`. The source experiment below identifies the database screen.

Windows step rows attach only to matching route area and icon pairs. They demonstrate guided objective visits. Installed metadata alone cannot verify visible actors, interaction timing, dialogue, repeated outcomes or actor availability in each state. Those still require runtime comparisons. No list in this report is promoted automatically to a playable script.

## Checks against the original game

[The source controller](../tests/source_two.py) runs on the verified standalone US image with the local mGBA core. [The observer](../tools/audit/r3_source_ii.py) checks the results without launching a Windows campaign. These are independent reports. The first run uses ordinary buttons from power-on. The second uses isolated experiments with explicitly staged prerequisites.

```powershell
python -B -m tests.source_two $image checks/r3ii/opening.json
python -B -m tests.source_two $image checks/r3ii/branches.json --staged
python -B -m unittest discover -s tests -p "test_r3_events*.py"
```

Set `$image` to the local file. Choose fresh report paths for each run. Both reports include the source and core digests. The image-dependent screen checks use the local Windows core and its RGB output. A different core, rendering convention or timing can require a new comparison.

### Power-on route

The opening replay covers **43,815 frames and 11 checkpoints**. It uses no RAM staging, snapshots, imported saves or event injection. Trunks completes both training attacks and takes the flight pad. Gohan obtains the textbook, leaves through the window, breaks the first obstruction and tries the level-2 mountain gate in area 8 at 40 XP. The gate remains shut. In area 14, 552 frames of ordinary movement, melee and blasts reduce the opponent from 130 HP to zero while Gohan retains 85 HP. The scene awards 20 XP, crossing the 50 XP threshold. After waking up and leaving home Gohan returns to the same gate, opens it at level 2, sets flag 273 and enters area 10. The replay continues to the hill in area 11 and returns through the open gate before reaching area 12.

### Isolated source experiments

Each experiment first completes the 12,141-frame flight approach. The [field test helper](../tests/source_cast_two.py) and controller alter disposable emulator RAM for the next landing, party slot, level 50 XP, active character mask, Gohan form 2 and the specified flag set. The player is positioned near the interaction. No save, image or native profile is modified. These checks establish how the original game reacts under those conditions. They do not establish that the player can earn all prerequisites in the Windows adaptation.

| Case | Prerequisites and controls | Observed result |
| --- | --- | --- |
| Main ending | Area 261, Gohan, flag 195, approach and talk | The live event record at RAM `0x03007CC8` runs `0x3DD044` through cursor 88 and switches to `0x3B8140` at cursor 1. |
| Alternate ending | Area 67, slot 5, flags 195, 302, 303, 305, 306, approach, open and enter | RAM `0x03007D50` runs `0x3C4E98` through cursor 29 and makes the same switch. |
| Terminal | Area 150, approach the computer, press A and dismiss with B | An empty database opens with enemy statistics and portrait fields. Closing it returns control in the same room. Populated pages remain untested. |
| Roshi | Area 294, separate conversations as Gohan, Piccolo and Vegeta before flag 130 | The source sets flags 215, 216 and 217 respectively. Operation 83 changes each active character mask from `0x41` to `0x45`. |
| Generator pickup | Area 252, activate each pickup separately, then try a second | Exactly one of 114, 115 and 116 turns on. Trying a second leaves that one bit set. |
| Generator delivery | Area 247, each carried part staged separately with previously installed parts | Delivery clears the carried bit and sets 117, 118 or 119 respectively. Completing the set also sets 93. The area 253 branch is checked separately below. |

Both endings show credits, set 196 and visit **all 26** post-credit cursors in order. The shared sequence visits areas 167, 1 and 145. After operation 97 the event becomes inactive and the title screen returns. The verifier checks the live script record, flag order, active slot, field changes and screen digests. The type-5 step itself changes the list and dispatches the next command within one update. The observed handoff and the redirect entry are checked together.

For charged melee, the two observed Roshi masks are applied separately on the same combat field in area 252. Holding A for 38 frames and releasing for 12 gives the ordinary idle controller with the earlier mask. With the new mask the charged controller is active. Gohan and Vegeta advance 12 pixels while Piccolo turns in place. These probes test the later combat form of Gohan. His opening outfit lacks that animation in a separate staged experiment. No conclusion about when that outfit can learn the move follows from an artificial combination.

The paired map controls have a visible gameplay effect. Before pickup, during carry and after delivery, holding B for 24 frames costs **2, 0 and 2 EP** respectively. Map state is 1, 0 and 1. For the first pickup, pressing A for ten frames away from the object enters an attack only when empty-handed. The same walk, dash and Start inputs still work while carrying. The sampled walk and dash cover 24 and 45 pixels respectively in both branches. These observations support a combat restriction. They leave other item, flight and transformation inputs untested.

### Source dialogue

The read-only parser follows the word order and bit order of the routine at file offset `0x7FD6BC`, copied into RAM at `0x03000000`. It bounds each expanded message to the original 2,048-byte payload allocation. The corrected graph has **2,037 distinct message headers**. These comprise 1,064 plain, 880 compressed, 41 formatted and 52 compressed formatted entries. All compressed streams terminate within bounds. The audit records counts and lengths, including terminators. It does not retain decoded dialogue or expand formatting variables.

The staged tests compare the original live decompression buffer against the decoded bytes at 18 steps of the main ending and its continuation, 15 of the alternate ending and its continuation, and three lesson steps. That is 36 comparisons, including two shared steps observed on both routes. These samples verify the reader for the observed messages. Other dialogue still needs a check for presentation, timing and conditional availability in the adaptation.

### Additional staged callbacks

Run `python -B -m tests.test_r3_events_probes $image checks/r3ii/probes.json` to repeat [these separate experiments](../tests/test_r3_events_probes.py). They reuse the flight checkpoint and disposable field setup with the original opening form assignments.

* In area 168 the Vegeta sequence at `0x3D21F0` combines operation 82 with operation 83. His mask changes from `0x41` to `0x69` and form 8 changes to 11, then returns to 8 with flag 77 set. This associates the pair with the transformation lesson. It does not isolate what mask 32 alone permits.
* In area 287 the enemy starts with one HP instead of 5,210 for an isolated final hit. Piccolo attacks with ordinary controls. The original defeat callback at `0x3E24A0` enters step 8, operation 137 attaches a 140-tick controller, and the screen shows an energy beam from Cell through Piccolo. The probe checks every timer value and the middle frame before confirming step 9. This does not measure a full fight or the other beam call in area 325.
* In area 246 the three deliveries are staged separately just north of the exit with flag 113, one carried part and any prior installed parts. Crossing south under controller input enters area 253. Each part installs automatically before a dialogue dismissal, and the third sets 93. A different branch picks up a part in area 252, leaves for area 246 and runs into a hit. The cargo breaks, flag 114 clears and combat state returns to 1. The [continuous controller run](R3_CARRY.md) later completed all three deliveries without a reset after the initial landing.

### Party and encounter controls

Run `python -B -m tests.source_controls_two $image checks/r3ii/controls.json` with a fresh output path. The [test](../tests/source_controls_two.py) starts each branch at the same flight checkpoint after 12,141 frames of play. It sets a temporary field, position, character and level 50. Some branches also set prerequisite flags, roster masks or an initial form. No personal saves or installed campaign files are involved.

Each row below follows an active script record and verifies the resulting field and flags. The audit separately checks that the operations occur in the script. A step can dispatch multiple calls in one frame. A matching cursor alone cannot prove every internal operation, recipient or animation.

| Areas | Observations |
| --- | --- |
| 65 | At cursor 4 slot 1 has mask `0x40`. At cursor 5 it has `0x43`. Flag 57 is set by the end. |
| 263 | With the first five masks staged at `0x43`, the leader changes from slot 0 to 1. Slots 0 and 3 each lose bit 1. Flag 144 is set. |
| 266 | The transfer to area 17 changes the leader from slot 0 to 3 within cursor 18. Slot 1 loses bit 1. Slot 3 reaches `0x6F`. Flag 129 is set. |
| 1, 12, 256, 295 | The active scenes arrive in 19, 176, 258 and 293 respectively and set flags 2, 28, 138 and 143. |
| 10, 54, 126, 215 | The scenes finish in place with flags 8, 23, 39 and 90 respectively. |

In area 14, Gohan starts in combat form 2. The opening event `0x3B959C` leads to a 125 HP opponent. The controller moves toward the enemy and punches for 1,964 frames. No combat state is edited during the fight. At zero HP the enemy starts `0x3B985C`. Dismissing dialogue returns control in area 19 with flags 9 and 10. The earlier beam probe in area 287 remains a separate last-hit check.

In area 248, triggering `0x3DAE70` with flag 124 leads to area 254 and cursor 27. The test samples one effect record after 43 frames and three after 91 frames. The screen digests at offsets 89 and 121 match a centered explosion followed by offset explosions. The script reaches cursor 28 and finishes in area 249 with flags 125 and 126.

The area 302 interaction at `0x3E6620` reached cursor 12 and released all five tested fighters. Slots 0 through 4 showed form changes 2 to 5, 6 to 7, 8 to 11, 18 to 18 and 19 to 20. Starting in 5, 7, 11 or 20 left the form unchanged and shortened the sampled sequence by 160 frames. Using Gohan’s bedroom outfit from the beginning of the game in this late encounter stalled at cursor 11 in a separate artificial setup. The check uses his later combat outfit. This observation does not establish a reachable stall on a normal route.
