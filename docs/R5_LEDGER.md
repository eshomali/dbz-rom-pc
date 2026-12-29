# R5 native encounter ledger

The [56 combat windows](R5_NATIVE.md) cover **35 different target types**. The installed base pack has **71 records** in its boss table. An entry can represent a projectile-like hand, an obstacle, a flight pickup, a scene actor or a helper. Counting it as an extra boss fight would inflate the story.

The [ledger check](../tests/r5_ledger.py) verified the complete 35-run recording against the pinned control tree, including all 5,081,582 frames, starting saves, controls and resulting slots. It matches every combat window with the live fighter, room, enemy, reward recipient and transition. The [supplementary controller runs](../tests/r5_ledger_play.py) used the same earned slots and the earlier 40-item museum route. They reproduced the same nine results with two local Windows observers. All evidence stays under `checks`.

## What each record does

| Records | Role and evidence |
| --- | --- |
| 0, 10, 18, 27, 28, 35, 37, 40, 49, 51, 59, 60, 61, 63, 70, 80, 85, 90, 91, 96, 100, 109, 110, 111, 115, 116, 118, 119, 120, 121, 122, 129, 130, 145, 148 | Main recording, 56 windows. The pair in case 54, timer phases, and returns to a previous opponent each keep their actual controller timing. |
| 4, 25, 29, 137 | Babidi variants in 8-71 and West City, Vegeta alongside 119 in 20-7. Their live records include scene activity. |
| 6, 7, 24, 142, 143 | Inside Buu. Blisters and their Enzymes in four rooms, 32 Blood Cell slots in eleven rooms, five Worm Head slots in three rooms and generated bodies. |
| 14, 52, 53, 55, 57 | Freeze helper at run 19 frame 12,541, three Janemba parts in 18-14 and the separately placed field hands in 18-1 through 18-13. |
| 38, 45, 136, 147 | Goten's tag sequence, Hercule and Gravity Chamber Vegeta with one free-control frame each before their defeat sequences, and Yamu in the original pair. |
| 141 | Twelve flight markers in 0-50. Slot zero is conditional and has no defeat handler. Its position (1982,448) appears at run 2 frame 137,620. |
| 39, 112 | Trunks as the sparring leader and Yamu defeated first produced the other sparring opponent and the other Spopovich. |
| 13, 56, 146 | Extra controller branches produced the swarm alongside 120, Mini-Janemba alongside 51 and Mini-Yakon alongside 145. |
| 54 | [Janemba's strike](../engine/crates/wf-core/src/enemy.rs) reads type 0x36 and creates a special Hand body. The normal enemy list omits it. The impact observer saw ten hands over 390 samples. Each hit marker first became true at tick 16. |
| 26 | Disabled slot 2 of 8-71. The sequence uses 29 and 27 in slots 0 and 1, then 4 in slot 3. Scripts 343 and 344 and the earned route agree. |
| 132 | Disabled slot 10 of 7-6. The earned ending uses scene actor 273 and a direct jump to 312, described below. |
| 117 | Only a disabled placement in 0-99. No live occurrence in this campaign. |
| 11, 81, 135 | Alternate Broly, ninja and fighter records with no placement or observed indirect activation. |
| 34, 84, 114, 126, 144 | No placed or observed actor. Three inert helpers, a zero-HP placeholder and a worm-part record. Head 142 actually produces 143. |

That yields 54 enemy-list types on the reference route, five additional enemy-list types and one special body with direct evidence, plus eleven records without a live activation. This last classification applies to the installed content and tested routes. It makes no claim about every possible cartridge state.

## Placements and callbacks

All **175 placement records** retain their room, object list, slot, condition, position and handler in the private report. Of the 87 disabled on entry, 28 belong to 0-99. Outside that room, 137 slots have a matching type and room in the campaign, five more in the museum recording, and three more on the Trunks, Yamu and volcano branches. The other two are 26 and 132. Room evidence does not identify a particular instance when copies share a type. The ledger uses the slot's actual callback to distinguish repeated fights where available.

- The principal route entered **61 of 72 distinct defeat targets**. Of those, 51 belong to numbered windows and ten to other events, including 192 for Vegeta, 302 for Hercule, 017 and seven inline flight events. Shared targets 226, 308 and 309 were checked again with the alternate actors.
- The usual start is two frames after the last combat frame. In cases 0, 5, 6, 8, 10, 13, 21, 32, 33, 38, 39 and 48 it was 215–225 frames later. The ledger follows the whole interval, even when a level window delays a callback. Case 39 also needs the second fusion owner's delayed credit.
- Cases 43, 52, 53, 54 and 55 have different transitions. In 52, the type 60 and 61 pair becomes one type 61 at run 19 frame 68,425. The timer events in 53 and 55 remove the copies at 73,930 and 84,658, in scripts 462 and 463. Neither pays kill XP. Case 54 pays 472,530 XP for two Shadow Colossi without a boss callback.
- The remaining **eleven targets** are three flight contacts, seven barrier openings, and the postgame jump to 312. The first two groups were tested from controller-earned positions with in-memory bookmarks. This observer mode suppresses the frame log. The script checks the live callback and its consequence before returning to the bookmark.
- No added fight, duplicate reward or scripted HP reduction was needed.

## Why case 43 advances at full enemy HP

Type 119 in 20-7 has no placement defeat handler. The installed AI graph connects states 671, 676 and 681 to the event headers of scripts 474, 475 and 476. The check follows those references and compares them with the live game. Frame numbers are from run 19.

| Frame | Observed state |
| ---: | --- |
| 4,408 | Goku has 4,442 HP. Type 119 has 125,000 HP. Vegeta 137 is also present. |
| 6,820 | Script 474 begins with Goku at 2,067 HP. |
| 8,027 | Script 475 begins with Goku at 1,569 HP. |
| 9,441–9,443 | Type 119 has stayed at 125,000 HP every frame. It disappears at 9,442. Script 476 starts at 9,443 and Goku's XP moves from 23,486,159 to 23,604,899. |
| 11,541–11,543 | Vegito becomes active. Type 120 replaces the previous encounter. |
| 12,175–12,622 | Vegito fights 120. Script 477 begins without another XP grant. |

A separate defeat branch reached zero player HP at 7,370 and the title at 7,855. This is a dangerous scripted fight. Enemy HP alone cannot indicate completion.

## Alternate routes and interactions

- **Both orders in 7-6.** The original order defeats 111 for 450 XP then 148 for 400. The other order invokes 309 at 251,768 after Yamu 147 for 350, replaces 111 with 112 and invokes 308 at 252,008 for 500. Both give Gohan 850 total. The second order retains both flags 52 and 53 without a second payment.
- **Both leaders in 6-9.** Switching at the pad before the flight produces Goten 39 instead of Trunks 130. Script 226 starts at 5,700. Trunks earns 11,500 and reaches 6-7 with flag 130.
- **Indirect spawns.** At run 1 frame 44,995, run 13 frame 304,156 and run 19 frame 12,400, the respective owners and types 146, 56 and 13 coexist. A separate impact recording replayed the same Janemba inputs with a byte-identical ordinary trace. The first hand marked contact at 302,538, the tenth at 303,051.
- **Shadow Colossi.** The main run covers 20-3 and the pair in 20-4. The earned museum run supplies 12-13, 15-10, 15-15, 15-22 and 15-32. A detour from its frame 91,593 enters 15-27 at 91,717 with flag 180 set. These nine slots require 149 or 180.
- **Flight contacts.** Starting from run 2 frame 137,620, the three contacts triggered handlers ending in D04 at 138,240, D68 at 138,720 and E1C at 138,292. Each entered event 509 and set its own previously clear flag, respectively 393, 394 and 396.
- **Barriers.** From run 19 each pair tried to cross without hitting the blocker and repeated with punches. The same final 96 directional ticks failed before and crossed after in all seven pairs. Each distinct inline callback also calls the installed area's opening routine.
- **Ending.** Using the earned run 19 final slot, events 190, 311 and 312 appeared at 2,914, 9,309 and 13,323. The game returned to title. No type 132 appeared during that sequence. Counting 312 as a playable Uub victory would be incorrect.

| Room | Start frame | Direction | Callback suffix | Final coordinate closed → open |
| --- | ---: | --- | --- | --- |
| 21-4 | 17,460 | Left | D77C | x 88 → 48 |
| 21-6 | 18,528 | Up | D8CC | y 193 → 73 |
| 21-6 | 19,260 | Right | D894 | x 144 → 191 |
| 21-8 | 32,453 | Down | D9AC | y 112 → 216 |
| 21-8 | 32,609 | Down | D9E4 | y 119 → 224 |
| 21-13 | 33,354 | Up | DC0C | y 192 → 160 |
| 21-13 | 33,553 | Down | DC40 | y 176 → 224 |

## Reproduction

Use the verified 35-run reference, the recorded R4 museum folder and a local Windows test observer with hand impact logging. Use new private destinations. A fresh observer must reproduce the same ordinary trace for the two Janemba branches.

```powershell
$src = @('--root', 'checks/r5/native51', '--museum', 'checks/museumR4/confirmed/first/museum')
$exe = 'checks/observer.exe'
python -B tests/r5_ledger_play.py @src --exe $exe --out checks/r5/extra
python -B tests/r5_ledger_play.py @src --exe $exe --out checks/r5/hand --hand-only
python -B tests/r5_ledger.py @src --supp checks/r5/extra --hand checks/r5/hand --out checks/r5/ledger.json
```
