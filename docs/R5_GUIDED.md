# Guided combat reference

Use the row for the active type and the matching pattern below. The type identifies a distinct placement in the Windows campaign. It does not identify a unique boss in the original games. The listed fighter and kill XP describe the all-objectives route. A different eligible leader or XP multiplier can change those results.

## How to read a fight

- **Range and facing**. [Melee decisions](../engine/crates/wf-core/src/enemy.rs) require a hittable player and overlap with both the extended body box and the facing strike rectangle. Projectiles require axis alignment within 128 pixels. Step across the line during the charge. A two-shot cast has a six-tick pause between actions and a 16-tick wait after the cast.
- **Timing**. Speed is in 1/256 pixel per field tick. The two wait columns give programmed wind-up and recovery ticks around the ordinary melee action. The native animation takes additional time. Heavy checks contact on tick 60. A low-HP combo has two melee actions followed by a 32-tick recovery. The gap between strikes is six ticks except for second-form Frieza, who faces the player, winds up for 11 ticks and waits 12 ticks between strikes.
- **Vulnerability**. The normal hit and stun controller remains active during pursuit, wind-up, casts and recovery. A reactive guard has a 100-tick cooldown, runs for up to 20 ticks, then counters. Bait it and move away. None of the guided patterns installs a separate invulnerability phase or scripted arena hazard. Existing walls and terrain still apply.
- **Readability**. A held stance precedes ordinary strikes. The charge and release poses track Ki casts. Enhanced poses require the optional artwork. The native meter uses 53 steps and rounds positive HP upward. It belongs to the live opponent only. It disappears for the island chase and for victory.
- **Defeat**. Only the active placement in its assigned room can advance the fight. A numbered continuation waits for the previous fighter's kill credit before changing opponents. End means the victory prompt becomes available. Confirming it finishes that objective once, grants eligible training and advances the story. Zero XP means zero kill credit even if a separate story award follows. Rest before fighting to set up a manual save. Death returns to the last saved objective, beginning at its first round.

## Patterns

| Pattern | Speed | Wind-up | Recovery | Guard trigger | Shots and cooldown | Other response |
| --- | ---: | ---: | ---: | --- | --- | --- |
| Spar | 200 | 12 | 38 | None | None | Long opening |
| Rush | 382 | 4 | 25 | None | None | Closes rapidly |
| Heavy | 214 | 60 | 36 | None | None | Move before impact |
| Counter | 246 | 8 | 28 | Incoming projectile | None | Punishes distant fire |
| Skirmish | 232 | 10 | 26 | None | 1 / 100 | Backs off up to 20 ticks after melee |
| Volley | 248 | 10 | 24 | None | 2 / 145 | Sidestep both casts |
| Duel | 272 | 8 | 28 | Incoming melee | 1 / 145 | Punishes repeated punches |
| EarlyPressure | 295 | 11 | 30 | None | 1 / 145 | Slower combo below half HP |
| Pressure | 335 | 5 | 21 | None | 1 / 145 | Combo below half HP |
| Final | 288 | 7 | 23 | Incoming melee | 2 / 145 | Combo below half HP |
| Frieza | 356 | 7 | 23 | Incoming melee | 2 / 145 | Fast approach and combo below half HP |

[AI decision trees](../engine/crates/wf-core/src/legacy/combat/tactics.rs) and [stage transitions](../engine/crates/wf-core/src/legacy/combat.rs) define these rules. A listed ability is available to the AI. A short fight may end before it chooses that action.

## Legacy I

| Type | Encounter | Fighter | Pattern | Kill XP | On defeat |
| ---: | --- | --- | --- | ---: | --- |
| 505 | `i.landing` | Goku | Spar | 15 | End |
| 513 | `i.raditz` | Goku | Duel | 70 | End, Other World form and recovery |
| 515 | `i.princess` | Goku | Skirmish | 50 | End, palace escape is also possible |
| 523 | `i.bubbles` | Goku | Rush | 150 | End |
| 524 | `i.gregory` | Goku | Skirmish | 90 | End |
| 529 | `i.city.north` | Goku | Spar | 100 | End |
| 530 | `i.city.park` | Goku | Skirmish | 110 | End |
| 531 | `i.city.last` | Goku | Counter | 120 | End |
| 533 | `i.nappa` | Goku | Heavy | 270 | End |
| 534 | `i.vegeta` 1/2 | Goku | Duel | 0 | Vegeta 2, same fighter |
| 734 | `i.vegeta` 2/2 | Goku | Pressure | 240 | End, heal |
| 548 | `i.recoome` | Goku | Heavy | 170 | End |
| 549 | `i.burter` | Goku | Rush | 180 | End |
| 550 | `i.jeice` | Goku | Skirmish | 190 | End |
| 551 | `i.ginyu` | Goku | Duel | 90 | End, body swap and restricted move |
| 553 | `i.restore` | Goku | Counter | 320 | End, recover Goku's body |
| 581 | `i.detour.wing` | Goku | Rush | 75 | End |
| 582 | `i.detour.guard` | Goku | Duel | 75 | End |
| 555 | `i.ship.road` | Goku | Skirmish | 220 | End |
| 558 | `i.frieza.first` | Goku | Skirmish | 230 | End, second form follows |
| 559 | `i.frieza.second` | Goku | EarlyPressure | 240 | End, third form follows |
| 560 | `i.frieza.third` | Goku | Volley | 300 | End, rage precedes the final form |
| 562 | `i.frieza.final` | Goku | Frieza | 840 | End, 40 zenie and Future Trunks handoff |

## Legacy II

| Type | Encounter | Fighter | Pattern | Kill XP | On defeat |
| ---: | --- | --- | --- | ---: | --- | --- |
| 584 | `ii.spar` | Trunks | Spar | 150 | End |
| 585 | `ii.pepper` | Trunks | Rush | 150 | End |
| 588 | `ii.scout` | Trunks | Skirmish | 310 | End |
| 589 | `ii.frieza` | Trunks | Volley | 350 | End |
| 592 | `ii.dream` | Gohan | Duel | 106 | End |
| 596 | `ii.highway` | Piccolo | Spar | 109 | End |
| 597 | `ii.camp` | Piccolo | Heavy | 112 | End |
| 656 | `ii.dino` | Piccolo | Heavy | 115 | End |
| 600 | `ii.gravity` | Vegeta | Spar | 115 | End |
| 658 | `ii.yamcha` | Vegeta | Rush | 360 | End |
| 659 | `ii.tien` | Vegeta | Skirmish | 121 | End, 125 zenie and one training point |
| 601 | `ii.training.end` | Vegeta | Spar | 118 | End |
| 604 | `ii.virus` | Gohan | Counter | 0 | End, defense only, Vegeta takes over |
| 605 | `ii.nineteen` | Vegeta | Counter | 124 | End, hand off to Piccolo |
| 606 | `ii.gero` | Piccolo | Counter | 124 | End |
| 607 | `ii.track` | Piccolo | Counter | 0 | End, choose cliff or trail |
| 608 | `ii.cliff` | Piccolo | Skirmish | 127 | End, check both ambushes |
| 609 | `ii.trail` | Piccolo | Counter | 127 | End, check both ambushes |
| 612 | `ii.eighteen` | Vegeta | Rush | 130 | End, hand off to Piccolo |
| 616 | `ii.imperfect` | Piccolo | Duel | 133 | End |
| 619 | `ii.first.chamber` | Trunks | Heavy | 136 | End |
| 620 | `ii.seventeen` 1/3 | Piccolo | Rush | 0 | No. 17 escapes via island 297 |
| 820 | `ii.seventeen` 2/3 | Piccolo | Counter | 0 | No. 17 third round |
| 1020 | `ii.seventeen` 3/3 | Piccolo | Pressure | 139 | End, Piccolo recovers |
| 622 | `ii.second.form` | Vegeta | Heavy | 142 | End, hand off to rested Trunks |
| 624 | `ii.perfect` 1/2 | Trunks | Counter | 0 | Second Cell phase, retain Trunks |
| 824 | `ii.perfect` 2/2 | Trunks | Pressure | 145 | End, pay Trunks once |
| 663 | `ii.cooler` | Piccolo | Volley | 154 | End, 125 zenie and two training points |
| 626 | `ii.second.chamber` | Gohan | Duel | 148 | End |
| 632 | `ii.ball.4` | Goku | Skirmish | 154 | End |
| 638 | `ii.duel` 1/2 | Goku | Duel | 0 | Move from 324 to 325 |
| 838 | `ii.duel` 2/2 | Goku | Volley | 0 | End, hand off to Gohan |
| 640 | `ii.juniors` 1/4 | Gohan | Duel | 0 | Cell sends first Junior, Piccolo enters |
| 840 | `ii.juniors` 2/4 | Piccolo | Rush | 157 | Second Junior, Vegeta enters |
| 1040 | `ii.juniors` 3/4 | Vegeta | Skirmish | 157 | Third Junior, Trunks enters |
| 1240 | `ii.juniors` 4/4 | Trunks | Heavy | 157 | End, return to Gohan |
| 642 | `ii.fall` | Gohan | Volley | 0 | End, sacrifice |
| 644 | `ii.victory` | Gohan | Final | 1070 | End, reset Gohan and hand off to Piccolo |
| 646 | `ii.future.18` | Trunks | Skirmish | 520 | End |
| 647 | `ii.future.17` | Trunks | Duel | 530 | End |
| 648 | `ii.future.cell` | Trunks | Pressure | 540 | End, conclude the future battles |
