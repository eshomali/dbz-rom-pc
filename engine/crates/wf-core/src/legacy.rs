//! Guided Legacy I and II adventure. The persistent ledger owns the story. The
//! temporary panel holds only input focus and a proposed fade transition.
pub mod art;
pub mod balance;
mod chase;
pub mod combat;
pub mod collect;
pub mod contacts;
pub mod excursion;
pub mod delivery;
pub mod forage;
mod gear;
pub mod encounters;
mod install;
mod journey;
mod music;
pub mod optional;
mod roaming;
pub use roaming::field_opponents;
mod route;
pub mod second;
pub mod third;
pub mod travel;
use crate::{
    campaign::{
        Fighter::{FutureTrunks, Goku},
        Move, Quest,
    },
    content::GameData,
    eras,
    field::{AreaId, Mode},
    fieldcontent::ObjRef,
    input,
    lab::WORLD,
    story::Story,
    world::World,
};
pub use install::{campaign, install};
use route::{Anchor, SIDES, STORY};
pub use route::{CHAPTERS, NAMES};

pub const ID: &str = "legacy-one";
const REACH: u32 = 28;
const COMBAT: i32 = 10100;
const WON: i32 = 10101;
// Story flags are serialized. Allocate new slots after the original 157,
// even though the hunt takes place in the middle of the second story.
const fn marker_index(i: usize) -> i32 {
    match i {
        128..=136 => (157 + i - 128) as i32,
        137.. => (i - 9) as i32,
        _ => i as i32,
    }
}
const fn shown(i: usize) -> i32 {
    10200 + marker_index(i)
}
const fn battle(i: usize) -> i32 {
    10400 + marker_index(i)
}
const fn enemy_key(i: usize) -> u16 {
    256 + i as u16
}
type Point = (i32, i32);
#[derive(Debug, Clone, Copy)]
pub struct Step {
    pub id: &'static str,
    pub label: &'static str,
    pub line: &'static str,
    pub room: usize,
    pub icon: i32,
    pub level: i32,
    anchor: Anchor,
}
#[derive(Debug, Clone, Copy, Default)]
struct Target {
    at: Point,
    landing: Point,
}
#[derive(Debug, Clone)]
pub struct Route {
    forage: Vec<Vec<forage::Patch>>,
    patrols: roaming::Patrols,
    targets: Vec<Target>,
    rounds: Vec<Target>,
    outings: Vec<Target>,
    aliases: Vec<(usize, usize, Point)>,
    meetings: Vec<encounters::Meeting>,
    conversations: Vec<[Vec<encounters::Line>; 2]>,
    network: travel::Network,
    extended: bool,
}
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, serde::Serialize, serde::Deserialize)]
pub enum Change {
    Next,
    Fight,
    Round,
    Rest,
    Fly,
    Side(usize),
    Journal,
    Claim(usize),
    Resume,
    Begin,
    Leader(usize),
    Buy(usize),
    Depart,
    Home,
    Meet(usize),
    FinishMeeting(usize),
    Escape,
    Gear(usize),
    Apply { index: usize, slot: usize },
    Excursion,
}
#[derive(Debug, Default, Clone, Copy, PartialEq, Eq, Hash, serde::Serialize, serde::Deserialize)]
pub enum Panel {
    #[default]
    Closed,
    Talk,
    Flight {
        row: usize,
        choice: usize,
    },
    Journal { page: usize, index: usize },
    Drill { step: usize, since: u32 },
    Found,
    Fade(Change),
    Inspect { zone: usize, page: usize },
    Meeting { n: usize, page: usize },
    Deliver { choice: usize },
    Piece { choice: usize, page: usize },
    Flare { since: u32 },
    Dialogue { step: usize, complete: bool, page: usize },
    Island { tick: u16 },
    Ring { id: u16 },
    Retry,
    Finale { page: usize },
    Satchel { choice: usize, note: forage::Note },
    Allocate { slot: usize },
    Contact { index: usize },
    Guest,
    GuestMap { index: usize },
}
pub fn enabled(d: &GameData) -> bool {
    d.field
        .as_ref()
        .and_then(|f| f.lab.as_ref())
        .is_some_and(|l| l.legacy.is_some())
}
pub fn steps() -> impl Iterator<Item = &'static Step> {
    STORY.iter().chain(SIDES.iter().flat_map(|side| side.steps.iter()))
}
pub fn all_steps() -> impl Iterator<Item = &'static Step> {
    steps()
        .chain(second::MAIN)
        .chain(second::SIDES.iter().flat_map(|p| p.steps))
}
fn series(s: &Story) -> (usize, &'static [Step], &'static [route::Path]) {
    if eras::has(s, second::JOURNEY) {
        (steps().count(), second::MAIN, second::SIDES)
    } else {
        (0, STORY, SIDES)
    }
}
fn on_side(s: &Story, i: usize) -> bool {
    if eras::has(s, eras::SECOND) {
        return true;
    }
    let (base, main, _) = series(s);
    i >= base + main.len()
}
fn done(s: &Story, key: &str) -> bool {
    s.ledger().and_then(|l| l.quests.get(key)) == Some(&Quest::Complete)
}
fn next(s: &Story) -> Option<usize> {
    let (base, main, _) = series(s);
    chase::order(s, main)
        .find(|(_, q)| !done(s, q.id) && !journey::historical(s, q.id))
        .map(|(i, _)| base + i)
}
fn current(s: &Story) -> Option<usize> {
    let l = s.ledger()?;
    all_steps()
        .enumerate()
        .filter_map(|(i, q)| (l.quests.get(q.id) == Some(&Quest::Active)).then_some(i))
        .last()
}
// The original River Town exit (quest 21) depends on the rescue and
// three local hand-ins. Keep each errand's existing key and reward.
const RIVER: &str = "i.river";
fn town_task(s: &Story, finishing: Option<usize>) -> Option<usize> {
    SIDES[1..=3].iter().flat_map(|path| path.steps).find_map(|q| {
        if done(s, q.id) {
            return None;
        }
        steps().position(|g| g.id == q.id).filter(|i| Some(*i) != finishing)
    })
}
fn crater_open(s: &Story) -> bool {
    done(s, "i.rescue.home")
        && (town_task(s, None).is_none()
            || !eras::has(s, RIVER) && s.ledger().is_some_and(|l| l.quests.contains_key("i.crater")))
}
fn focus_step(s: &Story, i: usize, finishing: Option<usize>) -> usize {
    if all_steps().nth(i).unwrap().id == "i.crater" {
        return town_task(s, finishing).unwrap_or(i);
    }
    i
}
fn activate(s: &mut Story, i: usize) {
    let key = all_steps().nth(i).unwrap().id;
    s.ledger_mut().unwrap().begin(key);
    let focus = focus_step(s, i, None);
    if focus != i {
        s.ledger_mut().unwrap().begin(all_steps().nth(focus).unwrap().id);
    }
    s.set_flag(shown(focus), true);
}
pub fn begin(s: &mut Story) {
    // Grow the extra party slot on recruitment so pre-II saves remain identical.
    s.chars.truncate(10);
    s.event(eras::START);
    s.event(balance::TRAINING);
    activate(s, 0);
}
pub fn chapter(s: &Story) -> usize {
    if eras::has(s, eras::SECOND) {
        8
    } else if done(s, "ii.victory") {
        7
    } else if done(s, "ii.shelter") {
        6
    } else if done(s, "ii.return") {
        5
    } else if eras::has(s, eras::FIRST) {
        4
    } else if done(s, "i.vegeta") {
        3
    } else if done(s, "i.revive") {
        2
    } else if done(s, "i.raditz") {
        1
    } else {
        0
    }
}
fn unlocked(s: &Story, room: usize) -> bool {
    if eras::has(s, second::JOURNEY) {
        return journey::unlocked(s, room);
    }
    if eras::has(s, eras::FIRST) {
        return room == 42;
    }
    let room = match room {
        8 => 5,
        9 if !crater_open(s) => return false,
        19 | 21 => 17,
        38 | 39 => 36,
        n => n,
    };
    steps().any(|q| q.room == room && s.ledger().is_some_and(|b| b.quests.contains_key(q.id)))
}
fn confined(s: &Story) -> bool {
    (done(s, "i.ginyu") && !done(s, "i.restore"))
        || (done(s, "ii.games") && !done(s, "ii.victory"))
}
fn other_world(s: &Story) -> bool {
    done(s, "i.raditz") && !done(s, "i.revive")
}
fn visit(s: &Story, room: usize) -> bool {
    !confined(s) && (other_world(s) == matches!(room, 3 | 10..=15))
}
fn side_index(s: &Story, n: usize) -> Option<usize> {
    if confined(s) || other_world(s) {
        return None;
    }
    if eras::has(s, eras::SECOND) {
        let path = SIDES.iter().chain(second::SIDES).nth(n)?;
        let key = path.steps.iter().find(|q| !done(s, q.id))?.id;
        return all_steps().position(|q| q.id == key);
    }
    let (base, _, sides) = series(s);
    let path = sides.get(n)?;
    if !done(s, path.after) || (base == 0 && eras::has(s, eras::FIRST)) || (base != 0 && journey::future(s)) {
        return None;
    }
    let key = path.steps.iter().find(|q| !done(s, q.id))?.id;
    all_steps().position(|q| q.id == key)
}
fn following(s: &Story, i: usize) -> Option<usize> {
    let (base, main, sides) = if i < steps().count() {
        (0, STORY, SIDES)
    } else {
        series(s)
    };
    let mut end = base + main.len();
    if i < end {
        let mut line = chase::order(s, main);
        line.find(|(n, _)| base + n == i)?;
        return line.next().map(|(n, _)| base + n);
    }
    for side in sides {
        end += side.steps.len();
        if i < end {
            return if i + 1 == end { next(s) } else { Some(i + 1) };
        }
    }
    None
}

pub fn safe(s: &Story) -> bool {
    !s.flag(COMBAT) && !s.flag(WON) && combat::clear(s)
}
pub fn valid(s: &Story, room: usize, xp: &[i64]) -> bool {
    let Some(l) = s.ledger() else { return false };
    let two = eras::has(s, second::JOURNEY);
    let third = eras::has(s, eras::SECOND);
    if !safe(s)
        || optional::is_field(room)
        || !optional::valid(s)
        || !encounters::valid(s)
        || !delivery::valid(s)
        || !eras::has(s, eras::START)
        || (!third && !s.valid_party())
        || (!third && other_world(s) != matches!(room, 3 | 10..=15))
        || (!third && confined(s) && if two {
            room != second::room(324) && room != second::room(325)
        } else {
            room != 30
        })
        || s.chars.len() != 10 + usize::from(done(s, "ii.home"))
        || (!eras::has(s, eras::SECOND) && !unlocked(s, room) && !travel::can_save(s, room))
    {
        return false;
    }
    let finished = done(s, "i.frieza.final");
    if eras::has(s, RIVER) && done(s, "i.crater") && !crater_open(s)
        || eras::has(s, eras::NAMEK) != finished
        || eras::has(s, eras::FIRST) != finished
        || (!two
            && (eras::has(s, eras::SECOND)
                || eras::has(s, eras::RETURNED)
                || eras::CELL.iter().any(|id| eras::has(s, id))
                || l.roster.len() != 1 + usize::from(finished)
                || s.current != if finished { FutureTrunks.slot() as i32 } else { 0 }))
        || (two && (!finished || !journey::valid(s)))
    {
        return false;
    }
    let Some(hero) = l.roster.get(&Goku) else { return false };
    if hero.learned.contains_key(&15) != done(s, "i.beam")
        || hero.learned.contains_key(&20) != done(s, "i.rage")
        || eras::has(s, "i.rage") != done(s, "i.rage")
        || eras::has(s, "i.restored") != done(s, "i.restore")
        || eras::has(s, "i.palace.escape") && !done(s, "i.princess")
        || hero.restriction.is_some() != (done(s, "i.ginyu") && !done(s, "i.restore"))
        || hero.restriction.as_ref().is_some_and(|r|
            r.until != "i.restored" || r.blocked != [15] || r.restore_form.is_some())
        || !third
            && ((s.chars[0].form == 2) != (chapter(s) == 1)
                || !matches!(s.chars[0].form, 0 | 2) && !(s.chars[0].form == 3 && done(s, "i.rage")))
    {
        return false;
    }
    for id in l.roster.keys() {
        let r = &s.chars[id.slot()].rec;
        if r.xp < 0 || xp.partition_point(|v| *v <= r.xp) as i32 != r.level {
            return false;
        }
    }
    // Every chain has a completed prefix. Only the main chain and at most
    // one unlocked excursion may have a live entry.
    let mut active = 0;
    let mut count = 0;
    for (main, sides) in [(STORY, SIDES), (second::MAIN, second::SIDES)]
        .into_iter()
        .take(1 + usize::from(two))
    {
        for (line, path) in std::iter::once(main).chain(sides.iter().map(|p| p.steps)).enumerate() {
            let mut gap = false;
            for (_, step) in chase::order(s, path) {
                if journey::historical(s, step.id) {
                    continue;
                }
                match l.quests.get(step.id) {
                    None => {
                        if line == 0 && !gap {
                            return false;
                        }
                        gap = true;
                        continue;
                    }
                    Some(Quest::Active) if !gap => {
                        gap = true;
                        active += 1;
                    }
                    Some(Quest::Complete) if !gap => {}
                    _ => return false,
                }
                if line > 0 {
                    let after = sides[line - 1].after;
                    // Older saves could collect the flowers before the rescue.
                    let old_flowers = after == "i.rescue.home" && !eras::has(s, RIVER) && done(s, "i.bridge.cross");
                    if !done(s, after) && !old_flowers {
                        return false;
                    }
                }
                count += 1;
            }
        }
    }
    let focus = current(s);
    if eras::has(s, RIVER) && l.quests.contains_key("i.crater") && !crater_open(s)
        && focus != town_task(s, None)
    {
        return false;
    }
    count == l.quests.len()
        && (!third || focus.is_none() || s.flag(third::CLEAR))
        && active <= if third || finished && !two { 1 } else { 2 }
        && all_steps()
            .enumerate()
            .all(|(i, _)| s.flag(shown(i)) == (focus == Some(i)) && !s.flag(battle(i)))
}

fn heal(s: &mut Story) {
    let r = &mut s.chars[s.current as usize].rec;
    r.hp = r.max_hp;
    r.ep = r.max_ep;
}
fn reward(w: &mut World, i: usize, destination: i32) {
    let goal = all_steps().nth(i).unwrap();
    let s = &mut w.story;
    let after = if goal.id == "ii.track" && destination == chase::TRAIL as i32 + 1 {
        all_steps().position(|q| q.id == "ii.trail")
    } else {
        following(s, i)
    };
    if !s.ledger_mut().unwrap().finish(goal.id, Quest::Complete) {
        return;
    }
    s.set_flag(shown(i), false);
    delivery::finish(s, goal.id);
    forage::grant(s, goal.id);
    s.set_flag(WON, false);
    if on_side(s, i) && after == next(s) {
        s.add_zenie(balance::SIDE_Z)
    }
    balance::grant(s, goal.id, &w.data, &mut w.rng);
    if goal.id == "i.fruit" && eras::has(s, "i.palace.escape") {
        // A player who flew past the palace earns the missing training XP
        // by rescuing the spirits in HFIL, never from a phantom kill.
        balance::grant(s, "i.hfil.training", &w.data, &mut w.rng);
    }
    if eras::has(s, second::JOURNEY) {
        journey::reward(s, goal.id, &w.data, &mut w.rng);
    }
    match goal.id {
        "i.bridge.cross" | "i.rescue.home" => s.event(RIVER),
        "i.raditz" => {
            s.chars[0].form = 2;
            heal(s)
        }
        "i.beam" => {
            s.learn(Goku, 15, Move::default());
            s.set_loadout(Goku, &[7, 15]);
        }
        "i.revive" => {
            s.chars[0].form = 0;
            heal(s)
        }
        "i.ginyu" => {
            s.restrict_moves(Goku, "i.restored", vec![15], None);
        }
        "i.restore" => s.event("i.restored"),
        "i.rage" => {
            s.event("i.rage");
            s.learn(
                Goku,
                20,
                Move {
                    event: Some("i.rage".into()),
                    ..Default::default()
                },
            );
            s.set_loadout(Goku, &[7, 15, 20]);
            s.chars[0].form = 3;
            s.chars[0].ss_gauge = s.chars[0].rec.max_ep;
            heal(s);
        }
        "i.frieza.final" => {
            s.chars[0].form = 0;
            s.chars[0].ss_gauge = 0;
            s.event(eras::NAMEK);
            let ok = eras::Crossing::ToFuture.apply(s, &w.data, &mut w.rng);
            debug_assert!(ok);
        }
        "i.fruit" | "i.tank" | "i.vegeta" => heal(s),
        _ => {}
    }
    if let Some(j) = after {
        activate(s, j);
        if !eras::has(s, eras::SECOND) {
            journey::assign(s)
        }
    }
}
pub(crate) fn arrive(w: &mut World, from: AreaId, to: AreaId) -> bool {
    if to.world != WORLD {
        if third::active(w)
            && w.story.flag(third::CLEAR)
            && from.world == WORLD
            && (to.world, to.area) == (4, 1)
            && w.field.as_ref().is_some_and(|f| f.journey == Panel::Fade(Change::Home))
        {
            if let Some(i) = current(&w.story) {
                w.story.set_flag(shown(i), false);
                w.story
                    .ledger_mut()
                    .unwrap()
                    .quests
                    .remove(all_steps().nth(i).unwrap().id);
            }
            w.field.as_mut().unwrap().journey = Panel::Closed;
            return true;
        }
        return from.world == WORLD
            && to.world == 1
            && to.area == 1
            && w.field
                .as_ref()
                .is_some_and(|f| f.journey == Panel::Fade(Change::Depart))
            && journey::depart(w, from);
    }
    arrive_in_campaign(w, from, to);
    true
}
fn arrive_in_campaign(w: &mut World, from: AreaId, to: AreaId) {
    let Some(f) = w.field.as_mut() else { return };
    let Panel::Fade(change) = std::mem::take(&mut f.journey) else {
        return;
    };
    let s = &mut w.story;
    let active = current(s);
    if to.world != WORLD || from.world != WORLD {
        return;
    }
    match change {
        Change::Fly | Change::Depart | Change::Home => {}
        Change::Begin => {
            if active.is_none()
                && done(s, "ii.training")
                && !eras::has(s, second::JOURNEY)
                && from.area == 43
                && to.area == 43
                && f.area.world == WORLD
            {
                s.event(second::JOURNEY);
                s.event(journey::TIMELINE);
                activate(s, steps().count());
            }
        }
        Change::Journal => {}
        Change::Meet(n) => encounters::arrive(w, n, from, to, false),
        Change::FinishMeeting(n) => encounters::arrive(w, n, from, to, true),
        Change::Escape => {
            if let Some(i) = active.filter(|&i| all_steps().nth(i).unwrap().id == "i.princess") {
                if from.area == 12 && to.area == 13 && safe(s) {
                    s.event("i.palace.escape");
                    reward(w, i, to.area);
                }
            }
        }
        Change::Claim(index) => optional::claim(w, index, from, to),
        Change::Apply { index, slot } => optional::apply(w, index, slot, from, to),
        Change::Excursion => w.field.as_mut().unwrap().journey = Panel::Guest,
        Change::Leader(id) => journey::choose(s, id),
        Change::Buy(item) => journey::buy(s, item),
        Change::Gear(item) => gear::claim(s, item),
        Change::Rest => heal(s),
        Change::Resume => {
            if let Some(i) = active.filter(|&i| on_side(s, i)) {
                s.set_flag(shown(i), false);
                s.ledger_mut().unwrap().quests.remove(all_steps().nth(i).unwrap().id);
                if let Some(j) = next(s) {
                    activate(s, j);
                    journey::assign(s);
                }
            }
        }
        Change::Side(n) => {
            if eras::has(s, eras::SECOND) && active.is_none() && s.flag(third::CLEAR) {
                if let Some(j) = side_index(s, n) {
                    activate(s, j)
                }
            } else if let (Some(i), Some(j)) = (active, side_index(s, n)) {
                s.set_flag(shown(i), false);
                activate(s, j);
                journey::assign(s);
            }
        }
        Change::Round => {
            let Some(i) = active else { return };
            let goal = all_steps().nth(i).unwrap();
            let stage = combat::phase(s) + 1;
            if goal.id == "ii.seventeen" && stage == 1 && s.flag(COMBAT)
                && from.area == second::room(296) as i32 + 1
                && to.area == combat::island::ROOM as i32 + 1
            {
                f.journey = Panel::Island { tick: 0 };
                return;
            }
            if s.flag(COMBAT) && stage < combat::stages(goal.id)
                && to.area == combat::step(goal, stage).room as i32 + 1
            {
                combat::start(w, i, stage);
            }
        }
        Change::Fight | Change::Next => {
            let Some(i) = active else { return };
            let goal = all_steps().nth(i).unwrap();
            let last = if s.flag(WON) { combat::stages(goal.id) - 1 } else { 0 };
            if from.area != combat::step(goal, last).room as i32 + 1 {
                return;
            }
            if change == Change::Next && (goal.level == 0 || s.flag(WON)) {
                reward(w, i, to.area);
            } else if change == Change::Fight && goal.level > 0 && to.area == from.area {
                combat::start(w, i, 0);
            }
        }
    }
}
pub(crate) fn defeated(w: &mut World, area: i32, obj: ObjRef) {
    if enabled(&w.data) {
        roaming::defeated(w, area, obj);
        combat::defeated(w, area, obj);
    }
}

#[derive(Clone, Copy)]
pub struct OptionRow {
    pub name: &'static str,
    pub value: &'static str,
    pub count: usize,
    travel: Option<(Change, usize)>,
}
impl OptionRow {
    pub fn destination(&self) -> Option<usize> {
        self.travel.map(|(_, room)| room)
    }
}
fn name(r: usize) -> &'static str {
    if r < NAMES.len() {
        NAMES[r]
    } else {
        second::AREAS[r - NAMES.len()].1
    }
}
pub fn flight(s: &Story, room: usize, row: usize, choice: usize, extended: bool) -> Vec<OptionRow> {
    let (base, _, sides) = series(s);
    let focus = current(s);
    // A connecting map has no save pad. Give every Flight operation a
    // real, eligible base to return to, including after the credits.
    let room = if travel::passage(room) {
        focus.and_then(|i| all_steps().nth(i)).map_or(0, |q| q.room)
    } else { room };
    let dest = focus.and_then(|i| all_steps().nth(i)).map_or(room, |q| q.room);
    let post = eras::has(s, eras::SECOND);
    let trips: Vec<_> = SIDES
        .iter()
        .filter(|_| post)
        .chain(sides)
        .enumerate()
        .filter_map(|(n, path)| {
            let q = all_steps().nth(side_index(s, n)?)?;
            Some((path.name, Change::Side(n), q.room))
        })
        .collect();
    let room_count = NAMES.len() + if base == 0 { 0 } else { second::AREAS.len() };
    let previous: Vec<_> = (0..room_count)
        .filter(|&i| post || visit(s, i) && unlocked(s, i))
        .map(|i| (name(i), Change::Fly, i))
        .collect();
    let option = |i, name, choices: &[(&'static str, Change, usize)]| {
        let idx = if row == i { choice } else { 0 };
        let entry = choices.get(idx);
        OptionRow {
            name,
            value: entry.map_or("None yet", |v| v.0),
            count: choices.len(),
            travel: entry.map(|v| (v.1, v.2)),
        }
    };
    let side = if focus.is_some_and(|i| on_side(s, i)) {
        let r = next(s).and_then(|i| all_steps().nth(i)).map_or(room, |q| q.room);
        if r == 9 && !crater_open(s) {
            option(2, "Town task", &[(name(dest), Change::Fly, dest)])
        } else {
            option(2, "Resume", &[(name(r), Change::Resume, r)])
        }
    } else {
        option(2, "Side trip", &trips)
    };
    let first = if extended && base == 0 && focus.is_none() && done(s, "ii.training") {
        option(0, "Continue", &[("Legacy II", Change::Begin, 42)])
    } else {
        option(0, "Objective", &[(name(dest), Change::Fly, dest)])
    };
    let mut rows = vec![
        first,
        option(1, "Rest / save", &[(name(room), Change::Rest, room)]),
        side,
        option(3, "Revisit", &previous),
    ];
    let meetings = encounters::choices(s);
    if !meetings.is_empty() {
        rows.push(option(4, "Meet", &meetings));
    }
    if post {
        rows.push(option(4, "Return", &[("West City", Change::Home, room)]));
    } else if base != 0 {
        rows.push(option(4, "Party", &journey::party(s, room)));
    }
    let shop = |index| {
        let offers = journey::offers(s, room);
        let mut shop = option(index, "Shop", &offers);
        if offers.is_empty() {
            shop.value = if !journey::open(s) {
                "Closed"
            } else {
                journey::unavailable(s)
            };
        }
        shop
    };
    if !post && base != 0 {
        rows.push(shop(rows.len()));
    }
    if let Some((options, reason)) = gear::offers(s, room) {
        let mut kit = option(rows.len(), "Gear", &options);
        if options.is_empty() {
            kit.value = reason;
        }
        rows.push(kit);
    }
    if extended && base != 0 {
        rows.push(option(rows.len(), "Journal", &[("Collections", Change::Journal, room)]));
    }
    // On a postgame visit, keep Return and the Journal in their normal
    // positions. Big Mouth is the one location that still sells II food.
    if post && extended && s.flag(third::CLEAR) && room == second::room(92) {
        rows.push(shop(rows.len()));
    }
    rows
}

#[cfg(test)]
mod flight_tests {
    use super::*;

    #[test]
    fn cleared_food_shop_keeps_the_return_row_and_charges_for_each_meal() {
        let mut s = Story::default();
        s.progress.0 = Some(Default::default());
        s.chars.resize(11, Default::default());
        let ledger = s.ledger_mut().unwrap();
        ledger.events.extend([second::JOURNEY.into(), eras::SECOND.into()]);
        for id in ["ii.depart.future", "ii.city", "ii.report"] {
            ledger.quests.insert(id.into(), Quest::Complete);
        }
        s.zenie = 3100;
        let food = second::room(92);
        let names = |s: &Story, room| flight(s, room, 0, 0, true)
            .iter().map(|r| r.name).collect::<Vec<_>>();
        assert!(!names(&s, food).contains(&"Shop"));
        s.set_flag(third::CLEAR, true);
        let rows = names(&s, food);
        assert!(rows.contains(&"Return") && rows.contains(&"Journal"));
        assert!(!names(&s, second::room(91)).contains(&"Shop"));
        assert_eq!(rows.last(), Some(&"Shop"));
        let row = rows.len() - 1;
        let initial = s.supply(7);
        for count in 1..=2 {
            let selected = flight(&s, food, row, 2, true)[row];
            assert!(matches!(selected.travel, Some((Change::Buy(2), r)) if r == food));
            journey::buy(&mut s, 2);
            assert_eq!(s.supply(7), initial + count);
        }
        assert_eq!(s.zenie, 0);
        journey::buy(&mut s, 2);
        assert_eq!(s.supply(7), initial + 2);
    }
}

pub struct Hud {
    pub goal: Option<&'static Step>,
    pub room: usize,
    pub at: Option<Point>,
    pub hero: Point,
    pub near: bool,
    pub pad: Point,
    pub combat: bool,
    pub won: bool,
    pub panel: Panel,
    pub side: bool,
    pub extended: bool,
}
pub fn hud(w: &World) -> Option<Hud> {
    let f = w.field.as_ref()?;
    if f.area.world != WORLD {
        return None;
    }
    let room = f.area.area.checked_sub(1)? as usize;
    let lab = w.data.field.as_ref()?.lab.as_ref()?;
    let focus = current(&w.story);
    let route = lab.legacy.as_ref()?;
    let goal = focus.and_then(|i| all_steps().nth(i));
    let at = if optional::is_field(room) {
        Some(route.outings.get(room - optional::BASE)?.at)
    } else {
        focus.filter(|_| goal.is_some_and(|q| q.room == room))
        .map(|i| route.targets[i].at)
    };
    let a = &w.pl_ref(w.player_idx(0)?).a;
    let hero = (a.x >> 8, a.y >> 8);
    let pad = if travel::passage(room) { (-1024, -1024) } else { *lab.pads.get(room)? };
    let near = at.is_some_and(|(x, y)| hero.0.abs_diff(x) <= REACH && hero.1.abs_diff(y) <= REACH);
    Some(Hud {
        goal,
        room,
        at,
        hero,
        near,
        pad,
        combat: w.story.flag(COMBAT),
        won: w.story.flag(WON),
        panel: f.journey,
        extended: route.extended,
        side: focus.is_some_and(|i| on_side(&w.story, i)),
    })
}
fn fade(w: &mut World, change: Change, room: usize, point: Point) {
    w.field.as_mut().unwrap().journey = Panel::Fade(change);
    crate::field::warp_fade_slow(w, WORLD, room as i32 + 1, 1, point.0, point.1);
}
fn advance(w: &mut World, h: &Hud) {
    let trail_first = h.won && h.goal.is_some_and(|q| q.id == "ii.track")
        && w.input[0].held & input::L != 0;
    let walk = w.input[0].held & input::R != 0 && travel::can_walk_next(w, h);
    w.input[0] = Default::default();
    let Some(i) = current(&w.story) else { return };
    let lab = w.data.field.as_ref().unwrap().lab.as_ref().unwrap();
    if h.goal.is_some_and(|q| q.id == second::EXIT) {
        let (x, y) = eras::SNAKE_WAY;
        w.field.as_mut().unwrap().journey = Panel::Fade(Change::Depart);
        crate::field::warp_fade_slow(w, 1, 1, 1, x, y);
    } else if !h.won && h.goal.is_some_and(|q| q.level > 0) {
        let p = lab.legacy.as_ref().unwrap().targets[i].landing;
        fade(w, Change::Fight, h.room, p);
    } else {
        let room = if trail_first {
            chase::TRAIL
        } else {
            following(&w.story, i)
                .filter(|_| !walk)
                .map(|j| focus_step(&w.story, j, Some(i)))
                .and_then(|j| all_steps().nth(j))
                .map_or(h.room, |q| q.room)
        };
        let p = if room == h.room { h.hero } else { lab.pads[room] };
        fade(w, Change::Next, room, p);
    }
}
pub(crate) fn tick(w: &mut World) {
    if crate::menu::active(w)
        || w.field
            .as_ref()
            .is_none_or(|f| f.busy || f.arrival.is_some() || !matches!(f.mode, Mode::Normal))
    {
        return;
    }
    if combat::advance(w) {
        return;
    }
    if excursion::tick(w) || optional::tick(w) || contacts::tick(w) {
        return;
    }
    travel::touch(w);
    roaming::approach(w);
    let k = w.input[0].pressed;
    if k == 0 && w.field.as_ref().is_some_and(|f| f.journey == Panel::Closed) {
        return;
    }
    if k & input::SELECT != 0 && third::at_gate(w) {
        let start = w.data.field.as_ref().unwrap().lab.as_ref().unwrap().pads[0];
        w.input[0] = Default::default();
        fade(w, Change::Fly, 0, start);
        return;
    }
    let Some(h) = hud(w) else { return };
    if forage::tick(w, &h) {
        return;
    }
    if h.combat {
        encounters::combat(w, &h);
        return;
    }
    let prev = h.panel;
    let mut panel = prev;
    match prev {
        Panel::Journal { .. } | Panel::Found | Panel::Drill { .. } | Panel::Satchel { .. }
        | Panel::Ring { .. } | Panel::Retry | Panel::Finale { .. }
        | Panel::Allocate { .. } | Panel::Contact { .. } | Panel::Guest | Panel::GuestMap { .. } => return,
        Panel::Dialogue { step, complete, page } => {
            panel = encounters::read(w, step, complete, page, k);
        }
        Panel::Piece { choice, page } => {
            if k & input::B != 0 {
                panel = Panel::Deliver { choice };
            } else if k & input::A != 0 {
                panel = if encounters::piece(w, choice, page + 1).is_some() {
                    Panel::Piece { choice, page: page + 1 }
                } else {
                    Panel::Deliver { choice }
                };
            }
        }
        Panel::Flare { .. } => panel = Panel::Closed,
        Panel::Meeting { n, page } => {
            if k & input::B != 0 {
                panel = Panel::Closed;
            } else if k & input::A != 0 {
                if encounters::page(w, n, page + 1).is_some() {
                    panel = Panel::Meeting { n, page: page + 1 };
                } else {
                    w.input[0] = Default::default();
                    fade(w, Change::FinishMeeting(n), h.room, h.hero);
                    return;
                }
            }
        }
        Panel::Closed if h.won && k & input::A != 0 => {
            advance(w, &h);
            return;
        }
        Panel::Closed if h.won => return,
        Panel::Closed if k & input::SELECT != 0 => panel = Panel::Flight { row: 0, choice: 0 },
        Panel::Closed if k & input::A != 0 && w.input[0].held & input::L != 0
            && travel::reading(w, &h).is_some() => {
            panel = Panel::Inspect { zone: travel::reading(w, &h).unwrap().zone, page: 0 }
        }
        Panel::Closed if k & input::A != 0 && w.input[0].held & input::L != 0
            && encounters::nearby(w, &h).is_some() => {
            panel = Panel::Meeting { n: encounters::nearby(w, &h).unwrap(), page: 0 };
        }
        Panel::Inspect { .. } => panel = travel::turn_page(w, &h, k),
        Panel::Closed if k & input::A != 0 && travel::take(w, &h) => return,
        Panel::Closed if h.near && k & input::A != 0 => panel = Panel::Talk,
        Panel::Closed | Panel::Fade(_) | Panel::Island { .. } => return,
        Panel::Deliver { choice } => {
            let Some(next) = delivery::tick(w, &h, choice, k) else { return };
            panel = next;
        }
        Panel::Talk => {
            if k & input::L != 0 && encounters::approach(w).is_some() {
                panel = encounters::approach(w).unwrap();
            } else if k & input::SELECT != 0 && h.goal.is_some_and(|q| q.id == "i.princess") {
                w.input[0] = Default::default();
                let pad = w.data.field.as_ref().unwrap().lab.as_ref().unwrap().pads[12];
                fade(w, Change::Escape, 12, pad);
                return;
            }
            if k & input::B != 0 {
                panel = Panel::Closed
            } else if let Some(next) = h.goal.and_then(|g| delivery::enter(&w.story, g, k)) {
                panel = next;
            } else if k & input::A != 0 {
                advance(w, &h);
                return;
            }
        }
        Panel::Flight { row, choice } => {
            let rows = flight(&w.story, h.room, row, choice, h.extended);
            let opt = rows[row];
            if k & input::L != 0 && encounters::recap(w).is_some() {
                panel = encounters::recap(w).unwrap();
            } else if k & (input::SELECT | input::B) != 0 {
                panel = Panel::Closed
            } else if k & (input::UP | input::DOWN) != 0 {
                panel = Panel::Flight {
                    row: (row + if k & input::UP != 0 { rows.len() - 1 } else { 1 }) % rows.len(),
                    choice: 0,
                };
            } else if k & (input::LEFT | input::RIGHT) != 0 && opt.count > 0 {
                let n = opt.count;
                panel = Panel::Flight {
                    row,
                    choice: (choice + if k & input::LEFT != 0 { n - 1 } else { 1 }) % n,
                };
            } else if k & input::A != 0 {
                if let Some((change, room)) = opt.travel {
                    if change == Change::Journal {
                        w.field.as_mut().unwrap().journey = Panel::Journal { page: 0, index: 0 };
                        w.input[0] = Default::default();
                        return;
                    }
                    if change == Change::Home {
                        w.input[0] = Default::default();
                        w.field.as_mut().unwrap().journey = Panel::Fade(change);
                        let (x, y) = third::WEST;
                        crate::field::warp_fade_slow(w, 4, 1, 1, x, y);
                        return;
                    }
                    // The road into the cave needs Vegeta, then Goku. Keep a
                    // legal party change on the same footprint, otherwise the
                    // journey back to the pad strands Goku outside the road.
                    // Rest and all other Flight entries still use a real pad.
                    if matches!(change, Change::Leader(_)) && travel::passage(h.room)
                        && h.room < optional::BASE {
                        w.input[0] = Default::default();
                        fade(w, change, h.room, h.hero);
                        return;
                    }
                    let lab = w.data.field.as_ref().unwrap().lab.as_ref().unwrap();
                    let p = if let Change::Meet(n) = change {
                        lab.legacy.as_ref().unwrap().meetings[n].landing
                    } else if row == 0 {
                        current(&w.story).map_or(lab.pads[room], |i| {
                            let spot = lab.legacy.as_ref().unwrap().targets[i];
                            // Land within interaction range. A battle still starts
                            // at full separation on the validated approach strip.
                            if eras::has(&w.story, second::JOURNEY) {
                                (spot.landing.0.max(spot.at.0 - 24), spot.at.1)
                            } else {
                                spot.landing
                            }
                        })
                    } else {
                        lab.pads[room]
                    };
                    w.input[0] = Default::default();
                    fade(w, change, room, p);
                    return;
                }
            }
        }
    }
    w.input[0] = Default::default();
    w.field.as_mut().unwrap().journey = panel;
}
