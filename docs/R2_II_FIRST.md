# Legacy II first visits on Windows

The R2 controller checks reached **309 playable source areas on each route**.
The campaign has 310 Windows rooms for them because the present-day street
and future time machine in area 7 use different room IDs. Every route uses
60 guided rooms and 250 temporary rooms. Seventeen additional source areas
serve scripted scenes and area 176 is represented by Flight. Their R2
checks are documented in [R2_II.md](R2_II.md).

## What changed for the player

- The road at 13 needs Vegeta. The cave at 28 needs Goku. Party changes in
  temporary rooms now keep the character at the same spot, so Goku can
  take over inside the cave. The same change lets Piccolo open the wall
  at 97 and Future Trunks lead at 98. Party still offers only eligible
  characters. Rest still returns to a valid save pad.
- A two-way flight from Kame Island (298) to 299 opens after the first
  absorption. Previously the approach depended on area 306, which becomes
  a Dragon Ball destination after the wall in 310 has already disappeared.
  Vegeta can now reach that wall while the second form is active.
- The Highlands pad and quest are on one bank of 315. The path to 317 is
  on the other bank. Use the short flight between the two before entering
  Snow Pass. The link opens after the broadcast.

## Evidence from the two routes

| Check | Full | Main |
| --- | ---: | ---: |
| Registered signs including both labels | 22 | 22 |
| Controller checks of gates and their approaches | 40 | 35 |
| Expected refusals in those checks | 17 | 13 |
| Temporary-room exploration trips, including variant checks | 251 | 250 |
| Windows rooms reached by departure | 310 | 288 |
| Windows rooms reached including deferred side trips | 310 | 310 |

Full takes side quests before departure. Main clears the third era and
then returns for 22 deferred rooms. Both reached all nine post-training
layouts. Full reached the earlier layout of 103 during its dinosaur
excursion. Main first reached 103 after training because it deferred
that excursion.

Each test begins on a copy of the running campaign at the named objective.
The planner reads the available pads and field links. Each accepted trip
uses the Flight menu, directional input, the live interaction prompt and
the normal action button. The checks compare arrival collision, party,
earned XP, quest and reward state, and return coordinates. They do not
place the player at a door, grant levels or set progression flags.
The two campaigns continue from the original checkpoints. Consequently
these are independent trips at the observed story windows. The unbroken
campaign and save sequence remain part of 8H.

## Gate outcomes

Names omit the `ii.` prefix. Two levels separated by a slash give Full
then Main. A level alongside a character-only door is the observed level,
not a new requirement. The source comparisons are in [R2_LEVELS.md](R2_LEVELS.md).

| Register | Observed approach and result |
| --- | --- |
| Label1, II01 | At `dream`, Gohan 32 came from his house through 17 and the present-day street, opened the wall in 8 and entered 10. |
| II02 | At `evacuate`, Gohan 38 walked from South Island through 184 to 196 and back. |
| II03 | The route through North Pass required `track` complete. Gohan 39 opened 205 during `cliff` and made the round trip through 206. |
| II04, II05 | The forced Piccolo visit at `imperfect` failed at 272. The later entrance at 288 refused Trunks at `blueprints` and Gohan 42 at `chip` or `cure`. At `ball.1`, Gohan 50 entered 289, reached 292 and returned to 288. The two entrances share the same opening. |
| II06 | Piccolo 33 reached 97 from West City at `record` / `mayor`. |
| II07 | Full used Piccolo 50 on New Namek. Main used the registered Piccolo reserve at 53 after the credits. |
| II08 | Piccolo 40 / 39 opened 211 at `cliff` and reached 212 and back. |
| II09 | Piccolo 42 / 41 reached 268 from West Highway at `shell`. The route through 274 still needed `shell` complete. |
| II10 | Gohan was refused at `city`. Vegeta 35 crossed 13 → 22 at `jungle` / `parts`. |
| II11 | Vegeta 41 / 39 was refused at `cliff`. At `ball.1`, Vegeta 52 / 51 opened 230 and walked through 232 and back. |
| II12 | At `second.form`, Vegeta 46 / 45 took the new flight from 298, opened the wall at 310 and visited 311. |
| II13 | Piccolo reached 98 before Trunks could lead. Trunks 38 was refused at `evacuate`. At `ball.1`, Piccolo opened the earlier wall and Trunks 51 entered 107. |
| II14, Label2 | Trunks 40 entered 250 from the stasis room at `pod` and crossed back to 255. The alternate display shares this predicate. |
| II15 | Vegeta got as far as 28 at `jungle` / `parts`. At `ball.1`, switching to Goku 50 there opened 31. The longer cave route used all five switches and reached 41. |
| II16 | At `scout`, Trunks reached 55 and the story-locked short flight. At `home`, Goku 32 crossed the gap but failed the level 35 door. Goku 50 passed at `dende`. |
| II17 | Piccolo reached 217 at `cliff` while Goku was unavailable. Goku 50 opened the wall at `dende`. |
| II18 | Goku 50 reached 317 from the Highlands on the Snow Rescue branch at `dende`. The Dragon Ball visit tested the opposite approach from 320. The later Full trip refused Trunks after Goku’s sacrifice. Main returned after the credits with Goku 73. |
| II19 | Goku 51 opened 323 before the Games. The separate reload check confirms entry to 324 still requires the story hand-in. |
| II20 | The guest wall at 67 was story-locked on the West City visit. After four trophies the Journal route refused Hercule at 48 and accepted the fifth drill at 50. |

## Rechecking the evidence

Use the Windows and readiness commands in [R2.md](R2.md). The private
report places the two route summaries under `fields.second.first_visits`
and the individual gate runs on their matching register entries. Each
room’s `field_proof.first_visits` points to an objective or a captured
controller route. The area 7 street has a separate `present_street`
entry. Route indexes start at zero. Step zero is the initial pad.

The audit requires every recorded gate checkpoint and the actual return
to its origin. It separately verifies the connected trips through the
four lab switches, the two banks of 235, the earlier 284 branch and the
five-switch cave. Run the focused checks with
`python -B -m unittest discover -s tests -p 'test_r2_visits.py'`.
