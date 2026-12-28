//! Deliberate, on-foot travel. Door use changes area and position only.
//! Stable quest IDs, save pads and the two era handoffs stay on the guided route.
use super::*;
use crate::{
    content::{MapCollision, GRID},
    fieldcontent::{AreaDef, FieldData, Song},
    lab::Campaign,
};
use std::collections::BTreeMap;
mod first;
mod hops;
mod passages;
#[cfg(test)]
mod tests;
pub use passages::extra_maps;

const PASSAGES: usize = NAMES.len() + second::AREAS.len();
pub fn passage(room: usize) -> bool {
    room >= PASSAGES
}
pub(super) fn can_save(s: &Story, room: usize) -> bool {
    first::accessible(s, room) || (!passage(room) && passages::allowed(s, room))
}

#[derive(Clone, Debug)]
struct Open {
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
    edge: Exit,
    approach: Point,
    arrival: Point,
    gate: Option<passages::Gate>,
    anchors: Vec<usize>,
    facing: Option<u8>,
    lane: Option<Lane>,
}
#[derive(Clone, Debug, Default)]
pub(super) struct Network {
    links: BTreeMap<usize, Vec<Link>>,
    edits: Vec<Open>,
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
fn stand(col: &MapCollision, at: Point) -> Option<Point> {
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

fn prepare(edge: Exit, gate: Option<passages::Gate>, from: &MapCollision, to: &MapCollision) -> Option<Link> {
    let [x, y, r, b] = edge.rect;
    let approach = stand(from, ((x + r) / 2 - 8, (y + b) / 2 - 4))?;
    let arrival = stand(to, edge.at)?;
    Some(Link {
        edge,
        approach,
        arrival,
        gate,
        anchors: vec![],
        facing: None,
        lane: None,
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
    hops::append(&mut exits);
    let routes = passages::routes(pack)?;
    for id in routes.rooms() {
        let map = format!("l2_{id:03}");
        let key = format!("ii.passage.{id:03}");
        let title = passages::title(id);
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
                song: Song::None,
                combat: false,
                objects: vec![],
                rom: 0,
            },
        );
    }
    // Hold only one collision per participating map while compiling the
    // geometry. The live world owns the layer with story-dependent edits.
    let mut cache = BTreeMap::new();
    let mut add = |edge: Exit, gate: Option<passages::Gate>, landing: Landing| -> Result<(), String> {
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
    Ok(network)
}

pub(crate) fn apply_openings(w: &mut World, area: i32) {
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
        if edit.room as i32 + 1 == area && done(&w.story, edit.after)
            && (edit.after != "i.rescue.home" || crater_open(&w.story))
        {
            col.mark_both(edit.rect, 1);
        }
    }
}

fn links(w: &World, room: usize) -> &[Link] {
    w.data
        .field
        .as_ref()
        .and_then(|f| f.lab.as_ref())
        .and_then(|l| l.legacy.as_ref())
        .and_then(|r| r.network.links.get(&room))
        .map(Vec::as_slice)
        .unwrap_or_default()
}

impl Link {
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
        let d = (hero.0 - self.approach.0).abs().max((hero.1 - self.approach.1).abs());
        zone.min(d)
    }
    fn locked(&self, s: &Story) -> Option<String> {
        let e = &self.edge;
        if (!eras::has(s, eras::SECOND) && !visit(s, e.to)) || e.after.is_some_and(|key| !done(s, key)) {
            return Some("Story locked".into());
        }
        if e.from < 42 {
            if !first::accessible(s, e.to) {
                return Some("Story locked".into());
            }
        } else if self.anchors.is_empty() || self.anchors.iter().any(|&r| !passages::allowed(s, r)) {
            return Some("Story locked".into());
        }
        self.gate.and_then(|g| g.locked(s))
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
        .filter(|l| l.distance(h.hero) <= 10)
        .min_by_key(|l| {
            let (x, y) = l.approach;
            (
                l.distance(h.hero),
                l.locked(&w.story).is_some(),
                (x - h.hero.0).abs() + (y - h.hero.1).abs(),
            )
        })
}
fn priority(h: &Hud) -> bool {
    h.near || h.hero.0.abs_diff(h.pad.0) <= 15 && h.hero.1.abs_diff(h.pad.1) <= 15
}
pub(super) fn take(w: &mut World, h: &Hud) -> bool {
    if priority(h) && w.input[0].held & input::R == 0 {
        return false;
    }
    let Some(link) = nearest(w, h) else { return false };
    let target = link.edge.to;
    let arrival = link.landing(h.hero);
    let direction = link.facing;
    let blocked = link.locked(&w.story).is_some();
    if !blocked {
        fade(w, Change::Fly, target, arrival);
        if let (Some(dir), Some(Mode::FadeOut { facing, .. })) = (direction, w.field.as_mut().map(|f| &mut f.mode))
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
    if h.room >= 42 || h.side || h.goal.is_none_or(|g| {
        (g.level > 0 && !h.won) || matches!(g.id, "i.raditz" | "i.revive" | "i.ginyu" | "i.rescue.home")
    }) {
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
}
pub fn markers<'a>(w: &'a World, h: &'a Hud) -> impl Iterator<Item = Marker> + 'a {
    let focus = nearest(w, h);
    links(w, h.room).iter().map(move |link| {
        let lock = link.locked(&w.story);
        let hint = focus.filter(|other| std::ptr::eq(*other, link)).map(|_| {
            let key = if priority(h) { "S+X" } else { "X" };
            let verb = if link.edge.mode == 2 { "Fly" } else { "Go" };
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
            destination: link.edge.to,
            arrival: link.landing(link.approach),
            locked: lock.is_some(),
            hint,
        }
    })
}
