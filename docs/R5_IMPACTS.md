# R5 contact and timing on Windows

The [guided](R5_GUIDED.md) and [native](R5_NATIVE.md) routes supply the encounters. This check follows the hit message from delivery to the live recipient and compares it with the rendered fight. It uses the Windows test executable, local packs, the playable controls and isolated profiles. No character or enemy values are injected. The normal path runs between branches. Each experiment returns to an in-memory bookmark and checks that the profile slot is unchanged.

## What changed

The installed art exposed a visible reach problem. In phase 624 at frame 38,741 and phase 838 at frame 48,066, the shot and standing target could be 19 or 20 pixels apart on the 240 by 160 picture. Collision was valid. A 43-pixel-wide physical box surrounded a standing cel with about 20 visible pixels across. Ordinary collision and layer visibility checks alone missed it.

[Guided impacts](../engine/crates/wf-render/src/guided_impact.rs) now connect the projectile or fist to the receiving body with a short amber stroke and sparks. A front guard gets blue sparks. The effect starts on the accepted damage or guard, contracts on the next tick and scatters over two more ticks. Its coordinates follow the camera and shake. This uses a temporary drawing list, no extra content assets. The original hit boxes, damage, AI clocks and saved state are unchanged. The effect is limited to player versus guided opponents. It stays off in the native campaign.

## Results

Windows release test observer `57e3fa611a815d0a81c920b332baf1f4cb2b8f890c109c088279289ab4e88244`. This pass exercised the local content with installed era art and again with the optional art absent. Cases use the enemy type for guided combat and the [native table index](R5_NATIVE.md) for III.

| Check | Guided, installed | Guided, fallback | Native |
| --- | ---: | ---: | ---: |
| Phases | 64 | 64 | 56 |
| Both actors visible, landed melee, landed projectile | 64 | 64 | 56 |
| Incoming damage, successful front guard, recovery | 64 | 64 | 56 |
| Projectile tracked from creation to visible impact | 64 | 64 | 56 |
| Movement alone avoided an expected hit | 64 | 64 | 56 |
| Opponent entered hurt animation 10 and recovered | 64 | 63 | 51 |
| Visible changing boss meters | 64 | 64 | 47 |
| Visible changing timers | 0 | 0 | 3 |
| Attack timings tested | 4,872 | 5,050 | 3,887 |
| Same-tick reciprocal damage | 4 | 0 | 4 |

The full sweep measured the mark by removing only that layer and rendering again. In all 128 guided cases, a visible mark coincided with visible outgoing melee, an outgoing projectile and an incoming attack, and with a successful guard. The previous 19- and 20-pixel gaps in 624 and 838 showed a connecting stroke on the exact impact tick. Manual review of the following frames confirmed that the stroke receded as the target flashed red. Case 622 at frames 37,924 and 37,925 showed the blue guard effect. The native checks found no guided mark.

Before and after the effect, all 15 input manifests and 13 resulting slots matched byte for byte. The four guided streams matched in 353,161 records after excluding their pixel measurements. All 11 native impact streams matched byte for byte with pixel measurements included. The comparison build was `3c87d331d29c888920793f064e2c23d22765ca3b774d028fe70c99f6cc7ca638`.

The main audit measured 2,015 guided impact samples where both endpoints and the mark were visible. It uses half-open pixel bounds. The gap is the smaller of the direct distance and the largest remaining distance to the connecting mark, taking the larger of the horizontal and vertical distances. Of these, 1,716 had touching or overlapping bounds, and all were within five pixels. The measuring code rejects a larger gap. This test measures bounding rectangles. It cannot tell where every opaque hand pixel falls.

- All guided cases showed both fighters, an actionable cue window, changing health, an interruption of a combat action into state 14 and the opponent resuming play. The fallback sparring partner in 601 uses the [held reaction](R4_MOTIONS.md) with a flash and slide. The native windows 27, 28, 30, 43 and 54 took attack messages without a standard raw 10 flinch. Do not treat a damage calculation as XP, a defeat or an HP change. In particular [case 43](R5_LEDGER.md) follows a scripted response.
- In 34 the damaging actor can be Janemba's hand. The test tracks the hand separately and accepts its incoming hit only on an active strike. In 43 the incoming effect is drawn separately from its damage source. A manual check of frames 4,591 and 4,592 showed the orange orb at the fighter's head, followed by the explosion and red flash. The source sprite alone was measurable in 55 other native windows.
- Native windows 17, 18, 27, 37, 43 and 54 have no visible health meter in this sample. Windows 52, 53 and 55 use visible changing timers. The other 47 have visible bars and changing fill. A layer counts as visible when removing it and rendering again changes at least one pixel.
- The first movement test avoided 164 attacks. Twenty cases needed a different lead, diagonals or a later attack. The comparison requires movement, a living target on the expected contact tick and no incoming damage from the turn through twelve ticks after that expected hit. Five visible guided shots were already in flight when the ordinary observer polled. Replaying the preceding 32 input ticks identified the original launch. The projectile must be owned by the player, begin within 32 pixels per axis, and keep the same ID and kind to contact.

### Simultaneous attacks

The probe aims A and B toward a living target at leads from 1 to 44 ticks before an observed incoming hit, stopping at a positive exchange. Earlier contact can shorten this range. A trade requires reciprocal attacker and target IDs, positive damage on both sides and one simulation tick. Damage is recorded in 1/1024 HP. The figures below are computed damage, separate from displayed whole HP. A third actor, a blocked zero or a nearby hit on a different tick cannot supply the other half.

| Case | Lead and input | Tick | To enemy | To player |
| --- | --- | ---: | ---: | ---: |
| Guided 515 | 33, right + B | 11681 | 6690 | 1986 |
| Guided 608 | 32, right + B | 25034 | 20615 | 8592 |
| Guided 640 | 18, right + B | 49498 | 32640 | 11412 |
| Guided 644 | 18, right + B | 53481 | 51360 | 12072 |
| Native 26 | 4, down + A | 115858 | 1160992 | 51979 |
| Native 27 | 1, left + A | 67969 | 267425 | 73222 |
| Native 54 | 1, right + A | 97884 | 8899551 | 458436 |
| Native 55 | 27, left + B | 81215 | 19516 | 3780 |

The guided exchanges were reciprocal projectiles. Native 55 had a shot against a beam. The three other native exchanges were body attacks. All other tested timings remain recorded as separate or interrupted outcomes. A failed timing does not prove a trade is impossible with a different attack, distance or approach. The tests sample real delivery and selected frames. They do not establish exact pixel overlap of every animation or every possible controller sequence.

## Reproduce

Use the [Windows test build and fresh guided inputs](R5.md#reproduction) and the [verified chain of native saves](R5_NATIVE.md). Use a separate local content directory without the optional artwork for fallback. Keep all inputs and results under `checks/`. Replace the example paths with your private paths. The observer is the Cargo release test executable for `wf-native`. The public game executable has no observer. The optional `--photos` flag saves private frame captures.

```powershell
python -B tests/test_r5_impacts.py
$exe = 'checks/observer.exe'
python -B tests/r5_impacts.py --exe $exe --run checks/legacy-run-normal --out checks/hits --photos
python -B tests/r5_impacts.py --exe $exe --run checks/legacy-run-no-art --fallback checks/no-art --out checks/hits-fallback --photos
python -B tests/r5_impacts.py --exe $exe --native checks/native-verified --out checks/hits-native --photos
foreach ($name in 'hits', 'hits-fallback', 'hits-native') {
    python -B tests/r5_impact_audit.py --root "checks/$name"
}
python -B tests/r5_reposition.py --exe $exe --run checks/legacy-run-normal --audit checks/hits --out checks/follow
python -B tests/r5_reposition.py --exe $exe --run checks/legacy-run-no-art --fallback checks/no-art --audit checks/hits-fallback --out checks/follow-fallback
python -B tests/r5_reposition.py --exe $exe --run checks/native-verified --audit checks/hits-native --out checks/follow-native
```

[The observer](../engine/crates/wf-native/src/replay_test/impacts.rs) uses `WF_R5_IMPACTS` and explicit probe labels. Its [delivery hook](../engine/crates/wf-core/src/contact_trace.rs) is compiled only with `travel-trace`. Preview calculations on cloned worlds, including beam previews, are excluded. Full records check each damage event against the recipient, attacker and amount. Timing probes keep sparse damage messages and record a full frame when both sides deal damage. The audit rejects a hit without strict overlap of the actual attack and receiver rectangles, mismatched full-frame events, missing phases, a frozen meter where required or a trade without the matching tick. Run the [additional movements](../tests/r5_reposition.py) after the base audit to measure the later paired openings.
