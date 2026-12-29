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

// The northward crossing in 186 has a live seven-guard lock on current
// field packs. Walk each approach and fight whoever intercepted us first.
// The clone still owns its normal XP, knockback and drop side effects.
fn clear_drones(s: &mut Session) -> bool {
    let entrance = room(186);
    let locked = |s: &Session| {
        let h = here(s);
        let result = markers(&s.world, &h)
            .any(|m| m.destination == entrance && m.at == (192, 104) && m.locked);
        result
    };
    if !locked(s) {
        return false;
    }
    // The walking probes normally use an unhosted Session. Level-ups
    // and drops require the actual script host or the field can stay busy.
    use wf_app::story::StorySim;
    use wf_view::Sim;
    thread_local! {
        static PACKS: wf_app::wf_content::Packs = {
            let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..");
            let mut args = crate::default_args(root.join("checks").join(format!("legacy-run-{}", std::process::id())));
            args.content = std::env::var_os("WF_LEGACY_TEST_CONTENT").map(std::path::PathBuf::from)
                .unwrap_or_else(|| root.join("userdata/content"));
            args.campaign = legacy::ID.into();
            crate::load_packs(&args).unwrap()
        };
    }
    let mut sim = PACKS.with(|packs| StorySim::with_session(packs, session(&s.world)).unwrap());
    let drive = |sim: &mut StorySim, key| sim.step(&[key], &mut Vec::new());
    let mut budget = 8000;
    let before = sim.session.world.story.ledger().unwrap().events.clone();
    let anchors = [
        (104, 232),
        (112, 152),
        (208, 176),
        (224, 120),
        (224, 248),
        (312, 200),
        (328, 144),
    ];
    for (slot, &(x, y)) in anchors.iter().enumerate().cycle().take(anchors.len() * 4) {
        if !locked(&sim.session) {
            break;
        }
        if wf_core::eras::has(&sim.session.world.story, &format!("ii.patrol.186.{slot}")) {
            continue;
        }
        // Walk quietly to a clear approach, then close the distance. A
        // moving target can intercept us well before its starting tile.
        // Contact rather than arrival at that tile starts the fight.
        for (dx, dy, key) in [
            (0, 40, input::UP),
            (-40, 0, input::RIGHT),
            (40, 0, input::LEFT),
            (0, -40, input::DOWN),
        ] {
            if ground::walk(&mut sim.session, (x + dx, y + dy), 2) {
                drive(&mut sim, key);
                drive(&mut sim, 0);
                if sim.session.world
                    .ents
                    .iter()
                    .any(|e| !e.removed && matches!(e.body, wf_core::world::Body::Enemy(_)))
                {
                    break;
                }
            }
        }
        if !sim.session
            .world
            .ents
            .iter()
            .any(|e| !e.removed && matches!(e.body, wf_core::world::Body::Enemy(_)))
        {
            let _ = ground::approach(&mut sim.session, (x, y), 2);
        }
        while let Some((a, b)) = sim.session.world.ents.iter().find_map(|entity| {
            if entity.removed {
                return None;
            }
            let wf_core::world::Body::Enemy(enemy) = &entity.body else {
                return None;
            };
            Some((enemy.a.px(), enemy.a.py()))
        }) {
            assert!(budget > 0, "patrol did not release at {x},{y}");
            budget -= 1;
            let (u, v) = here(&sim.session).hero;
            let (dx, dy) = (a - u, b - v);
            let h = if dx > 0 { input::RIGHT } else { input::LEFT };
            let v = if dy > 0 { input::DOWN } else { input::UP };
            let far = dx.abs().max(dy.abs()) > 24;
            let key = if far {
                (if dx.abs() > 5 { h } else { 0 }) | (if dy.abs() > 5 { v } else { 0 })
            } else if dx.abs() > dy.abs() {
                h
            } else {
                v
            };
            if !far {
                drive(&mut sim, input::A | key);
            }
            for _ in 0..4 {
                drive(&mut sim, key);
            }
        }
        // XP posts one tick after removal and can trigger a level-up
        // dialog. Advance it before issuing the next movement command.
        drive(&mut sim, 0);
        for tick in 0..600 {
            if tick > 12 && !sim.host().running() && !sim.session.world.field.as_ref().is_some_and(|f| f.busy)
                && !wf_core::menu::active(&sim.session.world)
            {
                break;
            }
            drive(&mut sim, if tick > 12 && tick % 5 == 0 { input::A } else { 0 });
        }
        for _ in 0..30 {
            drive(&mut sim, 0);
        }
    }
    *s = sim.session;
    let earned = s
        .world
        .story
        .ledger()
        .unwrap()
        .events
        .difference(&before)
        .filter(|key| key.starts_with("ii.patrol.186."))
        .count();
    assert_eq!(earned, 7, "room {} at {:?}, level-up {:?}, busy {:?}, menu {}, panel {:?}, events {:?}",
        here(s).room, here(s).hero, s.world.story.levelup_char, s.world.field.as_ref().map(|f| f.busy),
        wf_core::menu::active(&s.world), here(s).panel, s.world.story.ledger().unwrap().events.difference(&before));
    assert!(!locked(s));
    true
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
    let mut patrol_xp = None;
    for pair in path.windows(2) {
        let (a, b) = (pair[0], pair[1]);
        assert_eq!(here(&s).room, room(a));
        if (a, b) == (186, 187) {
            let entry = here(&s);
            let leader = s.world.story.current as usize;
            let live_xp = |w: &World| w.pl_ref(w.player_idx(0).unwrap()).rec.xp;
            let xp = live_xp(&s.world);
            if clear_drones(&mut s) {
                patrol_xp = Some(leader);
                let gained = live_xp(&s.world) - xp;
                assert_eq!(gained, 210);
                log.push(json!({
                    "room":entry.room, "start":entry.hero, "end":here(&s).hero,
                    "patrol":186, "leader":leader, "xp":gained, "defeats":7,
                }));
            }
        }
        if let Some(actor) = teammate(a, b) {
            lead(&mut s, actor, &mut log);
        }
        if !step(&mut s, b, a == b, false, &mut log, 2) {
            return false;
        }
    }
    if std::env::var_os("WF_R5_FIELD_AUDIT").is_some()
        && w.data.sprite(1277).is_some()
        && matches!(path.last(), Some(51 | 103 | 104 | 106 | 117 | 135 | 136 | 138 | 204 | 209 | 245 | 272))
    {
        // These groups can retire when the quest advances. Probe their
        // original arrival as well as the later exploration state.
        let h = here(&s);
        r2_first::patrols(&s.world, &[(h.room, h.hero)].into_iter().collect(), 2);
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
        let earned = if Some(slot) == patrol_xp { 7 * 30 } else { 0 };
        assert_eq!(
            s.world.story.chars[slot].rec.xp,
            w.story.chars[slot].rec.xp + earned
        );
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
        if goal == "ii.jungle"
            && std::env::var_os("WF_R5_FIELD_AUDIT").is_some()
            && w.data.sprite(1277).is_some()
        {
            // The 105 return route requires the same flag that retires
            // these patrols. Take the early valley road from the jungle.
            // The north entrances to 102 lead to disconnected banks.
            let mut s = session(w);
            fly(&mut s, 0, choices(w, 0)[0]);
            valid(&s);
            let mut log = Vec::new();
            for id in [101, 98, 100] {
                assert!(step(&mut s, id, false, false, &mut log, 2), "jungle {id}");
            }
            let h = here(&s);
            let mut crossed = false;
            for m in markers(&s.world, &h).collect::<Vec<_>>() {
                if m.destination != room(102) || m.locked {
                    continue;
                }
                let mut branch = session(&s.world);
                let Some(row) = use_marker(&mut branch, &m) else { continue };
                let mut segment = vec![row];
                if step(&mut branch, 103, false, false, &mut segment, 2) {
                    log.extend(segment);
                    s = branch;
                    crossed = true;
                    break;
                }
            }
            assert!(crossed, "no safe valley landing");
            for id in [103, 104, 106] {
                if id != 103 {
                    assert!(step(&mut s, id, false, false, &mut log, 2), "valley {id}");
                }
                let h = here(&s);
                assert_eq!(h.room, room(id));
                r2_first::patrols(&s.world, &[(h.room, h.hero)].into_iter().collect(), 2);
            }
            eprintln!("R5 valley approach {}", Value::Array(log));
        }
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
