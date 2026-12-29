# Guided opponent motion checks

The [controller audit](../tests/r4_opponents.py) covers the Legacy I and II fights with and without the era art layer. Its scope is the objective and opponent roles on non-player era sheets, the two original Legacy packs, and stock sheets used as guided enemies. The swapped body shares the Ginyu opponent sheet. Player-only looks use the separate player review.

## Evidence

The audit reads the Rust route declarations in installation order, including the training handoff before the Legacy I side paths. It resolves each extra round to its own enemy type and the style in [tactics.rs](../engine/crates/wf-core/src/legacy/combat/tactics.rs). Each earned route must encounter all expected types across its two parts. The primary tests cover 64 encounter stages in each of two pack configurations.

The observer follows the original buttons until each encounter. It restores that exact in-memory prefix for alternative inputs and continues the original route after testing the alternatives. Waiting lets the opponent finish a heavy swing or projectile. A lateral approach closes distance. A blast provokes a counter. An upward punch can draw a block while the enemy is moving toward the player. Against the three Cell encounters that needed a later interception, the branch waits 100 ticks from the fight fade, presses Up and A for two, then waits 34.

A positive sample requires the actor's displayed raw action, matching facing, atlas frame and mirror, and a positive framebuffer difference when that draw alone is omitted. The detector records the underlying controller separately. The audit checks both copies of the replay, the branch inputs and lengths, starting profile, original endpoint and selected image. One visible sample establishes selection. It does not certify every cel, transition, camera angle or player judgment of the art.

| Mode | Sheet and action pairs | Visibly selected | Excluded for these roles |
| --- | ---: | ---: | ---: |
| Era layer | 527 | 296 | 231 |
| Original Legacy packs | 336 | 191 | 145 |

The four repeated runs exercised 244 controller branches and 334,407 ticks per pass. Every one of the 691 applicable stage and action combinations had a visible draw. The 863 pairs count a stock sheet separately in each applicable configuration. They include actions already seen in prior tests. Among the original 1,052 missing matches, this check covers 251 Legacy sheet actions. Seven received a new positive sample and 244 have a role-specific exclusion. The new observations were the guards of Android 19, Imperfect Cell and Perfect Cell, second-form Cell walking, Tien releasing a projectile, and Yamcha winding up and striking.

## How to interpret exclusions

- The marker object in [install.rs](../engine/crates/wf-core/src/legacy/install.rs) has no behaviour script, starts idle and has no walking speed. The audit separates an idle-only marker from a sheet with no objective or opponent binding at all.
- Every style uses the movement, attack and damage controllers. HeavyStrike uses the first strike. Ordinary melee can also choose the second and third strikes if present. The shared hit tree comes from auxiliary state 12. The check follows its state references through 17, including the distinct volleyball presentation.
- Counter, Duel and Final can enter Block. Skirmish, Volley, Duel, Pressure and Final can cast. When cue tracks are present on an upgraded opponent, controller raw 8 during KiBlast displays charge 24, and the shot displays release 25 over controller 5. Windup 23 can replace controller 1 or 5. A fallback brace can display raw 8 before a shot. That visual alone does not establish a successful block.
- An exclusion applies only to these guided marker and combat roles. A shared base sheet can have unrelated playable, scripted or native uses. A fallback copy can reuse source cels without selecting the original raw action. The audit keeps those cases separate.

## Reproduce

Use a private test binary containing the exact presented-action observer, the local inventory and the four verified controller fixtures. The fallback content directory must have the same base and both Legacy packs without the era art. All replay outputs stay under the ignored checks folder. Use empty result directories for new runs.

```powershell
python -B -m unittest tests.test_r4_opponents
python -B tests/r4_opponents.py plan
python -B tests/r4_opponents.py run --exe $observer
python -B tests/r4_opponents.py audit --exe $observer
python -B tests/r4_opponents.py generate --exe $observer
python -B tests/r4_opponents.py check-generated --exe $observer
```

The plan command is optional. Run rebuilds the plans, replays each twice and checks the source tracks. Audit rechecks the existing evidence. Generate and check-generated use a separate private list of runtime-only actions. The source inventory and its counts never absorb a generated track.

## Fallback reactions

Krillin's sparring opponent uses stock sheet 157 when the optional layer is absent. That sheet has reaction 13 and no hurt 10. Installing an extra raw 10 altered the random sequence and movement at tick 20,571 of the original second route. The final selector keeps the attack and hit controller intact. It shows the existing reaction in the guided battle while the missing-animation hold displays idle. The paired passes identified controller 1 and visible raw 13 with frame 34 on tick 20,557 and frame 35 on 20,564. The unbranched 68,150-tick comparison reached the handoff with identical buttons, trace and save bytes. An authored hurt track takes precedence if one becomes available.

Compare the original travel and battle inputs after any future changes to this selector. The command requires the local fallback fixture, a fresh output directory and the same no-art content root.

```powershell
python -B tests/r4_replay.py --exe $observer --buttons "$fixture/buttons.txt" --slot "$fixture/start.sav" --compare $fixture --content $fallback --out $comparison
```

Five other opponents have combat-only copies. Their generated tracks reuse a movement, reaction or weapon cel from their own sheet. The adapter keeps the original atlas and any tracks already present. The separate generated-motion audit reconstructs each expected facing from that sheet, then requires the displayed raw, mirror and actual visible cel to match. A generated attack derived from a reaction never counts as playback of the original reaction.

The generated-only replays covered five sheets and nine encounters. Across 15 branches and 133,400 ticks per pass, all 20 applicable encounter and action combinations appeared. Thirteen of the 15 generated sheet actions were visible. Bubbles uses Rush and the stationary robot uses Spar. Neither style can select the generated guard.
