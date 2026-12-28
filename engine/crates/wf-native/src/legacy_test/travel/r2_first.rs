//! Reach every Legacy I exit by walking from a save pad or a landing
//! already reached by this probe. Never position a walker at a door.
use super::*;
use legacy::travel::{markers, scenery};
use std::collections::{BTreeSet, VecDeque};

type Point = (i32, i32);

fn entrance(s: &mut Session, room: usize, (x, y): Point) {
    field::load_area(
        &mut s.world,
        AreaId {
            world: 99,
            area: room as i32 + 1,
            variant: 1,
        },
        x,
        y,
        None,
    );
    for _ in 0..4 {
        s.step(&[0]);
    }
}

fn verify(w: &World, room: usize, (x, y): Point) {
    let h = legacy::hud(w).unwrap();
    assert_eq!((h.room, h.hero), (room, (x, y)));
    let col = w.col.as_ref().unwrap();
    assert!(
        col.test(Layer::Walk, x, y, x + 16, y + 8),
        "blocked {room} at {x},{y}"
    );
    assert!(
        [(8, 0), (-8, 0), (0, 8), (0, -8)]
            .into_iter()
            .any(|(u, v)| col.test(Layer::Walk, x + u, y + v, x + u + 16, y + v + 8)),
        "isolated {room} at {x},{y}"
    );
    let cam = w.camera(0);
    assert!(
        (cam.x0..cam.x1).contains(&(x + 8)) && (cam.y0..cam.y1).contains(&(y + 4)),
        "off camera {room} at {x},{y}, {cam:?}"
    );
    assert_eq!(legacy::flight(&w.story, room, 1, 0, true)[1].count, 1);
}

pub(super) fn observe(w: &World, goal: &str) {
    // A paired before/after probe for every source collision change. Load
    // a disposable copy of the map, never advance the caller's quests.
    for (before, after, room, rect) in [
        ("i.bridge.cross", "i.rescue.girl", 4, [192, 432, 224, 448]),
        ("i.bridge.cross", "i.rescue.girl", 4, [192, 416, 224, 432]),
        ("i.bridge.cross", "i.rescue.girl", 4, [192, 400, 224, 416]),
        ("i.rescue.home", "i.crater", 6, [176, 16, 224, 64]),
        ("i.rescue.home", "i.crater", 6, [136, 40, 176, 64]),
        ("i.spirit.guide", "i.fruit", 12, [528, 736, 552, 752]),
        ("i.city.home", "i.city.north", 22, [200, 152, 216, 312]),
    ] {
        if goal != before && goal != after {
            continue;
        }
        let mut s = session(w);
        let at = w.data.field.as_ref().unwrap().lab.as_ref().unwrap().pads[room];
        entrance(&mut s, room, at);
        let col = s.world.col.as_ref().unwrap();
        let [x, y, r, b] = rect;
        assert_eq!(
            col.test(Layer::Walk, x, y, r, b),
            goal == after,
            "Legacy I opening {goal} {room} {rect:?}"
        );
    }
    let mut h = legacy::hud(w).unwrap();
    if matches!(goal, "i.swap" | "i.restore") {
        assert!(markers(w, &h).all(|m| m.locked), "body swap escape");
        assert!(choices(w, 3).is_empty());
    }
    if matches!(goal, "i.yemma" | "i.princess" | "i.revive") {
        assert!(choices(w, 3).iter().all(|v| [3, 10, 11, 12, 13, 14, 15]
            .iter()
            .any(|&i| legacy::NAMES[i] == *v)));
    }
    if matches!(goal, "i.princess" | "i.summit") {
        let mut route = session(w);
        let hero = route.world.player_idx(0).unwrap();
        let max = route.world.pl_ref(hero).rec.max_hp;
        wf_core::player::script_set_hp(&mut route.world, hero, max);
        let room = if goal == "i.princess" { 11 } else { 3 };
        fly(&mut route, 0, legacy::NAMES[room]);
        assert_eq!(hp(&route.world), max, "damage on arrival at {goal}");
        let target = legacy::hud(&route.world).unwrap().at.unwrap();
        // The hand-in is from talking distance. Never walk through an NPC.
        assert!(ground::walk(&mut route, target, 20), "approach to {goal}");
        assert!(legacy::hud(&route.world).unwrap().near);
        assert_eq!(hp(&route.world), max, "damage on approach to {goal}");
    }
    if matches!(goal, "i.rescue.home" | "i.crater") {
        h.room = 6;
        let crater = markers(w, &h).find(|m| m.destination == 9).unwrap();
        assert_eq!(!crater.locked, goal == "i.crater");
        assert_eq!(
            choices(w, 3).contains(&legacy::NAMES[9]),
            goal == "i.crater"
        );
    }
}

fn hp(w: &World) -> i32 {
    w.pl_ref(w.player_idx(0).unwrap()).rec.hp
}

fn effects(w: &World, lab: &lab::Lab) {
    // Health checks use a controlled injury only in this cloned branch.
    for (room, at, amount) in [
        (3, (200, 1400), -10),
        (11, (200, 1400), -100),
        (19, (184, 112), 2),
        (10, (24, 120), 200000),
        (22, (552, 232), 200000),
        (37, (112, 136), 100000),
    ] {
        let mut s = session(w);
        for _ in 0..2 {
            let i = s.world.player_idx(0).unwrap();
            let max = s.world.pl_ref(i).rec.max_hp;
            wf_core::player::script_set_hp(&mut s.world, i, max - 7);
            entrance(&mut s, room, at);
            let expected = (max - 7 + amount).clamp(1, max);
            assert_eq!(hp(&s.world), expected, "field {room}, {at:?}");
            let bytes = wf_core::snapshot::to_bytes(&s.world);
            let resumed = wf_core::snapshot::from_bytes(&s.world.data, &bytes).unwrap();
            assert_eq!(
                resumed.field.as_ref().unwrap().legacy_contact,
                s.world.field.as_ref().unwrap().legacy_contact
            );
            s.world = resumed;
            for _ in 0..12 {
                s.step(&[0]);
            }
            assert_eq!(hp(&s.world), expected, "repeated effect in {room}");
        }
    }

    // Strike one physical obstacle from the adjacent ground. Round-trip a
    // manual save at the pad and check re-entry against the original mask.
    let mut s = session(w);
    fly(&mut s, 3, legacy::NAMES[2]);
    let pad = legacy::hud(&s.world).unwrap().pad;
    let count = scenery(&s.world, 2).count();
    assert_eq!(count, 13);
    let obstacles = scenery(&s.world, 2).collect::<Vec<_>>();
    let mut hit = false;
    'outer: for ((x, y), _) in obstacles {
        if s.world
            .col
            .as_ref()
            .unwrap()
            .test(Layer::Walk, x, y, x + 16, y + 16)
        {
            continue;
        }
        for at in [(x, y - 8), (x, y + 16), (x + 16, y + 4), (x - 16, y + 4)] {
            let mut attempt = session(&s.world);
            if !ground::walk(&mut attempt, at, 1) {
                continue;
            }
            press(&mut attempt, input::A | input::R);
            if scenery(&attempt.world, 2).any(|(p, _)| p == (x, y)) {
                continue;
            }
            assert_eq!(scenery(&attempt.world, 2).count() + 1, count);
            assert!(attempt
                .world
                .col
                .as_ref()
                .unwrap()
                .test(Layer::Walk, x, y, x + 16, y + 16));
            entrance(&mut attempt, 2, pad);
            let mut slots = Saves::default();
            slots.set(0, Some(save_data(&attempt.world, true)));
            let bytes = lab
                .decode(&lab.encode(&slots.slot_bytes(0)).unwrap())
                .unwrap();
            slots.set_slot_bytes(0, &bytes);
            attempt.world.story = slots.slot(0).unwrap().story.clone();
            entrance(&mut attempt, 2, pad);
            assert!(!scenery(&attempt.world, 2).any(|(p, _)| p == (x, y)));
            assert!(attempt
                .world
                .col
                .as_ref()
                .unwrap()
                .test(Layer::Walk, x, y, x + 16, y + 16));
            hit = true;
            break 'outer;
        }
    }
    assert!(hit, "No reachable destructible in the landing site");
}

pub(super) fn walk_all(world: &World, lab: &lab::Lab) {
    let mut seen = BTreeSet::new();
    let mut todo = VecDeque::new();
    let mut missing = BTreeSet::new();
    let mut obstacles = 0;
    let mut crossings = 0;
    for room in 0..42 {
        let mut s = session(world);
        fly(&mut s, 3, legacy::NAMES[room]);
        let h = legacy::hud(&s.world).unwrap();
        verify(&s.world, room, h.pad);
        // Also cover the final field, which has an arrival but no exit.
        // Pick a direction on live safe ground and walk back to the pad.
        let (x, y) = h.pad;
        let mut step = session(&s.world);
        let adjacent = [(x + 8, y), (x - 8, y), (x, y + 8), (x, y - 8)]
            .into_iter()
            .find(|&(u, v)| {
                step.world
                    .col
                    .as_ref()
                    .unwrap()
                    .test(Layer::Walk, u, v, u + 16, v + 8)
            })
            .unwrap();
        assert!(ground::walk(&mut step, adjacent, 1), "pad walk in {room}");
        assert!(ground::walk(&mut step, h.pad, 1), "pad return in {room}");
        eprintln!("R2 padI {room} {} {}", h.pad.0, h.pad.1);
        todo.push_back((room, h.pad));
        obstacles += scenery(&s.world, room).count();
        for (n, m) in markers(&s.world, &h).enumerate() {
            assert!(!m.locked, "locked after credits {room} {:?}", m.at);
            missing.insert((room, n, m.at));
        }
    }
    assert_eq!(obstacles, 112);
    assert_eq!(missing.len(), 123);
    while let Some((room, start)) = todo.pop_front() {
        if !seen.insert((room, start)) {
            continue;
        }
        let mut s = session(world);
        entrance(&mut s, room, start);
        let h = legacy::hud(&s.world).unwrap();
        for (n, m) in markers(&s.world, &h).enumerate() {
            let key = (room, n, m.at);
            if !missing.contains(&key) {
                continue;
            }
            let mut sim = session(&s.world);
            if !ground::walk(&mut sim, m.at, 1) {
                continue;
            }
            let hero = sim.world.player_idx(0).unwrap();
            let facing = sim.world.pl_ref(hero).a.facing;
            let form = sim.world.pl_ref(hero).form;
            let at = legacy::hud(&sim.world).unwrap();
            if markers(&sim.world, &at).nth(n).unwrap().hint.is_none() {
                continue;
            }
            press(&mut sim, input::A | input::R);
            assert_eq!(
                legacy::hud(&sim.world).unwrap().panel,
                Panel::Fade(legacy::Change::Fly)
            );
            settle(&mut sim);
            verify(&sim.world, m.destination, m.arrival);
            let p = sim.world.pl_ref(sim.world.player_idx(0).unwrap());
            assert_eq!(p.a.facing, facing, "facing at {key:?}");
            assert_eq!(p.form, form, "form at {key:?}");
            assert_eq!(
                sim.world.story.current, world.story.current,
                "leader at {key:?}"
            );
            eprintln!(
                "R2 walkI {room} {n} {} {} {} {} {} {} {} {facing} {} {}",
                start.0,
                start.1,
                at.hero.0,
                at.hero.1,
                m.destination,
                m.arrival.0,
                m.arrival.1,
                sim.world.story.current,
                p.form
            );
            assert_eq!(
                sim.world.story.ledger().unwrap().quests,
                world.story.ledger().unwrap().quests
            );
            missing.remove(&key);
            crossings += 1;
            todo.push_back((m.destination, m.arrival));
        }
    }
    eprintln!("R2 Legacy I: 42 pads, {crossings}/123 walked, missing {missing:?}");
    assert!(missing.is_empty());
    effects(world, lab);
    eprintln!("R2 Legacy I: {obstacles} obstacles, break and reload, six health contacts twice");
}
