//! Deliberate, on-foot travel. Door use changes area and position only.
//! Stable quest IDs, save pads and the two era handoffs stay on the guided route.
use super::*;
use crate::{
    content::{MapCollision, GRID},
    fieldcontent::{AreaDef, FieldData},
    lab::Campaign,
};
use std::collections::BTreeMap;
mod access;
pub(super) fn source(room: usize) -> Option<usize> {
    access::source(room)
}
mod first;
mod hops;
mod passages;
pub(super) use passages::room as field_room;
#[cfg(test)]
mod tests;
pub use first::terrain::{field_hint, reading, scenery, Contact, Reading};
pub(super) use first::terrain::{touch, turn_page};
pub use passages::extra_maps;

const LATE: [usize; 9] = [7, 8, 9, 11, 12, 13, 15, 19, 103];

pub fn late_maps() -> impl Iterator<Item = String> {
    LATE.into_iter().map(|id| format!("l2_{id:03}_late"))
}

// The second layout in each ALFE scene list uses the same selector.
// Keep the stable campaign area and pad IDs. Only the selected map changes.
pub(crate) fn late_map(s: &Story, area: i32) -> Option<String> {
    let r = usize::try_from(area.checked_sub(1)?).ok()?;
    let id = access::source(r)?;
    (LATE.contains(&id)
        && passages::room(id) == r
        && done(s, "ii.training.end")
        && !journey::future(s))
    .then(|| format!("l2_{id:03}_late"))
}
pub(super) fn journal_lock(s: &Story, id: u16) -> Option<&'static str> {
    // Check access at the time of the trip. Old saves may already have
    // earned these receipts before the physical approaches were restored.
    let visited = |key: &str| s.ledger().is_some_and(|b| b.quests.contains_key(key));
    let (area, slot, mark, reason) = match id {
        222 if !visited("ii.cliff") => return Some("Reach the ice shelf"),
        242 if !visited("ii.jungle") => return Some("Visit the jungle"),
        303 if !done(s, "ii.ship") => return Some("Take the spaceship"),
        305 if !visited("ii.egg") => return Some("Visit the cavern"),
        228 => (205, 0, "ii.south", "Bring Gohan"),
        234 => (310, 2, "ii.absorb17", "Bring Vegeta"),
        196 => (67, 5, "ii.report", "Train Hercule to 50"),
        _ => return None,
    };
    if !done(s, mark) {
        return Some("Continue the story");
    }
    (!access::cleared(s, area) && passages::Gate::interior(slot, 0).locked(s).is_some())
        .then_some(reason)
}

pub(super) const PASSAGES: usize = NAMES.len() + second::AREAS.len();
pub fn passage(room: usize) -> bool {
    room >= PASSAGES
}
pub(super) fn can_save(s: &Story, room: usize) -> bool {
    first::accessible(s, room) || (!passage(room) && passages::allowed(s, room))
}

#[derive(Clone, Debug)]
struct Open {
    stone: Option<usize>,
    room: usize,
    rect: [i32; 4],
    after: &'static str,
}
#[derive(Clone, Debug)]
struct Exit {
    from: usize,
    to: usize,
    rect: [i32; 4],
    at: Point,
    mode: u8,
    after: Option<&'static str>,
}
#[derive(Clone, Copy, Default)]
struct Landing {
    condition: Option<u32>,
    facing: Option<u8>,
    edge: bool,
}

// Crossing a long street at the north end should keep the walker at the
// north end. Clamp offsets to an uninterrupted run of safe landing pixels
// so a gap cannot place them on a different island or inside a wall.
#[derive(Clone, Debug)]
struct Lane {
    horizontal: bool,
    min: i32,
    max: i32,
}
impl Lane {
    fn new(col: &MapCollision, [x, y, r, b]: [i32; 4], (u, v): Point) -> Self {
        let horizontal = r - x >= b - y;
        let half = (r - x).max(b - y) / 2;
        let open = |n| {
            if horizontal {
                fit(col, u + n, v)
            } else {
                fit(col, u, v + n)
            }
        };
        let length = |dir| (1..=half).take_while(|n| open(n * dir)).count() as i32;
        Self {
            horizontal,
            min: -length(-1),
            max: length(1),
        }
    }
    fn land(&self, start: Point, end: Point, hero: Point) -> Point {
        if self.horizontal {
            (end.0 + (hero.0 - start.0).clamp(self.min, self.max), end.1)
        } else {
            (end.0, end.1 + (hero.1 - start.1).clamp(self.min, self.max))
        }
    }
}
#[derive(Clone, Debug)]
struct Link {
    patrol_gate: bool,
    edge: Exit,
    approach: Point,
    arrival: Point,
    gate: Option<passages::Gate>,
    anchors: Vec<usize>,
    facing: Option<u8>,
    lane: Option<Lane>,
    condition: Option<u32>,
}
#[derive(Clone, Debug, Default)]
pub(super) struct Network {
    terrain: first::terrain::Features,
    links: BTreeMap<usize, Vec<Link>>,
    late_links: BTreeMap<usize, Vec<Link>>,
    edits: Vec<Open>,
}

impl Network {
    pub(super) fn arrivals(&self, room: usize) -> impl Iterator<Item = Point> + '_ {
        self.links.values().flatten().filter(move |link| link.edge.to == room).map(|link| link.arrival)
    }
}

fn fit(col: &MapCollision, x: i32, y: i32) -> bool {
    if x < 0 || y < 0 || x + 16 > col.world_w || y + 8 > col.world_h {
        return false;
    }
    (y / 8..=(y + 7) / 8)
        .all(|row| (x / 8..=(x + 15) / 8).all(|c| col.walk[row as usize * GRID + c as usize] == 1))
}

// Look for a whole 16x8 footprint with an adjacent step. In particular, a
// legal single tile is insufficient. Clamp edge exits to the actual field.
pub(super) fn stand(col: &MapCollision, at: Point) -> Option<Point> {
    let valid = |x, y| {
        fit(col, x, y)
            && [(0, 8), (0, -8), (8, 0), (-8, 0)]
                .into_iter()
                .any(|(dx, dy)| fit(col, x + dx, y + dy))
    };
    if valid(at.0, at.1) {
        return Some(at);
    }
    let (x, y) = (at.0.div_euclid(8), at.1.div_euclid(8));
    (y - 16..=y + 16)
        .flat_map(|v| (x - 16..=x + 16).map(move |u| (u * 8, v * 8)))
        .filter(|&(x, y)| valid(x, y))
        .min_by_key(|&(x, y)| (x - at.0).pow(2) + (y - at.1).pow(2))
}

fn prepare(
    edge: Exit,
    gate: Option<passages::Gate>,
    from: &MapCollision,
    to: &MapCollision,
) -> Option<Link> {
    let [x, y, r, b] = edge.rect;
    let approach = stand(from, ((x + r) / 2 - 8, (y + b) / 2 - 4))?;
    let arrival = stand(to, edge.at)?;
    Some(Link {
        patrol_gate: false,
        edge,
        approach,
        arrival,
        gate,
        anchors: vec![],
        facing: None,
        lane: None,
        condition: None,
    })
}

pub(super) fn install(
    pack: &Campaign,
    field: &mut FieldData,
    strings: &mut Vec<Vec<u16>>,
) -> Result<Network, String> {
    let mut network = Network::default();
    let mut exits = vec![];
    first::read(pack, &mut exits, &mut network.edits)?;
    network.terrain = first::terrain::read(pack)?;
    hops::append(&mut exits);
    let routes = passages::routes(pack)?;
    // 297 is an event-only crossing. No door, travel list entry or save pad.
    let crossing = field.maps.contains_key("l2_297").then_some(297);
    for id in routes.rooms().filter(|&id| id != 297).chain(crossing) {
        let map = format!("l2_{id:03}");
        let key = format!("ii.passage.{id:03}");
        let title = if id == 297 { "Island pursuit".to_owned() } else { passages::title(id) };
        let area = (PASSAGES + id + 1) as i32;
        let name_id = strings.len() as i64;
        strings.push(title.encode_utf16().collect());
        field.areas.insert(
            (WORLD, area),
            AreaDef {
                world: WORLD,
                area,
                key,
                name: Some(title.clone()),
                maps: vec![map],
                variant_selector: 0,
                name_id,
                banner: title,
                on_enter: None,
                on_leave: None,
                song: music::legacy_ii(id),
                combat: false,
                objects: vec![],
                rom: 0,
            },
        );
    }
    // Hold only one collision per participating map while compiling the
    // geometry. The live world owns the layer with story-dependent edits.
    let mut cache = BTreeMap::new();
    let mut add =
        |edge: Exit, gate: Option<passages::Gate>, landing: Landing| -> Result<(), String> {
            for room in [edge.from, edge.to] {
                if let std::collections::btree_map::Entry::Vacant(entry) = cache.entry(room) {
                    let map = field
                        .area(WORLD, room as i32 + 1)
                        .and_then(|a| field.map_of(a, 1))
                        .ok_or_else(|| format!("Missing travel map for campaign room {room}"))?;
                    entry.insert(field.collision(map));
                }
            }
            let from = edge.from;
            let to = edge.to;
            let mut link = prepare(edge, gate, &cache[&from], &cache[&to])
                .ok_or_else(|| format!("No safe Legacy threshold or arrival for {from} to {to}"))?;
            link.facing = landing.facing;
            link.patrol_gate = matches!(access::source(from), Some(49 | 186))
                && from == to && link.edge.mode == 2 && link.arrival.1 < link.approach.1
                && pack.source.last().is_some_and(|obj| obj["field_actors"].is_array());
            link.condition = landing.condition;
            if landing.edge {
                link.lane = Some(Lane::new(&cache[&to], link.edge.rect, link.arrival));
            }
            if let Some(anchors) = routes.anchors.get(&to) {
                link.anchors = anchors.clone();
            }
            network.links.entry(from).or_default().push(link);
            Ok(())
        };
    for e in exits {
        add(e, None, Landing::default())?;
    }
    for (e, g, landing) in routes.links {
        add(e, g, landing)?;
    }
    // The second map for 103 keeps the original exit records, but the last
    // walkable row moved north by 160 pixels. Keep the original route for
    // the early map and for older packs. Rebuild both sides of the crossing
    // against the actual late walk mask, including the sliding edge lane.
    if let Some(map) = field.maps.get("l2_103_late") {
        let col = field.collision(map);
        let (north, south) = (passages::room(103), passages::room(104));
        for (from, to) in [(north, south), (south, north)] {
            let Some(base) = network.links.get(&from) else {
                continue;
            };
            let mut links = base.clone();
            for link in links.iter_mut().filter(|l| l.edge.to == to) {
                if from == north && link.edge.rect == [480, 976, 513, 993] {
                    link.edge.rect = [480, 816, 513, 833];
                    link.approach =
                        stand(&col, (488, 820)).ok_or("No safe south exit on late map 103")?;
                } else if to == north && link.edge.at == (496, 984) {
                    link.edge.at = (496, 824);
                    link.arrival = stand(&col, link.edge.at)
                        .ok_or("No safe southern arrival on late map 103")?;
                    link.lane = Some(Lane::new(&col, link.edge.rect, link.arrival));
                }
            }
            network.late_links.insert(from, links);
        }
    }
    Ok(network)
}

pub(crate) fn apply_openings(w: &mut World, area: i32) {
    super::forage::arrive(&mut w.story, area);
    let inactive = roaming::inactive_on_entry(w, area);
    if let Some(field) = &mut w.field {
        field.legacy_contact = Contact::default();
        field.legacy_contact.encountered = inactive;
    }
    let Some(route) = w
        .data
        .field
        .as_ref()
        .and_then(|f| f.lab.as_ref())
        .and_then(|l| l.legacy.as_ref())
    else {
        return;
    };
    let Some(col) = w.col.as_mut() else { return };
    for edit in &route.network.edits {
        if edit.room as i32 + 1 == area
            && (done(&w.story, edit.after) || edit.stone.is_some_and(|slot| super::delivery::stone(&w.story, slot)))
            && (edit.after != "i.rescue.home" || crater_open(&w.story))
        {
            col.mark_both(edit.rect, 1);
        }
    }
    first::terrain::block(route, &w.story, col, area);
    let r = area as usize - 1;
    if route.network.links.contains_key(&r) && r >= NAMES.len() {
        access::restore(&w.story, col, r);
    }
}

fn links(w: &World, room: usize) -> &[Link] {
    w.data
        .field
        .as_ref()
        .and_then(|f| f.lab.as_ref())
        .and_then(|l| l.legacy.as_ref())
        .and_then(|r| {
            let network = &r.network;
            network
                .late_links
                .get(&room)
                .filter(|_| done(&w.story, "ii.training.end") && !journey::future(&w.story))
                .or_else(|| network.links.get(&room))
        })
        .map(Vec::as_slice)
        .unwrap_or_default()
}

impl Link {
    // Entering the arena is itself a story hand-in. The first visit
    // cannot use the normal "already visited" rule for room 324.
    fn games_entry(&self, s: &Story) -> bool {
        access::source(self.edge.from) == Some(323)
            && access::source(self.edge.to) == Some(324)
            && current(s)
                .and_then(|i| all_steps().nth(i))
                .is_some_and(|q| q.id == "ii.games")
    }
    fn visible(&self, s: &Story, h: &Hud) -> bool {
        let e = &self.edge;
        if e.after == Some("ii.training.end") && !done(s, "ii.training.end") {
            return false;
        }
        if e.mode == 4 {
            // The party's wall switch and the guest's finale are separate
            // actions on the same gate. Either one may happen first.
            if h.panel == Panel::Guest && access::source(e.from) == Some(67) {
                return !s.ledger().is_some_and(|l| l.rewards.contains("optional.196"));
            }
            return access::source(e.from).is_some_and(|id| !access::cleared(s, id));
        }
        if access::source(e.from) == Some(289) && matches!(access::source(e.to), Some(272 | 288)) {
            return done(s, "ii.imperfect") == (access::source(e.to) == Some(288));
        }
        access::selected(s, self.condition, e.to)
    }
    fn landing(&self, hero: Point) -> Point {
        let [x, y, r, b] = self.edge.rect;
        self.lane.as_ref().map_or(self.arrival, |lane| {
            lane.land(((x + r) / 2, (y + b) / 2), self.arrival, hero)
        })
    }
    fn distance(&self, hero: Point) -> i32 {
        let [x, y, r, b] = self.edge.rect;
        let (u, v) = (hero.0 + 8, hero.1 + 4);
        let zone = (u - u.clamp(x, r)).abs().max((v - v.clamp(y, b)).abs());
        let d = (hero.0 - self.approach.0)
            .abs()
            .max((hero.1 - self.approach.1).abs());
        zone.min(d)
    }
    fn locked(&self, s: &Story) -> Option<String> {
        let e = &self.edge;
        if (!eras::has(s, eras::SECOND) && !visit(s, e.to))
            || e.after
                .is_some_and(|key| !done(s, key) && !journey::historical(s, key))
        {
            return Some("Story locked".into());
        }
        if self.games_entry(s) {
            if !access::cleared(s, 323) {
                return Some("Open the wall first".into());
            }
            return passages::Gate::interior(4, 0).locked(s);
        }
        if self.patrol_gate {
            let left = match access::source(e.from) {
                Some(49) if !eras::has(s, "ii.patrol.49.clear") => roaming::remaining(s, 49, 3),
                Some(186) if !done(s, "ii.virus") => roaming::remaining(s, 186, 7),
                _ => 0,
            };
            if left > 0 {
                let noun = if left == 1 { "patrol" } else { "patrols" };
                return Some(format!("Defeat {left} more {noun}"));
            }
        }
        if access::source(e.from) == Some(41)
            && access::source(e.to) == Some(34)
            && !access::cleared(s, 39)
        {
            return Some("Finish the cave switches".into());
        }
        if e.from < 42 {
            if !first::accessible(s, e.to) {
                return Some("Story locked".into());
            }
        } else if self.anchors.is_empty()
            || !access::region(s, e.to)
                .unwrap_or_else(|| self.anchors.iter().all(|&r| passages::allowed(s, r)))
        {
            return Some("Story locked".into());
        }
        if e.mode == 4 {
            if let Some(reason) = access::control_locked(s, access::source(e.from)?) {
                return Some(reason);
            }
        }
        if let Some(id @ (211 | 230 | 323)) = access::source(e.from) {
            if e.mode != 4
                && matches!(access::source(e.to), Some(212 | 232 | 324))
                && !access::cleared(s, id)
            {
                return Some("Open the wall first".into());
            }
        }
        if matches!(access::source(e.from), Some(272 | 288))
            && access::source(e.to) == Some(289)
            && access::cleared(s, 272)
        {
            return None;
        }
        self.gate.and_then(|g| g.locked(s))
    }
    fn travel_lock(&self, w: &World, h: &Hud) -> Option<String> {
        if h.panel == Panel::Guest && self.edge.mode == 4 && access::source(h.room) == Some(67) {
            return optional::blocked(&w.story, 196).map(str::to_owned);
        }
        if h.panel == Panel::Guest && (self.edge.mode == 4 || self.gate.is_some()
            || self.games_entry(&w.story) || access::source(self.edge.to) == Some(289)) {
            return Some("Return with the party".into());
        }
        self.locked(&w.story)
    }
    fn title(&self) -> String {
        if passage(self.edge.to) {
            passages::title(self.edge.to - PASSAGES)
        } else {
            name(self.edge.to).into()
        }
    }
}

fn nearest<'a>(w: &'a World, h: &Hud) -> Option<&'a Link> {
    links(w, h.room)
        .iter()
        .filter(|l| l.visible(&w.story, h) && l.distance(h.hero) <= 10)
        .min_by_key(|l| {
            let (x, y) = l.approach;
            (
                l.distance(h.hero),
                l.travel_lock(w, h).is_some(),
                (x - h.hero.0).abs() + (y - h.hero.1).abs(),
            )
        })
}
fn priority(w: &World, h: &Hud) -> bool {
    if h.panel == Panel::Guest { return false; }
    h.near || h.hero.0.abs_diff(h.pad.0) <= 15 && h.hero.1.abs_diff(h.pad.1) <= 15
        || roaming::engaged(w, h.room)
}
pub(super) fn take(w: &mut World, h: &Hud) -> bool {
    // A switch or exit underneath a patrol must not swallow punches.
    if priority(w, h) && w.input[0].held & input::R == 0 {
        return false;
    }
    let Some(link) = nearest(w, h) else {
        return first::terrain::break_near(w, h);
    };
    let target = link.edge.to;
    let arrival = link.landing(h.hero);
    // The generic scene fade faces south. A Legacy I field crossing with
    // no explicit orientation keeps the direction of the approach.
    let direction = link.facing.or_else(|| {
        if h.room < 42 {
            w.player_idx(0).map(|i| w.pl_ref(i).a.facing)
        } else {
            None
        }
    });
    let blocked = link.travel_lock(w, h).is_some();
    if !blocked && link.games_entry(&w.story) {
        w.field.as_mut().unwrap().journey = Panel::Talk;
    } else if !blocked && link.edge.mode == 4 {
        let id = access::source(link.edge.from).unwrap();
        if h.panel == Panel::Guest {
            // His own wall leads straight to the ending. Leave the ordinary
            // party's switch for them, including after cancelling the scene.
            if id == 67 { excursion::next(w); }
            w.input[0] = Default::default();
            return true;
        }
        access::open(w, id);
        if id == 322 {
            let slot = w.story.current as usize;
            // The live player writes their record back on area change.
            // Updating the story alone would lose the pickup at the pad.
            let player = w.player_idx(0).unwrap();
            w.pl(player).rec.points += 5;
            w.story.chars[slot].rec.points = w.pl_ref(player).rec.points;
        }
    } else if !blocked {
        if matches!(access::source(link.edge.from), Some(272 | 288))
            && access::source(target) == Some(289)
        {
            access::open(w, 272);
        }
        let change = if h.panel == Panel::Guest { Change::Excursion } else { Change::Fly };
        fade(w, change, target, arrival);
        if let (Some(dir), Some(Mode::FadeOut { facing, .. })) =
            (direction, w.field.as_mut().map(|f| &mut f.mode))
        {
            *facing = Some(dir);
        }
    }
    w.input[0] = Default::default();
    true
}

// Accept the reward in place when the next objective is one local exit
// away. Never intercept a battle start, a timeline change or an era handoff.
pub fn can_walk_next(w: &World, h: &Hud) -> bool {
    if h.room >= 42
        || h.side
        || h.goal.is_none_or(|g| {
            (g.level > 0 && !h.won)
                || matches!(g.id, "i.raditz" | "i.revive" | "i.ginyu" | "i.rescue.home")
        })
    {
        return false;
    }
    let Some(to) = current(&w.story)
        .and_then(|i| following(&w.story, i))
        .and_then(|j| all_steps().nth(j))
    else {
        return false;
    };
    to.room != h.room
        && links(w, h.room).iter().any(|l| {
            l.edge.to == to.room
                && l.edge
                    .after
                    .is_none_or(|id| done(&w.story, id) || h.goal.is_some_and(|g| g.id == id))
        })
}

pub struct Marker {
    pub at: Point,
    pub destination: usize,
    pub arrival: Point,
    pub locked: bool,
    pub hint: Option<String>,
    pub local_action: bool,
}
pub fn markers<'a>(w: &'a World, h: &'a Hud) -> impl Iterator<Item = Marker> + 'a {
    let focus = nearest(w, h);
    links(w, h.room)
        .iter()
        .filter(|l| l.visible(&w.story, h))
        .map(move |link| {
            let lock = link.travel_lock(w, h);
            let hint = focus.filter(|other| std::ptr::eq(*other, link)).map(|_| {
                let key = if priority(w, h) { "S+X" } else { "X" };
                let verb = if link.edge.mode == 2 { "Fly" } else { "Go" };
                if link.edge.mode == 4 {
                    match access::source(link.edge.from) {
                        Some(67) if h.panel == Panel::Guest && lock.is_none() => return format!("{key}  City finale"),
                        Some(138) => return format!("{key}  Rescue the child"),
                        Some(322) if lock.is_none() => return format!("{key}  Capsule +5 points"),
                        _ => {}
                    }
                    return match &lock {
                        Some(reason) => format!("Locked / {reason}"),
                        None if link.gate.is_none() => format!("{key}  Switch"),
                        None => format!("{key}  Open / {}", link.gate.unwrap().requirement()),
                    };
                }
                match &lock {
                    Some(reason) => format!("{} / {}", link.title(), reason),
                    None if link.edge.from == link.edge.to && link.edge.mode == 2 => {
                        let (x, y) = link.approach;
                        let dir = match link.arrival {
                            (u, _) if u > x => "east",
                            (u, _) if u < x => "west",
                            (_, v) if v > y => "south",
                            _ => "north",
                        };
                        if dir == "south"
                            && access::source(link.edge.from) == Some(49)
                            && !eras::has(&w.story, "ii.patrol.49.clear")
                        {
                            return format!("{key}  Fly south / Defeat patrols to return");
                        }
                        format!("{key}  Fly {dir}")
                    }
                    None => match link.gate.and_then(|g| g.helper(&w.story)) {
                        Some(name) => format!("{key}  {name} helps / {}", link.title()),
                        None => format!("{key}  {verb}  {}", link.title()),
                    },
                }
            });
            Marker {
                at: link.approach,
                local_action: link.edge.mode == 4,
                destination: link.edge.to,
                arrival: link.landing(link.approach),
                locked: lock.is_some(),
                hint,
            }
        })
}
