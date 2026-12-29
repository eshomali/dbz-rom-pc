//! Flight branch coverage at the actual point of each hand-in. The active
//! playthrough keeps only its own inputs. Each probe restores the complete
//! simulation, including the script host, RNG and frame counter.
use super::*;
use std::collections::BTreeSet;
use wf_core::{
    battle::Outcome,
    campaign::Quest,
    eras,
    menu::title::{self, Boot},
    session::Session,
    story::Story,
};

// Independent expectations for the order of the two Side trip lists.
// The three River Town errands can start early but become compulsory.
struct Path(&'static str, &'static str, &'static [&'static str]);
const PATHS: &[Path] = &[
    Path("Nest rescue", "i.landing", &["i.detour.egg", "i.detour.nest"]),
    Path("Toy boat", "i.bridge.cross", &["i.detour.boat", "i.detour.sail"]),
    Path(
        "Flowers for Sue",
        "i.rescue.home",
        &[
            "i.detour.bloom1",
            "i.detour.bloom2",
            "i.detour.bloom3",
            "i.detour.bloom4",
            "i.detour.bloom5",
            "i.detour.sue",
        ],
    ),
    Path("Missing cat", "i.bridge.cross", &["i.detour.cat", "i.detour.pet"]),
    Path("Lost capsules", "i.city.last", &["i.detour.capsule", "i.detour.lab"]),
    Path(
        "Shelter check",
        "i.plant.three",
        &["i.detour.west", "i.detour.east", "i.detour.north"],
    ),
    Path(
        "Evacuation",
        "i.refuge",
        &["i.detour.wing", "i.detour.guard", "i.detour.safety"],
    ),
    Path("Missing record", "ii.city", &["ii.record", "ii.sleeve", "ii.music"]),
    Path(
        "Jungle rescue",
        "ii.cargo",
        &["ii.jungle", "ii.egg", "ii.dino", "ii.meal"],
    ),
    Path("Ring challenge", "ii.gravity", &["ii.yamcha", "ii.tien"]),
    Path("Lost plans", "ii.blueprints", &["ii.chip", "ii.repair"]),
    Path("New Namek", "ii.perfect", &["ii.ship", "ii.cooler"]),
    Path("Snow rescue", "ii.mastery", &["ii.tracks", "ii.rescue"]),
];

fn done(s: &Story, id: &str) -> bool {
    s.ledger().unwrap().quests.get(id) == Some(&Quest::Complete)
}

fn choices(w: &World, row: usize) -> Vec<&'static str> {
    let h = legacy::hud(w).unwrap();
    let entry = |choice| legacy::flight(&w.story, h.room, row, choice, h.extended)[row];
    (0..entry(0).count).map(|n| entry(n).value).collect()
}

fn check_list(w: &World) {
    let h = legacy::hud(w).unwrap();
    let s = &w.story;
    let book = s.ledger().unwrap();
    let row = legacy::flight(s, h.room, 2, 0, h.extended)[2];
    if h.side {
        let forced = book.quests.get("i.crater") == Some(&Quest::Active);
        assert_eq!(row.name, if forced { "Town task" } else { "Resume" });
        assert_eq!(row.count, 1);
        return;
    }
    assert_eq!(row.name, "Side trip");
    let post = eras::has(s, eras::SECOND);
    let second = eras::has(s, legacy::second::JOURNEY);
    let closed = (done(s, "i.raditz") && !done(s, "i.revive"))
        || (done(s, "i.ginyu") && !done(s, "i.restore"))
        || (done(s, "ii.games") && !done(s, "ii.victory"))
        || (eras::has(s, eras::FIRST) && !done(s, "ii.depart.future"))
        || (done(s, "ii.farewell") && !done(s, "ii.report"));
    let expected: Vec<_> = PATHS
        .iter()
        .filter(|Path(_, after, steps)| {
            (post || (!closed && second == after.starts_with("ii.") && done(s, after)))
                && !done(s, steps.last().unwrap())
        })
        .map(|p| p.0)
        .collect();
    assert_eq!(choices(w, 2), expected, "at {:?}", h.goal.map(|g| g.id));
}

fn receipts(s: &Story) {
    let rewards = &s.ledger().unwrap().rewards;
    for key in ["ii.sleeve", "ii.egg", "ii.chip", "ii.rescue"] {
        assert_eq!(done(s, key), rewards.contains(&format!("collect.{key}")), "{key}");
    }
}

#[derive(Debug, PartialEq)]
pub(super) struct Earnings {
    complete: BTreeSet<String>,
    receipts: BTreeSet<String>,
    progress: Vec<(i64, i32)>,
    cash: u32,
    bag: Vec<u8>,
    gear: Vec<i32>,
}

pub(super) fn earnings(s: &Story) -> Earnings {
    let l = s.ledger().unwrap();
    Earnings {
        complete: l.quests.keys().filter(|k| done(s, k)).cloned().collect(),
        receipts: l.rewards.clone(),
        progress: s.chars.iter().map(|c| (c.rec.xp, c.rec.points)).collect(),
        cash: s.zenie,
        bag: s.supplies.clone(),
        gear: s.equipment.clone(),
    }
}

// Use a normal pad, both persisted codecs and the title's Continue code.
// The copied field needs only Flight input, no script events or quest edits.
pub(super) fn reload(sim: &mut Run, lab: &lab::Lab) {
    sim.fly(1, 0);
    let w = sim.world();
    let h = sim.hud();
    assert_eq!(h.hero, h.pad);
    let mut prior = w.clone();
    prior.saves.set(0, Some(save_data(w, true)));
    let bytes = prior.saves.slot_bytes(0);
    let restored = lab.decode(&lab.encode(&bytes).unwrap()).unwrap();
    assert_eq!(restored, bytes);
    prior.saves = Saves::default();
    prior.saves.set_slot_bytes(0, &restored);
    prior.saves.pending = Some(Boot::Continue {
        slot: 0,
        chosen: w.story.current,
    });
    let mut loaded = Session {
        data: w.data.clone(),
        world: title::boot(&w.data, &mut prior).unwrap(),
        config: Default::default(),
        prev: Default::default(),
        outcome: Outcome::Running,
        hook: None,
        presenter: Default::default(),
    };
    let expected = art::first_draw(w).expect("missing body at save point");
    let mut first = None;
    for _ in 0..175 {
        loaded.step(&[0]);
        if first.is_none() {
            first = art::first_draw(&loaded.world);
        }
    }
    assert_eq!(first, Some(expected), "first body after reload in {}", h.room);
    eprintln!("R4 reload room {} sheet {expected}", h.room);
    let back = &loaded.world;
    art::actors(back, false);
    let hud = legacy::hud(back).unwrap();
    assert_eq!(hud.room, h.room);
    assert_eq!(hud.goal.map(|q| q.id), h.goal.map(|q| q.id));
    assert_eq!(back.story.current, w.story.current);
    assert_eq!(back.story.ledger().unwrap().quests, w.story.ledger().unwrap().quests);
    assert_eq!(back.story.ledger().unwrap().events, w.story.ledger().unwrap().events);
    assert_eq!(back.story.ledger().unwrap().roster, w.story.ledger().unwrap().roster);
    assert_eq!(earnings(&back.story), earnings(&w.story));
    check_list(back);
    loaded.step(&[SELECT]);
    assert_eq!(
        legacy::hud(&loaded.world).unwrap().panel,
        Panel::Flight { row: 0, choice: 0 }
    );
}

pub(super) fn return_home(sim: &mut Run) {
    sim.press(SELECT);
    for _ in 0..4 {
        sim.press(DOWN);
    }
    assert_eq!(sim.hud().panel, Panel::Flight { row: 4, choice: 0 });
    sim.press(A);
    sim.hold(0, 175);
    assert!(legacy::third::at_gate(sim.world()));
    assert!(eras::has(&sim.world().story, legacy::third::CREDITS));
    sim.press(SELECT);
    sim.ready();
    assert!(sim.hud().goal.is_none());
}

fn interrupt(sim: &mut Run, path: &Path, next: &str, lab: &lab::Lab) {
    let h = sim.hud();
    assert_eq!(h.goal.unwrap().id, next);
    let s = &sim.world().story;
    let row = legacy::flight(s, h.room, 2, 0, h.extended)[2];
    if row.name == "Town task" {
        sim.fly(2, 0);
    } else {
        if eras::has(s, eras::SECOND) {
            return_home(sim);
        } else {
            sim.fly(2, 0);
        }
        assert!(!sim.hud().side);
        assert!(!sim.world().story.ledger().unwrap().quests.contains_key(next));
        reload(sim, lab);
        let choices = choices(sim.world(), 2);
        let choice = choices.iter().position(|&p| p == path.0).unwrap();
        sim.fly(2, choice);
    }
    assert!(sim.hud().side);
    assert_eq!(sim.hud().goal.unwrap().id, next);
    assert_eq!(sim.hud().room, sim.hud().goal.unwrap().room);
    reload(sim, lab);
}

fn revisit(sim: &mut Run, goal: &legacy::Step, lab: &lab::Lab) {
    let room = if goal.room < legacy::NAMES.len() {
        legacy::NAMES[goal.room]
    } else {
        legacy::second::AREAS[goal.room - legacy::NAMES.len()].1
    };
    if eras::has(&sim.world().story, eras::SECOND) {
        return_home(sim);
    }
    let n = choices(sim.world(), 3).iter().position(|&name| name == room).unwrap();
    sim.fly(3, n);
    let h = sim.hud();
    assert_eq!(h.room, goal.room);
    assert_ne!(h.goal.map(|q| q.id), Some(goal.id));
    assert!(!h.combat && !h.won);
    assert!(sim.world().live_enemies().is_empty());
    reload(sim, lab);
}

pub(super) fn before(sim: &Run, goal: &legacy::Step, lab: &lab::Lab) {
    let w = sim.world();
    let s = &w.story;
    check_list(w);
    receipts(s);
    let path = PATHS.iter().find(|p| p.2.contains(&goal.id));
    assert_eq!(sim.hud().side, path.is_some(), "{}", goal.id);
    if let Some(path) = path {
        assert!(done(s, path.1));
        assert_eq!(path.2.iter().copied().find(|k| !done(s, k)), Some(goal.id));
    }
    if matches!(goal.id, "ii.sleeve" | "ii.egg" | "ii.chip" | "ii.rescue") {
        // A forged pickup receipt cannot skip the actual hand-in.
        let mut d = save_data(w, true);
        d.story
            .ledger_mut()
            .unwrap()
            .rewards
            .insert(format!("collect.{}", goal.id));
        let mut bad = Saves::default();
        bad.set(0, Some(d));
        assert!(lab.encode(&bad.slot_bytes(0)).is_err());
    }
    match goal.id {
        "ii.spar" => {
            assert_eq!(s.current, 9);
            assert!(done(s, "ii.training") && goal.level != 0);
        }
        "ii.yamcha" | "ii.tien" => {
            assert!(goal.level != 0);
            assert_eq!(done(s, "ii.yamcha"), goal.id == "ii.tien");
        }
        "ii.cooler" => {
            assert!(goal.level != 0 && done(s, "ii.ship"));
            if !eras::has(s, eras::SECOND) {
                assert_eq!(s.current, 10);
            }
        }
        _ => {}
    }
}

pub(super) fn after(sim: &mut Run, goal: &legacy::Step, lab: &lab::Lab) {
    let w = sim.world();
    receipts(&w.story);
    let Some(path) = PATHS.iter().find(|p| p.2.contains(&goal.id)) else {
        return;
    };
    assert!(done(&w.story, goal.id));
    let next = path.2.iter().copied().find(|k| !done(&w.story, k));
    let paid = earnings(&w.story);
    let kills = w.stats.kills;
    let post = eras::has(&w.story, eras::SECOND);
    let start = sim.app.sim.snapshot().unwrap();
    let hash = sim.app.sim.state_hash();
    let offset = sim.buttons.len();
    reload(sim, lab);
    if let Some(id) = next {
        interrupt(sim, path, id, lab);
    } else {
        revisit(sim, goal, lab);
    }
    assert_eq!(earnings(&sim.world().story), paid, "extra payout at {}", goal.id);
    assert_eq!(sim.world().stats.kills, kills);
    assert!(sim.app.sim.restore(&start));
    assert_eq!(sim.app.sim.state_hash(), hash);
    sim.buttons.truncate(offset);
    eprintln!("Side {} postgame {post} next {next:?}", goal.id);
}

pub(super) fn finished(w: &World) {
    for path in PATHS {
        assert!(path.2.iter().all(|key| done(&w.story, key)), "{}", path.0);
    }
    assert!(choices(w, 2).is_empty());
    receipts(&w.story);
}
