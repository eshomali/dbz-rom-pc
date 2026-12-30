# R7 and R8 readiness review

The Windows release in this review has SHA-256 `d6cf9f94e1632bf0b11c6b57e24c338e6f6ecbfe21005d41ee403d30c9d94c59`. The matching test executable has SHA-256 `c46bd9757b5ffb432187f60fb0a59dfbca814a949e7d8b977973510f72230f1a`. The tests ran recorded inputs on installed packs in private profiles. A cold Continue starts a new Windows process. Observer checks cover intermediate frames. The release checks compare saved results.

## Replayed for this review

| Route | What passed |
| --- | --- |
| [Legacy I pickups](R7_FIRST.md) | From a cleared West City save, independent walks collected all 234 actors, including 24 under cover and 31 adjusted for collision. The fresh route checked seven supply grants. The deferred laboratory hand-in, Classic and an older pack without the pickup table passed separately. |
| [Legacy II stat items](R7_SECOND.md) | Both the forward Snow Pass order and reverse postgame order paid 30 claims, with four cancellations on each branch. The guard drop, replacement enemy, on-foot collection of all 30 prizes and school book, then cold Continue gave no duplicate payout. |
| [Inventory and icons](R6_ITEMS.md) | Both Classic and Trilogy repeated the 46 inventory cases. The private overlay checked 245 icon definitions, including the three non-square corrections. |
| [Party, credits and collection](R7_NATIVE.md) | Starting from the earned pre-party save, the credits, pyramid return and 40 donations took 274,035 release frames. Each cold restart used the previous release save. All three saves matched their archived observer references byte for byte. The final West City save held all 42 display and completion flags, zero exhibit items and skill 12 on both partners. |
| [Journal and guest](R7.md) | From a cleared West City slot, 60,152 release frames completed the deferred errands and 52 Journal claims. A cold Continue retained all 166 completed quests, the receipts, rewards and party switch. The observer checked 47 contact placements, the fish exchange and guest travel at all 56 destinations. |
| [Ordinary Legacy II maps](R7_SECOND.md) | Two release walks took 114,941 and 108,257 frames. The second used four alternate locations. Each earned 43 receipts and 500 Z after the errands. Attempting all 43 again from the Journal after a cold restart left progress and cash unchanged. The four saved results matched their archived observer references. |
| [Options and story progress](../tests/r8_visits.py) | Skipping title credits and letting the pause-menu credits finish preserved the Earth and cleared slots. Two West City trips worked in succession. The unfinished nest rescue survived title Continue, paid 125 Z once and stayed complete after launcher Continue. |
| [Save locations](R8_PADS.md) | The observer checked two save and Continue cycles at 148 locations. Of the 46 native locations, 10-30 and 4-1 used earned positions and 44 used staged positions. Separate release launches made two cold saves at each of 10-30 and 4-1. The observer verified 102 different on-disk saves during a single Revisit tour. Its final save matched the release after 83,728 frames. |
| [Unsafe saves](../tests/r8_pads.py) | Both fades, the temporary outing and the fight left the save intact. A safe save back home kept the earned prize. The 1,186-frame release run matched the observer's final save. |
| [Earned native arrivals](../tests/r8_arrivals.py) | The release reached all 46 native points from outside each room and saved again after 46 launcher and 46 title Continues. Checks included both variants of 7-1, scripted points 6-20 and 18-9, cooldowns at 7-5 and 8-1 and movement on the save input at 10-14 and 21-14. At 10-30 the observer confirmed the incoming shot could hit after waiting, moving or attacking. |
| [Recovery](R8_STORAGE.md) | A real Windows file lock blocked saving and retry succeeded. The health report preserved the profile. All three recovery options rejected damaged sources and restored intact copies, archiving each replaced generation. Title Continue worked after restoring the previous crossing. Sibling slots, the Classic sentinel and original files stayed intact. A new house trip repaired a damaged crossing and kept both good saves. |

## How the counts fit together

Fresh import audits matched the counts below. The current Legacy II inventory, rewards and placements also matched the final archived report. Thirteen focused collection, forage and placement checks passed against the installed maps and current report. The [register](READINESS_REGISTER.md) connects individual pickups to the new walks and receipt checks.

- [Legacy I](R7_FIRST.md) has 29 referenced items and 234 pickup actors at 232 positions, including 24 covered actors. Supplies can replenish. Windows adjusts 31 approaches for collision and allows the covered herb in room 14. Of the seven side chains, three town errands must finish before the crater. The other four can wait until the postgame.
- [Legacy II](R7_SECOND.md) has 50 definitions and 81 pickup records. There are 59 distinct fixed awards, four alternate placements sharing awards and 18 hidden records. The 25 capsule awards include 22 pickups and three NPC awards. The original 52 Journal receipts comprise 17 conversations, 22 pickups, four trophies, three sparring matches, five guest bouts and the finale. Another 32 Memories and 30 stat stops bring the menu total to 114. These overlap the field records. The 166 campaign objectives have their own completion checks.
- [Buu's Fury](R7_NATIVE.md) has 40 gallery items. The two co-located item-70 triggers share an outcome. The [opposite gallery order and isolated second trigger](R7_MUSEUM.md) are earlier checks. Earlier gear evidence covers the 17 distinct items from 18 fixed grants and 13 recipe outputs. It does not establish an equip and reload cycle for every shop and enemy drop.
- [Native saves](R8_PADS.md) count 43 regular objects, a second variant of 7-1 and two scripted points. The other 102 persistent destinations are 42 in Legacy I, Future Training and 59 in Legacy II.

## Save comparison and scope

The current Windows release ran 5,960,614 approach frames and 81,098 frames across 92 cold Continues. The 6,041,712 frames span overlapping branches. Each approach matched its fresh observer save. Both restart paths preserved the expected location and party state, advanced play time by 272 frames at 36 points and 89 frames at ten points, and backed up the preceding save. Across the seven initial routes and 39 remaining routes, all 138 control files and all 138 resulting saves matched their [earlier R8 counterparts](R8_PADS.md) byte for byte.

## Additional compatibility and failure checks

- The [party bridge](R8_BRIDGE.md) ran again on the pinned observer using the Legacy recordings, the 127,768-frame opening and the new R6 checkpoints. It checked both crossings, a KO and retry, the time jump, three fusions, the guest and Continue after credits.
- The [historical slot check](R8.md) upgraded an unsealed Classic save and recovered after corruption. Separate 96- and 157-quest slots, a postgame reserve and a Snake Way checkpoint loaded without changing sibling slots. The pre-training crossing still reached the mansion and title Continue. The game rejected all 12 deliberately damaged copies even with recalculated checksums.
- A 500-frame recording replayed on an identical copied pack. The game rejected an altered collision file for both the save and recording, detected removal of the file and rejected a reordered descriptor. The source profile remained intact.
- The [media check](R8_MEDIA.md) exercised four earned generations. Real Windows write denials on primary and backup files recovered in fresh processes. Injected partial writes and Windows error 112 covered manual and crossing saves, retry and title load. No physical disk was filled.

These checks cover separate branches and restarts. The three fresh continuous journeys belong to 8H and human first attempts remain deferred by the owner.

## Repeat on a private installation

Use the earned inputs described in the linked route guides. Keep inputs, profiles and output under ignored local directories. The credits and field commands also regenerate observer references. Use the West City slot from the direct story route with unfinished errands. Use the new Journal output directory as `$journalRun`. The arrival command runs all 46 routes sequentially.

~~~powershell
python -B -u tests/r7_native_credits.py $museumRecordings --exe $observer --release
python -B -u tests/r7_journal.py --epilogue $westCity --exe $observer
python -B -u tests/r7_contacts.py $journalRun $legacyThreeLog $secondReport --exe $observer --release
python -B -u -m tests.r7_forage $observer $westCity --fresh
python -B -u tests/r7_collect.py $snowSlot $returnSlot --prior-guard $oldProof --exe $observer --release
python -B -u tests/r8_visits.py $westCity $earth
python -B -u tests/r8_pads.py --early $early --late $westCity --revisit $island --departure $departure --exe $observer --release
python -B -u tests/r8_arrivals.py $campaign $city $islandReturn --observer $observer --jobs 1
python -B -u tests/r8_storage.py $journalRun $crossingProfile
python -B -u tests/r8_saves.py $mayor $oldDeparture $snake $revisit $classic --before-training $olderSnake
python -B -u tests/r8_media.py --observer $observer
python -B -u tests/r8_bridge.py $legacyRecordings $nativeRecordings --opening $opening --exe $observer
~~~
