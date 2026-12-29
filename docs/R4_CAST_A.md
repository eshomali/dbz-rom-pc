# R4 cast checks in the campaign

This group covers 19 open animations on 16 sheets. Nine private controller replays
include fourteen branches and 462,537 simulated frames per pass. Two cold passes used
the same starting saves, inputs, installed assets and Windows observer. The audit
compares the plans, terminal results, selector logs, drawn samples and retained
framebuffers. For the first positive sample on each track it joins the AI event by
branch, tick, enemy type, sheet and raw animation. A requested pose alone earns no
credit. The table reports the first positive pixel sample in the chosen branch.

| Campaign check | Sheet and raw | Room | Tick | AI state |
| --- | --- | --- | ---: | ---: |
| Annihilator melee | 8 / 5 | 8-14 | 5788 | 137 |
| Broly rock stun | 29 / 21 | 15-32 | 65982 | 62 |
| Bruiser stun | 30 / 10 | 15-21 | 34790 | 6 |
| Ion Cannon hit | 136 / 10 | 10-20 | 4393 | 326 |
| Summoned Mini-Janemba hit | 144 / 10 | 18-14 | 303338 | 2 |
| Lich collapse | 159 / 18 | 18-5 | 96361 | 531 |
| Lich recovery | 159 / 19 | 18-5 | 96677 | 531 |
| Elite soldier hit after the sheet change | 163 / 10 | 8-14 | 5681 | 2 |
| Majin soldier hit | 166 / 10 | 8-50 | 25575 | 2 |
| Super soldier approach | 169 / 2 | 8-12 | 8918 | 482 |
| Super soldier throw | 169 / 20 | 8-12 | 8998 | 482 |
| Metal Hulk guard | 182 / 8 | 8-13 | 7137 | 314 |
| Metal Hulk stun | 182 / 10 | 8-13 | 7189 | 6 |
| Phantom hit | 211 / 10 | 15-2 | 1026 | 2 |
| Poltergeist hit | 220 / 10 | 18-3 | 27740 | 2 |
| Power Mechandoid changes back | 222 / 21 | 20-6 | 3043 | 371 |

The Broly branch draws him onto the rock through a charge counterattack.
State 61 tests the landing and 62 selects the stun when the rock breaks.
The Lich branch crosses the hit counter that starts the two PlayAnimOnce calls
in state 531. Against Metal Hulk, Trunks cycles the skill selection at the same
room entry in separate branches. One triggers the guard against a charging
player. The other uses Burning Attack to reach StunHold via attack subtype 10.

## Three campaign exclusions

The selector review follows tree, reaction and on-hit edges of the installed AI
and checks the scene commands against the field engine. Numbers are decimal.

* **77 / 10**. Type 23 starts with graphics 86. The lowered states 486 through
  491 use on-hit substate 493, which counts melee hits and returns to 486.
  At activation 479 also ends its hit sequence in 493. State 495 raises the
  shield before 480 and changes graphics to 172. The 492 damage path therefore
  plays the hit on sheet 163. Breaking goes to graphics 85, sheet 76.
  See `nodes.rs` RaiseShield, LowerShield, ShieldBreak and shield_gfx.
  `enemy.rs` set_anim_with clears the prior drawn graphic when the next
  animation starts. The positive 163 sample confirms the distinction.
* **134 / 18**. Type 49 uses Idle on defeat. In the field `enemy.rs` leaves
  this enemy in its existing pose until the scene takes control. Events 217 and
  289 address graphics 143 with animation ID 12, which maps to raw 13.
  Neither the combat graph nor the scene selects knockdown. The [Battle check](R4_FINISH.md)
  recorded the separate fallback on sheet 134.
* **143 / 19**. Despite the installed name, sheet 143 is the type 55 body part
  in this encounter. State 269 has PartMirrorAnim and JanembaPartFlash.
  The part's movement controller follows the main actor and the hit handler
  selects raw 10. The hand-strike code that sets raw 19 calls janemba_arm,
  restricted to types 52 and 53. The summoned type 56 is sheet 144.

## Two campaign routes through the save pads

**Bruiser.** The Volcano route uses the original switch to Trunks on the
15-19 pad before the branch takes him through 15-20 to the Bruiser in 15-21.
The direct 15-19 exit listed in the graph sits on a disconnected section of
the map. With flag 179 still clear, the Bruiser spawns at (96, 120). Two L
presses select Burning Attack from this save. A short B press triggers subtype
10 and pushes state 6 through substate 5. The life counter falls from
6,850,560 to 6,829,208 internal units. Normal punches do not enter this
StunHold path.

**Ion Cannon.** Goten starts in 10-1, transforms before 10-5 and punches
through the Juggernaut in the narrow corridor. After 10-12 he uses the pad
at (191, 139) in 10-14 to switch to Trunks. The route goes through 10-15
to 10-20 with 167 set and 168 clear. One L press selects Energy Blast here.
The player faces up and hits the turret while it is still in state 320.
The on-hit handler delegates through 323 and 324 to the zero-distance slide
in 326. The turret's life counter falls from 1,510,400 to 1,484,390 internal
units and the first visible hurt frame changes 182 pixels.

These two checks are separate from the launcher Battle runs.

## Repetition

Run `python -B tests/test_r4_cast_a.py` without game content. With the
private source profiles and action observer installed, use
`python -B tests/r4_cast_a.py --exe checks/r4next/actions6.exe --audit-only`
to verify the saved proof. Omit `--audit-only` and choose a fresh private
`--out` folder to rerun it. The default inventory is the same as
`tests/r4_branches.py`. The nine sources are stable runs 002, 011, 013,
019 plus five alternate button paths under `checks/r4finish/cast_a/inputs`.
The volcano and castle paths start from 011 and 014 respectively.
The elite path starts from 018. The majin and trunks paths both start from
023. The latter uses the party selector on the starting pad before flying to
the forest. Their starting save bytes must agree with the named stable runs.
All slots, inputs, generated captures and reports stay private.
