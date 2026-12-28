//! II has many more map records than the guided campaign has save rooms.
//! Only mount reciprocal, resolved links rooted at a present-day story map.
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
    fn meets(self, current: i32, level: i32) -> bool {
        current == LEADS[self.slot].0.slot() as i32 && level >= self.level
    }
    // Neither Legacy-only fighter can lead the native team after the
    // credits. They can help on revisits, at their own earned level. In
    // particular, Kid Trunks must never supply Future Trunks' level.
    pub(super) fn helper(self, s: &Story) -> Option<&'static str> {
        let (fighter, label) = LEADS[self.slot];
        (matches!(fighter, Fighter::Piccolo | Fighter::FutureTrunks)
            && eras::has(s, eras::SECOND)
            && s.flag(third::CLEAR)
            && s.ledger()?.roster.get(&fighter)?.absent_until.is_some()
            && !s.chars.get(fighter.slot())?.in_party())
        .then_some(label)
    }
    pub(super) fn locked(self, s: &Story) -> Option<String> {
        let (fighter, label) = LEADS[self.slot];
        let allowed = s.ledger().is_some_and(|b| b.roster.contains_key(&fighter))
            && s.chars.get(fighter.slot()).is_some_and(|c| {
                c.in_party() && self.meets(s.current, c.rec.level)
                    || self.helper(s).is_some() && c.rec.level >= self.level
            });
        (!allowed).then(|| format!("{label} Lv {}", self.level))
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
fn room(id: usize) -> usize {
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
        || (journey::open(s) && [91, 92, 93, 95].iter().any(|&shop| self::room(shop) == room))
}

#[derive(Default)]
pub(super) struct Routes {
    pub links: Vec<(Exit, Option<Gate>, Landing)>,
    pub anchors: BTreeMap<usize, Vec<usize>>,
}
impl Routes {
    pub fn rooms(&self) -> impl Iterator<Item = usize> + '_ {
        self.anchors.keys().filter(|&&id| passage(id)).map(|id| id - PASSAGES)
    }
}

pub(super) fn routes(pack: &Campaign) -> Result<Routes, String> {
    let Some(rows) = pack.source.last().and_then(|v| v.get("travel")) else {
        return Ok(Routes::default());
    };
    let raw: Vec<Row> =
        serde_json::from_value(rows.clone()).map_err(|e| format!("Invalid Legacy II travel table: {e}"))?;
    if raw.len() != 655 || raw.iter().filter(|e| e.condition.is_none()).count() != 586 {
        return Err("Incomplete Legacy II travel table".into());
    }
    for e in &raw {
        let [x, y, r, b] = e.rect;
        if [e.from, e.to].iter().any(|&n| n == 0 || n == 176 || n > 326)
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
    let eligible: Vec<_> = raw
        .into_iter()
        .filter(|e| {
            // On these six map pairs the reverse door is on a disconnected
            // island. Never move it through a wall to make it accessible.
            let pair = (e.from.min(e.to), e.from.max(e.to));
            if matches!(
                pair,
                (55, 58) | (66, 96) | (117, 118) | (186, 187) | (211, 212) | (230, 232)
            ) {
                return false;
            }
            // Only the north gap in 55 connects to the level gate. Two of
            // the three exits at 101 are over 32px from walkable ground.
            if e.from == 55 && e.to == 50 && e.rect[1] >= 392 || e.from == 101 && e.to == 98 && e.rect[0] >= 400 {
                return false;
            }
            e.from >= 8
                && e.to >= 8
                && e.condition.is_none()
                && !e.review
                && e.gate.is_none_or(|g| g.matched && g.clear.is_none())
        })
        .collect();
    let pairs: BTreeSet<_> = eligible.iter().map(|e| (e.from, e.to)).collect();
    let mut adj = BTreeMap::<usize, BTreeSet<usize>>::new();
    for &(a, b) in &pairs {
        if pairs.contains(&(b, a)) {
            adj.entry(a).or_default().insert(b);
        }
    }
    // A through route cannot open the far side of an unvisited region.
    // At equal distances require both neighborhoods. Guided rooms always
    // consult their own visit history, even when their exits are adjacent.
    let mut queue = VecDeque::new();
    for &(id, _) in &second::AREAS[..second::ORIGINAL_AREAS] {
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
    for mut e in eligible {
        if !pairs.contains(&(e.to, e.from)) || !distance.contains_key(&e.from) {
            continue;
        }
        if (e.from, e.to) == (50, 55) {
            e.rect[3] = e.rect[3].min(321);
        }
        let [x, y, r, b] = e.rect;
        let at = if e.kind == "edge" {
            (e.at.0 + (r - x) / 2, e.at.1 + (b - y) / 2)
        } else {
            e.at
        };
        result.links.push((
            Exit {
                from: room(e.from),
                to: room(e.to),
                rect: e.rect,
                at,
                mode: 1,
                after: None,
            },
            e.gate,
            Landing {
                facing: Some(e.land_facing),
                edge: e.kind == "edge",
            },
        ));
    }
    Ok(result)
}

pub fn extra_maps(pack: &Campaign) -> Result<Vec<String>, String> {
    Ok(routes(pack)?.rooms().map(|id| format!("l2_{id:03}")).collect())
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
            s.ledger_mut().unwrap().roster.entry(id).or_default().absent_until = Some("ii.reserve".into());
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
