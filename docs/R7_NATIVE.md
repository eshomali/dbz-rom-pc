# R7 · Buu’s Fury side quests and the ending

The first R4 collection started in **Free travel**, after defeating Kid Buu and before the credits. [The new route](../tests/r7_native_credits.py) went directly from that earned save to the party, accepted the invitation, watched the ending and continued from the **Epilogue**. It earned all 40 exhibits after the credits. Separate controller branches checked the one-way chest, other optional equipment, trade refusals and what happens on return visits.

## Collection from the Epilogue

| Windows observer run | Frames | Result |
| --- | ---: | --- |
| Party and credits | 24,059 | Event 190 led to the title. West City saved with `iii.credits` and no exhibits. |
| Cold Continue | 1,741 | Changed from Goku to Goten, flew to the pyramid and saved with no exhibits. |
| Cold Continue and collection | 248,235 | Obtained items 43–82 at all 40 expected sources. The last arrived at frame 229,354. Each donation removed one item and set its display flag. The last handoff at 246,159 taught skill 12. All 42 flags persisted. |
| Gallery visits after reload | 6,060 and 12,244 | All 15 museum and 25 cafe titles and descriptions worked. The items stayed out of the bag. |
| Two further reloads | 3,215 and 3,470 | Goku and Vegeta could each lead the dance and fly as Gogeta. A separate character swap confirmed skill 12 exactly once per partner. |

The credited return slot hashes to `234abd430fbb515bc9b66338aef38c16b824e751cad97331a6a518f3644ff3de`. The final West City slot hashes to `2cb770e677aa2343962c2c18dd8b0a0dc44313a4137838dd81f0f2e9cf9c2b11`. The observer saved a full frame trace of each of these runs. [The earlier museum checks](R7_MUSEUM.md) cover the reverse donation order, a partial gallery save, shop shortfalls, three missed drops and viewer compatibility. That reverse order used Free travel.

The `--release` check copied just the original pre-party slot into an empty Windows profile. It replayed 274,035 inputs in three processes, loading the preceding release save each time. The ending, pyramid return and completed collection saves each matched the observer byte for byte. The gallery, lesson and flight details above use observer traces. The release executable had SHA-256 `dc5ad08a185a1e81bcfa2fe898cfbe54dc554b50f20911f239d029fbb37bbfca`.

## Two repairs for Trilogy

* **Yajirobe's supply.** Event 230 used to advance the four-bit claim count even when he said he had nothing. Repeated requests took the counter from nine to fifteen without a reward. [The stock script correction](../engine/crates/wf-app/src/story/economy.rs) advances it only for positive availability. Early play exhausted the first two chapter allocations and repeated three empty visits. In each late route, eight more successful requests brought the counter to nine and three empty requests left the inventory, flags and wallet unchanged. The opening gift is separate. An old save with an inflated count has no receipt identifying which visits failed, so this change leaves old counts intact.
* **Super Gloves.** The south exit from 6-20 is one-way. [The warning](../engine/crates/wf-app/src/legacy.rs) appears near the exit while the player can still turn around. Taking the west chest gives gear 63 and sets flag 198. If missed, speak to Dende at the Lookout after defeating Kid Buu. The original chest and Dende share that flag. Dende asks first and defaults to No. A prior claim, including a pair later sold, prevents another grant. The ending never requires a claim.

[The chapter test](../tests/r7_native_chapter.py) reached the warning with Gotenks. The rendered 240 × 160 frame showed both lines at frame 17,670. Taking the exit without the chest led to 6-16 with neither item nor flag. The alternative crossed both gaps, took the gloves, tried again, returned to the exit without the banner and left with exactly one pair. The [overlay condition](../engine/crates/wf-app/src/story.rs) permits the draw outside the lab only for the active Trilogy chapter here. Classic lacks the required Trilogy data. The [event adapter](../engine/crates/wf-app/src/story/economy.rs) also skips Classic and overrides of either the chest or Dende. Classic exclusion rests on those guards and the script tests.

A separate R6 Epilogue save with no gloves flew from West City to the Lookout. Declining preserved the offer. Accepting changed the gear list by exactly one pair and set only flag 198. Talking again restored Dende's ordinary dialogue. A pad save and fresh process retained the pair, the flag, the credits and ordinary dialogue. Goku could then take exhibit 76, enter Other World through the northwest hall and reach all eight tested branches there.

## Forty optional branches

[The native interaction suite](../tests/r7_native.py) replayed the same 40 branches from Free travel and from the genuine credited return slot. This is a count of test branches. Several include multiple acquisitions. The suite uses temporary bookmarks of controller-earned positions to try alternatives, records the inputs and restores the prior position before continuing the original route. It never writes inventory, moves the player by script or supplies flags.

| Branches | Observed |
| --- | --- |
| Steak, lighthouse and ninja trades | Declined the steak and each of the six lighthouse and six bandana exchanges before accepting. Each accepted trade consumed its required item. Final repeat visits paid nothing, including with bandanas left. |
| Fishing and Yajirobe | Declined Korin, backed out of the fish list, traded small fish, large fish and a red snapper, then tried a missing snapper. The delayed snapper paid Holy Water. The collection timing awarded exhibit 80. The bean counter checks ran separately. |
| School and airship | Declined the school race, then ran it twice in 941 ticks each. Only the first win gave shoes. Returning down the Warlord lift left item 58 and flag 151 set with the return trigger gone. |
| Floor pickups | Returned to the positions of 77 on the summit and 79 in the forest. Each stayed at one copy and the floor list was empty. |
| Capsule Corp. | Mrs. Brief took dirty gear 1, withheld the reward on immediate repeat, and returned clean gear 9 after leaving and coming back. A further visit gave a cookie. Dr. Brief's Scouter upgrade set 153 only once. |
| Treasure and key | Tested all four pyramid chests, both desert routes, both remote summit chests, East District gear and the key and locked chest, both forest routes including Vegeta's level-120 gate, and the Power Pole. Repeat checks left the reward state unchanged. |
| Other World | Dabura's gift in Heaven, all three HFIL chests including the remote switch, both Grand Kai weights, the office, mansion and Cave of the Ancients were reachable. On returning to the training ground the weight chest triggers were absent. |
| Other exhibits | Repeated the search or talk input at the summit, city, lab, Hercule chest, coast, forest, home, sword, district and Lookout. No extra awards appeared. |

## Equipment inventory and remaining boundaries

[The R6 reference audit](R6_ITEMS.md) found 156 linked gear IDs, four empty slots and two excluded definitions. Its direct equipment grants cover 30 distinct IDs. The fixed grants outside laundry and prototype exchanges span **18 events for 17 IDs**. All 18 gave the expected gear during these controller tests.

| Source events | Equipment IDs in order |
| --- | --- |
| 82, 83, 99, 115 | 49, 83, 5, 8 |
| 236, 315, 316, 370, 371 | 63, 141, 15, 20, 18 |
| 423, 425, 426, 432, 433 | 21, 142, 146, 147, 61 |
| 440, 441, 442, 490 | 141, 93, 143, 41 |

The Cotton Gi in event 99 was collected during the original story segment. The chest in event 236 used its original chapter and the Dende alternative. The other fixed rewards were exercised after the credits. The two routes to equipment 141 are distinct.

## All ten laundry recipes and three prototypes

[Six controller recordings](../tests/r7_native_recipes.py) start separately from the same credited pyramid return slot. Gear 1 was already in the bag. The other twelve required items came from enemies during these trips. The player returned to Capsule Corp. by ordinary travel each time. The six recordings total **1,851,695 frames** and include 18 exchanges covering all 13 recipes. A repeated recipe on another trip counts once toward coverage.

| Trip | Map and recipe ingredients picked up | Mrs. Brief, event 185 | Dr. Brief, event 199 | Frames |
| --- | --- | --- | --- | ---: |
| `81wash` | 10-31 gave 81 | 1 → 9, 81 → 108 | | 35,701 |
| `104tech` | 10-4 gave 114, 80, 47 and 4 | | 4 → 33, 47 → 70, 80 → 105 | 173,005 |
| `14tech` | 14-2 gave 47, 114 and 3 | 3 → 30, 1 → 9, 114 → 159 | 47 → 70 | 143,479 |
| `18wash` | 18-3 gave 46 and 79 | 1 → 9, 46 → 64, 79 → 98 | | 384,648 |
| `9wash` | 9-2 gave 45, 113 and 78 | 1 → 9, 45 → 54, 78 → 87, 113 → 134 | | 392,810 |
| `2wash` | 18-6 gave 2 | 2 → 17, 1 → 9 | | 722,052 |

The verifier checks each recorded frame against the buttons held. It requires one item removed at the right desk, the matching pending flags, the ready flag after leaving for room 4-21, one correct output on returning and cleared flags afterward. Dr. Brief also requires Scouter flag 153. A separate trace review of `104tech` found that asking again immediately after depositing each of 4, 47 and 80 reached event 199, node 25 with no early award. Asking after the final collection reached node 2 with no duplicate. In `14tech`, asking again after handing over 3 reached event 185, node 76 without an early award.

The longest trip picked up gear 2 at frame 698,527, crossed the east passage of HFIL 18-5 on the way out, deposited the item at 720,138 and received gear 17 at 720,837. This includes the approach and repeated fights. It is a single route measurement and gives no estimate of average drop time.

All six trips passed a second playback on the [final R7 observer](R7.md). After each last exchange the player walked back to the West City pad and saved. A fresh process continued that slot. The equipment counts matched the inventory after hand-in for all six saves and all six reloads, including 17 and 9 on the longest trip. The original credited slot stayed unchanged.

Together the fixed rewards and conversions cover all 30 directly granted gear IDs. The R6 shop and enemy source inventory does not demonstrate that every gear definition has been purchased, dropped, equipped and reloaded. The branches check repeat interactions and specific permanent changes. They do not individually save and reload at every chest, test every dialogue permutation or revisit every closed story map. These are targeted Windows controller runs. The uninterrupted trilogy runs and human play review remain separate.

## Reproduction

Use a private Windows observer with the existing local assets and earned R4 and R6 recordings. The credits, chapter and 40-branch checks used observer SHA-256 `352a912943dfdb663a7987d40b7ab161f2c7624ca8aa693a9b368da92b2e1b7d`. Set `$credited` to the private output directory printed by the first command.

~~~powershell
$exe = 'checks/r7close/verify2.exe'
$r4 = 'checks/museumR4/rechecked/first'
python -B -u tests/r7_native_credits.py $r4 --exe $exe --release
python -B -u tests/r7_native.py "$r4/museum" --exe $exe
python -B -u tests/r7_native.py "$r4/museum" --exe $exe --epilogue $credited
python -B -u tests/r7_native_chapter.py checks/r6close/tmp68oos5wr "$r4/museum" --exe $exe
python -B -u tests/r7_native_recipes.py $credited checks/r7/native/loot --exe $exe
python -B -u tests/r7_gear_continue.py $recipeTraces --exe $observer
~~~

The recipe run uses the same observer and six private button files named for the trips above. Replace its `--exe $exe` with `--review <trace-directory>` to check an existing full set of recordings. Fresh runs write about 3.5 GB under the private controls directory.

Give the [Continue check](../tests/r7_gear_continue.py) the six-trip directory printed by the recipe test as `$recipeTraces`. For `$observer`, use the test executable from the current Windows build. Each run starts at the credited pyramid, replays the route, walks to the West City save pad and starts a new process to check the equipment.

The two branch suites produce private summaries and controller inputs. The chapter suite also captures the warning, its absence and Dende’s offer. Keep saves, binaries, imported content, captures and logs under the ignored local directories.
