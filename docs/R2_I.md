# R2 · Legacy I exploration

The local Legacy I pack supplies field positions, collision and source records. The Trilogy route supplies the story state, Revisit destinations and the short flights needed to cross gaps. Run the Windows `third_test::play_third` probe with output capture disabled and no `WF_THIRD_TEST_SLOT` override to collect both the earlier story checks and the postgame field walks.

## Field rules

- The three added exits and nine scene crossings still require their guided outcomes. Quest 33's fourth exit definition has reversed horizontal limits and the same destination as its direct warp. Installation now checks that both facts hold. The fruit pickup remains the approach to the working crossing.
- The 112 obstacles are breakable once per campaign. Strike with X beside one. S+X selects a field interaction where an objective or save pad would otherwise take priority. A nearby door has priority over a breakable. The game records the field and position in the save ledger. Breaking an object restores its original walk mask, including any underlying boundary. Combat and reserved landing strips retain their previous clearance. The four visual types use small, locally drawn markers. Object groups have no verified reward meaning, so breaking one awards no XP.
- Each of the 200 valid Snake Way damage regions affects the walker once on entry to a contiguous patch. Damage stops at one HP. The mandatory approaches to the palace and summit cross damage regions. The game reserves a four-pixel margin around the route from landing to objective and around travel anchors. Four recovery regions use their signed source values up to the current maximum. Loading a field starts a fresh contact. Four more damage rectangles have reversed vertical limits and no interior. The importer rejects unexpected values or inversions.
- The 47 talk pairs and 12 message regions select local field hints. These hints cannot grant items, complete objectives or unlock doors. The original dispatch and side effects remain open and require source-specific comparisons. A contextual hint alone cannot close those rows.

## Evidence and limits

The story probe checks the seven changed rectangles on disposable copies of the relevant before and after states. It checks the crater restriction, the Other World Revisit list and the lack of a body-swap escape.

The postgame probe selects each of 42 fields through Revisit and walks off and back to each pad. Each exit walk starts on a verified pad or a landing reached earlier in the same run. A cloned session follows the live walk mask with directional button presses, selects the threshold and activates it. The destination check covers the hero position, camera, facing, leader, form, 16 × 8 feet, an adjacent step, availability of Rest / save and unchanged quests. The required 123 crossings comprise 95 source zones, three added exits, nine scene crossings and both directions of eight short flights.

The effects probe enters each of six representative health regions twice with a controlled injury. It checks exact HP and idle contact after a snapshot restore. Only active contacts add a tagged extension to Trilogy snapshots. Classic snapshots and the manual slot format stay unchanged. The probe also approaches one solid obstacle by walking, breaks it and checks clearance after a save round trip and re-entry. This samples each health effect and one persistent break. Individual object and region interactions still need field-by-field review.

`tools/audit/r2_first.py` rejects incomplete walk logs, repeated crossings, unexpected destinations and starts disconnected from the previous landings. It joins the measured rows to the active source keys. The original inventory stays intact. Postgame access does not establish every earlier story state, leader or form.
