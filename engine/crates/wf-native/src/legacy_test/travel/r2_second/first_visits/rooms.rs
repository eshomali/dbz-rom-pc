//! Explore each new field on a separate, input-only branch of the active
//! story. Planning reads the candidate exits, but only controller arrivals
//! count as evidence. The recorded campaign never inherits branch receipts.
use super::*;
use std::{
    cell::RefCell,
    collections::{BTreeSet, VecDeque},
};

thread_local! {
    static VISITED: RefCell<BTreeSet<usize>> = RefCell::new(BTreeSet::new());
}

// Some approaches require a different teammate from the next gate.
// Story state, level and collision checks remain the runtime's responsibility.
fn teammate(a: usize, b: usize) -> Option<&'static str> {
    Some(match (a, b) {
        (8, 10) | (184, 196) | (205, 206) | (288, 289) => "Gohan",
        (13, 22) | (230, 232) | (310, 311) => "Vegeta",
        (28, 31) | (55, 56) | (317, 318) => "Goku",
        (97, 98) | (173, 174) | (211, 212) | (268, 269) | (268, 125) | (268, 285) => "Piccolo",
        (98, 107) | (250, 255) => "Trunks",
        _ => return None,
    })
}

fn paths(w: &World) -> Vec<Vec<usize>> {
    let mut h = legacy::hud(w).unwrap();
    let previous = choices(w, 3);
    let team = choices(w, 4);
    let mut seen = BTreeSet::new();
    let mut q = VecDeque::new();
    let mut paths = Vec::new();
    for &(id, title) in legacy::second::AREAS {
        if id >= 8 && (previous.contains(&title) || h.goal.is_some_and(|g| g.room == room(id))) {
            q.push_back(vec![id]);
            seen.insert(id);
        }
    }
    while let Some(p) = q.pop_front() {
        let a = *p.last().unwrap();
        h.room = room(a);
        for m in markers(w, &h) {
            if !legacy::travel::passage(m.destination) {
                continue;
            }
            let b = m.destination - passage(0);
            if seen.contains(&b) {
                continue;
            }
            if m.locked
                && !teammate(a, b).is_some_and(|who| team.contains(&who))
                && !matches!((a, b), (211, 212) | (230, 232))
            {
                continue;
            }
            let mut path = p.clone();
            path.push(b);
            seen.insert(b);
            paths.push(path.clone());
            q.push_back(path);
        }
    }
    paths
}

fn walk(w: &World, goal: &str, path: &[usize]) -> bool {
    let mut s = session(w);
    let origin = here(&s);
    let pad = room(path[0]);
    let name = legacy::second::AREAS[pad - legacy::NAMES.len()].1;
    let row = if origin.goal.is_some_and(|q| q.room == pad) {
        0
    } else {
        3
    };
    // A III slot loaded on its own has no first-visit history in this
    // test process. Both eras offer West City, Kame Island and Kame House.
    fly_matching(&mut s, row, name, Some(pad));
    assert_eq!(here(&s).room, pad);
    valid(&s);
    let start = here(&s).hero;
    let layout = s.world.field.as_ref().unwrap().map.clone();
    let mut log = Vec::new();
    for pair in path.windows(2) {
        let (a, b) = (pair[0], pair[1]);
        assert_eq!(here(&s).room, room(a));
        if let Some(actor) = teammate(a, b) {
            lead(&mut s, actor, &mut log);
        }
        if !step(&mut s, b, a == b, false, &mut log, 2) {
            return false;
        }
    }
    fly_matching(&mut s, row, name, Some(pad));
    assert_eq!((here(&s).room, here(&s).hero), (pad, start));
    valid(&s);
    assert_eq!(
        s.world.story.ledger().unwrap().quests,
        w.story.ledger().unwrap().quests
    );
    assert_eq!(
        s.world.story.ledger().unwrap().rewards,
        w.story.ledger().unwrap().rewards
    );
    for slot in 0..w.story.chars.len() {
        assert_eq!(s.world.story.chars[slot].rec.xp, w.story.chars[slot].rec.xp);
    }
    eprintln!(
        "R2 routeII {}",
        json!({"goal":goal,"pad":pad,"row":row,"layout":layout,
        "start":start,"return":here(&s).hero,"origin":origin.room,"path":path,
        "post":wf_core::eras::has(&w.story,wf_core::eras::SECOND),
        "party":choices(w,4),"actions":log})
    );
    true
}

pub(super) fn observe(w: &World, goal: &str) {
    if !goal.starts_with("ii.") || goal == "ii.training" {
        return;
    }
    VISITED.with_borrow_mut(|seen| {
        if goal == "ii.spar" {
            seen.clear();
        }
        let h = legacy::hud(w).unwrap();
        let target = h.goal.unwrap().room;
        if seen.insert(target) {
            let mut s = session(w);
            let name = choices(w, 0)[0];
            fly(&mut s, 0, name);
            valid(&s);
            assert_eq!(here(&s).room, target);
            eprintln!(
                "R2 storyII {goal} {target} {} {}",
                here(&s).hero.0,
                here(&s).hero.1
            );
        }
        if goal == "ii.south" {
            // Revisit the changed scenes from earned pads after training.
            // On Main, the dinosaur side quest and 103 await the credits.
            for id in [7, 8, 9, 11, 12, 13, 15, 103] {
                seen.remove(&room(id));
            }
            assert!(walk(w, goal, &[19]));
        }
        for path in paths(w) {
            let r = room(*path.last().unwrap());
            if !seen.contains(&r) && walk(w, goal, &path) {
                seen.insert(r);
            }
        }
        // A static shortest path misses locked switches and the two
        // separate banks of 235 and 287. Keep each detour on one session.
        let detour: &[usize] = match goal {
            "ii.track" => &[
                145, 146, 148, 148, 150, 148, 146, 152, 153, 153, 162, 153, 154, 154, 156, 156,
                154, 155,
            ],
            "ii.cliff" => &[229, 230, 233, 235, 238, 239, 235, 240, 241],
            "ii.imperfect" => &[134, 123, 124, 125, 268, 268, 285, 286, 285, 284],
            "ii.ball.1" => &[
                19, 17, 7, 12, 13, 22, 24, 26, 28, 31, 36, 47, 47, 36, 48, 48, 36, 31, 37, 40, 40,
                37, 32, 35, 38, 38, 35, 33, 36, 39, 39, 36, 34, 41,
            ],
            _ => &[],
        };
        if !detour.is_empty() {
            assert!(
                walk(w, goal, detour),
                "unreachable II detour {goal} {detour:?}"
            );
            seen.extend(detour.iter().map(|&n| room(n)));
        }
        if matches!(goal, "ii.depart" | "ii.rescue") && seen.contains(&42) {
            // Main defers the final side paths until the credits. Area 7
            // contributes both a future save room and a present-day street.
            if goal == "ii.rescue" {
                assert_eq!(seen.len(), 310, "incomplete II controller visits");
            }
            eprintln!("R2 areaII {goal} {} rooms", seen.len());
        }
    });
}
