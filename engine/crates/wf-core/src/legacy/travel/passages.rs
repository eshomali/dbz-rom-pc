//! II has many more map records than the guided campaign has save rooms.
//! Route resolved links through story anchors, keeping conditional branches distinct.
use super::*;
use crate::campaign::Fighter;
use serde::Deserialize;
use std::collections::{BTreeSet, VecDeque};

#[derive(Clone, Copy, Debug, Deserialize)]
pub(super) struct Gate {
    slot: usize,
    level: i32,
    matched: bool,
    clear: Option<u32>,
}
const LEADS: [(Fighter, &str); 5] = [
    (Fighter::Gohan, "Gohan"),
    (Fighter::Piccolo, "Piccolo"),
    (Fighter::Vegeta, "Vegeta"),
    (Fighter::FutureTrunks, "Trunks"),
    (Fighter::Goku, "Goku"),
];
impl Gate {
    pub(super) fn interior(slot: usize, level: i32) -> Self {
        Self {
            slot,
            level,
            matched: true,
            clear: None,
        }
    }
    pub(super) fn requirement(self) -> String {
        if self.slot == 5 {
            return "Hercule Lv 50".into();
        }
        let label = LEADS[self.slot].1;
        if self.level == 0 {
            label.into()
        } else {
            format!("{label} Lv {}", self.level)
        }
    }
    fn meets(self, current: i32, level: i32) -> bool {
        current == LEADS[self.slot].0.slot() as i32 && level >= self.level
    }
    // Revisit has no party selector. After the credits, use the requested
    // teammate's earned level. Kid Trunks cannot stand in for Future Trunks.
    pub(super) fn helper(self, s: &Story) -> Option<&'static str> {
        if self.slot == 5 {
            return None;
        }
        let (fighter, label) = LEADS[self.slot];
        let entry = s.ledger()?.roster.get(&fighter)?;
        let member = s.chars.get(fighter.slot())?.in_party();
        let available = if matches!(fighter, Fighter::Piccolo | Fighter::FutureTrunks) {
            !member && entry.absent_until.as_deref() == Some("ii.reserve")
        } else {
            member && entry.absent_until.is_none() && s.current != fighter.slot() as i32
        };
        (available && eras::has(s, eras::SECOND) && s.flag(third::CLEAR)).then_some(label)
    }
    pub(super) fn locked(self, s: &Story) -> Option<String> {
        if self.slot == 5 {
            return (!optional::guest_ready(s)).then(|| self.requirement());
        }
        let fighter = LEADS[self.slot].0;
        let allowed = s.ledger().is_some_and(|b| b.roster.contains_key(&fighter))
            && s.chars.get(fighter.slot()).is_some_and(|c| {
                c.in_party() && self.meets(s.current, c.rec.level)
                    || self.helper(s).is_some() && c.rec.level >= self.level
            });
        (!allowed).then(|| self.requirement())
    }
}
#[derive(Deserialize)]
struct Row {
    from: usize,
    to: usize,
    rect: [i32; 4],
    at: Point,
    kind: String,
    land_facing: u8,
    condition: Option<u32>,
    gate: Option<Gate>,
    review: bool,
}

// These seven West City doors are paired with direct exits from the
// corresponding buildings. A zero selector alone never grants access.
// The Trilogy adaptation uses the city visit as its own explicit condition.
fn city_door(e: &Row) -> bool {
    if e.condition != Some(0) || e.kind != "door" || e.gate.is_some() || e.review {
        return false;
    }
    let (x, y, height) = match (e.from, e.to) {
        (64, 85) => (296, 592, 248),
        (64, 94) => (248, 712, 248),
        (64, 83) => (512, 712, 248),
        (68, 80) => (272, 208, 248),
        (68, 82) => (416, 240, 248),
        (68, 78) => (160, 696, 312),
        (68, 86) => (288, 648, 312),
        _ => return false,
    };
    e.rect == [x, y, x + 9, y + 29] && e.at == (112, height)
}

// Added, milestone-gated approaches into otherwise disconnected field
// groups. Each destination has a physical return or onward exit. These
// paths do not award visits, collectibles, experience or quest receipts.
type Approach = (usize, Point, usize, Point, &'static str);
const APPROACHES: &[Approach] = &[
    (54, (400, 552), 52, (128, 216), "ii.return"),
    (52, (128, 216), 54, (400, 552), "ii.return"),
    (141, (120, 80), 142, (208, 440), "ii.evacuate"),
    (142, (208, 440), 141, (120, 80), "ii.evacuate"),
    (143, (264, 168), 144, (264, 168), "ii.evacuate"),
    (165, (168, 136), 167, (168, 136), "ii.gero"),
    // Reach the flight chain from the first island as soon as 17 is
    // absorbed. The coast pad only unlocks after 18 and the wall in 310
    // has already retired by then. This hop grants no visit to that pad.
    (298, (256, 316), 299, (168, 128), "ii.absorb17"),
    (299, (160, 124), 298, (264, 320), "ii.absorb17"),
    // Island flights use scripted takeoff, scene change, then landing.
    // Aim at the final walkable point, never the offscreen transfer frame.
    (299, (304, 364), 300, (232, 296), "ii.absorb17"),
    (300, (224, 292), 299, (312, 368), "ii.absorb17"),
    (300, (504, 340), 301, (184, 184), "ii.absorb17"),
    (301, (176, 180), 300, (512, 344), "ii.absorb17"),
    (301, (344, 324), 305, (192, 168), "ii.absorb17"),
    (305, (184, 164), 301, (352, 328), "ii.absorb17"),
    (309, (496, 372), 312, (80, 168), "ii.absorb17"),
    (312, (72, 164), 309, (504, 376), "ii.absorb17"),
];
pub(in crate::legacy) fn room(id: usize) -> usize {
    // Called by passage and field placement binding alike.
    // Map 7 also depicts a present-day street. Never share the future
    // time-machine save room or its quest actor with that street.
    if id == 7 {
        return PASSAGES + 7;
    }
    second::AREAS
        .iter()
        .position(|a| a.0 == id)
        .map_or(PASSAGES + id, |p| NAMES.len() + p)
}
pub(super) fn title(id: usize) -> String {
    format!("Passage {id:03}")
}

pub(super) fn allowed(s: &Story, room: usize) -> bool {
    if eras::has(s, eras::SECOND) {
        return s.flag(third::CLEAR);
    }
    if !eras::has(s, second::JOURNEY) || journey::future(s) {
        return false;
    }
    journey::unlocked(s, room)
        || (journey::open(s)
            && [91, 92, 93, 95]
                .iter()
                .any(|&shop| self::room(shop) == room))
}

#[derive(Default)]
pub(super) struct Routes {
    pub links: Vec<(Exit, Option<Gate>, Landing)>,
    pub anchors: BTreeMap<usize, Vec<usize>>,
}
impl Routes {
    pub fn rooms(&self) -> impl Iterator<Item = usize> + '_ {
        self.anchors
            .keys()
            .filter(|&&id| passage(id))
            .map(|id| id - PASSAGES)
    }
}

pub(super) fn routes(pack: &Campaign) -> Result<Routes, String> {
    let Some(rows) = pack.source.last().and_then(|v| v.get("travel")) else {
        return Ok(Routes::default());
    };
    let raw: Vec<Row> = serde_json::from_value(rows.clone())
        .map_err(|e| format!("Invalid Legacy II travel table: {e}"))?;
    if raw.len() != 655 || raw.iter().filter(|e| e.condition.is_none()).count() != 586 {
        return Err("Incomplete Legacy II travel table".into());
    }
    for e in &raw {
        let [x, y, r, b] = e.rect;
        if [e.from, e.to]
            .iter()
            .any(|&n| n == 0 || n == 176 || n > 326)
            || x >= r
            || y >= b
            || e.rect.iter().any(|v| !(-32..=2080).contains(v))
            || !(0..2048).contains(&e.at.0)
            || !(0..2048).contains(&e.at.1)
            || e.land_facing > 3
            || !matches!(e.kind.as_str(), "door" | "edge")
            || e.gate
                .is_some_and(|g| g.slot >= LEADS.len() || !(1..=200).contains(&g.level))
        {
            return Err(format!("Invalid II link {} to {}", e.from, e.to));
        }
    }
    // 1 -> 19 spans the future and present objective sets. Only the guided
    // timeline may make that handoff. The zero-tag 103 -> 102 record repeats
    // a direct edge and must not produce a second marker on that threshold.
    let eligible: Vec<_> = raw
        .into_iter()
        .filter(|e| {
            e.from >= 7
                && e.to >= 7
                && (e.condition.is_none_or(access::supported) || city_door(e))
                && (!e.review || matches!(e.from, 8 | 67 | 97 | 205 | 217 | 250 | 268 | 310 | 323))
                && e.gate.is_none_or(|g| {
                    g.matched
                        && matches!(
                            (e.from, g.clear),
                            (_, None) | (288, Some(282)) | (323, Some(195))
                        )
                })
        })
        .collect();
    let mut pairs: BTreeSet<_> = eligible.iter().map(|e| (e.from, e.to)).collect();
    let approaches = APPROACHES
        .iter()
        .copied()
        .filter(|&(from, _, to, _, _)| match (from, to) {
            (54, 52) | (52, 54) => pairs.contains(&(52, 57)) && pairs.contains(&(57, 52)),
            (141, 142) | (142, 141) | (143, 144) => {
                pairs.contains(&(142, 143))
                    && pairs.contains(&(143, 142))
                    && pairs.contains(&(144, 142))
            }
            (165, 167) => pairs.contains(&(167, 145)) && pairs.contains(&(167, 149)),
            (298..=301, _) | (305, 301) => {
                pairs.contains(&(305, 306)) && pairs.contains(&(306, 305))
            }
            (309, 312) | (312, 309) => pairs.contains(&(308, 309)) && pairs.contains(&(309, 308)),
            _ => false,
        })
        .collect::<Vec<_>>();
    if pairs.contains(&(16, 7)) {
        pairs.insert((7, 16));
    }
    pairs.extend(approaches.iter().map(|&(from, _, to, _, _)| (from, to)));
    // Explicit one-way arrivals have a normal guided room with Flight
    // or a connected onward path. 289 returns to the current variant.
    let usable = |a, b| {
        pairs.contains(&(b, a))
            || matches!(
                (a, b),
                (8, 14)
                    | (188, 191)
                    | (288, 289)
                    | (323, 324)
                    | (256, 257)
                    | (256, 259)
                    | (143, 144)
                    | (144, 142)
                    | (165, 167)
                    | (167, 145)
                    | (167, 149)
            )
    };
    let mut adj = BTreeMap::<usize, BTreeSet<usize>>::new();
    for &(a, b) in &pairs {
        if usable(a, b) {
            adj.entry(a).or_default().insert(b);
            adj.entry(b).or_default().insert(a);
        }
    }
    // A through route cannot open the far side of an unvisited region.
    // At equal distances require both neighborhoods. Guided rooms always
    // consult their own visit history, even when their exits are adjacent.
    let mut queue = VecDeque::new();
    for &(id, _) in second::AREAS {
        if id >= 8 && adj.contains_key(&id) {
            queue.push_back((id, id, 0));
        }
    }
    let mut result = Routes::default();
    let mut distance = BTreeMap::new();
    while let Some((id, base, d)) = queue.pop_front() {
        if *distance.entry(id).or_insert(d) < d {
            continue;
        }
        let roots = result.anchors.entry(room(id)).or_default();
        if roots.contains(&room(base)) {
            continue;
        }
        roots.push(room(base));
        for &other in &adj[&id] {
            queue.push_back((other, base, d + 1));
        }
    }
    for (from, (x, y), to, at, key) in approaches {
        result.links.push((
            Exit {
                from: room(from),
                to: room(to),
                rect: [x, y, x + 16, y + 8],
                at,
                mode: 2,
                after: Some(key),
            },
            None,
            Landing::default(),
        ));
    }
    // The second layout of area 7 adds the missing doorway back into
    // building 16. Its other new exit overlaps the old east lane. Keep
    // the upper stretch of the wider one for the distinct arrival in 8.
    if pairs.contains(&(16, 7)) && distance.contains_key(&7) {
        result.links.push((
            Exit {
                from: room(7),
                to: room(16),
                rect: [240, 448, 257, 473],
                at: (112, 172),
                mode: 1,
                after: Some("ii.training.end"),
            },
            None,
            Landing {
                facing: Some(1),
                ..Default::default()
            },
        ));
    }
    for mut e in eligible {
        if !usable(e.from, e.to) || !distance.contains_key(&e.from) {
            continue;
        }
        let city = city_door(&e);
        if (e.from, e.to) == (7, 8) && e.rect == [1000, 168, 1009, 257] {
            result.links.push((
                Exit {
                    from: room(7),
                    to: room(8),
                    rect: [1000, 136, 1009, 192],
                    at: (0, 404),
                    mode: 1,
                    after: Some("ii.training.end"),
                },
                None,
                Landing {
                    facing: Some(3),
                    ..Default::default()
                },
            ));
            e.rect[1] = 192;
        }
        if city {
            e.condition = None;
        }
        // The landing at the top of the steps in 10 is an isolated four-
        // footprint patch. Use the walkable foot of those steps in both
        // directions, retaining the room 8 gate on the only approach.
        if (e.from, e.to) == (10, 11) && e.rect == [240, 96, 249, 121] {
            e.rect = [240, 144, 249, 153];
        }
        if (e.from, e.to) == (11, 10) && e.at == (240, 116) {
            e.at = (240, 144);
        }
        if (e.from, e.to) == (50, 55) {
            // The long western boundary is split by impassable ground.
            e.rect[3] = 321;
            result.links.push((
                Exit {
                    from: room(50),
                    to: room(55),
                    rect: [0, 392, 9, 441],
                    at: (448, 416),
                    mode: 1,
                    after: None,
                },
                None,
                Landing {
                    facing: Some(e.land_facing),
                    edge: true,
                    condition: e.condition,
                },
            ));
        }
        let [x, y, r, b] = e.rect;
        let at = if (e.from, e.to) == (188, 191) {
            // The original y=752 lies below the shorter, present-day layout.
            (456, 568)
        } else if e.kind == "edge" {
            (e.at.0 + (r - x) / 2, e.at.1 + (b - y) / 2)
        } else {
            e.at
        };
        // Both northbound records occupy the same doorway, with adjacent
        // arrival positions. Give the left and right approaches their own lane.
        if (e.from, e.to) == (32, 36) {
            if e.at.0 == 140 {
                e.rect[2] = 244;
            } else {
                e.rect[0] = 244;
            }
        }
        // The two east exits in 101 are projections onto a curved coast.
        // Retain both destination offsets, use separate walkable shore points.
        if (e.from, e.to) == (101, 98) && e.rect[0] >= 400 {
            let (x, y) = if e.rect[0] > 400 {
                (400, 96)
            } else {
                (360, 64)
            };
            e.rect = [x, y, x + 16, y + 8];
        }
        if matches!(e.from, 211 | 230 | 323) {
            // The wall inside the map owns this check, south of the actual exit.
            e.gate = None;
        }
        if let Some(g) = &mut e.gate {
            // Preserve progression tests with a real shortfall. For already
            // qualified recruits the sign asks for the fighter alone.
            if !matches!(g.level, 35 | 50) {
                g.level = 0;
            }
        }
        if (e.from, e.to) == (289, 272) {
            result.links.push((
                Exit {
                    from: room(289),
                    to: room(288),
                    rect: e.rect,
                    at,
                    mode: 1,
                    after: None,
                },
                None,
                Landing {
                    facing: Some(e.land_facing),
                    edge: e.kind == "edge",
                    condition: None,
                },
            ));
        }
        result.links.push((
            Exit {
                from: room(e.from),
                to: room(e.to),
                rect: e.rect,
                at,
                mode: 1,
                after: if city {
                    Some("ii.city")
                } else if e.gate.is_some() {
                    access::milestone(e.from)
                } else {
                    None
                },
            },
            e.gate,
            Landing {
                facing: Some(e.land_facing),
                edge: e.kind == "edge",
                condition: e.condition,
            },
        ));
    }
    access::controls(&mut result, pack.source.last().is_some_and(|obj| obj["field_actors"].is_array()));
    Ok(result)
}

pub fn extra_maps(pack: &Campaign) -> Result<Vec<String>, String> {
    Ok(routes(pack)?
        .rooms()
        .map(|id| format!("l2_{id:03}"))
        .collect())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn only_registered_legacy_reserves_help_on_cleared_revisits() {
        let mut s = Story::default();
        s.progress.0 = Some(Default::default());
        s.chars.resize(11, Default::default());
        s.current = Fighter::KidTrunks.slot() as i32;
        s.chars[Fighter::KidTrunks.slot()].rec.level = 100;
        for slot in [1, 3] {
            let gate = Gate {
                slot,
                level: 50,
                matched: true,
                clear: None,
            };
            let id = LEADS[slot].0;
            s.ledger_mut()
                .unwrap()
                .roster
                .entry(id)
                .or_default()
                .absent_until = Some("ii.reserve".into());
            s.chars[id.slot()].rec.level = 50;
            s.set_flag(third::CLEAR, false);
            assert!(gate.locked(&s).is_some());
            s.ledger_mut().unwrap().events.insert(eras::SECOND.into());
            assert!(gate.locked(&s).is_some());
            s.set_flag(third::CLEAR, true);
            assert!(gate.locked(&s).is_none());
            s.chars[id.slot()].rec.level = 49;
            assert!(gate.locked(&s).is_some());
            s.chars[id.slot()].rec.level = 50;
            s.ledger_mut()
                .unwrap()
                .roster
                .get_mut(&id)
                .unwrap()
                .absent_until = Some("ii.city".into());
            assert!(gate.locked(&s).is_some());
            s.ledger_mut().unwrap().roster.remove(&id);
            assert!(gate.locked(&s).is_some());
        }
    }

    #[test]
    fn postgame_native_teammates_use_their_own_earned_level() {
        for slot in [0, 2, 4] {
            let mut s = Story::default();
            s.progress.0 = Some(Default::default());
            s.chars.resize(11, Default::default());
            s.current = Fighter::KidTrunks.slot() as i32;
            s.chars[Fighter::KidTrunks.slot()].rec.level = 100;
            let id = LEADS[slot].0;
            let gate = Gate::interior(slot, 50);
            s.ledger_mut().unwrap().roster.entry(id).or_default();
            s.ledger_mut().unwrap().events.insert(eras::SECOND.into());
            s.chars[id.slot()].flags |= 1;
            s.chars[id.slot()].rec.level = 50;
            assert!(gate.locked(&s).is_some());
            s.set_flag(third::CLEAR, true);
            assert!(gate.locked(&s).is_none());
            s.chars[id.slot()].rec.level = 49;
            assert!(gate.locked(&s).is_some());
            s.chars[id.slot()].rec.level = 50;
            s.chars[id.slot()].flags &= !1;
            assert!(gate.locked(&s).is_some());
            s.ledger_mut()
                .unwrap()
                .roster
                .get_mut(&id)
                .unwrap()
                .absent_until = Some("iii.reserve".into());
            assert!(gate.locked(&s).is_some());
            s.chars[id.slot()].flags |= 1;
            assert!(gate.locked(&s).is_some());
            s.ledger_mut().unwrap().roster.remove(&id);
            assert!(gate.locked(&s).is_some());
        }
    }

    #[test]
    fn needs_the_actual_lead_and_level() {
        for (slot, current) in [1, 10, 4, 9, 0].into_iter().enumerate() {
            let gate = Gate {
                slot,
                level: 40,
                matched: true,
                clear: None,
            };
            assert!(!gate.meets(current, 39));
            assert!(!gate.meets(3, 100));
            assert!(gate.meets(current, 40));
            assert!(gate.meets(current, 41));
        }
    }
}
