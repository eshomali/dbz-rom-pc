# R3 · Legacy II event and object evidence

[The audit](../tools/audit/r3_events.py) reads the verified ALFE image, installed area metadata, travel pack and native observations. It returns private metadata to the R3 report. It never exports dialogue, decodes graphics or executes the cartridge. All offsets below are file offsets. Slot indexes are zero-based. The event numbers in prose count from one.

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

The type-5 handler at `0xB494` switches the list and resets the cursor. Two such entries target **0x3B8140**. Area 67 conditional object 9 points to `0x3C4E98`, step 30. Area 261 fixed NPC 4 points to `0x3DD044`, step 89. Both preceding code steps contain a write to flag 196. These are static caller chains. The report retains the candidate separately pending a live source dispatch and outcome comparison.

## Operations

The audit verifies all 145 table slots and indexes calls with the [native reference used in phase 1](PHASE_1.md#encounter-review-and-conversion-blockers). The original 21 tentative IDs account for 549 sites. The following review distinguishes observed handler behavior from proposed gameplay names.

| IDs | Direct evidence | Remaining uncertainty |
| --- | --- | --- |
| 29, 30 | Broadcast message 4 with payload 2n+1 or 2n | Which recipient changes a particular object |
| 45, 78 | Palette copy to object memory, layer adjustment via 0x62C0 | Intended visual reset and priority |
| 54, 60, 89 | Queue movement, a wait candidate or a two-actor command | Flight, hit detection and exact destination |
| 80, 81 | Set or clear character flag mask 2 | Menu eligibility in every scene |
| 85, 90 | Attach the same controller with default or explicit parameters | Boss behavior and completion |
| 86, 88 | State bit 1 and a spawned object, or message 16 | HUD behavior and which enemies disappear |
| 93, 94, 95 | Shared effect queue with offsets, separate actor reaction | Explosion and damage visuals |
| 96, 99, 100 | Two-actor or coordinate commands | Projectile and impact timing |
| 97 | Scene teardown and restart path | Exact recovery state |
| 126 | Current form descriptor bit zero | When the form must revert |

The three previously unnamed operations have seven prefix sites and six more in the larger graph. The audit checks handlers, static arguments and multiplicity.

* **82** sets mask 32 in a character record at offset +20. The six calls cover slots 0 through 4 with slot 3 twice. The additional call in area 283 targets Piccolo. No ability name is inferred from this bit.
* **123** writes one to map state +12. Operation 122 clears the same word. Four more writes occur in the event shared by areas 247 and 253. No direct proof identifies all controls governed by that state.
* **137** queues a timed command for an actor. The routine at 0x1D7DC decrements the timer and updates a position using facing after eight ticks. The defeat sequences in areas 287 and 325 pass actors 28 and 0 respectively, each with duration 140.

## Area evidence and limits

All 245 fixed NPCs, 197 walkers and 666 enemies match installed location, role and sprite metadata. The training room belongs to the first pack. Area 176 uses flight. Three fixed NPCs have null interaction pointers. The nine alternate layouts share their area's actor descriptors. The [variant checks](../tools/audit/r2_variants.py) verify the flag-68 selector, retained exits and two extra entrances. All 69 conditional doors match the travel pack's source, rectangle, condition, destination, arrival and landing. The other 378 conditional entries include 154 sequences, 179 inline controls, 14 flight entries, 30 save controls and one modal control. There are 348 auxiliary objects including 340 inline actions, three lists and five immediate returns. Nineteen of 22 displays match a local level predicate.

The 30 save controls use factory `0x10AC7`. The virtual handler at `0x109EC` tests the party, branches through a choice path, and calls `0x4030` to store the current area, position and slot state. It also passes `0x3B6428` to the event constructor. Twenty-nine placements are unconditional. The one in area 252 requires flags 114, 115 and 116 all clear. The first step of `0x3B6564` and step 28 of `0x3D8528` both contain clears for those flags. The private report records every source pad and its condition. This does not establish a corresponding playable Windows save pad in each location. The separate modal control in area 150 invokes `0x19204`. Its exact visible behavior remains unverified.

Windows step rows attach only to matching route area and icon pairs. They demonstrate guided objective visits. Installed metadata alone cannot verify visible actors, interaction timing, dialogue, repeated outcomes or actor availability in each state. Those still require runtime comparisons. No list in this report is promoted automatically to a playable script.

Run `python -B -m unittest discover -s tests -p "test_r3_events.py"` for the synthetic parser checks.
