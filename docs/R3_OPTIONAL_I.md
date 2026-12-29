# Legacy I optional quests on the original cartridge

Run the [optional quest checks](../tests/source_optional_one.py) from the project root with the standalone US image and a local mGBA libretro core.

```powershell
python -B -m tests.source_optional_one $legacyI
```

Use `--core` to select another local copy of the core. Keep the optional `--details` output private.

The test plays from power-on to the house door and restores that in-memory snapshot before each of four cases. A temporary warp in emulator memory shortens travel. The game handles movement, dialogue, item pickup, quest flags, skill selection and rewards. These tests never write inventory, player stats, task bits, quest bits or skill flags. They use no campaign save.

## Egg delivery, q06

Before the pickup, sprite 82 uses conversation 62 at entry 0, then 6. Both visits leave XP and quest progress unchanged. Collecting item 26 at (928, 24) sets task 11 and adds one egg. Returning to the receiver and walking away keeps the egg and gives no XP.

Speaking to the receiver then selects entry 8. The conversation ends before payment. Task 12 and q06 complete, the egg count drops to zero and the player gains 350 XP. Another visit selects entry 10. Pressing the action button at the original pickup site again gives no egg or XP.

## Room 5 meetings, q14 and q15

The two tests reverse the order of the meetings. The player walks between the characters. Sprite 108 uses conversation 79 at 0 then 10. Sprite 83 uses 63 at 0 then 7. Each initial conversation completes its own task and quest before the 500 XP payment. Repeats give zero XP. Both orders finish at 1,000 XP.

## Solar Flare, q71

The last staged point is outside the room 5 doorway. The original exit leads to room 6 at (80, 136). Walking north at X136 stops at Y64. The left shoulder button still selects only skill 0. Walking away and returning causes no reward.

Flying north for four movement frames reaches Y56. On the next frame the game sets task 111 and q71, changes the skill mask from 1 to 5 and starts conversation 78 at entry 28. Flying back through the same trigger does not restart the lesson. After landing, two presses of the left shoulder button select skill 2 and then 0. XP stays at zero.

These checks establish the specified cartridge interactions and selection of the learned skill. They do not test combat use of the skill, cancellation during dialogue, every approach to the trigger or a continuous route between areas. The [Windows comparison](R3_I.md) tracks adapted rewards separately.
