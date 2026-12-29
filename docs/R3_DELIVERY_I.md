# R3 · Legacy I delivery and defeat controls

[The delivery test](../tests/source_delivery_one.py) checks what happens when
the last prerequisite of q11, q19, q44 or q48 is met in the standalone US
game. These are **staged cartridge branches**. See [the story
comparison](R3_I.md) for the Windows routes and the original input-only
opening.

Run from the project root with `$legacyI` set to the private image.

```powershell
python -B -m tests.source_delivery_one $legacyI
```

Use `--core` to select a local mGBA libretro core outside the default tools
folder. To keep a private per-branch report, run the following commands.

```powershell
New-Item -ItemType Directory -Force -Path checks/r3j | Out-Null
python -B -m tests.source_delivery_one $legacyI --details | Set-Content -Encoding ascii checks/r3j/legacy-I-delivery.json
```

## What was staged

The test boots the game and plays 4,271 frames to the house door. Each case
starts from that same in-memory snapshot. The [cast harness](R3_CAST_I.md)
provides a temporary warp in emulator work RAM. Here it also chooses the
arrival coordinates near each interaction. Returning to the same room uses
an intermediate trip through area 8. The cartridge retains quest progress,
inventory and experience between trips. Ordinary buttons trigger the
pickups, conversations, deliveries, attacks and payouts.

The six combat cases additionally set the active player's experience to
500,000 immediately before an ordinary q18 hand-in. The original game
processes the 400 XP reward and raises the fighter to 9,000 HP. This
provides a strong enough player for a single hit on each full-health
opponent. The tests never set quest bits, inventory, enemy health or
payouts. They use no battery save or native profile.

## Results

All 86 cases passed 629 checks of task bits, quest bits, XP and the first
23 inventory counts. The test also checks selected live text pointers
during interactions and repeats. Room numbers, item numbers and bit
numbers below refer to the original cartridge.

| Group | Cases | Observations |
| --- | --- | --- |
| q11, bridge | 16 | All six orders of picking up items 5, 6 and 7, plus the ten empty or partial ordered selections. The game used the lowest available item first. Each placement triggered its own q08, q09 or q10 and its matching parent task. A partial bridge never paid. Finishing the third section triggered q11, conversation 59 at entry 5, item 11 and 350 XP. Walking forward to speak again selected entry 10 without a second payment. |
| q19, escort and delivery | 10 | Each of the five q17 pickups (items 0–4) worked independently, both before and after the q04–05 escort. Each pickup set its own task bit (28–32). Sprite 8 took the selected item and q18 paid 400 XP. The escort paid 500 XP. Only the second event completed q19, at 900 total XP. Speaking again selected conversation 8 at entry 28 and gave no additional reward. |
| q19, several items held | 52 | After the escort, each of the 26 possible sets of two to five eligible items was collected in both ascending and descending order. Sprite 8 took the lowest-numbered item present, left the others in inventory and paid 400 XP once. Returning with the remaining items triggered entry 28 without another deduction or payout. Only picking up all five completed q17. |
| q44, two deliveries | 2 | Escort q40–41 supplied item 21. Area 17 supplied item 22. With both held, sprite 13 took 21 first and paid 1,500 XP through q42. Giving 22 through q43 added one item 19. Delivering 22 before the escort reversed the completion order. Each item set only its own parent task. Both orders completed q44 once. Speaking again selected entry 0 and changed neither reward. |
| q48, three defeats | 6 | All six orders of defeating sprites 86, 87 and 88 in area 17. Each enemy started at 7,000 HP and paid 1,000 XP. The first two stayed absent on the next arrivals. The last defeat completed q48 for another 1,500 XP, giving 4,500 XP over the three fights. A new visit selected conversation 17 at entry 2 with no additional reward. |

The tests isolate delivery order, selected dialogue branches, prerequisite
bits and rewards. The temporary warps bypass travel, and the combat cases
skip the normal level curve. They give no estimate of route difficulty,
ordinary travel time or Windows encounter balance. The multi-item checks
hold escort progress constant and reverse pickup order for each set. They
cover every set of eligible items without playing every permutation.
