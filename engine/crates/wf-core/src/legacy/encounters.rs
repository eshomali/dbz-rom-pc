//! Early Earth conversations. The source dialogue is a private, optional overlay.
//! Reward delivery always happens on the confirmed return, never on page open.
use super::*;
use crate::lab::Campaign;

struct Visit {
    id: &'static str,
    title: &'static str,
    room: usize,
    actor: Option<usize>,
    talk: (usize, usize),
    fallback: &'static str,
}
const VISITS: &[Visit] = &[
    Visit { id: "i.tien", title: "Tien", room: 4, actor: Some(13), talk: (73, 0),
        fallback: "Watch the river. The current\ncan pull you off the path." },
    Visit { id: "i.chiaotzu", title: "Chiaotzu", room: 4, actor: Some(14), talk: (14, 0),
        fallback: "You can get across once the\nbridge is back together." },
    Visit { id: "i.yamcha", title: "Yamcha", room: 5, actor: Some(15), talk: (79, 0),
        fallback: "Check the houses. Someone\nhere might know the way." },
    Visit { id: "i.puar", title: "Puar", room: 5, actor: Some(16), talk: (63, 0),
        fallback: "Keep an eye out for the lost\ncat on the way through town." },
    Visit { id: "i.river.warning", title: "Riverbank", room: 4, actor: None, talk: (0, 105),
        fallback: "Stay out of the current. Look\nfor a way across the bridge." },
    Visit { id: "i.solar", title: "Solar Flare", room: 6, actor: None, talk: (78, 28),
        fallback: "Use a flash of light to buy\ntime when an enemy closes in." },
];

#[derive(Clone, Debug)]
pub(super) struct Meeting {
    pub(super) at: Point,
    pages: Vec<String>,
}

pub(super) fn install(pack: &Campaign, field: &crate::fieldcontent::FieldData) -> Result<Vec<Meeting>, String> {
    let index = &pack.source[pack.rooms.len()];
    VISITS.iter().map(|v| {
        let src = &pack.source[v.room];
        let (set, entry) = v.talk;
        let point = if let Some(n) = v.actor {
            let a = &src["actors"][n];
            if a["conversation"] != set || a["entry"] != entry {
                return Err(format!("Wrong conversation for {}", v.id));
            }
            serde_json::from_value(a["at"].clone()).map_err(|_| "Missing speaker position")?
        } else {
            let q = if v.room == 4 { 74 } else { 71 };
            let [x, y, r, b]: [i32; 4] = serde_json::from_value(index["quests"][q]["tasks"][0]["args"]["rect"].clone())
                .map_err(|_| "Missing encounter zone")?;
            ((x + r - 16) / 2, (y + b - 8) / 2)
        };
        let map = field.maps.get(&pack.rooms[v.room].map).ok_or("Missing conversation map")?;
        let at = install::nearest(&field.collision(map), point, 0, &[])?;
        let mut pages = vec![];
        if !index["dialogue"].is_null() {
            append(index, set, entry, &mut pages)?;
        }
        if pages.is_empty() {
            pages.push(v.fallback.to_owned());
        }
        pages.push(match v.id {
            "i.solar" => "Solar Flare learned! A +\nBackspace blinds foes. 10 EP.",
            "i.river.warning" => "The crossing is marked.",
            _ => "Training complete.     +7 XP",
        }.into());
        Ok(Meeting { at, pages })
    }).collect()
}

fn append(index: &serde_json::Value, set: usize, mut entry: usize, pages: &mut Vec<String>) -> Result<(), String> {
    let group = index["dialogue"][set].as_array().ok_or("Missing dialogue group")?;
    let mut seen = std::collections::BTreeSet::new();
    while seen.insert(entry) {
        let row = group.get(entry).ok_or("Invalid dialogue continuation")?;
        if row["speaker"] == 255 { return Ok(()) }
        for text in row["pages"].as_array().ok_or("Missing dialogue")? {
            pages.push(text.as_str().ok_or("Invalid dialogue page")?.to_owned());
        }
        entry = row["next"].as_u64().ok_or("Missing dialogue continuation")? as usize;
    }
    Err("Cyclic conversation".into())
}

pub(super) fn conversations(pack: &Campaign) -> Result<Vec<[Vec<String>; 2]>, String> {
    let index = &pack.source[pack.rooms.len()];
    steps().map(|goal| {
        let mut pair = [vec![], vec![]];
        for (phase, pages) in ["approach", "complete"].into_iter().zip(&mut pair) {
            if let Some(entries) = index["dialogue_index"][goal.id][phase].as_array() {
                for entry in entries {
                    let [set, start] = serde_json::from_value(entry.clone()).map_err(|_| "Invalid dialogue start")?;
                    append(index, set, start, pages)?;
                }
            }
        }
        if goal.id == "i.frieza.final" && !index["dialogue_ending"].is_null() {
            let ending: Vec<String> = serde_json::from_value(index["dialogue_ending"].clone())
                .map_err(|_| "Invalid epilogue pages")?;
            pair[1].extend(ending);
        }
        Ok(pair)
    }).collect()
}

pub fn dialogue(w: &World, step: usize, complete: bool, page: usize) -> Option<(&'static str, &str, usize)> {
    let route = w.data.field.as_ref()?.lab.as_ref()?.legacy.as_ref()?;
    let goal = steps().nth(step)?;
    if (complete && !done(&w.story, goal.id)) || (!complete && current(&w.story) != Some(step)) {
        return None;
    }
    let list = &route.conversations.get(step)?[usize::from(complete)];
    Some((goal.label, list.get(page)?, list.len()))
}

pub fn approach(w: &World) -> Option<Panel> {
    let step = current(&w.story)?;
    dialogue(w, step, false, 0)?;
    Some(Panel::Dialogue { step, complete: false, page: 0 })
}

fn cycle(w: &World, index: usize, reverse: bool) -> Option<Panel> {
    let n = steps().count();
    for delta in 1..=n {
        let step = (index + if reverse { n - delta } else { delta }) % n;
        if dialogue(w, step, true, 0).is_some() {
            return Some(Panel::Dialogue { step, complete: true, page: 0 });
        }
    }
    None
}
pub fn recap(w: &World) -> Option<Panel> {
    if eras::has(&w.story, second::JOURNEY) { return None }
    cycle(w, 0, true)
}
pub(super) fn read(w: &World, step: usize, complete: bool, page: usize, k: u16) -> Panel {
    let back = if complete { Panel::Flight { row: 0, choice: 0 } } else { Panel::Talk };
    if k & input::B != 0 { return back }
    if complete && k & (input::LEFT | input::RIGHT) != 0 {
        return cycle(w, step, k & input::LEFT != 0).unwrap_or(back);
    }
    let page = page + usize::from(k & input::A != 0);
    if dialogue(w, step, complete, page).is_none() { return back }
    Panel::Dialogue { step, complete, page }
}

fn ready(s: &Story, v: &Visit) -> bool {
    match v.room {
        4 => done(s, "i.landing"),
        5 => done(s, "i.bridge.cross"),
        6 => done(s, "i.rescue.home") && crater_open(s),
        _ => false,
    }
}
fn open(s: &Story, v: &Visit) -> bool {
    ready(s, v) && !done(s, "i.raditz") && !s.ledger().unwrap().rewards.contains(v.id)
}
pub(super) fn choices(s: &Story) -> Vec<(&'static str, Change, usize)> {
    VISITS.iter().enumerate().filter(|(_, v)| open(s, v))
        .map(|(n, v)| (v.title, Change::Meet(n), v.room)).collect()
}
pub(super) fn valid(s: &Story) -> bool {
    VISITS.iter().all(|v| !s.ledger().unwrap().rewards.contains(v.id) || ready(s, v))
}
fn meetings(w: &World) -> &[Meeting] {
    &w.data.field.as_ref().unwrap().lab.as_ref().unwrap().legacy.as_ref().unwrap().meetings
}
pub(super) fn nearby(w: &World, h: &Hud) -> Option<usize> {
    VISITS.iter().enumerate().filter(|(_, v)| v.room == h.room && open(&w.story, v))
        .map(|(n, _)| {
            let (x, y) = meetings(w)[n].at;
            (h.hero.0.abs_diff(x) + h.hero.1.abs_diff(y), n)
        }).filter(|&(d, _)| d <= 25).min().map(|(_, n)| n)
}
pub fn page(w: &World, n: usize, p: usize) -> Option<(&'static str, &str, usize)> {
    let pages = &meetings(w).get(n)?.pages;
    Some((VISITS.get(n)?.title, pages.get(p)?, pages.len()))
}
pub(super) fn arrive(w: &mut World, n: usize, from: AreaId, to: AreaId, confirmed: bool) {
    let Some(v) = VISITS.get(n) else { return };
    if to.area != v.room as i32 + 1 || !open(&w.story, v) { return }
    if !confirmed {
        w.field.as_mut().unwrap().journey = Panel::Meeting { n, page: 0 };
    } else if from == to && w.story.ledger_mut().unwrap().rewards.insert(v.id.into()) && v.actor.is_some() {
        let template = w.data.chars.iter().find(|c| c.index == 0);
        w.data.curve().award(&mut w.story.chars[0].rec, 7, template, &mut w.rng);
    }
}

pub fn learned(s: &Story) -> bool {
    !eras::has(s, eras::FIRST) && (!done(s, "i.ginyu") || done(s, "i.restore"))
        && (done(s, "i.crater") || s.ledger().is_some_and(|l| l.rewards.contains("i.solar")))
}
pub(super) fn combat(w: &mut World, h: &Hud) {
    if let Panel::Flare { since } = h.panel {
        if w.frame.wrapping_sub(since) >= 45 {
            w.field.as_mut().unwrap().journey = Panel::Closed;
        }
    } else if h.panel == Panel::Closed && w.input[0].pressed & input::SELECT != 0
        && w.input[0].held & input::L != 0 && learned(&w.story) {
        if let Some(i) = w.player_idx(0) {
            if w.pl_ref(i).rec.ep >= 10 && w.pl_ref(i).rec.hp > 0 {
                crate::player::lose_ep(w, i, 10);
                w.stats.ep_spent += 10;
                w.field.as_mut().unwrap().journey = Panel::Flare { since: w.frame };
            }
        }
    }
    w.input[0].pressed &= !input::SELECT;
}
