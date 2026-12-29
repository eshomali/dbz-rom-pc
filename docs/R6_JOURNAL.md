# R6 Journal rewards and limits

The ordinary full route runs the Journal on a temporary branch. Its balance
measurements exclude those prizes. Setting `WF_R6_JOURNAL=1` in the Windows
test process keeps all 52 claims from the four reward pages in the Legacy II
recording. The other three pages are memories. They pay no second story reward.

## Where the rewards landed

The early route used buttons from a new game through I, continued its own save
in II, and reached Snake Way. It spent no points, bought one rice ball, kept the
starting outfit and used free rests. The same II recording then ran in a second
process. A third process continued the resulting Snake Way checkpoint.

| Before the next objective | Claims just made | Change |
| --- | ---: | --- |
| Yamcha | 3 sparring wins | All five fighters rose from level 36 to 40. Gohan gained 10 points, one from normal growth and nine from sparring. |
| Second absorption | 30 capsule steps | 1,690 to 1,940 Z. The pilot switched to Gohan and Vegeta for their respective capsules. |
| Spaceship | 9 rescue steps | 1,940 to 2,190 Z. |
| Departure | 4 trophies and 6 guest outings | 2,440 to 2,940 Z. |
| Snake Way | 52 receipts retained | The regular 100 Z crossing bonus brought the wallet to 3,040 Z. |

Every fighter gained exactly 1,500 XP over the regular route. The five Snake Way
balances were 19,359 for Goku, 16,624 for Gohan, 15,567 for Vegeta, 16,678 for
Future Trunks and 16,097 for Piccolo. Both runs completed the same 41 Legacy II
combat rounds with the same leaders and enemy types. The comparison checks
every objective before and after the hand-in, including the training step at
the first crossing.

| From Yamcha through the future story | Winning combat ticks | HP lost | EP spent | Attempts |
| --- | ---: | ---: | ---: | ---: |
| Regular full route | 14,198 | 622 | 403 | 32 |
| Early Journal | 12,256 | 453 | 435 | 32 |

These are two controller runs. Extra outings change the input timing, so the
difference cannot be attributed solely to levels. The totals omit travel,
menus and time spent earning the bonuses.

The other route took the main path into III before doing the Journal. The III
test uses staged story events and an ending fixture to reach the credits.
After Continue, the pilot used buttons for ten deferred paths, six fights and
all four reward pages. The wallet rose from 2,165 to 3,165 Z. All five fighters
gained 1,500 XP and Gohan gained nine additional points. Returning via West
City, reloading and trying to claim the finale again preserved the rewards.
The [fresh campaign run](R6_CAMPAIGN.md) subsequently reproduced all
52 claims after defeating Kid Buu and watching the credits. Its wallet
went from 84,310 to 85,310 Z during the claims. The two runs have
different starting balances and the same payout.

## Boundary cases

The [limit checks](../tests/r6_journal_limits.py) use private copies of two
earned departure saves. They stage starting balances and levels, then use
controller input for every transaction and drill.

- At 124, 349 and 1,549 Z the shop rejected the next available food. At
  exactly 125, 350 and 1,550 Z each purchase filled the corresponding stack
  to 255. The shop skipped earlier full stacks and refused another purchase
  without charging when all three were full.
- Starting one Z short of the 32-bit wallet maximum, the finale paid up to
  4,294,967,295 Z. Spending 125 Z and trying again after Continue left
  4,294,967,170 Z.
- With all first prizes already claimed, four deficits of 1, 500, 600 and
  1,351 XP closed in three wins. Extra practice stopped each reserve at 12,250
  XP, left Goku's XP unchanged and awarded only normal level-up points. Cancelling the
  result and attempting a fourth win after closure paid nothing.
- In a separate [archived save replay](../tests/journal.py), an unedited
  older departure had Vegeta at 9,602 XP. Three regular wins and three extra
  practices brought him to exactly 12,250. The original slot remained unchanged.

## Reproduce privately

Use installed local packs and the Windows test executable built with
`Build-Windows.ps1 -Test`. Start from a fresh PowerShell 7 session at the
repository root. The following commands run the ordinary comparison and both
Journal tests in their own processes. Private logs and saves stay under
`checks/`.

```powershell
$exe = python -B -c "import sys; sys.path.insert(0,'tests'); from replay_trace import test_binary; print(test_binary())"
$dir = New-Item -ItemType Directory -Path ("checks/r6-" + [guid]::NewGuid())
& $exe play_legacy_two --ignored --nocapture --test-threads=1 *> "$dir/base.log"
if ($LASTEXITCODE) { throw "Baseline failed" }
$env:WF_R6_JOURNAL = "1"
try {
    foreach ($test in "play_legacy_one","play_legacy_two","play_third") {
        & $exe $test --ignored --nocapture --test-threads=1 *> "$dir/$test.log"
        if ($LASTEXITCODE) { throw "$test failed" }
    }
} finally {
    Remove-Item Env:WF_R6_JOURNAL
}
Get-Content "$dir/play_legacy_one.log","$dir/play_legacy_two.log","$dir/play_third.log" |
    Set-Content -Encoding utf8 "$dir/routes.log"
python -B -m tools.audit.balance "$dir/routes.log"
python -B tests/r6_journal.py "$dir/play_legacy_two.log" "$dir/play_third.log" --baseline "$dir/base.log" --exe $exe
```

The [replay check](../tests/r6_journal.py) prints its new output directory on
the first line. Pass that directory to `python -B tests/r6_journal_limits.py`
with the same `--exe` argument. The archived test additionally needs a private
pre-Journal II departure with a reserve still below level 50 after the first
three wins.
