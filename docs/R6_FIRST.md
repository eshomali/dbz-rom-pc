# R6 · First attempts with a delayed controller

One automated route cleared **45 of 50 encounters on the first attempt**.
The other five ended in a KO, followed by a successful second attempt from
the save pad. The input file contains all five losses. A first-time human
playthrough is deferred until the end of the cycle.

| Campaign | First-attempt clears | Phases won on first exposure | Fight ticks including losses | HP damage | EP spent |
| --- | ---: | ---: | ---: | ---: | ---: |
| Legacy I | 17/20 | 18/21 | 19,920 | 507 | 594 |
| Legacy II | 28/30 | 35/37 | 22,808 | 866 | 946 |

The encounter count requires clearing every phase before a KO. The 63
rounds include five losing rounds. Counting just the 58 victories gives
37,016 ticks, 962 damage and 1,431 EP spent. The counters cover the time
between each round's opening sample and the kill or KO. Travel, dialogue,
phase transitions and recovery waits fall outside that interval.

## Where the player fell

| Objective | Level | Opening HP | KO after ticks | Rematch ticks | HP left |
| --- | ---: | ---: | ---: | ---: | ---: |
| Catch Burter | 18 | 65 | 1,113 | 924 | 21 |
| Confront Captain Ginyu | 20 | 73 | 1,346 | 415 | 67 |
| Reclaim your body | 20 | 73 | 1,487 | 2,065 | 2 |
| Face Imperfect Cell | 41 | 80 | 1,034 | 497 | 67 |
| Guard the time machine | 54 | 120 | 732 | 985 | 21 |

Three losses clustered around the Ginyu Force. Reclaiming the body was
the longest rematch and ended with 2 HP. Vegeta's second phase also
ended with 2 HP, down from 33 at the opening sample. Second-form and
final Frieza left 61 and 64 HP on this route. The human pass should check
whether players understand the changed abilities after the body swap and
have time to respond at the Vegeta phase change. A single scripted route
cannot predict new players' success rates.

## How the controller works

The [controller](../engine/crates/wf-native/src/legacy_test/first.rs)
starts fresh, follows the 141 required objectives, rests and saves before
each fight and uses only the starter shirt. It leaves all points unspent,
skips extra rewards and buys no gear or food. Navigation and dialogue are
scripted using the game's objective and proximity indicators. The test
assumes the player knows where to go.

During combat the controller samples the gap between the two fighters
in four-pixel units every six simulation ticks. Decisions use the sample
from twelve ticks earlier. A repeating pattern approaches, lines up,
punches up close, fires at range, guards periodically and backs off.
It has no enemy-specific timing tables and makes no decisions from HP,
attack animations or random state. The first rematch waits six extra
ticks and tries ranged attacks more often. A third try would wait
eighteen extra ticks. Three consecutive losses stop the test.

Each defeat stays in the same run through the title screen and Continue.
The 1,207 ticks before regaining control include deliberate waits. The
test checks the saved character records, position, active objective,
wallet, inventory and reward history after each recovery. There are no
snapshot restores, skipped losses or simulated reward grants.

## Reproduction

Build the Windows executable and tests with the three local packs
installed. Run from the repository root.

~~~powershell
pwsh -NoProfile -File .\Build-Windows.ps1 -Test
python -B tests/r6_first.py
~~~

The [regression](../tests/r6_first.py) prints the private button file and
checkpoint paths. It accepts an explicit Rust test executable using
`--exe` and an optional fresh direct route `start.sav` from `play_third` using
`--baseline`. The direct comparison allows different clocks and remaining
HP and EP. All other decoded fields must match.

The same 127,768 inputs ran from Quick New Game in the Windows release
and a fresh frame observer. The observer checked every round's opening
and outcome and every KO, title and return to the pad. Both replays wrote
identical manual saves before Future Cell and identical Snake Way
checkpoints. The checkpoint had 915 Z and 17,704 / 15,345 / 13,586 /
15,178 / 13,607 XP for Goku, Gohan, Vegeta, Future Trunks and Piccolo.
The input file, logs, frame records and saves stay under `checks/`.

| Private file | SHA-256 |
| --- | --- |
| `buttons.txt` | `80933ace620c32e6b77d378f6a5914e8186bfa9a4281195cf33d6f613c09752f` |
| `slot1.sav.checkpoint` | `ee19f8a6a8d3bc63d67a69ffcd751691602a888c1d0ba09815358a12b4d46524` |
