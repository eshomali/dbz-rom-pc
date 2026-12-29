//! Legacy I field supplies. The room owns each placement, while the campaign
//! owns the bag. Story receipts remain the only gate for scripted gifts.
use super::*;
use crate::lab::Campaign;

// Fixed bag slots keep both stacks independent of native shop quantities.
// Existing saves simply have no occupied slots.
const HERBS: [&str; 6] = [
    "i.pack.h0",
    "i.pack.h1",
    "i.pack.h2",
    "i.pack.h3",
    "i.pack.h4",
    "i.pack.h5",
];
const BEANS: [&str; 3] = ["i.pack.b0", "i.pack.b1", "i.pack.b2"];
const FISH: [&str; 3] = ["ii.catch.0", "ii.catch.1", "ii.catch.2"];
pub const TRADE: usize = 4096;
pub const TOWER: Point = (248, 176);

pub fn fish(s: &Story) -> usize {
    count(s, &FISH)
}
pub fn at_tower(h: &Hud) -> bool {
    h.room == second::room(265)
        && h.hero.0.abs_diff(TOWER.0) <= REACH
        && h.hero.1.abs_diff(TOWER.1) <= REACH
}

// The original indexed callbacks all use slot 0 here. Area 102 instead
// points to a capsule. The separate hidden fish at slot 2 is not its prize.
pub(super) fn catch(s: &mut Story, area: usize, slot: usize) {
    let source = matches!(
        (area, slot),
        (98, 0..=4)
            | (100, 0..=6)
            | (101, 0..=3)
            | (117, 0..=10)
            | (214 | 229 | 308, 0..=2)
            | (242, 2..=7)
            | (300, 0..=11)
            | (301 | 310, 0..=7)
            | (305, 0..=10)
            | (306, 0..=6)
            | (307, 0..=12)
            | (309, 0..=9)
    );
    if source {
        add(s, &FISH);
    }
}

fn exchange(s: &mut Story) -> Note {
    if fish(s) < FISH.len() {
        return Note::NeedFish;
    }
    if !add(s, &BEANS) {
        return Note::Full;
    }
    for key in FISH {
        s.ledger_mut().unwrap().events.remove(key);
    }
    Note::Traded
}
const FIELD: &str = "i.gather.";
const RADIUS: u32 = 24;
const USE_HERB: usize = 0;
const USE_BEAN: usize = 1;
const ITEM: usize = 2;

#[derive(Clone, Debug)]
pub(super) struct Patch {
    at: Point,
    id: u8,
    key: String,
    cover: Option<String>,
}

// A flight-only shelf on the cartridge can have no place for Windows'
// 16x8 walking footprint. Flood only from real pads and travel arrivals,
// and move such a pickup to the nearest reachable bank. Never open terrain.
fn fit(
    rows: &mut [Patch],
    room: usize,
    pad: Point,
    field: &crate::fieldcontent::FieldData,
    network: &travel::Network,
) -> Result<(), String> {
    use crate::content::GRID;
    use std::collections::{BTreeMap, BTreeSet, VecDeque};
    if rows.is_empty() {
        return Ok(());
    }
    let map = field
        .area(WORLD, room as i32 + 1)
        .and_then(|a| field.map_of(a, 1))
        .ok_or("Missing Legacy I pickup map")?;
    let col = field.collision(map);
    let mut reached = vec![false; GRID * GRID];
    let mut feet = Vec::new();
    let mut todo = VecDeque::from([pad]);
    todo.extend(network.arrivals(room));
    while let Some((u, v)) = todo.pop_front() {
        let (x, y) = (u & !7, v & !7);
        if x < 0 || y < 0 || x + 16 > col.world_w || y + 8 > col.world_h {
            continue;
        }
        let i = (y / 8) as usize * GRID + (x / 8) as usize;
        if reached[i] || col.walk[i] != 1 || col.walk[i + 1] != 1 {
            continue;
        }
        reached[i] = true;
        feet.push((x, y));
        todo.extend([(x + 8, y), (x - 8, y), (x, y + 8), (x, y - 8)]);
    }
    let mut occupied: BTreeSet<_> = rows.iter().map(|p| p.at).collect();
    let mut moved = BTreeMap::new();
    for p in rows {
        let (x, y) = p.at;
        if let Some(&at) = moved.get(&p.at) {
            p.at = at;
            continue;
        }
        // Leave one pixel for walking to a rim with a fractional speed.
        if feet
            .iter()
            .any(|&(u, v)| x.abs_diff(u).max((y + 4).abs_diff(v)) < RADIUS)
        {
            continue;
        }
        let at = feet
            .iter()
            .copied()
            .filter(|at| !occupied.contains(at))
            .min_by_key(|&(u, v)| ((u - x).pow(2) + (v - y).pow(2), v, u))
            .ok_or_else(|| format!("No safe pickup bank in Legacy I room {room}"))?;
        moved.insert(p.at, at);
        occupied.insert(at);
        p.at = at;
    }
    Ok(())
}

fn missing(pack: &Campaign) -> bool {
    // Early templates predate the field item table. Continue to mount
    // those templates without granting partial or guessed placements.
    pack.source
        .iter()
        .take(42)
        .all(|src| match src.get("pickups") {
            None => true,
            Some(v) => v.as_array().is_some_and(|items| items.is_empty()),
        })
}

pub(super) fn install(
    pack: &Campaign,
    pads: &[Point],
    maps: &crate::fieldcontent::FieldData,
    network: &travel::Network,
) -> Result<Vec<Vec<Patch>>, String> {
    if missing(pack) {
        return Ok(Vec::new());
    }
    let mut fields = Vec::new();
    let mut counts = [0; 7];
    for (room, src) in pack.source.iter().take(42).enumerate() {
        let mut field = Vec::new();
        for (index, obj) in src["pickups"]
            .as_array()
            .ok_or("Missing Legacy I pickups")?
            .iter()
            .enumerate()
        {
            let id = obj["item"]
                .as_u64()
                .and_then(|n| u8::try_from(n).ok())
                .ok_or("Invalid field item")?;
            let slot = [11, 12, 13, 19, 31, 32, 33]
                .iter()
                .position(|&n| n == id)
                .ok_or("Unknown field item")?;
            counts[slot] += 1;
            let (x, y): Point = serde_json::from_value(obj["at"].clone())
                .map_err(|_| "Invalid item coordinates")?;
            if !(0..=2040).contains(&x) || !(0..=2040).contains(&y) {
                return Err("Field item outside Legacy I map bounds".into());
            }
            let covered = src["obstacles"]
                .as_array()
                .ok_or("Missing terrain")?
                .iter()
                .any(|o| o["at"] == obj["at"]);
            field.push(Patch {
                at: (x, y),
                id,
                key: format!("{FIELD}{room}.{index}."),
                cover: covered.then(|| format!("i.break.{room}.{x}.{y}")),
            });
        }
        fit(&mut field, room, pads[room], maps, network)?;
        fields.push(field);
    }
    if counts != [30, 38, 26, 6, 23, 70, 41] {
        return Err("Legacy I pickup census changed".into());
    }
    Ok(fields)
}

fn count(s: &Story, slots: &[&str]) -> usize {
    slots.iter().take_while(|id| eras::has(s, id)).count()
}

pub fn stock(s: &Story) -> (usize, usize) {
    (count(s, &HERBS), count(s, &BEANS))
}

fn add(s: &mut Story, slots: &[&str]) -> bool {
    let Some(&key) = slots.get(count(s, slots)) else {
        return false;
    };
    s.ledger_mut().is_some_and(|l| l.events.insert(key.into()))
}

fn gifts(goal: &str) -> (usize, usize) {
    match goal {
        "i.island.return" => (1, 2), // q00, q01, q02
        "i.bridge.cross" => (1, 0),  // q11
        "i.revive" => (1, 1),        // q38, q39
        "i.detour.lab" => (0, 1),    // q43. q41's capsule is a story receipt.
        _ => (0, 0),
    }
}

pub fn preview(s: &Story, goal: &str) -> Option<String> {
    let (h, b) = gifts(goal);
    if h + b == 0 {
        return None;
    }
    let (herbs, beans) = stock(s);
    let a = h.min(HERBS.len() - herbs);
    let c = b.min(BEANS.len() - beans);
    Some(if a + c == 0 {
        "Satchel full".into()
    } else {
        format!(
            "Herbs +{a}   Senzu +{c}{}",
            if a + c < h + b { "   Limited" } else { "" }
        )
    })
}

pub(super) fn grant(s: &mut Story, goal: &str) {
    let (h, b) = gifts(goal);
    for _ in 0..h {
        add(s, &HERBS);
    }
    for _ in 0..b {
        add(s, &BEANS);
    }
}

// Retain the current room through saves, rest, fades and same-room hops.
// Leaving the room resets field supplies, never the bag or obstacle flags.
pub(super) fn arrive(s: &mut Story, area: i32) {
    let Some(l) = s.ledger_mut() else { return };
    if !l.events.iter().any(|v| v.starts_with(FIELD)) {
        return;
    }
    let prefix = format!("{FIELD}{}.", area - 1);
    l.events
        .retain(|v| !v.starts_with(FIELD) || v.starts_with(&prefix));
}

fn stamp<'a>(s: &'a Story, p: &Patch) -> Option<&'a String> {
    s.ledger()?
        .events
        .range::<str, _>((
            std::ops::Bound::Included(p.key.as_str()),
            std::ops::Bound::Unbounded,
        ))
        .next()
        .filter(|event| event.starts_with(&p.key))
}

fn ready(s: &Story, p: &Patch) -> bool {
    if p.cover.as_ref().is_some_and(|key| !eras::has(s, key)) {
        return false;
    }
    let Some(event) = stamp(s, p) else {
        return true;
    };
    p.id >= 31
        && event[p.key.len()..]
            .parse::<u64>()
            .is_ok_and(|until| s.play_frames >= until)
}

fn patches(w: &World, room: usize) -> Option<&[Patch]> {
    w.data
        .field
        .as_ref()?
        .lab
        .as_ref()?
        .legacy
        .as_ref()?
        .forage
        .get(room)
        .map(Vec::as_slice)
}

#[derive(Clone, Copy, Debug)]
pub struct Pickup {
    pub index: usize,
    pub at: Point,
    pub id: u8,
}
impl Pickup {
    pub fn name(self) -> &'static str {
        match self.id {
            11 => "Green herb",
            12 => "Gold herb",
            13 => "Red herb",
            19 => "Senzu Bean",
            31 => "Flight orb +5 EP",
            32 => "Flight orb +10 EP",
            _ => "Flight orb +20 EP",
        }
    }
    fn distance(self, (x, y): Point) -> u32 {
        self.at.0.abs_diff(x).max((self.at.1 + 4).abs_diff(y))
    }
}

pub fn site(w: &World, room: usize, index: usize) -> Option<Point> {
    Some(patches(w, room)?.get(index)?.at)
}

pub fn visible(w: &World, room: usize) -> Vec<Pickup> {
    let Some(patches) = patches(w, room) else {
        return Vec::new();
    };
    let mut out = Vec::new();
    // Later actor wins at the two stacked coordinates. Taking the flight
    // refill exposes the underlying herb or bean even after a reload.
    for (index, p) in patches.iter().enumerate().rev() {
        if ready(&w.story, p) && !out.iter().any(|v: &Pickup| v.at == p.at) {
            out.push(Pickup {
                index,
                at: p.at,
                id: p.id,
            });
        }
    }
    out
}

pub fn nearby(w: &World, h: &Hud) -> Vec<Pickup> {
    let mut items = visible(w, h.room);
    items.retain(|p| p.distance(h.hero) <= RADIUS);
    items.sort_by_key(|p| (p.distance(h.hero), p.index));
    items
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, serde::Serialize, serde::Deserialize)]
pub enum Note {
    Ready,
    Taken,
    Full,
    Recharged,
    Healed,
    Healthy,
    Empty,
    Moved,
    NeedFish,
    Traded,
}

fn take(w: &mut World, h: &Hud, index: usize, hero: usize) -> Note {
    let Some(item) = nearby(w, h).into_iter().find(|p| p.index == index) else {
        return Note::Moved;
    };
    let Some(p) = patches(w, h.room).and_then(|list| list.get(index)).cloned() else {
        return Note::Moved;
    };
    let old = stamp(&w.story, &p).cloned();
    let amount = match item.id {
        31 => 5,
        32 => 10,
        33 => 20,
        _ => 0,
    };
    let deadline = if amount > 0 {
        let rec = &mut w.pl(hero).rec;
        rec.ep = rec.max_ep.min(rec.ep.saturating_add(amount));
        w.story.play_frames.saturating_add(900)
    } else {
        let slots: &[&str] = if item.id == 19 { &BEANS } else { &HERBS };
        if !add(&mut w.story, slots) {
            return Note::Full;
        }
        0
    };
    let book = w.story.ledger_mut().unwrap();
    if let Some(event) = old {
        book.events.remove(&event);
    }
    book.events.insert(format!("{}{deadline}", p.key));
    if amount > 0 {
        Note::Recharged
    } else {
        Note::Taken
    }
}

fn consume(w: &mut World, hero: usize, choice: usize) -> Note {
    let slots: &[&str] = if choice == USE_BEAN { &BEANS } else { &HERBS };
    let n = count(&w.story, slots);
    if n == 0 {
        return Note::Empty;
    }
    let rec = &w.pl_ref(hero).rec;
    if rec.hp >= rec.max_hp {
        return Note::Healthy;
    }
    let hp = if choice == USE_BEAN {
        rec.max_hp
    } else {
        rec.hp.saturating_add(rec.max_hp / 4)
    };
    crate::player::script_set_hp(w, hero, hp);
    w.story.ledger_mut().unwrap().events.remove(slots[n - 1]);
    Note::Healed
}

// Hold R and press B on a regular Legacy map. The existing A actions
// retain their priority, including object strikes, save pads and exits.
pub(super) fn tick(w: &mut World, h: &Hud) -> bool {
    let k = w.input[0].pressed;
    let opening = h.panel == Panel::Closed && k & input::B != 0 && w.input[0].held & input::R != 0;
    if !opening && !matches!(h.panel, Panel::Satchel { .. }) {
        return false;
    }
    if (h.room >= 42 && (!eras::has(&w.story, second::JOURNEY) || optional::is_field(h.room)))
        || h.combat
        || h.won
        || w.story.ledger().is_none()
    {
        return false;
    }
    let Some(hero) = w.player_idx(0) else {
        return false;
    };
    if w.pl_ref(hero).rec.hp <= 0 {
        return false;
    }
    let list = nearby(w, h);
    let keys = || {
        list.iter()
            .map(|p| p.index + ITEM)
            .chain(at_tower(h).then_some(TRADE))
            .chain([USE_HERB, USE_BEAN])
    };
    let first = keys().next().unwrap();
    let panel = match h.panel {
        Panel::Satchel { .. } if k & (input::B | input::SELECT) != 0 => Panel::Closed,
        Panel::Satchel { choice, note } => {
            let mut next = choice;
            let note = if k & (input::UP | input::DOWN) != 0 {
                let options: Vec<_> = keys().collect();
                let n = options.len();
                let current = options.iter().position(|&key| key == choice).unwrap_or(0);
                next = options[(current + if k & input::UP != 0 { n - 1 } else { 1 }) % n];
                Note::Ready
            } else if k & input::A != 0 {
                if choice == TRADE && at_tower(h) {
                    exchange(&mut w.story)
                } else if choice < ITEM {
                    consume(w, hero, choice)
                } else {
                    let result = take(w, h, choice - ITEM, hero);
                    next = nearby(w, h).first().map_or(USE_HERB, |p| p.index + ITEM);
                    result
                }
            } else {
                note
            };
            Panel::Satchel { choice: next, note }
        }
        _ => Panel::Satchel {
            choice: first,
            note: Note::Ready,
        },
    };
    w.input[0] = Default::default();
    w.field.as_mut().unwrap().journey = panel;
    true
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn fish_sources_are_the_indexed_callbacks_only() {
        let mut s = Story::default();
        s.progress.0 = Some(Box::default());
        let mut sources = 0;
        for area in 0..327 {
            for slot in 0..16 {
                catch(&mut s, area, slot);
                if fish(&s) == 1 {
                    sources += 1;
                    s.ledger_mut().unwrap().events.remove(FISH[0]);
                }
            }
        }
        assert_eq!(sources, 111);
        for _ in 0..4 {
            catch(&mut s, 102, 0);
        }
        assert_eq!(exchange(&mut s), Note::NeedFish);
        for _ in 0..4 {
            catch(&mut s, 229, 0);
        }
        for _ in 0..3 {
            assert!(add(&mut s, &BEANS));
        }
        assert_eq!(exchange(&mut s), Note::Full);
        assert_eq!(fish(&s), 3);
        s.ledger_mut().unwrap().events.remove(BEANS[2]);
        assert_eq!(exchange(&mut s), Note::Traded);
        assert_eq!((fish(&s), stock(&s)), (0, (0, 3)));
        assert_eq!(exchange(&mut s), Note::NeedFish);
    }

    #[test]
    fn empty_template_and_classic_are_unchanged() {
        let mut old = campaign();
        old.source = vec![serde_json::json!({"obstacles": []}); 42];
        assert!(missing(&old));
        old.source[3]["pickups"] = serde_json::json!([]);
        assert!(missing(&old));
        old.source[3]["pickups"] = serde_json::json!([{}]);
        assert!(!missing(&old));
        let mut classic = Story::default();
        grant(&mut classic, "i.revive");
        arrive(&mut classic, 5);
        assert_eq!(classic, Story::default());
    }

    #[test]
    fn grants_are_capped_and_room_refresh_is_local() {
        let mut s = Story::default();
        s.progress.0 = Some(Box::default());
        grant(&mut s, "i.island.return");
        assert_eq!(stock(&s), (1, 2));
        grant(&mut s, "i.bridge.cross");
        grant(&mut s, "i.revive");
        assert_eq!(stock(&s), (3, 3));
        grant(&mut s, "i.detour.lab");
        assert_eq!(stock(&s), (3, 3));
        s.ledger_mut().unwrap().events.remove(BEANS[2]);
        grant(&mut s, "i.detour.lab");
        assert_eq!(stock(&s), (3, 3));
        for _ in 0..3 {
            assert!(add(&mut s, &HERBS));
        }
        assert!(!add(&mut s, &HERBS));
        let p = Patch {
            at: (40, 120),
            key: "i.gather.3.15.".into(),
            cover: None,
            id: 31,
        };
        s.event("i.gather.3.15.900");
        arrive(&mut s, 4);
        s.play_frames = 899;
        assert!(!ready(&s, &p));
        s.play_frames = 900;
        assert!(ready(&s, &p));
        arrive(&mut s, 5);
        assert!(stamp(&s, &p).is_none());
        assert_eq!(stock(&s), (6, 3));
    }
}
