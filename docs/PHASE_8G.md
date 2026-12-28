# Phase 8G · Optional routes and museum exhibits

Open **Play Trilogy.exe → Trilogy** with both Legacy packs installed. During Legacy II press **Backspace**, then **Up** to reach **Journal**. It also appears when revisiting the earlier games from West City after the credits. **Left / Right** changes the page and **Up / Down** chooses a stop. **X** travels, inspects and confirms. Walk to the marker first. **Z** backs out. At the result panel, **Z** leaves without claiming the reward.

An outing returns to the current objective's save pad or the island pad during free play. **Save there** before closing the game. Temporary fields cannot become Continue destinations. Earlier saves start with empty Journal pages. The existing 166 guided objectives, quest IDs and save fingerprint remain intact.

## What you can finish

| Page | Requirements and outcomes |
| --- | --- |
| 37 · Golden Capsules | Meet the researcher after reaching West City. Check 22 locations, deliver an autograph, get the angler's request before fetching bait, and speak with one more local. Later stops open with story progress. Return 25 capsules for 250 Z and short landings on subsequent Journal outings. |
| 38 · Missing Namekians | After the encounter with Perfect Cell, visit the lobby, find seven friends in any order and send them home for 250 Z. Six cannot trigger the send-off. The existing New Namek trip and Cooler fight remain available independently. |
| Sparring | Finish gravity training. Win three rounds in order. Follow the highlighted direction or press X within 120 simulation frames per step. A mistake or timeout resets the drill. Press X to retry. Each win grants 500 team XP and three assignable points for Gohan once. |
| Trophies | Resolve Trunks's future. In Flight → Party, select the matching level-50 fighter for each trophy. Gohan, Piccolo, Future Trunks and Vegeta can finish in any order. During postgame revisits each named reserve must still qualify, even when the native roster cannot select them. |
| Hercule | The fourth trophy opens a guest circuit at level 40. Five drills add two levels apiece. Reach 50, then complete the city finale for 500 Z. The guest uses the installed player sheet. The main party, equipment and native character slots stay intact. |

After all three sparring wins and the future report, the last round becomes **Extra practice** if any trophy fighter is still short. Each success awards up to 500 XP to each such fighter, capped at level 50. This lets older slots recover after exhausting their battles. The one-time money and stat awards remain closed.

## Where this differs from the source

The [offline audit](../tools/audit/optional.py) links source events to the [52 Journal entries](../engine/crates/wf-core/src/legacy/optional.rs). Of those anchors, 43 match source coordinates before collision checks. Nine use adapted positions. The game chooses a clear approach on the converted map. Journal trips use separate short fields. They do not establish a continuous walking route to every pickup.

* There are 26 field placements of item 17. The four area pairs 179/190, 271/286, 273/275 and 308/310 each share a flag. The alternate records have no award callback. The three NPC awards complete flags 218–242. Turning in the set records the reward separately. The journal retains collection history. Flight already supplies world travel, so the Golden Capsule shortens landings. The finale leaves the last NPC available to prevent a permanent miss.
* Seven rescues and the send-off use separate receipts. The guided rescue chain and the earlier two-step ship and Cooler trip can be played in either order. The original ship checks and 600,000-XP defeat command are source evidence. The connected campaign uses its own progression curve.
* The ring uses timed combinations and flexible points in place of the three fixed stat items. Hercule's level-50 check is confirmed by the source. His five drills and short ending are adaptations. He remains a guest during those fields. Full party combat, the original ending sequence and full free-roam progression for him remain open.
* The [museum checks](../engine/crates/wf-native/src/third_test/exhibits.rs) stage acquisition commands, shop stock, drop callbacks, locations and the third campaign state. They exercise the donation scripts and exhibit buttons. These checks cannot establish that every item can be reached naturally in one playthrough.

## Implementation and checks

The [save and reward rules](../engine/crates/wf-core/src/legacy/optional.rs) authorize an award on return from the matching field. They validate known receipt IDs, prerequisites and fighter levels during load. [Side-path probes](../engine/crates/wf-native/src/legacy_test/side_paths.rs) cover the thirteen earlier paths, including three required River Town errands. [Journal probes](../engine/crates/wf-native/src/legacy_test/optional.rs) test locked entries, cancellation, interrupted drills, partial Continue, wrong leaders, duplicate claims and invalid saves.

The [importer](../engine/crates/wf-script/src/rom.rs) follows the computed museum dialogue entries. The [Trilogy loader](../engine/crates/wf-app/src/story/exhibits.rs) restores truncated viewers from an existing installation's own dialogue in memory, leaving custom viewer overrides alone. The [native handlers](../engine/crates/wf-script-core/src/natives.rs) prevent an extra copy from inflating the curator's count and preserve the second gallery's completion flag when it finishes last. Classic retains its original curator behavior.

## Verification record

* Legacy I and II completed 84 and 82 objectives. The direct branch took 141 objectives through the crossing. The staged postgame then finished ten deferred paths, including six fights, reaching 166. Both the pre-departure and revisit branches completed every Journal step, including eight timed drills. Three mandatory River Town chains account for the other side paths.
* A separate [Windows replay](../tests/journal.py) saved 52 receipts at the departure pad, closed the game process, continued into Snake Way and checked the crossing checkpoint. The rendered finale check failed on a version that accepted inputs while hiding the panel. The corrected overlay also runs in connecting passages without a save pad. A historical level-44 Vegeta at 9,602 XP finished three rounds and three extra drills at exactly 12,250 XP. The next attempt paid nothing.
* The staged exhibit suite tested 32 grant calls, three purchases including insufficient funds, three pickups and two drop callbacks. Both donation orders reached 25 and 15 unique items and one lesson each for Goku and Vegeta. Item 70 has two identical trigger records. All 41 placements resolve to 40 displays. The existing installation exercised the compatibility loader. A fresh scripts-only extraction separately produced 77 and 47 nodes, including 40 complete title, description and terminal triples. Running a fresh full installation is still pending.

### Repeat locally

Use the local Windows toolchain and installed packs. Keep all fixtures beneath the ignored `checks` directory. The offline audit takes your own US Legacy II input as `$legacyII`. Set `$run` to the **Legacy II** output directory printed by the native suite. For the last test, `$oldDeparture` is an isolated historical departure slot with a reserve still below 50 after the three regular rounds.

~~~powershell
python -B -m tools.audit.optional $legacyII
python -B -m unittest discover -s tests -p "test_*.py"
pwsh -NoProfile -File .\Build-Windows.ps1 -Test -TestLegacyOne -TestLegacyTwo -TestLegacyThree
python -B tests/journal.py "$run\journal.txt" "$run\saves\legacy-one\slot1.sav"
python -B tests/journal.py $oldDeparture
python -B tests/regression.py
~~~

These tests use isolated profiles and include staged events in III. The [repair and verification plan](PRE_8H_REPAIR_PLAN.md) precedes [full campaign validation](TRILOGY_PLAN.md#delivery-order), which remains on hold.
