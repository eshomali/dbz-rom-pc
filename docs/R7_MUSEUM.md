# R7 · Buu's Fury museum

The Windows Story observer ran two collection routes from an earned Free travel save between the final battle and the party. Both accepted all 40 exhibits and taught Fusion Dance once. For all three purchasable exhibits, the shop refused a wallet one Z short, accepted exact payment and removed the purchased exhibit from stock. Missed floor drops in the desert, on the train and in Pilaf’s Castle could be recovered by returning. A [separate run](R7_NATIVE.md) played through the party and credits before collecting the first exhibit.

## What was played

[The R4 collection log](R4_MUSEUM.md) describes each source and the separate flight rendering checks. The [R7 controller test](../tests/r7_museum.py) checks the original save and five input recordings by SHA-256. The save is the result of run 021 with zero exhibits, zero museum flags and no Fusion Dance for Goku. Each branch runs the native Windows game in its own private profile. Input consists of game buttons, including walking, flying, fighting, choosing dialogue, shopping and saving on the West City pad. No slot, wallet, inventory or quest flag is edited.

Each route replayed the actual acquisition of items 43–82 before any handoff. The [collection verifier](../tools/audit/r4_natural.py) checked exactly one gain per item at its expected map, the 941-tick school win, one removal per donation at the correct curator and all flag transitions. The pickup maps and frames matched across both routes. Event 389 granted item 58 directly after the airship boss fell in 12-28. It has no loose floor item to leave behind.

| Route | Observed outcome |
| --- | --- |
| Hercule Cafe first | In 248,235 frames, event 170 took 25 exhibits, then event 189 took 15. The final handoff of item 82 added skill 12 at frame 246,159. The saved slot matched R4 byte for byte. |
| Z-Fighter Museum first | Event 189 took 15. Asking again changed neither items nor flags. At the save pad the player held items 43–67 and flags 242–257 were set. Neither Goku nor Vegeta had the new lesson after a fresh Continue. |
| Resume and finish at the cafe | After 24 more handoffs the player still held item 67 and Goku lacked the lesson. Handing it in at frame 6,010 of the resumed run added skill 12. Another conversation left one copy. The player saved again after returning to West City. |
| Reload both complete slots | Each kept all 42 flags, including 241 and 257, with no exhibits left in inventory. The viewer events reached all 25 cafe and 15 museum title and description pairs. Each partner held skill 12 exactly once and could lead the dance independently, fuse into form 41 and fly on the world map in action 17. |

The partial slot’s SHA-256 is `b3db23cc25945d93a7c592d394c7427ec5f9164a8b4909ba03f817f452a8b68d`. The cafe-first and museum-first final slots hash to `4298eed5ab091d3d192dd6682afc463975b97904e71622e3a5e9c38b5d937eba` and `6278e9d1fdf36d947c0e21c13b802db4bf62f7955714b8c062aee3ea7d1e5933` respectively. Different routes spend different amounts of time in play.

## Item 70 and the two import paths

Room 4-26 has two sword display records at list 0, indices 0 and 15. Both use flag 244, the same rectangle, facing up, A and the same script. [The trigger scan](../engine/crates/wf-core/src/field.rs) stops on the first match. With both active in the installed pack, presses at (49, 90) and (49, 88) each produced one event 520 title and description cycle at nodes 9 and 10. They cannot select distinct records by position.

The optional `--isolate` check changes the first record’s condition in a disposable content copy so only index 15 is active. Both button presses on the same earned slot produced a byte-identical 2,390-frame state trace. The installed map hash stayed unchanged. This independently exercises index 15 in a controlled copy. The two ordinary presses alone prove the player-facing outcome.

[The import comparison](../tests/r7_museum_fresh.py) checks that the old two-node viewer events 519 and 520 are the only changes across 522 events and that inline scripts match. A separate temporary content copy uses the full freshly extracted scripts directory with 77 and 47 viewer nodes. It loads the same partial save, finishes the cafe and reloads to visit all 40 displays. The 8,656-frame handoff run and the 12,244- and 6,060-frame gallery runs matched the compatibility path’s state traces and saved bytes. The comparison holds other assets fixed. Full clean-install validation belongs to R9.

## Shop boundaries and missed drops

[The shop test](../tests/r7_museum_shop.py) starts each run from the same earned save. At the West City shop the wallet held 128,595 Z. One purchase at 6,545 Z left 122,050. Buying two copies instead and reselling both at 3,272 Z each left 122,049. Identical baskets per pair reached these balances through the shop menus.

| Exhibit | Room | Insufficient balance | Exact payment |
| --- | --- | ---: | ---: |
| 50 | 0-92 | 29,999 | 30,000 |
| 66 | 7-2 | 24,999 | 25,000 |
| 67 | 7-2 | 49,999 | 50,000 |

For each shortfall, pressing A twice left the offer, wallet, equipment, supplies and flags intact. Exact payment left zero Z and one copy of the exhibit. The offer disappeared and a second press did not duplicate the reward.

[The drop test](../tests/r7_museum_drops.py) checks inventory and the live floor list on departure, re-entry, recovery and repeat visits.

| Exhibit | Recovery and repeat |
| --- | --- |
| 69 | Goten left the object in 11-9 twice, returning through 11-10. The third break produced a collectible replacement. After pickup another visit and the same attacks yielded no duplicate. |
| 78 | A train boss rematch in 11-24 replaced the missed drop. A third win paid normal combat XP with no second exhibit. |
| 82 | After beating both guardians in 10-31, Goku left the map item behind and returned through 10-30. A second clear replaced the drop, which event 367 collected. A third clear produced no duplicate. |

## Reproduction

Use the local Windows test executable and private R4 recordings. Set `$collection` to the private directory printed by the first command. Use the same executable throughout. The old installed pack and the private script extraction must both be present to compare imports.

~~~powershell
python -B -u tests/r7_museum.py checks/museumR4/rechecked/first --exe checks/r6close/return.exe --isolate
python -B -u tests/r7_museum_shop.py checks/museumR4/rechecked/first/museum --exe checks/r6close/return.exe
python -B -u tests/r7_museum_drops.py checks/museumR4/rechecked/first/museum --exe checks/r6close/return.exe
python -B -u tests/r7_museum_fresh.py $collection checks/phase8g/script-review/base/scripts --exe checks/r6close/return.exe
~~~

Each test writes its summary and private traces under `checks/r7/museum`. Keep all saves, recordings, imported content, executables and generated logs local. This evidence covers the postgame collection, both donation orders, reloads, duplicate handoffs, the three purchases and recoverable floor drops. It does not cover every optional trade refusal, every possible return to a unique source, unrelated chapter-specific secrets or the uninterrupted trilogy routes planned for 8H.
