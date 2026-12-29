# R6 · From New Game through the credits

One fresh Windows profile reached the end of all three eras and saved the
postgame rewards. The installed executable ran offscreen with controller
inputs and captured gameplay frames. This is an automated balance run.
The human first playthrough is scheduled for the end of development.

## How the run was connected

1. [Quick New Game](R6_FIRST.md) reached Snake Way after 127,768 frames.
   All 141 mandatory objectives were complete, with 915 Z, the starter
   outfit, no Journal rewards and 17,704 XP on Goku.
2. The game restored its own crossing checkpoint. Every later launch used
   Continue in the same profile. We took only controller inputs from the
   earlier [wall routes](R2_EARNED.md). We stopped at the connecting save
   before optional detours in recordings 001, 008 and 014.
3. Buu’s Fury took 2,723,110 more frames through the credits and title.
   All 13 pad and ending saves matched a second run in the native observer
   byte for byte. Each run used only its own earned saves after Snake Way.
   The observer checked the active fighter and enemy across 56 combat
   windows and saw no acquisition of the [four excluded records](R6_ITEMS.md#availability).
4. From West City the same campaign returned to the earlier eras, cleared
   ten deferred paths including six fights, then claimed all 52 Journal
   rewards. A new save at Kame Island, Continue and another save retained
   all 166 objectives, the wallet, equipment, characters and claims.
   The independent observer also reproduced the island save byte for byte.

The journey took **2,850,878 input frames through Title**. It includes
defeats, save pads and process restarts. There was no quest injection,
edited inventory, XP override or jump to a later campaign fixture.
The alternative routes below each start at an earned pad. They are
separate comparisons and never replace a loss in this count.

## Levels and difficulty

The [provisional ranges](PRE_8H_REPAIR_PLAN.md) describe broad portions
of the story. The actual fighter, party changes and wall decide what the
player needs. These observations explain the differences.

| Story section | Provisional levels | What happened in the game |
| --- | --- | --- |
| Other World | 60–70 | Goku started at 60. The course earned 22,829 XP at 65, four over the requirement. |
| School and tournament | 65–80 | Gohan fought at 66. Kid Trunks began at 60 and reached 65. Guest Videl used her own level 50 record. |
| Babidi and Majin Vegeta | 80–110 | Gohan passed the separate 85 check at 100. Goku fought at 97. Vegeta survived the crater fight at 105 with 69 of 720 HP. |
| Dragon Balls and fusion | 110–145 | The children started lower. Goten defeated the Warlord at 120 on the recorded route and at 110 in the shopping branch. Goku handled the first Buu encounter at 97. Gotenks fought at 114–120. |
| HFIL and return | 110–145 | Optional training took Goku and Vegeta to 151 and 155. Gogeta fought at 153. Gohan went from 101 to 126 at the awakening, then earned the rest of the way to 140. |
| Final battles | 145–175 | Goku qualified for his 140 story check before the extra training. The two ending runs finished at 154 and 176. Vegeta was 155 in both. |
| Postgame | 175–200 | The longer run returned at 176 / 165 / 126 / 111 / 155 for Goku, Gohan, Goten, Kid Trunks and Vegeta. The lower-level finish unlocked free travel with Goku at 154 and Gohan at 140. Earlier walls keep their individual requirements. |

The checks include the [native recruitment and awakening rules](../engine/crates/wf-core/src/legacy/third.rs).
Vegeta joined his native role at 75 after carrying level 52. The children
start with the XP for their native joining levels. Gohan's once-only
awakening raised him 25 levels. These are scripted transitions. The
route earned the rest of the measured wall requirements in play.

### Where retries concentrated

The delayed controller lost five fights in I and II. All cleared on the
first rematch. The III route retained 21 defeats and recoveries. Goten
had 16, Goku three, Gohan one and Vegeta one. The highest concentration
was the castle return and airship, with ten failed attempts between them.

- [Goten](R6_GOTEN.md) escaped the castle at 104 after clearing five
  blockers and finished the airship at 110 using four Onigiri. Both
  alternatives avoided the previous losses. On the longer route the two
  purchases could be skipped without losing the Warlord reward.
- [The lower-level ending](R6_LEAN.md) kept Gohan at 140 and skipped
  Goku's training to 175. Closing the distance in the targeting fight
  helped Goku survive. The shorter route used food inside Buu. On the
  longer route Vegeta fell from 1,305 to 501 HP against Kid Buu. The
  timed defense succeeded. Both routes reached credits and loaded again.

These are viable options with different resource costs. There is no
evidence here for lowering the level checks or boosting the whole party
to the top of a band. No new damage, XP, shop or drop changes were applied.

## Money and rewards

| Point in the campaign | Wallet |
| --- | ---: |
| Start of III | 915 Z |
| Before the airship shopping choice | 23,110 Z |
| After two Onigiri on the longer route | 21,110 Z |
| Free travel and West City epilogue | 83,060 Z |
| Deferred paths finished | 84,310 Z |
| All claims saved and reloaded | 85,310 Z |

The [Journal](R6_JOURNAL.md) added 1,500 XP each to Goku, Gohan, Vegeta,
Future Trunks and Piccolo. Gohan's unspent points went from 10 to 19
during the claims. The additional 1,000 Z was paid once. The 40,145
revisit frames include the save after returning to the island.

## Repeating the run

Build on Windows with the supported local packs. Run the [first-attempt
test](R6_FIRST.md) and use the printed controller path as `$opening`.
Set `$branches` to the private directory containing the numbered
`runNNN/buttons.txt` recordings from [R2](R2_EARNED.md) and `$ending`
to the private `journey` directory from [the ending test](../tests/story_credits.py).
The source saves and old traces are not needed for this command.

~~~powershell
pwsh -NoProfile -File .\Build-Windows.ps1 -Test
python -B tests/r6_continuous.py $opening $branches $ending
~~~

The [runner](../tests/r6_continuous.py) creates a fresh directory below
`checks`. Allow several GB for the private traces. It runs the Windows
release, generates the deferred inputs from a copy of the earned epilogue
and checks them on the original profile. A separate observer replays
the III route and writes the phase and recovery measurements to
`proof.json`. It records start and end HP, EP, level and XP at the same
input boundaries as the encounter review. The final XP payment can
occur later than the last combat frame.
