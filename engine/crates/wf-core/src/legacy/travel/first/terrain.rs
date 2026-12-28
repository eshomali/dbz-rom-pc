//! Legacy I field records are independent of quest completion. Health applies
//! once upon entering a contiguous patch. A broken obstacle never pays XP.
use super::*;
use crate::world::Collision;
use serde::{Deserialize, Serialize};
use std::hash::{Hash, Hasher};

#[derive(Clone, Copy, Default, Debug, Eq, PartialEq, Serialize, Deserialize)]
pub struct Contact(i32);
impl Contact {
    pub fn clear(&self) -> bool {
        self.0 == 0
    }
}
// Ordinary worlds have no Legacy I contacts. Preserve their replay hashes.
impl Hash for Contact {
    fn hash<H: Hasher>(&self, state: &mut H) {
        if !self.clear() {
            self.0.hash(state);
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
}
#[derive(Clone, Copy, Debug)]
enum Effect {
    Health(i32),
    Hint(&'static str),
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

// Authored field guidance, not original dialogue or a substitute for a
// script callback. The source pairs are opaque IDs. Reject new pairs for
// review rather than turning an unknown script into a successful hand-in.
fn hint(room: usize, talk: [u8; 2]) -> Option<&'static str> {
    Some(match (room, talk) {
        (1, [0, 2 | 18 | 16]) => "Look for the missing issues",
        (2, [0, 4 | 6 | 14 | 82]) => "X breaks nearby obstacles",
        (3, [0, 20 | 22 | 24 | 88]) => "Keep to the safe path",
        (5, [0, 26]) => "Help the town before the crater",
        (7, [0, 28 | 32 | 34]) | (8, [0, 37]) => "Check Flight for town tasks",
        (10, [44, 0]) => "Follow Snake Way",
        (12, [0, 10 | 39 | 44]) | (12, [25, 10]) => "Use short flights between islands",
        (13, [0, 46 | 48]) | (14, [0, 53]) => "Finish training before returning",
        (15, [0, 90]) => "The return leads to Earth",
        (18, [0, 55]) | (20, [0, 62 | 64]) | (21, [0, 84]) => "Check the city for trouble",
        (19, [0, 58 | 60]) => "Rest here for a little health",
        (22, [43, 29]) => "Return the boy home first",
        (24, [0, 12 | 66]) => "Search the huts around the village",
        (28, [43, 33]) | (28, [0, 70]) => "Check both temple seals",
        (31, [0, 72 | 74]) | (33, [0, 92]) => "Use short flights to reach shelter",
        (34, [0, 76]) => "Head toward the ship",
        (38, [0, 97]) | (39, [0, 80]) => "Look for the recovery tank",
        (40, [43, 40]) => "The last crossing awaits",
        _ => return None,
    })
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
        for raw in src["zones"].as_array().ok_or("Missing zones")? {
            if raw.get("to").is_some() {
                continue;
            }
            let bounds: [i32; 4] = serde_json::from_value(raw["rect"].clone())
                .map_err(|_| "Invalid field rectangle")?;
            mode(&raw["mode"])?;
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
                Effect::Hint(
                    hint(room, pair)
                        .ok_or_else(|| format!("Unrecognized event in field {room}"))?,
                )
            } else if raw["message"] == true {
                Effect::Hint(match room {
                    9 => "Prepare for the crater fight",
                    10 => "Check-in station / Recovery",
                    21 => "Check the city streets",
                    29 => "Search the vault for a passage",
                    _ => return Err(format!("Unknown message in field {room}")),
                })
            } else {
                return Err(format!("Unknown field record in room {room}"));
            };
            terrain.zones.push(Zone {
                rect: rect(&raw["rect"])?,
                effect,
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
    if f.legacy_contact.0 == value || p.rec.hp <= 0 {
        return;
    }
    let hp = p.rec.hp;
    w.field.as_mut().unwrap().legacy_contact = Contact(value);
    if value != 0 {
        // Flights can set down near the edge. Exploration hazards may
        // injure a walker, never kill them during an arrival.
        crate::player::script_set_hp(w, i, (hp + value).max(1));
    }
}

pub fn field_hint(w: &World, h: &Hud) -> Option<&'static str> {
    let field = terrain(w, h.room)?;
    if nearby(w, h).is_some() {
        return Some(if priority(h) {
            "S+X  Break"
        } else {
            "X  Break"
        });
    }
    let amount = health(field, h.hero);
    if amount < 0 {
        return Some("Danger   Leave the hazard");
    }
    // One recovery patch spans an entire room. Its two local hints
    // would never appear if the general recovery notice took priority.
    field
        .zones
        .iter()
        .find_map(|z| match z.effect {
            Effect::Hint(text) if z.contains(h.hero) => Some(text),
            _ => None,
        })
        .or_else(|| (amount > 0).then_some("Recovery point"))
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
