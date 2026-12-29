# R6 · The first Other World level gate

Goku needs **level 65 at 22,825 XP** to open III01. The main route reaches
that threshold without a purchase, a Journal reward or a repeat fight.
The previous refusal omitted the level and the route back. The
[updated dialogue](../engine/crates/wf-script-core/src/natives.rs)
gives the level, points left and explains that the trainees return. This
applies only to the under-level result of event 517 in Trilogy room 1-15.
The wrong-fighter response, other walls and Classic keep their own messages.

## Windows results

The [input test](../tests/r6_training.py) starts each Trilogy branch with
a copy of the earned Snake Way save, walks to the mansion, saves there,
then plays through the course. The final frame listed below is the first
sample with control in 1-16. All six branches crossed alive.

| Route | Starting XP | Refused at XP | XP when opened | Frames to control |
| --- | ---: | --- | ---: | ---: |
| Main route, nine wins and duel | 17,704 | None | 22,829 | 12,657 |
| Left one trainee alive | 17,704 | 22,304 | 22,829 | 14,158 |
| Passed all nine without fighting | 17,704 | 18,104 / 20,204 / 22,304 | 23,504 | 16,817 |
| Lost after five wins and continued | 17,704 | None | 22,829 | 20,084 |
| Full route with 52 Journal receipts | 19,359 | None | 23,884 | 12,259 |
| Historical save at the level-60 threshold | 17,700 | None | 22,825 | 12,657 |

- **XP.** The [existing award](../engine/crates/wf-core/src/legacy/balance.rs)
  gives Goku 525 XP per trainee before level 65 and the standard 225
  afterward. The duel pays 400 once. Nine wins plus the duel earn exactly
  5,125 XP, the difference between levels 60 and 65. The four extra XP
  on today's main route are unnecessary. The historical save retained
  its two level-49 reserves. No change to the XP curve or awards was needed.
- **Recovery.** A single missed opponent left Goku 521 XP short. The
  [single-return check](R2_TRAINING.md#iii01-earned-recovery) again earned
  the missing level in one fight. Skipping all nine brought him to the
  gate at level 60 after the duel. Walking left restored four opponents
  on each of three visits. The ninth recovery win reached 22,829. The
  next three each paid 225. The duel never restarted.
- **Defeat.** Goku fell in 1-14 at frame 11,807 with 20,329 XP. The title
  appeared at 12,291. Continue restored play at the mansion at 12,397
  with 135 HP, 90 EP and 17,704 XP. The save was unchanged. Replaying
  the course earned the same 22,829 XP as the first branch.
- **Journal.** The full route included 1,500 team XP from sparring. Seven
  trainee wins reached level 65 at 23,034 XP. The last two paid 225 each.
  The duel was still required and paid 400. The mansion save preserved
  the 52 receipts and 3,040 Z.
- **Classic.** From a fresh launch, the stock course ended at level 62
  with 4,625 XP. The original refusal appeared and blocked movement.
  This branch stops at the refusal. See [the tournament run](R1.md)
  for the longer Classic route.

I checked the rendered refusals at 240 × 160. The new hint fits on three
lines and keeps the original 51 typing frames. Replaying all seven input
streams on the previous Windows observer matched all 116,607 recorded
gameplay frames. The frame log excludes dialogue text. The test queries
it separately on denial and keeps the images private.

## Reproduce

Use the native test executable from a Windows test build as `$observer`.
Use the 141-objective `start.sav` from `Trilogy test output` as `$direct`
and the Snake Way checkpoint from [the Journal test](../tests/r6_journal.py)
as `$journal`. Both inputs must be under `checks/`.

```powershell
python -B tests/r6_training.py $direct $journal --exe $observer
python -B -m unittest discover -s tests -p test_tournament.py
```

To include the exact-threshold branch, append `--archive $old` with a
historical 141-objective Snake Way slot at 17,700 XP. To repeat the
before-and-after comparison, append `--compare $previous` with the
previous Windows test executable. The test writes fresh profiles, inputs,
frame logs, captures and `results.json` under `checks/r6/training/`.
Keep these local.
