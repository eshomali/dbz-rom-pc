//! Independent branches from live campaign checkpoints. Every move from
//! launch to the return pad uses the player controls, including party changes.
use super::*;
use serde_json::{json, Value};
mod rooms;

fn here(s: &Session) -> legacy::Hud {
    legacy::hud(&s.world).unwrap()
}

fn valid(s: &Session) {
    let h = here(s);
    let (x, y) = h.hero;
    assert_eq!(h.panel, Panel::Closed);
    assert!(
        s.world
            .col
            .as_ref()
            .unwrap()
            .test(Layer::Walk, x, y, x + 16, y + 8),
        "blocked landing in {} at {:?}",
        h.room,
        h.hero
    );
}

fn use_marker(s: &mut Session, m: &Marker) -> Option<Value> {
    let before = here(s);
    if !ground::walk(s, m.at, 1) {
        return None;
    }
    let h = here(s);
    let live = markers(&s.world, &h).find(|v| v.hint.is_some())?;
    if (live.at, live.destination, live.local_action) != (m.at, m.destination, m.local_action) {
        return None;
    }
    let hint = live.hint.unwrap();
    let events = s.world.story.ledger().unwrap().events.clone();
    let leader = s.world.story.current;
    press(s, input::A | input::R);
    if live.locked {
        assert_eq!(here(s).room, h.room);
        assert_eq!(here(s).hero, h.hero);
        assert_eq!(s.world.story.ledger().unwrap().events, events);
    } else if live.local_action {
        let after = here(s);
        assert_eq!(after.room, h.room);
        assert!(!markers(&s.world, &after).any(|v| v.local_action));
        assert_eq!(
            s.world.story.ledger().unwrap().events.len(),
            events.len() + 1
        );
    } else {
        assert_eq!(here(s).panel, Panel::Fade(legacy::Change::Fly));
        settle(s);
        let after = here(s);
        assert_eq!(after.room, live.destination);
        assert!(
            after.hero.0.abs_diff(live.arrival.0) <= 1
                && after.hero.1.abs_diff(live.arrival.1) <= 1
        );
    }
    valid(s);
    assert_eq!(s.world.story.current, leader);
    Some(
        json!({"room":h.room,"start":before.hero,"feet":h.hero,"at":m.at,
        "to":m.destination,"end":here(s).hero,"hint":hint,"leader":leader,
        "layout":s.world.field.as_ref().unwrap().map,
        "wall":m.local_action,"locked":m.locked}),
    )
}

// Try each physical approach on a clone of the same arrival. A split
// shore can require a short flight before the desired door comes into view.
fn step(
    s: &mut Session,
    to: usize,
    wall: bool,
    final_gate: bool,
    log: &mut Vec<Value>,
    depth: usize,
) -> bool {
    let h = here(s);
    let list = markers(&s.world, &h).collect::<Vec<_>>();
    for m in list.iter().filter(|v| {
        v.destination == room(to) && v.local_action == wall && (final_gate || !v.locked)
    }) {
        let mut branch = session(&s.world);
        if let Some(row) = use_marker(&mut branch, m) {
            *s = branch;
            log.push(row);
            return true;
        }
    }
    if depth == 0 {
        return false;
    }
    for m in list
        .iter()
        .filter(|v| v.destination == h.room && !v.locked && (!wall || !v.local_action))
    {
        let mut branch = session(&s.world);
        if let Some(row) = use_marker(&mut branch, m) {
            let n = log.len();
            log.push(row);
            if step(&mut branch, to, wall, final_gate, log, depth - 1) {
                *s = branch;
                return true;
            }
            log.truncate(n);
        }
    }
    false
}

fn lead(s: &mut Session, actor: &str, log: &mut Vec<Value>) {
    if !choices(&s.world, 4).contains(&actor) {
        return;
    }
    let h = here(s);
    let before = s.world.story.current;
    fly(s, 4, actor);
    let end = here(s);
    assert_eq!(end.room, h.room);
    if legacy::travel::passage(h.room) {
        assert_eq!(end.hero, h.hero)
    }
    valid(s);
    log.push(
        json!({"party":actor,"before":before,"leader":s.world.story.current,
        "room":h.room,"start":h.hero,"end":end.hero}),
    );
}

fn run(w: &World, goal: &str, id: usize, actor: &str, path: &[usize], denied: bool) {
    let post = wf_core::eras::has(&w.story, wf_core::eras::SECOND);
    let mut s = session(w);
    let from = path[0];
    let pad = legacy::second::AREAS[room(from) - legacy::NAMES.len()].1;
    let party = choices(w, 4);
    let mut log = Vec::new();
    let origin = here(&s);
    let (row, choice) = if origin.goal.is_some_and(|q| q.room == room(from)) {
        (0, pad)
    } else {
        (3, pad)
    };
    fly(&mut s, row, choice);
    assert_eq!(here(&s).room, room(from));
    valid(&s);
    let start = here(&s).hero;
    if actor != "Hercule" {
        let approach = match id {
            15 => "Vegeta",
            13 => "Piccolo",
            _ => actor,
        };
        lead(&mut s, approach, &mut log);
    }
    for (i, pair) in path.windows(2).enumerate() {
        let (a, b) = (pair[0], pair[1]);
        assert_eq!(here(&s).room, room(a));
        let last = i + 2 == path.len();
        if matches!(id, 13 | 15) && last {
            lead(&mut s, actor, &mut log);
        }
        // Trunks can reach the first shore of 55, but its short flights
        // are disabled until Goku returns. Probe the nearer lock first.
        let wall = a == b && goal != "ii.scout";
        if !step(&mut s, b, wall, last, &mut log, 2) {
            let h = here(&s);
            let options = markers(&s.world, &h)
                .map(|m| (m.destination, m.at, m.locked, m.local_action))
                .collect::<Vec<_>>();
            panic!(
                "missing II {goal} {id} {a}->{b} at {:?} lead {} {options:?}",
                h.hero, s.world.story.current
            );
        }
    }
    let gate = log.len() - 1;
    let locked = log[gate]["locked"] == true;
    assert_eq!(locked, denied, "{goal} {id} {:?}", log[gate]);
    if goal == "ii.scout" || (id == 20 && goal.starts_with("ii.")) {
        assert!(log[gate]["hint"].as_str().unwrap().contains("Story locked"));
    }
    let a = path[path.len() - 2];
    let b = path[path.len() - 1];
    if !locked && (a != b || matches!(id, 3 | 8 | 11 | 12)) {
        // Test the route out as well as the opening. For the shared trophy
        // room use the entire round trip before returning to the pad.
        let onward: &[usize] = match id {
            5 => &[290, 291, 292, 291, 290, 289, 288],
            3 => &[206, 205],
            8 => &[212, 211],
            11 => &[232, 230],
            12 => &[311, 310],
            _ => &[a],
        };
        for &next in onward {
            assert!(
                step(&mut s, next, false, false, &mut log, 2),
                "missing II {goal} {id} return {}->{next}",
                here(&s).room
            );
        }
    }
    let leader = s.world.story.current;
    let (xp, level) = if actor == "Hercule" {
        let marks = &s.world.story.ledger().unwrap().rewards;
        let n = (400..=404)
            .filter(|i| marks.contains(&format!("optional.{i}")))
            .count();
        (-1, 40 + 2 * n as i32)
    } else {
        let slot = match actor {
            "Gohan" => 1,
            "Goku" => 0,
            "Piccolo" => 10,
            "Vegeta" => 4,
            "Trunks" => 9,
            _ => unreachable!(),
        };
        let r = &s.world.story.chars[slot].rec;
        (r.xp, r.level)
    };
    fly(&mut s, row, choice);
    assert_eq!(here(&s).room, room(from));
    assert_eq!(here(&s).hero, start);
    valid(&s);
    assert_eq!(
        s.world.story.ledger().unwrap().quests,
        w.story.ledger().unwrap().quests
    );
    assert_eq!(
        s.world.story.ledger().unwrap().rewards,
        w.story.ledger().unwrap().rewards
    );
    assert_eq!(s.world.story.current, leader);
    for slot in 0..w.story.chars.len() {
        assert_eq!(s.world.story.chars[slot].rec.xp, w.story.chars[slot].rec.xp);
    }
    eprintln!(
        "R2 firstII {}",
        json!({"goal":goal,"id":id,"actor":actor,"xp":xp,"level":level,
        "party":party,"leader":leader,"post":post,"origin":origin.room,"row":row,
        "pad":room(from),"start":start,"return":here(&s).hero,"path":path,"gate":gate,"actions":log})
    );
}

pub(super) fn guest(w: &World, level: i32) {
    run(
        w,
        if level == 50 {
            "journal.50"
        } else {
            "journal.48"
        },
        20,
        "Hercule",
        &[90, 65, 67, 67],
        level < 50,
    );
}

pub(super) fn observe(w: &World, goal: &str) {
    rooms::observe(w, goal);
    let full = w.story.ledger().unwrap().quests.contains_key("ii.cooler");
    let post = wf_core::eras::has(&w.story, wf_core::eras::SECOND);
    let check = |id, name, path: &[usize], denied| run(w, goal, id, name, path, denied);
    match goal {
        "ii.scout" => check(16, "Goku", &[50, 55, 55], true),
        "ii.home" => check(16, "Goku", &[50, 55, 56], true),
        "ii.dream" => {
            check(21, "Gohan", &[19, 17, 7, 8, 8], false);
            check(1, "Gohan", &[19, 17, 7, 8, 8, 10], false);
        }
        "ii.city" => check(10, "Vegeta", &[19, 17, 7, 12, 13, 22], true),
        "ii.record" | "ii.mayor" if !post => {
            check(6, "Piccolo", &[64, 66, 97, 97], false);
            if goal == "ii.record" || !w.story.ledger().unwrap().quests.contains_key("ii.record") {
                check(20, "Hercule", &[90, 65, 67, 67], true);
            }
        }
        "ii.jungle" | "ii.parts" if !post => {
            check(10, "Vegeta", &[19, 17, 7, 12, 13, 22], false);
            check(15, "Goku", &[19, 17, 7, 12, 13, 22, 24, 26, 28, 31], true);
            check(13, "Trunks", &[64, 66, 97, 98, 107], true);
        }
        "ii.evacuate" => {
            check(2, "Gohan", &[179, 177, 182, 183, 184, 196], false);
            check(13, "Trunks", &[64, 66, 97, 98, 107], true);
        }
        "ii.cliff" => {
            check(3, "Gohan", &[215, 214, 211, 210, 209, 203, 205, 205], false);
            check(8, "Piccolo", &[215, 214, 211, 211], false);
            check(11, "Vegeta", &[229, 230, 230], true);
            check(17, "Goku", &[215, 216, 217, 217], true);
        }
        "ii.pod" => check(14, "Trunks", &[255, 250, 255], false),
        "ii.shell" => check(9, "Piccolo", &[134, 123, 124, 125, 268, 268], false),
        "ii.imperfect" => check(4, "Gohan", &[274, 273, 270, 271, 272, 289], true),
        "ii.blueprints" | "ii.chip" | "ii.cure" if !post => {
            check(5, "Gohan", &[274, 273, 270, 271, 288, 289], true)
        }
        "ii.second.form" => check(
            12,
            "Vegeta",
            &[298, 299, 300, 301, 305, 307, 308, 309, 310, 310],
            false,
        ),
        "ii.cooler" => check(7, "Piccolo", &[172, 173, 174], false),
        "ii.dende" => {
            check(16, "Goku", &[50, 55, 56], false);
            check(17, "Goku", &[215, 216, 217, 217], false);
            if choices(w, 2).contains(&"Snow rescue") {
                let mut s = session(w);
                fly(&mut s, 2, "Snow rescue");
                assert_eq!(here(&s).goal.unwrap().id, "ii.tracks");
                run(
                    &s.world,
                    "ii.dende.snow",
                    18,
                    "Goku",
                    &[315, 317, 318],
                    false,
                );
            }
        }
        "ii.ball.1" => {
            check(5, "Gohan", &[274, 273, 270, 271, 288, 289], false);
            check(11, "Vegeta", &[229, 230, 230], false);
            check(13, "Trunks", &[64, 66, 97, 98, 107], false);
            check(15, "Goku", &[19, 17, 7, 12, 13, 22, 24, 26, 28, 31], false);
        }
        "ii.ball.5" => check(18, "Goku", &[320, 318, 317, 318], false),
        "ii.games" => check(19, "Goku", &[323, 323], false),
        "ii.tracks" => check(18, "Goku", &[315, 317, 318], full && !post),
        _ => {}
    }
}
