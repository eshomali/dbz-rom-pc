# R4 museum collection and Gogeta

All 40 exhibits were earned in Story and turned in on one save. Both partners could initiate fusion after a restart. This replaces the two provisional observations in the [animation review](R4_FINISH.md). R5 remains on hold.

## How the route was played

The Windows test build used the installed trilogy campaign. The starting slot was an earned postgame save with money, equipment and trained characters. It held zero exhibits, had no donation flags and lacked the fusion lesson. Its SHA-256 was `6db2b818df061b19c88b6c4512bb774e24d3299325b95ecb4a396a5438b30c53`, the same as the save produced by the earlier run 021. This is a postgame collection test. Start-to-finish validation belongs to 8H.

The controller driver tried routes, including different trade timings, while planning. The final runs used fresh profiles and only timed game buttons. They used no bookmarks, inventory fixture, flag edits, teleports outside the game's own moves or modified saves. The driver automated movement, dialogue, combat and the five inputs of the fusion dance. Each of the five recordings below ran twice, totaling 273,224 logic frames per pass. The verifier compared every controller mask, trace, draw log and resulting slot. It also compared the full screenshots used for the flight checks.

| Recording | Frames | Result |
| --- | ---: | --- |
| Collection, donations and save | 248,235 | Forty separate gains, then 25 donations in Hercule City and 15 in West City. The save menu wrote the slot. |
| Hercule Cafe | 12,244 | All 25 titles and descriptions across three rooms |
| Z-Fighter Museum | 6,060 | All 15 titles and descriptions. The sword display also opened correctly a second time. |
| Goku starts fusion | 3,215 | Dance, form 41, takeoff and all four banking directions |
| Vegeta starts fusion | 3,470 | Switched on the save pad, then independently repeated both flight actions |

Each follow-up loaded the slot saved in West City. The saved file was identical across passes, with SHA-256 `4298eed5ab091d3d192dd6682afc463975b97904e71622e3a5e9c38b5d937eba`. Normal player profiles were left alone.

## Acquisition and display checks

| IDs | Sources observed |
| --- | --- |
| 43, 53–55, 64, 65, 68, 71 | Chests including the two Instant Transmission routes and the locked chest in East District 439 |
| 44–49 | Six ninja bandana trades in Fukurou Forest |
| 50, 66, 67 | Purchases for 30,000, 25,000 and 50,000 Zenie |
| 51, 52, 56, 59, 60, 62 | Six separate food and supply trades at the lighthouse |
| 57, 70, 76 | Searches in East District 439, the bedroom and Kami's Lookout |
| 58, 69, 78, 82 | Airship boss, desert prop, train boss and Pilaf's Castle encounter |
| 61, 63 | Three-lap school race and the West City steak trade |
| 72–75, 81 | Conversations in Goku's house, the Cave of the Ancients, Dr. Brief's lab, Yemma's Office and Grand Kai's Mansion |
| 77, 79 | Summit pickup and the Southwest Forest pickup after circling Yajirobe |
| 80 | Caught a red snapper and traded it to Korin |

The last item was the Power Pole at frame 229,354. The inventory then held exactly one of each item from 43 to 82. Event 170 accepted the first 25. Event 189 accepted the final 15. Each removal set its matching display flag. All 42 flags including both completion flags persisted after reload. The final handoff at frame 246,159 added skill 12. The duplicate trigger records for item 70 cover the same display and yielded one correct interaction per press from two approach positions.

## Flight evidence

On sheet 93, departure event 515 selects poses zero and two directly. Both were visible for action 15. The first changed 334 pixels at frame 1,975 in the Goku recording and 2,230 in the Vegeta recording. After the transition from West City to the world map, action 17 showed all 16 banking cels in each recording, turning both ways in forward and reverse flight. Only displayed cels matching the action and facing count. The renderer measured the difference made by removing the player draw from the same frame. No flight art change was needed.

## Fixes during play

* The school race stopwatch only advanced while a pending script action was polled. Both fast and slow finishes could report one tick. The clock now advances once per active logic tick and pauses in menus. The [race tests](../tests/r4_school.py) earned the shoes at 941 and 1,027 ticks, and correctly withheld them at 1,028 and 1,614.
* Other World accepted input without identifying the destination. The renderer now uses the active travel trigger and the installed label, with outlined brackets around the selected point. Earth, Yemma's Office, HFIL, Heaven, Grand Kai's Planet and Planet of the Kais all kept their label and cursor past 285 frames. Each arrived with the same map and player state as before the repair.

## Local verification

Open `checks/museumR4/index.html` on the original workstation for the 40 records and local screenshots. The [verifier](../tools/audit/r4_natural.py) also produces a machine-readable report and updates the two rows in a separate copy of each earlier review. The earlier campaign exclusions and blank slots retain their original evidence.

The commands below require the private recordings, existing review data and installed packs. Use a new output folder for a new pair of runs. The review command checks the saved pair without playing it again.

~~~powershell
python -B -m tools.audit.r4_natural --exe checks/museumR4/final.exe --out checks/museumR4/new-pair
python -B -m tools.audit.r4_natural --exe checks/museumR4/final.exe --out checks/museumR4/rechecked --review-only
python -B tests/r4_school.py --exe checks/museumR4/final.exe
python -B -m unittest tests.test_r4_natural tests.test_r4_school
~~~

Only source, tests and documentation belong in Git. Imported packs, executable files, saves, controller recordings, screenshots and generated reviews stay local.
