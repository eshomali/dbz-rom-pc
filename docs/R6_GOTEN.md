# R6 · Goten in Pilaf’s Castle and on the airship

These are **two independent branches** of the earned Windows campaign. The airship branch uses the original run’s 12-1 pad. The shorter castle exit was not used to create that pad. Both use the Windows input observer, ordinary movement, inventory and save controls. The original route and all saves stay private.

The installed Windows release also replayed the 5,236 castle frames and 17,601 airship frames. The saves in 10-1 and 12-27 matched the observer byte for byte.

## Where the retries came from

In the linked 010 recording Goten died six times on the castle return and four times on the airship. The rooms below are where HP reached zero. Earlier damage matters. The first airship attempt entered 12-9 with 720 HP and left it with 297. By 12-19 Goten had only 37 HP. Fighting every opponent and attempting the entire trip without supplies was expensive.

| Route | Original defeat rooms in order | Levels | Alternative |
| --- | --- | --- | --- |
| Castle | 10-4, 10-27, 10-3, 10-30, 10-4, 10-27 | 104 to 109 | Level 104, exit to 10-1 and save |
| Airship | 12-19, 12-16, 12-23, 12-13 | 110 | Level 110, save in 12-27, defeat the Warlord and collect the Dragon Ball |

## Castle return

Leave 10-30 to the right without going back into the guardian room. Fight the two enemies in 10-28 first. They can hold Goten in place if he tries to walk through them. Clear the three in 10-27, then head south through 21, 20, 15, 14, 12 and 5. Go left at the bottom of 4, right from the lower exit of 3, then south through 2 to the 10-1 save pad.

Goten started with 789 HP and 779,925 XP. The five wins earned 8,375 XP. He entered room 4 with 333 HP and room 3 with 243. He saved with 171 HP and 788,300 XP in 5,236 frames. He used no consumables, switches, extra training or rests.

## Airship

The 12-1 save had 827 of 922 HP, 607 EP, 1,190,660 XP and 23,110 Z. Its only supplies were three Dragon Balls. A direct run without food passed the four previous defeat rooms and then lost in 12-26. A separate test of reserve recovery to full health also lost there. Neither establishes that food is mandatory.

1. Fly to the shop in 7-2 and buy four Onigiri for 4,000 Z in total. Return to the airship with 19,110 Z. This branch made no other purchases.
2. Double tap and hold the travel direction on straight decks. Keep moving through the crowded passages and use the stairs. Avoid stopping to clear enemies on the way to the boss.
3. Eat one Onigiri in the empty room 12-14 and three in 12-24. They restored 200 HP each. Cross the narrow central passage in 12-26, take the upper-right door, then save in 12-27 before climbing to the Warlord.
4. Close the gap to the Warlord and use melee. Finish the dialogue. The win must set flags 95 and 116, give Dragon Ball item 30 exactly once and add 21,275 XP.

| Room | HP at entry | Lowest HP |
| --- | ---: | ---: |
| 12-13 | 606 | 474 |
| 12-16 | 651 | 615 |
| 12-19 | 615 | 483 |
| 12-23 | 428 | 306 |
| 12-26 | 906 | 141 |
| 12-28 | 141 | 96 |

Goten earned no XP until the boss. The branch took 17,601 frames. He finished at 110 with 1,211,935 XP and 96 HP. The original recording entered this boss at 120 after repeated training in 12-2. The lower-level branch establishes an alternative for this earned wallet and build. It has a narrow margin, particularly in 12-26. In another controller test, a different approach to that passage left 475 HP for the boss after healing with the same four items. That pilot purchased six and kept two. Neither trial establishes a first-time player’s success rate, a minimum price or a guaranteed safe route.

## Keeping the original training and skipping the purchases

On the current Windows campaign’s 010 recording, the shop sold two Onigiri at frames 255,191 and 255,234. Both stayed in the bag through the Warlord. I replaced the two A holds at 255,188–190 and 255,231–233 with neutral input. Both replays left the shop at 255,282. The alternative kept 23,110 Z there, trained to 120 along the same route and defeated the Warlord without purchasing food.

Across **505,000 frames**, the only differences in the observed fields were those button presses and releases, the Onigiri count and the wallet. Both branches reached 2,303,435 XP at 502,151, received Dragon Ball item 30 at 502,580 and set flags 116 and 95 by 502,858. At 505,000 the no-purchase wallet held 35,935 Z against 33,935 Z. This comparison retains the original retries, training and rests. The lower-level shopping branch above answers a separate question about avoiding that training.

## Reproduction

Use the earned 009 pad and the private 010 input directory. The verifier checks the seed and input digests, replays the original first 216,000 frames to reproduce the 12-1 pad, and checks that pad’s digest before testing the two branches. A previously earned matching pad can be supplied with `--airship` in place of `--recording`.

```powershell
python -B tests/r6_goten.py $pad009 --recording $run010 --exe checks/r6/v6.exe
```

To reproduce the no-purchase comparison alone, use the current campaign’s matching 010 directory, including its start, controls and trace.

```powershell
python -B tests/r6_goten.py $pad009 --no-buy $current010 --exe checks/r6/v6.exe
```

[The regression](../tests/r6_goten.py) checks the room order, Goten’s continuous leadership, HP, XP and purchase effects, saves, and Warlord rewards. It rejects any KO or title return during either alternative. The baseline contains normal recoveries. Output goes to a new private directory under `checks/r6close/goten`. See [R5 encounter windows](R5_NATIVE.md) and [the earned wall register](R2_EARNED.md) for the earlier route’s context.
