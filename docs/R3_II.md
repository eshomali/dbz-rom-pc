# R3 · Legacy II Journal

The Windows Journal now has seven pages. Its original 52 stops keep their
order, map numbers and receipt IDs. The three **Memories** pages add 32
one-time outings. They let the player revisit an earlier event after a story
change or during a later trip from III. An outing puts a marker on the
imported map. Its result recalls the scene in the past tense. It does not put
a historical NPC in the current party, revive a speaker or move the story
backward.

Select **Journal** in Flight. Change pages with left and right, highlight an
entry with up and down, and confirm to travel. Walk to the marker, inspect
it and follow any drill prompts. Confirm the result to return to the active
objective. Cancel before confirmation to leave the receipt unclaimed.
Completed entries stay marked after saving and returning. Roshi's lessons
also unlock charged melee during the II campaign. Hold attack through
the first punch, wait for the charge cue and release.

## How to read the evidence

[The Journal audit](../tools/audit/r3_journal.py) joins three separate things.

1. It reads all 43 pairs of predicates from the verified standalone US II
   image and checks their categories against the installed journey pack.
   The menu at offset `0x4A90` tests the pointer at row offset 4 first. A
   nonzero result appends to the **finished** group and skips the second
   test. Offset 8 at `0x4AB8` gives **active** when nonzero. Otherwise the row
   is hidden. The audit checks the control flow, both evaluator calls and
   the tab identity. It tests the display rule on all 730 local input
   combinations across the 43 rows. Some combinations cannot occur during
   normal play. This resolves the display polarity left open by the
   earlier [story inventory](../tools/audit/story_second.py).
2. It checks at least one static writer for each of 71 distinct flag or
   item inputs, plus flag 65 for the key handoff. The evidence includes
   placed NPCs, enemies, triggers, pickups, switches and two redirects.
   A script call establishes a possible change. It does not establish that
   every alternate branch was reached on a cartridge.
3. It checks the two Windows test paths against their route definitions,
   requiring each objective to be active before completion, the previous
   goal to be complete, the correct room, portrait ID, leader and ledger
   changes, and the expected outing receipts in prerequisite order. A
   portrait ID identifies the objective icon. Speaker checks use the NPC
   records separately.

The following columns use ALFE flag numbers and positive item counts
prefixed by **i**. **+** means all terms. **or** means at least one term.
**Seven** means 162, 163, 164, 185, 186, 187 and 188. The right column
describes the Windows adaptation. Bold indices are the 13 previously
unmatched topics. The original 43 topics and the 84 Windows outings are
different lists.

| Topic | Active | Finished | Windows outcome |
| --- | --- | --- | --- |
| 00 | 195 | Never | Dende after victory at the Lookout. The earlier hunt has a different trigger. |
| 01 | 191 | 193 | Games arrival and first duel. |
| 02 | Seven | 191 | Wishes turn-in after all seven pickups. |
| 03 | 158 | Seven | Radar and seven individual collection receipts. |
| 04 | 154 | 157 | Guided announcement and a separate family TV memory. |
| **05** | 154 | 156 | Bulma's workshop memory after finding Roshi. |
| **06** | 151 | 154 | Roshi at Capsule Corp after Perfect Cell. |
| 07 | 149 | 151 | Absorption of 18 and the Perfect Cell encounter. |
| 08 | 148 | 149 | Guided chamber training occurs earlier, before island defense. |
| 09 | 144 | 148 | Fight 17, then Cell absorbs him. |
| **10** | 143 | 144 | Lookout meeting recalled after Goku's recovery. |
| 11 | 141 | 143 | Recovery advances availability. Goku can lead again after mastery. |
| 12 | 136 | 140 | The basement blueprint objective includes the computer. |
| 13 | 132 | 136 | Gingertown battle. |
| 14 | 131 | 132 | The shell investigation covers the discovery. |
| 15 | 129 | 131 | The same investigation covers the machine. |
| 16 | 127 | 129 | Piccolo's union grants his move and stat increases. |
| 17 | 126 | 127 | Vegeta's duel with 18. |
| 18 | 86 | 126 | Northern trail, cliff, mountains and lab. |
| 19 | 77 | 86 | The guided southern meeting occurs before the defense. |
| 20 | 69 | 77 | Evacuation, virus, 19 and Gero. |
| 21 | 66 | 68 | End of training and the time jump. The city key remains optional. |
| **22** | 62 | 66 | Recover the city key and give it back to the mayor. |
| **23** | 58 or 59 | 62 | Village report after the mayor's request and nest defense. |
| 24 | 57 | 58 or 59 or 60 | The guided convoy request is separate from the village memory. |
| **25** | 30 | 57 | Food, music and the parade rendezvous. Piccolo already joins through city progression. |
| 26 | 29 | 30 | West City and Flight access. |
| 27 | 11 | 26 | Scout the landing, confront Frieza and witness Goku's return. |
| **28** | 2 | 4 | School book memory after visiting home. |
| **29** | 158 | i45 | Dende starts the radar event. Bulma's memory checks the existing radar. |
| 30 | 91 | 97 + 112 + 123 | Three generators, three individual parts and three installations. |
| 31 | 48 | 34 | Record errand and music delivery. |
| 32 | 33 or 37 | 48 | Jungle rescue and food delivery. |
| 33 | 38 | 43 | Guided convoy rescue combines the highway rescues. |
| 34 | i24 | i22 | Return the part to Bulma for the scouter. |
| 35 | i23 | 205 | Exchange her note at the electronics shop. |
| 36 | 30 | i22 or i23 or i24 | Cargo return and the separate scouter order. |
| **37** | 206 | i1 | Researcher, 25 unique capsules and a single reward. |
| **38** | 211 | 298 | Seven separate rescues and a send-off. |
| **39** | 69 | 215 + 216 + 217 | Roshi's three fighter-specific charged attacks. |
| 40 | 55 | 221 | The captive's award counts toward the 25. |
| **41** | 208 | 210 | Scouter detection, Newman's wolf and the stolen research. |
| **42** | 134 | 219 | Obtain bait and trade it to the angler for one of the 25. |

## Why the changes are separate from main progression

- **City and parade.** The book pickup is item 37 in area 20. Actor 72 in
  area 65 takes the food and music items. Actor 103 appears after 34 and
  before 57. In City Hall, actor 89 changes positions as 60, 65 and 66
  advance. One branch sets both 58 and 59. The alternative finish through
  60 comes from enemy class 101 in area 105. The report trigger checks
  60 with 62 clear. Area 121 gives item 39 and flag 65. The mayor removes
  the key and sets 66. The memories replay these events in one order after
  the relevant errands. They do not consume the player's earned supplies,
  remove party access or create a new compulsory door.
- **Equipment and the spy.** Bulma's note (23), the shop part (24) and
  scouter (22) are separate from the guided gravity drive and Lost Plans
  chip. The workshop can also supply a missing scouter and clear the
  earlier items in ALFE. In area 146 the trigger reads item 22 with 208
  clear. The class 74 opponent in area 155 sets 210 and awards a red
  access card (41). In Windows, Vegeta defeats the spy in the guided
  gravity encounter. The audit checks his form and new move. The recalled
  result records the card with no duplicate XP, extra key or gate change.
- **Roshi and friends.** Actor 88 has multiple placements. The selected
  training position in 294 requires 130 clear. Another requires 143 with
  151 clear. Actor 88 in 147 requires 151 with 195 clear. The two events
  check source fighter slots 0, 1 and 2 and set 215, 216 and 217.
  The Windows drills require Gohan, Piccolo and Vegeta respectively in II.
  A postgame visit recalls the lesson with the preserved roster and keeps
  the returning leader. These drills are separate from the paid sparring
  rounds 212–214. Actor 23 in 149 handles the workshop. The family TV
  trigger is in 160. The two memories may follow Roshi in either order.
  The Lookout trigger in 263 requires 143 with 144 clear.
- **Radar and wishes.** ALFE's workshop reads 158 and item 45, and can
  grant 45. The Windows hunt starts with the radar event at the guided
  Dende step. Six pickups and the Tao fight give items corresponding to
  29–35 in a fixed order. The audit checks the exact prior inventory at
  every step. ALFE removes all seven items at turn-in. Windows retains
  historical receipts and sets the returned event once. Actor 36 at
  the later Lookout position in 261 requires 195. The reminder itself
  has no ALFE completion test. Its Windows outing gets a local receipt.
- **Generators.** ALFE groups 94–96 in 219, 109–111 in 241 and 120–122
  in 252 feed 97, 112 and 123. Each group has three distinct switch
  callbacks. Loose parts 114–116 are collected one at a time and exchanged
  for 117–119 at the relay. Each installed part enables its own lab switch.
  Windows uses the three pickup positions in 252. Pick any part, install
  it at the relay in 247 and return for another. Each installation has
  a distinct input sequence and matches exactly one part. Attempting
  to carry two parts, install a missing one or run the final lab drill
  before all three installations fails. The three switches per generator
  use a single drill at that map's approach. This leaves the existing
  guided lab route and field collision unchanged. The probe completes the
  three groups in different orders and checks the final message and count.
- **Returning collections.** The [8G checks](../tools/audit/optional.py)
  retain 25 unique awards and seven rescues. The bait exchange consumes
  item 44 and gives item 17 in ALFE. Its Windows receipt 219 is one of
  the 25. The capsule turn-in and ship send-off each pay 250 Z once.
  The Cooler trip remains separate.

## Relay controls on the original and in Memories

In [staged source checks](../tools/audit/r3_source_ii.py), Gohan tried all
three pickups separately in area 252. Trying another pickup while carrying
one part kept only the first flag. Holding B for 24 frames spent two energy
points before pickup and zero while carrying each part. Separate area 247
branches began with the corresponding loose flag and the earlier parts
installed. Each delivery consumed its loose flag, set the matching
installation flag and restored the two-point energy cost. The third
delivery also set 93.

A separate check of part 114 compared the same starting position with and
without the part. Holding A for ten frames entered the melee attack only
when empty-handed. A run covered 45 pixels and a walk covered 24 in each
case. Start still opened the menu in both. These probes isolate specific
controls and the original pickup and delivery handlers. They use staged
room entries and do not measure the trip between them.

The Windows Journal remembers the outstanding part across visits. A pickup
and its installation are separate trips from the current objective. The
receipt prevents taking another part until installation, but it does not
apply a carrying state to the fighter during unrelated battles or disable
melee and ki attacks between outings. The memory preserves the order constraint
without extending the original lab restriction into the rest of the
campaign.

## Roshi's lessons

The two event lists at `0x3E3A8C` and `0x3CE79C` select the fighter,
check that fighter's lesson flag, call native 83 with the fighter and
zero, then set the flag. The routine at `0xAA7C` sets mask 4 on the
chosen fighter's record. The menu reads that mask at `0x369C` to select
the charged attack description. At the end of a punch, the held attack
button and the same mask at `0x85D0` allow controller 39. That controller
waits 16 updates and cancels an early release. Its release timing comes
from the current form descriptor.

| Fighter | Receipt | Attack | Hit opportunities after release | Advance per update |
| --- | --- | --- | --- | --- |
| Gohan | 215 | Kick | 8, 16 | 1 pixel |
| Piccolo | 216 | Spinning punch | 4, 8, 12, 16 | Stationary |
| Vegeta | 217 | Two-fist slam | 12, 16 | 1 pixel |

A staged interaction in area 294 ran the first lesson script for each
fighter. The chosen record changed from 0x41 to 0x45 and the corresponding
lesson flag appeared. Separate tests in area 252 compared each record
value from the same starting position. Holding A for 38 frames and releasing
for 12 selected a different motion with the lesson. Gohan and Vegeta
advanced 12 pixels by that sample. Piccolo remained in place. Those samples
used forms 2, 6 and 8 respectively for Gohan, Piccolo and Vegeta. They
measure motion in those forms, without establishing every form's behavior
or enemy damage.

The Windows implementation checks the receipt of the current leader
after the ordinary punch. It uses the 16-update charge, 24-update
release, movement and hit opportunities from the source. Collision
can stop movement and an enemy can interrupt the attack. The native
Buu's Fury sprites, melee frames, hit rectangle and damage rules still
apply. The receipt takes no ki slot. The unlock is dormant in Classic,
III and the postgame return. Previously earned lessons work immediately.

## Relay save compatibility

New pickups use receipts 114, 115 and 1116. Installation receipts are
117, 118 and 119. The right part uses 1116 because older saves used 116
for the whole set. Older 116 alone credits all pickups and allows the
three installations in any order. An older 93 also credits all three
installations. The save checker rejects duplicate claims using both old
and new receipts and two loose parts in a new run. No new slot field is
required.

## Verification boundary

The Windows probes require 83 guided transitions per path, including 15
deferred errands on the direct path. They branch from earned state to
exercise 52 existing and 32 additional visits per path. The new visits
check cancellation, wrong leaders for lessons in II, prerequisite locks,
the return pad, one receipt per success, reward preservation and reload
after every claim. The branch restores the prior snapshot and removes
its temporary inputs before the existing replay continues. No outing
becomes a Continue destination. The [combat probe](../engine/crates/wf-native/src/legacy_test/lesson.rs)
compares held attacks before and after each lesson on both routes.
It requires a confirmed receipt, a save round trip, a blocked second
claim and damage during a permitted release window against 19 or Gero.
The [Journal probe](../engine/crates/wf-native/src/legacy_test/optional.rs)
uses separate slot data for historical and invalid receipt combinations.

Run the synthetic checks with
`python -B -m unittest discover -s tests -p test_r3_journal.py`.
The local R3 report also needs the verified US source, installed private
pack and passing Windows logs for both paths. Old R2 progress lines
establish a baseline only. Missing either successful test or any required
transition or visit prevents a verified result. The report checks the
adaptation and source facts above. It does not reproduce the original
event VM, certify every branch, measure balance or replace the continuous
8H playthrough.
