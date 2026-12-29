//! Legacy I field records are independent of quest completion. Health applies
//! once upon entering a contiguous patch. A broken obstacle never pays XP.
use super::*;
use crate::world::Collision;
use serde::{Deserialize, Serialize};
use std::hash::{Hash, Hasher};

#[derive(Clone, Copy, Default, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(from = "i128", into = "i128")]
pub struct Contact {
    health: i32,
    read: u16,
    pub(in crate::legacy) encountered: u64,
}
// Postcard signed varints retain exactly the old i32 encoding when
// only health is present. The upper bits track this map's consumed calls.
impl From<Contact> for i128 {
    fn from(c: Contact) -> Self {
        if c.read == 0 && c.encountered == 0 {
            return c.health as i128;
        }
        (i128::from(c.encountered) << 48) | ((c.read as i128) << 32) | c.health as u32 as i128
    }
}
impl From<i128> for Contact {
    fn from(n: i128) -> Self {
        Self {
            health: n as i32,
            read: if n < 0 { 0 } else { (n >> 32) as u16 },
            encountered: if n < 0 { 0 } else { (n >> 48) as u64 },
        }
    }
}
impl Contact {
    pub fn clear(&self) -> bool {
        self.health == 0 && self.read == 0 && self.encountered == 0
    }
}
// Ordinary worlds have no Legacy I contacts. Preserve their replay hashes.
impl Hash for Contact {
    fn hash<H: Hasher>(&self, state: &mut H) {
        if !self.clear() {
            self.health.hash(state);
            if self.read != 0 {
                self.read.hash(state);
            }
            if self.encountered == 1 {
                true.hash(state);
            } else if self.encountered != 0 {
                self.encountered.hash(state);
            }
        }
    }
}

#[derive(Clone, Debug)]
struct Obstacle {
    at: Point,
    kind: u8,
    key: String,
    solid: bool,
}
impl Obstacle {
    fn bounds(&self) -> [i32; 4] {
        let (x, y) = self.at;
        [x, y, x + 16, y + 16]
    }

    fn present(&self, story: &Story) -> bool {
        !eras::has(story, &self.key)
    }

    fn distance(&self, (x, y): Point) -> u32 {
        self.at.0.abs_diff(x).max((self.at.1 + 4).abs_diff(y))
    }
}

#[derive(Clone, Debug)]
struct Zone {
    rect: [i32; 4],
    effect: Effect,
    mask: u16,
    mode: u8,
    imported: Option<Vec<String>>,
}
#[derive(Clone, Copy, Debug)]
enum Effect {
    Health(i32),
    Script(Script),
}
impl Zone {
    fn contains(&self, p: Point) -> bool {
        let (u, v) = (p.0 + 8, p.1 + 4);
        let [x, y, r, b] = self.rect;
        x <= u && u < r && y <= v && v < b
    }
}

#[derive(Clone, Debug, Default)]
struct Terrain {
    obstacles: Vec<Obstacle>,
    zones: Vec<Zone>,
    safe_runs: Vec<(Point, Point)>,
}
#[derive(Clone, Debug, Default)]
pub(in crate::legacy::travel) struct Features(Vec<Terrain>);

// New field guidance for older installations without the US text sidecar.
#[derive(Clone, Copy, Debug)]
struct Script {
    zone: usize,
    heading: &'static str,
    pages: &'static [&'static str],
}

#[derive(Debug)]
pub struct Reading {
    pub zone: usize,
    pub heading: &'static str,
    pub text: String,
    pub pages: usize,
    pub rows: usize,
    pub imported: bool,
    mask: u16,
}

fn event(room: usize, zone: usize, talk: [u8; 2]) -> Option<Script> {
    let pages: &'static [&'static str] = match (room, talk) {
        (1, [0, 2]) => &["One issue is still in the house."],
        (1, [0, 16]) => &["The other two issues are outside."],
        (1, [0, 18]) => &["Bring all three back to Roshi."],
        (2, [0, 4]) => &["Clear a path through the rocks.\nStrike from next to a boulder."],
        (2, [0, 6]) => &["A broken rock stays broken,\neven after you return."],
        (2, [0, 14]) => &["A short flight crosses the gap.\nLook for a travel marker."],
        (2, [0, 82]) => &["Follow the road to the bridge."],
        (3, [0, 20]) => &["Stay on the center of Snake Way."],
        (3, [0, 22]) => &["The path narrows ahead."],
        (3, [0, 24]) => &["The edges here will hurt.\nKeep moving toward the summit."],
        (3, [0, 88]) => &["Look for the summit crossing."],
        (5, [0, 26]) => &["Find the lost child and bring\nher home before the crater."],
        (7, [0, 28]) => &[
            "A child has gone missing.",
            "Look around town before you\nhead for the crater.",
            "Come back here to finish\nthe rescue.",
        ],
        (7, [0, 32]) => &["The rescue opens the crater road."],
        (7, [0, 34]) => &[
            "There is more to do in town.",
            "Open Flight for side trips.",
        ],
        (8, [0, 37]) => &["Check the next house for clues."],
        (10, [44, 0]) => &[
            "Check in before you leave.",
            "Snake Way leads to King Kai.",
            "Stay on the path and watch\nfor the palace crossing.",
        ],
        (12, [0, 10]) => &["Use the marked short flights\nto cross between islands."],
        (12, [0, 39]) => &[
            "Three spirits are missing.",
            "Look east, then south.",
            "The last one is to the west.",
            "Bring them back to their guide.",
        ],
        (12, [25, 10]) => &[
            "The fruit lies beyond the barrier.",
            "The guide can open the path\nonce all three spirits return.",
        ],
        (12, [0, 44]) => &["The fruit leads back to Snake Way."],
        (13, [0, 46]) => &["King Kai is waiting to train."],
        (13, [0, 48]) => &[
            "First, check in with King Kai.",
            "Try to catch Bubbles.",
            "Gregory is next.",
            "Learn the new technique before\nyou leave.",
        ],
        (14, [0, 53]) => &["Finish the lesson before returning."],
        (15, [0, 90]) => &["The road back leads to Earth."],
        (18, [0, 55]) => &[
            "A child needs a safe way home.",
            "Check the city streets next.",
        ],
        (19, [0, 58]) => &["Step inside to recover a little HP."],
        (19, [0, 60]) => &["Leave and come back to rest again."],
        (20, [0, 62]) => &["Look for a loose capsule in town."],
        (20, [0, 64]) => &["Bring the capsule to the lab."],
        (21, [0, 84]) => &["Check the park for trouble."],
        (22, [43, 29]) => &[
            "The fighting is up ahead.",
            "Make sure the child is safe and\nthe streets are clear.",
            "Find the survivors before you\ntake on the Saiyans.",
        ],
        (24, [0, 12]) => &["Restore the trees before heading\nfor the temple."],
        (24, [0, 66]) => &["Search around the village huts."],
        (28, [43, 33]) => &[
            "The temple holds three relics.",
            "Start on the west side.",
            "Then look to the east.",
            "The last relic is in the vault.",
            "Open the seals in order.",
            "West, north, then east.",
        ],
        (28, [0, 70]) => &["The vault lies beyond the relics."],
        (31, [0, 72]) => &["Get everyone to shelter."],
        (31, [0, 74]) => &["Check Flight for the evacuation."],
        (33, [0, 92]) => &["Reach the last shelter after\nthe guard fight."],
        (34, [0, 76]) => &["The road ahead leads to the ship."],
        (38, [0, 97]) => &["Search inside the ship for a tank."],
        (39, [0, 80]) => &["Recover before the last crossing."],
        (40, [43, 40]) => &[
            "The ship is behind you now.",
            "Watch your opponent's form.",
            "Each transformation changes\nthe fight.",
            "Look for Krillin after\nthe third form.",
            "The final crossing opens there.",
        ],
        _ => return None,
    };
    let heading = match talk[0] {
        43 => "King Kai",
        44 => "Check-in",
        25 => "Spirit guide",
        _ => "Field notes",
    };
    Some(Script {
        zone,
        heading,
        pages,
    })
}

fn message(room: usize, zone: usize) -> Option<Script> {
    let pages: &'static [&'static str] = match (room, zone) {
        (9, 0) => &["Prepare for the crater fight."],
        (10, 1) => &["Recovery station. Step onto\nthe healing spot to restore HP."],
        (21, 1) => &["Check the north streets and park."],
        (29, 35) => &["West vault. Check the side doors."],
        (29, 36) => &["North hall. Look for a seal."],
        (29, 37) => &["South hall. Search for the relic."],
        (29, 38) => &["The first seal is in the west."],
        (29, 39) => &["Find all three relics before\nyou open the seals."],
        (29, 40) => &["The north seal opens second."],
        (29, 41) => &["The east seal opens last."],
        (29, 42) => &["Check the eastern passage."],
        (29, 44) => &["The last seal opens the next path."],
        _ => return None,
    };
    Some(Script {
        zone,
        heading: "Notice",
        pages,
    })
}

pub fn reading(w: &World, h: &Hud) -> Option<Reading> {
    if h.combat || h.won {
        return None;
    }
    let field = terrain(w, h.room)?;
    let contact = w.field.as_ref()?.legacy_contact;
    field.zones.iter().find_map(|z| {
        let Effect::Script(script) = z.effect else {
            return None;
        };
        if contact.read & z.mask != 0 {
            return None;
        }
        let [x, y, r, b] = z.rect;
        let (u, v) = h.hero;
        // The US dispatcher requires the entire foot inside the rectangle.
        // The single airborne-only call belongs to the east short flight.
        let inside = x <= u && y <= v && u + 16 <= r && v + 8 <= b;
        let mode = if h.room == 31 && h.hero == (680, 200) {
            2
        } else {
            1
        };
        let page = match h.panel {
            Panel::Closed if inside && z.mode & mode != 0 => 0,
            Panel::Inspect { zone, page } if script.zone == zone => page,
            _ => return None,
        };
        let (text, pages) = match &z.imported {
            Some(pages) => (pages.get(page)?.clone(), pages.len()),
            None => (script.pages.get(page)?.to_string(), script.pages.len()),
        };
        Some(Reading {
            zone: script.zone,
            heading: script.heading,
            text,
            pages,
            rows: script.pages.len(),
            mask: z.mask,
            imported: z.imported.is_some(),
        })
    })
}

pub(in crate::legacy) fn turn_page(w: &mut World, h: &Hud, k: u16) -> Panel {
    let Panel::Inspect { zone, page } = h.panel else {
        return Panel::Closed;
    };
    if k & input::B != 0 {
        return Panel::Closed;
    }
    let Some(note) = reading(w, h) else {
        return Panel::Closed;
    };
    if k & input::A == 0 {
        return h.panel;
    }
    if page + 1 < note.pages {
        return Panel::Inspect {
            zone,
            page: page + 1,
        };
    }
    // Both US callbacks remove themselves from the active trigger list.
    // The talk continuation is temporary. A new area load resets the list.
    w.field.as_mut().unwrap().legacy_contact.read |= note.mask;
    Panel::Closed
}

pub(in crate::legacy::travel) fn read(pack: &Campaign) -> Result<Features, String> {
    let mut fields = Vec::new();
    for (room, src) in pack.source.iter().take(ROOMS).enumerate() {
        let mut terrain = Terrain::default();
        for raw in src["obstacles"].as_array().ok_or("Missing obstacles")? {
            let (x, y): Point = serde_json::from_value(raw["at"].clone())
                .map_err(|_| "Invalid obstacle position")?;
            let kind = raw["kind"]
                .as_u64()
                .filter(|k| *k < 4)
                .ok_or("Unknown obstacle")? as u8;
            if !(0..=2032).contains(&x) || !(0..=2032).contains(&y) || x % 8 != 0 || y % 8 != 0 {
                return Err("Invalid Legacy I obstacle position".into());
            }
            if terrain
                .obstacles
                .iter()
                .any(|o| o.at.0.abs_diff(x) < 16 && o.at.1.abs_diff(y) < 16)
            {
                return Err(format!("Overlapping Legacy I obstacles in room {room}"));
            }
            terrain.obstacles.push(Obstacle {
                at: (x, y),
                kind,
                key: format!("i.break.{room}.{x}.{y}"),
                solid: false,
            });
        }
        let mut calls = 0;
        for (zone, raw) in src["zones"]
            .as_array()
            .ok_or("Missing zones")?
            .iter()
            .enumerate()
        {
            if raw.get("to").is_some() {
                continue;
            }
            let bounds: [i32; 4] = serde_json::from_value(raw["rect"].clone())
                .map_err(|_| "Invalid field rectangle")?;
            let movement = mode(&raw["mode"])?;
            let effect = if let Some(hp) = raw["hp"].as_i64() {
                match (room, hp) {
                    (3, -10) | (11, -100)
                        if matches!(bounds, [161, 1481, 247, 1415] | [281, 593, 319, 503]) =>
                    {
                        // Two reversed rectangles on each copy of Snake Way.
                        // They have no interior. Reordering would invent hazards.
                        continue;
                    }
                    (3, -10) | (11, -100) | (19, 2) | (10 | 22, 200000) | (37, 100000) => {
                        Effect::Health(hp as i32)
                    }
                    _ => return Err(format!("Unknown health patch in field {room}")),
                }
            } else if let Some(id) = raw.get("talk") {
                let pair =
                    serde_json::from_value(id.clone()).map_err(|_| "Invalid Legacy I talk pair")?;
                Effect::Script(
                    event(room, zone, pair)
                        .ok_or_else(|| format!("Unrecognized event in field {room}"))?,
                )
            } else if raw["message"] == true {
                Effect::Script(
                    message(room, zone)
                        .ok_or_else(|| format!("Unknown message in field {room}"))?,
                )
            } else {
                return Err(format!("Unknown field record in room {room}"));
            };
            let mut mask = 0;
            let mut imported = None;
            if let Effect::Script(script) = effect {
                mask = 1u16
                    .checked_shl(calls)
                    .ok_or("Too many Legacy I conversations in one field")?;
                calls += 1;
                if let Some(pages) = raw.get("pages") {
                    let lines: Vec<String> = serde_json::from_value(pages.clone())
                        .map_err(|_| "Invalid Legacy I field pages")?;
                    if raw["rows"].as_u64() != Some(script.pages.len() as u64)
                        || lines.len() < script.pages.len()
                        || lines.iter().any(|s| {
                            s.is_empty()
                                || !s.is_ascii()
                                || s.lines().count() > 2
                                || s.lines().any(|l| l.len() > 34)
                        })
                    {
                        return Err("Legacy I field page layout mismatch".into());
                    }
                    imported = Some(lines);
                }
            }
            terrain.zones.push(Zone {
                rect: rect(&raw["rect"])?,
                effect,
                mask,
                mode: movement,
                imported,
            });
        }
        fields.push(terrain);
    }
    Ok(Features(fields))
}

impl Network {
    // Reserve complete approach strips for both objective Flight and the
    // reward-in-place route. Doors and the pad must remain clear on reload.
    pub(in crate::legacy) fn protect_landings(&mut self, pads: &[Point], targets: &[Target]) {
        for (room, terrain) in self.terrain.0.iter_mut().enumerate() {
            let mut protect = vec![(pads[room], pads[room])];
            for (step, target) in steps().zip(targets) {
                if step.room == room {
                    protect.push((target.landing, target.at));
                }
            }
            for link in self.links.values().flatten() {
                if link.edge.from == room {
                    protect.push((link.approach, link.approach));
                }
                if link.edge.to == room {
                    protect.push((link.arrival, link.arrival));
                }
            }
            for ob in &mut terrain.obstacles {
                let [x, y, r, b] = ob.bounds();
                ob.solid = !protect.iter().any(|&((ax, ay), (bx, by))| {
                    x < bx + 24 && ax - 8 < r && y < by + 16 && ay - 8 < b
                });
            }
            if terrain
                .zones
                .iter()
                .any(|z| matches!(z.effect, Effect::Health(v) if v < 0))
            {
                // Snake Way hazards reach the mandatory approach to the
                // palace and the summit. Keep Flight and hand-ins safe.
                terrain.safe_runs = protect;
            }
        }
    }
}

pub(in crate::legacy::travel) fn block(
    route: &Route,
    story: &Story,
    col: &mut Collision,
    area: i32,
) {
    if story.flag(COMBAT) || story.flag(WON) {
        return;
    }
    let Some(f) = route.network.terrain.0.get((area - 1) as usize) else {
        return;
    };
    for ob in &f.obstacles {
        if ob.solid && ob.present(story) {
            col.mark_both(ob.bounds(), 0);
        }
    }
}

fn terrain(w: &World, room: usize) -> Option<&Terrain> {
    w.data
        .field
        .as_ref()?
        .lab
        .as_ref()?
        .legacy
        .as_ref()?
        .network
        .terrain
        .0
        .get(room)
}

pub fn scenery(w: &World, room: usize) -> impl Iterator<Item = (Point, u8)> + '_ {
    terrain(w, room)
        .into_iter()
        .flat_map(|f| f.obstacles.iter())
        .filter(|ob| ob.present(&w.story))
        .map(|ob| (ob.at, ob.kind))
}

fn nearby<'a>(w: &'a World, h: &Hud) -> Option<&'a Obstacle> {
    terrain(w, h.room)?
        .obstacles
        .iter()
        .filter(|ob| ob.distance(h.hero) <= 22 && ob.present(&w.story))
        .min_by_key(|ob| ob.distance(h.hero))
}

pub(in crate::legacy::travel) fn break_near(w: &mut World, h: &Hud) -> bool {
    let Some(ob) = nearby(w, h) else { return false };
    let key = ob.key.clone();
    let solid = ob.solid;
    let (x, y) = ob.at;
    let Some(book) = w.story.ledger_mut() else {
        return false;
    };
    if !book.events.insert(key) {
        return false;
    }
    if let Some(col) = w.col.as_mut().filter(|_| solid) {
        // Restore the original four tiles independently. Two HFIL rocks
        // straddle a natural boundary. Breaking them must not create a bridge.
        for u in [x, x + 8] {
            for v in [y, y + 8] {
                let tile = col.map.walk[(v as usize / 8) * GRID + u as usize / 8];
                col.mark_both([u, v, u + 8, v + 8], tile);
            }
        }
    }
    // Leave the attack input in place for the usual punch animation.
    true
}

fn health(f: &Terrain, at: Point) -> i32 {
    if f.safe_runs
        .iter()
        .any(|&((x, y), (r, _))| (x - 4..=r + 4).contains(&at.0) && at.1.abs_diff(y) <= 4)
    {
        return 0;
    }
    f.zones
        .iter()
        .find_map(|z| match z.effect {
            Effect::Health(v) if z.contains(at) => Some(v),
            _ => None,
        })
        .unwrap_or_default()
}

pub(in crate::legacy) fn touch(w: &mut World) {
    let Some(f) = w.field.as_ref() else { return };
    if f.area.world != WORLD
        || !(1..=42).contains(&f.area.area)
        || f.journey != Panel::Closed
        || w.story.flag(COMBAT)
        || w.story.flag(WON)
    {
        return;
    }
    let Some(i) = w.player_idx(0) else { return };
    let p = w.pl_ref(i);
    let Some(terrain) = terrain(w, (f.area.area - 1) as usize) else {
        return;
    };
    let value = health(terrain, (p.a.x >> 8, p.a.y >> 8));
    if f.legacy_contact.health == value || p.rec.hp <= 0 {
        return;
    }
    let hp = p.rec.hp;
    w.field.as_mut().unwrap().legacy_contact.health = value;
    if value != 0 {
        // Flights can set down near the edge. Exploration hazards may
        // injure a walker, never kill them during an arrival.
        crate::player::script_set_hp(w, i, (hp + value).max(1));
    }
}

pub fn field_hint(w: &World, h: &Hud) -> Option<&'static str> {
    let field = terrain(w, h.room)?;
    if nearby(w, h).is_some() {
        return Some(if priority(w, h) {
            "S+X  Break"
        } else {
            "X  Break"
        });
    }
    let amount = health(field, h.hero);
    if amount < 0 {
        return Some("Danger   Leave the hazard");
    }
    (amount > 0).then_some("Recovery point")
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn sample() -> Campaign {
        let mut pack = crate::legacy::campaign();
        pack.source = vec![json!({"zones": [], "obstacles": []}); ROOMS];
        pack
    }

    #[test]
    fn health_only_snapshots_are_backward_compatible() {
        for hp in [0i32, -10, -100, 2, 100000, 200000] {
            let bytes = postcard::to_allocvec(&hp).unwrap();
            let old: Contact = postcard::from_bytes(&bytes).unwrap();
            assert_eq!(
                old,
                Contact {
                    health: hp,
                    read: 0,
                    encountered: 0,
                }
            );
            assert_eq!(postcard::to_allocvec(&old).unwrap(), bytes);
            let new = Contact {
                health: hp,
                read: 0x1ff,
                encountered: 1 << 39,
            };
            let single = Contact { encountered: 1, ..new };
            let previous = (1i64 << 48) | (0x1ff << 32) | hp as u32 as i64;
            assert_eq!(postcard::to_allocvec(&single).unwrap(), postcard::to_allocvec(&previous).unwrap());
            assert_eq!(
                postcard::from_bytes::<Contact>(&postcard::to_allocvec(&new).unwrap()).unwrap(),
                new
            );
        }
    }

    #[test]
    fn contact_uses_the_center_of_the_foot_and_an_exclusive_end() {
        let mut pack = sample();
        pack.source[3]["zones"] = json!([
            {"mode":3,"hp":-10,"rect":[8,4,24,20]},
            {"mode":3,"hp":-10,"rect":[161,1481,247,1415]}
        ]);
        let data = read(&pack).unwrap();
        let terrain = &data.0[3];
        assert_eq!(terrain.zones.len(), 1);
        assert_eq!(health(terrain, (0, 0)), -10);
        assert_eq!(health(terrain, (15, 15)), -10);
        assert_eq!(health(terrain, (0, 16)), 0);
        assert_eq!(health(terrain, (16, 0)), 0);
        assert_eq!(health(terrain, (192, 1420)), 0);
    }

    #[test]
    fn protected_flight_strip_keeps_the_surrounding_hazard_live() {
        let mut pack = sample();
        pack.source[11]["zones"] = json!([{"mode":1,"hp":-100,"rect":[32,8,192,56]}]);
        let mut data = read(&pack).unwrap();
        let field = &mut data.0[11];
        field.safe_runs.push(((40, 24), (120, 24)));
        for x in 40..=120 {
            assert_eq!(health(field, (x, 24)), 0);
            assert_eq!(health(field, (x, 32)), -100);
        }
        assert_eq!(health(field, (32, 24)), -100);
        assert_eq!(health(field, (128, 24)), -100);
    }

    #[test]
    fn unknown_callbacks_and_inverted_regions_require_review() {
        let mut pack = sample();
        for bad in [
            json!({"mode":3,"hp":-10,"rect":[0,30,16,12]}),
            json!({"mode":3,"hp":-99,"rect":[0,0,16,12]}),
            json!({"mode":3,"talk":[0,255],"rect":[0,0,16,12]}),
            json!({"mode":4,"hp":-10,"rect":[0,0,16,12]}),
        ] {
            pack.source[3]["zones"] = json!([bad]);
            assert!(read(&pack).is_err());
        }
    }

    #[test]
    fn reject_rocks_that_would_reopen_other_rocks_when_broken() {
        let mut pack = sample();
        pack.source[2]["obstacles"] = json!([
            {"at":[8,8],"kind":0},{"at":[16,8],"kind":1}
        ]);
        assert!(read(&pack).is_err());
        pack.source[2]["obstacles"][1]["at"] = json!([24, 8]);
        assert!(read(&pack).is_ok());
    }
}
