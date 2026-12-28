//! Check the field actions from actual story saves. The final few steps
//! start on the same walkable surface, never on the marker itself.
use super::*;
use wf_core::campaign::Fighter::Vegeta;
use wf_core::legacy::travel::{markers, Marker};

fn room(n: usize) -> usize {
    if n != 7 {
        if let Some(i) = legacy::second::AREAS.iter().position(|(id, _)| *id == n) {
            return legacy::NAMES.len() + i;
        }
    }
    passage(n)
}

fn probe(w: &World, from: usize, to: usize) -> Marker {
    let mut h = legacy::hud(w).unwrap();
    h.room = room(from);
    let m = markers(w, &h)
        .find(|m| m.destination == room(to) && m.local_action == (from == to))
        .unwrap_or_else(|| panic!("missing II gate {from}->{to}"));
    h.hero = m.at;
    let found = markers(w, &h)
        .find(|v| {
            v.destination == m.destination && v.at == m.at && v.local_action == m.local_action
        })
        .unwrap();
    found
}
fn load(s: &mut Session, r: usize, (x, y): (i32, i32)) {
    field::load_area(
        &mut s.world,
        AreaId {
            world: 99,
            area: r as i32 + 1,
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

pub(super) fn act(w: &World, lab: &lab::Lab, a: usize, b: usize, expected: &str) {
    let mut sim = session(w);
    let gate = probe(w, a, b);
    assert!(!gate.locked, "{a}->{b}: {:?}", gate.hint);
    let quests = w.story.ledger().unwrap().quests.clone();
    let (x, y) = gate.at;
    let mut walked = None;
    for n in [32, 24, 16, 8] {
        for p in [(x + n, y), (x - n, y), (x, y + n), (x, y - n)] {
            if p.0 < 0 || p.1 < 0 {
                continue;
            }
            if walked.is_some() {
                break;
            }
            load(&mut sim, room(a), p);
            let col = sim.world.col.as_ref().unwrap();
            if p.0 + 16 > col.map.world_w
                || p.1 + 8 > col.map.world_h
                || !col.test(Layer::Walk, p.0, p.1, p.0 + 16, p.1 + 8)
            {
                continue;
            }
            if ground::walk(&mut sim, gate.at, 1) {
                walked = Some(p);
            }
        }
        if walked.is_some() {
            break;
        }
    }
    let start = walked.unwrap_or_else(|| panic!("no walk to {a}->{b} at {:?}", gate.at));
    let h = legacy::hud(&sim.world).unwrap();
    let focus = markers(&sim.world, &h).find(|m| m.hint.is_some()).unwrap();
    assert_eq!(
        (focus.at, focus.destination),
        (gate.at, gate.destination),
        "focus {a}->{b}"
    );
    let hint = focus.hint.unwrap();
    if a == b {
        assert!(hint.contains(expected), "wrong sign {a}: {hint}");
    }
    sim.step(&[input::A | input::R]);
    if a != b {
        assert_eq!(
            legacy::hud(&sim.world).unwrap().panel,
            Panel::Fade(legacy::Change::Fly),
            "{a}->{b}"
        );
        settle(&mut sim);
        let h = legacy::hud(&sim.world).unwrap();
        assert_eq!(h.room, room(b));
        let (u, v) = h.hero;
        assert!(sim
            .world
            .col
            .as_ref()
            .unwrap()
            .test(Layer::Walk, u, v, u + 16, v + 8));
        assert!(
            markers(&sim.world, &h).any(|m| m.destination == room(a) && !m.locked),
            "no return {b}->{a}"
        );
    } else {
        let h = legacy::hud(&sim.world).unwrap();
        assert_eq!(h.panel, Panel::Closed);
        assert!(
            !markers(&sim.world, &h).any(|m| m.local_action),
            "wall remains in {a}"
        );
    }
    assert_eq!(sim.world.story.ledger().unwrap().quests, quests);
    // Restore at the original legal anchor. A passage itself has no slot.
    if a == b || a == 288 {
        let home = legacy::hud(w).unwrap();
        assert!(home.room < legacy::NAMES.len() + legacy::second::AREAS.len());
        load(&mut sim, home.room, home.pad);
        let mut slots = Saves::default();
        slots.set(0, Some(save_data(&sim.world, true)));
        let bytes = lab
            .decode(&lab.encode(&slots.slot_bytes(0)).unwrap())
            .unwrap();
        slots.set_slot_bytes(0, &bytes);
        sim.world.story = slots.slot(0).unwrap().story.clone();
        load(&mut sim, room(a), gate.at);
        let h = legacy::hud(&sim.world).unwrap();
        assert!(!markers(&sim.world, &h).any(|m| m.local_action));
        if a == 288 {
            assert!(!probe(&sim.world, 272, 289).locked);
        }
        if matches!(a, 211 | 230 | 323) {
            let next = match a {
                211 => 212,
                230 => 232,
                _ => 324,
            };
            let exit = probe(&sim.world, a, next);
            assert!(!exit.locked);
            assert!(
                ground::walk(&mut sim, exit.at, 1),
                "blocked after reopening {a}"
            );
            press(&mut sim, input::A | input::R);
            if a == 323 {
                assert_eq!(legacy::hud(&sim.world).unwrap().panel, Panel::Talk);
                assert_eq!(sim.world.story.ledger().unwrap().quests, quests);
                press(&mut sim, input::A);
            }
            settle(&mut sim);
            assert_eq!(legacy::hud(&sim.world).unwrap().room, room(next));
            if a == 323 {
                assert_eq!(legacy::hud(&sim.world).unwrap().goal.unwrap().id, "ii.duel");
            }
        }
    }
    eprintln!(
        "R2 door {a}->{b} start={start:?} feet={:?} actor={expected} hint={hint}",
        gate.at
    );
}

pub(super) fn observe(w: &World, lab: &lab::Lab, goal: &str) {
    if goal == "ii.virus" || goal == "ii.gero" {
        // The same exit points at two different heights across the battle.
        let target = if goal == "ii.virus" { 191 } else { 192 };
        let gate = probe(w, 188, target);
        assert!(!gate.locked);
        let mut sim = session(w);
        load(&mut sim, room(188), (387, 256));
        assert!(ground::walk(&mut sim, gate.at, 1));
        press(&mut sim, input::A | input::R);
        settle(&mut sim);
        let h = legacy::hud(&sim.world).unwrap();
        assert_eq!(h.room, room(target));
        let (x, y) = h.hero;
        assert!(sim
            .world
            .col
            .as_ref()
            .unwrap()
            .test(Layer::Walk, x, y, x + 16, y + 8));
        assert_eq!(
            sim.world.story.ledger().unwrap().quests,
            w.story.ledger().unwrap().quests
        );
        let dest = h.goal.unwrap().room;
        let objective = legacy::flight(&sim.world.story, h.room, 0, 0, true)[0];
        fly(&mut sim, 0, objective.value);
        assert_eq!(legacy::hud(&sim.world).unwrap().room, dest);
        eprintln!("R2 ridge 188->{target} {x} {y} returned at {goal}");
    }
    if goal == "ii.games" {
        assert!(probe(w, 323, 324).locked);
    }
    if goal == "ii.ball.5" {
        assert!(probe(w, 41, 34).locked);
    }
    let gates: &[Door] = match goal {
        "ii.shell" => &[Door(268, 268, Piccolo, 25)],
        "ii.second.form" => &[Door(310, 310, Vegeta, 30)],
        "ii.games" => &[Door(323, 323, Goku, 40)],
        "ii.ball.5" => &[
            Door(8, 8, Gohan, 2),
            Door(8, 10, Gohan, 2),
            Door(184, 196, Gohan, 15),
            Door(205, 205, Gohan, 25),
            Door(288, 289, Gohan, 50),
            Door(13, 22, Vegeta, 30),
            Door(230, 230, Vegeta, 50),
            Door(97, 97, Piccolo, 10),
            Door(211, 211, Piccolo, 30),
            Door(98, 107, FutureTrunks, 50),
            Door(250, 255, FutureTrunks, 30),
            Door(28, 31, Goku, 35),
            Door(55, 56, Goku, 35),
            Door(217, 217, Goku, 40),
        ],
        "ii.imperfect" => {
            let sign = probe(w, 272, 289);
            assert!(
                sign.locked
                    && sign
                        .hint
                        .as_deref()
                        .is_some_and(|v| v.contains("Gohan Lv 50")),
                "{:?}",
                sign.hint
            );
            assert!(!choices(w, 4).contains(&"Gohan"));
            return;
        }
        _ => return,
    };
    for &d @ Door(a, b, f, ref_level) in gates {
        let name = match f {
            Piccolo => "Piccolo",
            FutureTrunks => "Trunks",
            Gohan => "Gohan",
            Goku => "Goku",
            Vegeta => "Vegeta",
            _ => unreachable!(),
        };
        let mut s = session(w);
        if s.world.story.current as usize != f.slot() {
            fly(&mut s, 4, name);
        }
        let numeric = matches!(ref_level, 35 | 50);
        let expected = if numeric {
            format!("{name} Lv {ref_level}")
        } else {
            name.to_string()
        };
        assert!(
            s.world.story.chars[f.slot()].rec.level >= ref_level,
            "{a}: earned level"
        );
        let mut negative = s.world.clone();
        negative.story.current = if f == Goku { 1 } else { 0 };
        let sign = probe(&negative, a, b);
        assert!(
            sign.locked && sign.hint.as_deref().is_some_and(|v| v.contains(&expected)),
            "wrong leader {a}:{:?}",
            sign.hint
        );
        negative.story.current = f.slot() as i32;
        negative.story.chars[f.slot()].flags &= !1;
        assert!(probe(&negative, a, b).locked);
        negative.story.chars[f.slot()].flags |= 1;
        for n in [ref_level - 1, ref_level, ref_level + 1] {
            set_level(&mut negative, d, n);
            assert_eq!(
                probe(&negative, a, b).locked,
                numeric && n < ref_level,
                "{a} at {n}"
            );
        }
        act(&s.world, lab, a, b, &expected);
    }
}

pub(super) fn guest(w: &World, lab: &lab::Lab) {
    assert!(!probe(w, 67, 67).locked);
    let mut old = w.clone();
    old.story
        .ledger_mut()
        .unwrap()
        .rewards
        .remove("optional.404");
    assert!(probe(&old, 67, 67).locked);
    act(w, lab, 67, 67, "Hercule Lv 50");
}

// Follow only routes reached from an actual pad or a previous arrival.
// This branch keeps the postgame leader, even at gates for other fighters.
pub(super) fn explore(world: &World) {
    use std::collections::{BTreeSet, VecDeque};
    let pads = &world
        .data
        .field
        .as_ref()
        .unwrap()
        .lab
        .as_ref()
        .unwrap()
        .pads;
    let mut starts = VecDeque::new();
    let mut switches = VecDeque::new();
    let mut reached = BTreeSet::new();
    let mut passed = BTreeSet::new();
    let mut states = BTreeSet::new();
    let mut cave_starts = BTreeSet::new();
    let cave: BTreeSet<_> = (22..=48).map(room).collect();
    let mut root = world.clone();
    for (i, &(id, _)) in legacy::second::AREAS.iter().enumerate() {
        if id < 8 {
            continue;
        }
        let r = legacy::NAMES.len() + i;
        starts.push_back((r, pads[r]));
        eprintln!("R2 padII {r} {} {}", pads[r].0, pads[r].1);
    }
    // Finish the available walks before pressing another cave switch. An
    // immediate press can otherwise advance past a layout still in the queue.
    while let Some(((r, p), use_switch)) = starts
        .pop_front()
        .map(|entry| (entry, false))
        .or_else(|| switches.pop_front().map(|entry| (entry, true)))
    {
        let version = root.story.ledger().unwrap().events.len();
        if !states.insert((r, p, version, use_switch)) {
            continue;
        }
        reached.insert(r);
        if cave.contains(&r) {
            cave_starts.insert((r, p));
        }
        let mut w = session(&root);
        load(&mut w, r, p);
        let h = legacy::hud(&w.world).unwrap();
        for m in markers(&w.world, &h) {
            let key = (r, m.at, m.destination, m.local_action);
            if m.locked || passed.contains(&key) {
                continue;
            }
            if m.local_action && cave.contains(&r) && !use_switch {
                switches.push_back((r, p));
                continue;
            }
            if use_switch && !m.local_action {
                continue;
            }
            let mut s = session(&w.world);
            if !ground::walk(&mut s, m.at, 1) {
                continue;
            }
            let h = legacy::hud(&s.world).unwrap();
            if !markers(&s.world, &h)
                .any(|t| t.hint.is_some() && t.at == m.at && t.destination == m.destination)
            {
                continue;
            }
            let lead = s.world.story.current;
            let form = s.world.pl_ref(s.world.player_idx(0).unwrap()).form;
            press(&mut s, input::A | input::R);
            if m.local_action {
                assert!(
                    s.world.story.ledger().unwrap().events.len() > version,
                    "action at {key:?}"
                );
                root.story.ledger_mut().unwrap().events =
                    s.world.story.ledger().unwrap().events.clone();
                eprintln!("R2 actionII {r} {} {} {} {}", p.0, p.1, h.hero.0, h.hero.1);
                // Switches also change exits in other rooms. Recheck each
                // known walkable arrival without seeding unreached rooms.
                if cave.contains(&r) {
                    starts.extend(cave_starts.iter().copied());
                }
                starts.push_back((r, h.hero));
                passed.insert(key);
                break;
            }
            settle(&mut s);
            let end = legacy::hud(&s.world).unwrap();
            let (x, y) = end.hero;
            assert_eq!(end.room, m.destination, "{key:?}");
            assert!(
                x.abs_diff(m.arrival.0) <= 1 && y.abs_diff(m.arrival.1) <= 1,
                "{key:?} {x},{y} {:?}",
                m.arrival
            );
            let col = s.world.col.as_ref().unwrap();
            assert!(col.test(Layer::Walk, x, y, x + 16, y + 8));
            let cam = s.world.camera(0);
            assert!(
                (cam.x0..cam.x1).contains(&(x + 8)) && (cam.y0..cam.y1).contains(&(y + 4)),
                "offscreen {key:?}"
            );
            let actor = s.world.pl_ref(s.world.player_idx(0).unwrap());
            assert_eq!((s.world.story.current, actor.form), (lead, form));
            assert_eq!(
                s.world.story.ledger().unwrap().quests,
                world.story.ledger().unwrap().quests
            );
            eprintln!(
                "R2 walkII {r} {} {} {} {} {} {x} {y} {} {lead} {form}",
                p.0, p.1, h.hero.0, h.hero.1, end.room, actor.a.facing
            );
            starts.push_back((end.room, end.hero));
            passed.insert(key);
        }
    }
    let doors = passed.iter().filter(|e| !e.3).count();
    eprintln!(
        "R2 switches {:?}",
        root.story
            .ledger()
            .unwrap()
            .events
            .iter()
            .filter(|k| k.starts_with("ii.field."))
            .collect::<Vec<_>>()
    );
    for (a, b) in [
        (13, 22),
        (28, 31),
        (28, 32),
        (28, 33),
        (28, 34),
        (34, 41),
        (41, 34),
        (211, 212),
        (212, 211),
        (230, 232),
        (232, 230),
    ] {
        assert!(
            passed.iter().any(|e| e.0 == room(a) && e.2 == room(b)),
            "missing walk {a}->{b}"
        );
    }
    assert_eq!(
        passed
            .iter()
            .filter(|e| e.0 == room(32) && e.2 == room(36))
            .count(),
        2
    );
    eprintln!(
        "R2 reachII {} rooms {doors} crossings {} local actions",
        reached.len(),
        passed.len() - doors
    );
    // Count actual button crossings separately from staged threshold tests.
    assert!(
        doors >= 550 && reached.len() >= 255,
        "incomplete II exploration"
    );
}
