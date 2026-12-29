# R4 · Campaign cast checks from sheet 228 onward

This pass covers the 18 actions marked open in the original Cast review on sheets 228 and later. The paired observer runs from six earned Story slots. It accepts only buttons after loading the slot. The report separates campaign exclusions from observations in Battle mode.

## Reproduction

~~~powershell
python -B tests/r4_cast_b.py
python -B -m unittest tests.test_r4_cast_b
~~~

The private inputs are the original motion review, inventory, verified fixtures under checks/r4close/stable, mounted base and the actions5 test binary under checks/r4next. Three run023 travel prefixes come from the earlier local cast pilots for the cave, War Machine room and Shogun route. The script checks their starting slots and the exact input prefix digests before using them. The rest of each pilot is discarded. Use --pilots to specify the pilot directory and --out for an independent replay in a fresh directory under checks.

The default output is checks/r4finish/cast_b/report.json. The paired directories contain both runs, their input plans, retained images, pixel counts and results. Existing paired runs are verified against the expected branch plan, starting slot, binary, input stream and inventory. Only matching positive images can establish a visible action. Idle waiting, an actor appearing offscreen or a failed approach cannot establish an exclusion.

## Story observations

| Sheet and raw | Slot | Controller result |
| --- | --- | --- |
| 231 / 8 | 020 | Facing the Shadow Colossus, cycle off Instant Transmission and charge in its beam line. It blocks. |
| 231 / 10 | 020 | Switch to Kid Trunks in 20-1, punch through the rolling opponent in 20-2, then use Burning Attack in 20-3. |
| 232 / 5 | 023 | Approach the Shadow Warrior from below and guard during its attack. |
| 234 / 6 and 8 | 011 | Delay the first punch near one Shinobi, then in a separate branch punch near the other. The branches show its second melee strike and guard. |
| 247 / 19 | 017 | Approach the Super Majin Soldier and charge in line to provoke its dodge. |
| 263 / 19 | 023 | Back away from the Ultra Bio Mech to let it use its grapple. |
| 267 / 10 | 010 | Alternate left and right to escape VampireGrab. Fire after the graphic changes to the bat. Waiting through the full grab leaves the player unable to attack. |
| 282 / 19 | 023 | Step down into the War Machine’s line of fire and wait for its shot. |
| 292 / 10 | 001 | Pause during the Yakon fight, then use a nonlethal ranged hit on a summoned Mini-Yakon. |

The two Shadow Colossus probes branch independently from the same earned slot. Ordinary melee damage on this enemy need not select hurt. Hit state 5 dispatches attack subtype 10 to state 6, which uses StunHold. Kid Trunks’s Burning Attack supplies that subtype. In the recorded route, nine timed punch presses in the previous room let level 111 Trunks reach the encounter with 278 HP. Separate Battle observations take precedence over campaign-only exclusions in the combined review.

## Selector checks

* **Ronin, Samurai and Shogun walk** each share the same AI node vocabulary including their hit and reaction graphs. All 21, 41 and 63 respective placements specify stand only. RunMotionController has no walk path here. LungeStep holds the first cel of raw 5 and moves the enemy directly. A movement delta is insufficient evidence for raw 2.
* **Super Shield Soldier hurt** depends on which graphic is active. The initial type 125 graphic is 257, sheet 248. While protected, the hit handler at 0x1ED increments its counter on melee and redirects to 0x1E6. The Sequence handler runs all its children, so even a provisional transition in the first child is followed by that redirect. RaiseShield and ShieldBreak switch graphics to sheets 169 and 247 respectively before entering states that allow recoil. LowerShield returns to the protected graph. The old displayed cel cached by shield_gfx is cleared when an animation is set. A hurt pose on the replacement graphic does not establish hurt on 248.
* **Uub dash, ki blast, guard and victory** have no selectors in the ending scene. Room 7-6 disables enemy list 1 slot 10 at load. Event 311 creates actor 273 and jumps to event 312 without requesting the enemy slot. The actor’s state commands use IDs 0, 4–6, 9, 12 and 16. Walk commands use state 1 and glides retain the animation. Event 311 assigns the guard command to the player. The independent type 132 AI can block in Battle. The [Dojo test](R4_FINISH.md) also covers Uub as a player. These exclusions apply only to Story.

These checks use the installed AI state tables, actor placements and scenes together with the Windows implementations in nodes.rs, enemy.rs, scene.rs, player.rs and wf-script-core/src/natives.rs. They apply only to this mounted campaign. The tests keep previously unmatched actions open when an unreviewed selector appears.
