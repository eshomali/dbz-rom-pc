//! Private native-door fixtures. Read rectangles and callbacks from the loaded
//! campaign. Only the expected requirements and story states live in the test.
mod breaks;
mod layouts;
mod paths;
mod recheck;
mod triggers;

pub(super) fn paths(sim: &mut super::StorySim, phase: &str) {
    recheck::run(sim, phase);
    paths::run(sim, phase)
}
use super::*;
use wf_core::{
    fieldcontent::{Activation, ObjKind, ObjRef, TriggerKind},
    world::{Layer, World},
};

// (world, area, object, required slot, minimum level, open flag, preceding story flags)
// Flag 187 is a temporary passage. The other flags are permanent.
type Gate = (i32, i32, u16, i32, i32, i32, &'static [i32]);
const GATES: &[Gate] = &[
    (1, 15, 2, 0, 65, 157, &[10]),
    (2, 33, 0, 1, 140, 187, &[]),
    (2, 90, 0, 1, 65, 159, &[]),
    (8, 2, 0, 0, 70, 162, &[]),
    (8, 2, 1, 0, 100, 163, &[128, 162]),
    (8, 2, 2, 5, 125, 164, &[128, 149, 162, 163]),
    (8, 7, 0, 4, 120, 187, &[]),
    (9, 1, 2, 3, 80, 165, &[76]),
    (10, 1, 2, 3, 80, 166, &[76]),
    (10, 1, 3, 2, 120, 167, &[128, 166]),
    (10, 1, 4, 2, 145, 168, &[128, 149, 166, 167]),
    (11, 1, 1, 2, 80, 169, &[76]),
    (11, 1, 2, 1, 100, 170, &[128, 169]),
    (11, 1, 3, 3, 135, 171, &[128, 149, 169, 170]),
    (13, 1, 2, 2, 80, 187, &[]),
    (13, 1, 3, 3, 110, 187, &[119, 128]),
    (13, 1, 4, 0, 135, 187, &[119, 128, 149]),
    (14, 1, 1, 3, 80, 175, &[76]),
    (14, 1, 2, 1, 120, 176, &[128, 175]),
    (14, 1, 3, 4, 155, 177, &[128, 149, 175, 176]),
    (15, 1, 2, 2, 100, 178, &[109]),
    (15, 1, 3, 5, 140, 179, &[109, 128, 178]),
    (15, 1, 4, 1, 165, 180, &[109, 128, 149, 178, 179]),
    (18, 12, 0, 4, 100, 183, &[]),
    (20, 4, 0, 1, 140, 185, &[]),
    (20, 4, 1, 0, 175, 186, &[128, 149, 163, 185]),
];

fn settle(sim: &mut StorySim) {
    for tick in 0..3000 {
        if !sim.host().running()
            && !menu::active(sim.world())
            && !sim.world().field.as_ref().unwrap().busy
        {
            advance(sim, 0, 1);
            return;
        }
        advance(sim, if tick % 4 == 1 { A } else { 0 }, 1);
    }
    panic!("stalled in {}", sim.host().thread_summary());
}

fn enter(sim: &mut StorySim, world: i32, area: i32, x: i32, y: i32) {
    field::warp_fade_slow(&mut sim.session.world, world, area, 1, x, y);
    advance(sim, 0, 165);
    settle(sim);
    let f = sim.world().field.as_ref().unwrap();
    assert_eq!((f.area.world, f.area.area), (world, area));
}

fn open(w: &World, x: i32, y: i32) -> bool {
    w.col
        .as_ref()
        .unwrap()
        .test(Layer::Walk, x, y - 8, x + 16, y)
}

fn button(w: &World, at: ObjRef) -> bool {
    w.field
        .as_ref()
        .unwrap()
        .triggers
        .iter()
        .any(|t| t.obj == at)
}

fn feet(sim: &StorySim) -> (i32, i32) {
    let w = sim.world();
    let a = &w.pl_ref(w.player_idx(0).unwrap()).a;
    (a.px(), a.py())
}

// Begin on the approach side. Stop on a coordinate reached by the movement
// controller, including the 1-15 wall lesson if it fires on this attempt.
fn walk(sim: &mut StorySim, g: Gate, key: u16, goal: i32) {
    for _ in 0..120 {
        if sim.host().running() {
            settle(sim);
        }
        let (_, y) = feet(sim);
        if (key == UP && y <= goal) || (key == DOWN && y >= goal) {
            return;
        }
        advance(sim, key, 1);
    }
    panic!("walk {g:?} key {key} to {goal}, stopped at {:?}", feet(sim));
}

fn crossing(sim: &mut StorySim, g: Gate, y: i32, pass: bool) {
    if pass {
        // Clear the eight-pixel wall without touching the adjacent exit at 1-15.
        walk(sim, g, UP, y - 11);
        walk(sim, g, DOWN, y + 12);
    } else {
        advance(sim, UP, 12);
        assert!(feet(sim).1 >= y, "crossed a closed door {g:?}");
    }
    let a = sim.world().field.as_ref().unwrap().area;
    assert_eq!((a.world, a.area), (g.0, g.1), "unexpected exit {g:?}");
}

fn check_gate(sim: &mut StorySim, g: Gate, pad: Option<&lab::Lab>) {
    let (world, area, index, fighter, threshold, opened, flags) = g;
    let at = ObjRef::List(0, index);
    let data = Arc::clone(&sim.world().data);
    let room = data.field.as_ref().unwrap().area(world, area).unwrap();
    let signs = room.objects.iter().filter(|o| {
        matches!(
            &o.kind, ObjKind::MapSprite { params, label: Some(_), .. }
            if (params[1], params[2]) == (threshold, fighter)
        )
    });
    assert_eq!(signs.count(), 1, "unmatched level sign {g:?}");
    let item = room.objects.iter().find(|o| o.at == at).unwrap();
    let ObjKind::Trigger {
        rect,
        act: Activation::Button(_),
        kind: TriggerKind::Script(script),
    } = &item.kind
    else {
        panic!("missing gate {g:?}")
    };
    // Face north from the last walkable row below the barrier. Avoid
    // triggering the tutorial at 1-15 during the staged arrival.
    let (x, y) = (rect.center().0, rect.y1 - 8);
    if pad.is_some() {
        // Reuse the roster and ledger from the real credits slot. Select
        // one wall stage at a time, even at locations with several signs.
        let s = &mut sim.session.world.story;
        // Earlier stages are before the ending. A credits receipt on a
        // pre-clear timeline is correctly rejected by the slot validator.
        if !flags.contains(&third::CLEAR) {
            s.ledger_mut().unwrap().events.remove(third::CREDITS);
        }
        for bit in [119, 128, 149, 408, opened] {
            s.set_flag(bit, false);
        }
        for &(u, v, _, _, _, bit, _) in GATES {
            if (u, v) == (world, area) {
                s.set_flag(bit, false);
            }
        }
    }
    for &flag in flags {
        sim.session.world.story.set_flag(flag, true);
    }
    enter(sim, world, area, x, y + 16);
    assert!(button(sim.world(), at), "inactive {g:?}");
    assert!(!open(sim.world(), x, y), "missing wall {g:?}");
    let ready = sim.save_mem();
    let wrong = if fighter == 0 { 1 } else { 0 };
    for (who, level, present, pass) in [
        (wrong, threshold + 1, false, false),
        (wrong, threshold + 1, true, false),
        (fighter, threshold - 1, true, false),
        (fighter, threshold + 1, true, true),
        (fighter, threshold, true, true),
    ] {
        if pad.is_some() && (!pass || level != threshold) {
            continue;
        }
        sim.load_mem(&ready);
        let w = &mut sim.session.world;
        // Hold the would-be opener at the required level in the absent
        // and reserve cases. Only the active leader may open the wall.
        let gatekeeper = &mut w.story.chars[fighter as usize];
        gatekeeper.flags = (gatekeeper.flags & !1) | u8::from(present);
        gatekeeper.rec.level = threshold;
        gatekeeper.rec.xp = data.curve().at(threshold).unwrap();
        w.story.current = who;
        let cs = &mut w.story.chars[who as usize];
        cs.flags |= 1;
        cs.form = data.chars.iter().find(|c| c.index == who).unwrap().form;
        cs.rec.hp = cs.rec.max_hp;
        cs.rec.level = level;
        cs.rec.xp = data.curve().at(level).unwrap();
        let i = w.player_idx(0).unwrap();
        let mut p = field::make_player(w, 0, who);
        p.a.x = x << 8;
        p.a.y = (y + 32) << 8;
        p.a.facing = 1;
        *w.pl(i) = p;
        assert_eq!(field::leader_char(w), who);
        assert!(wf_core::player::fits(w, i, x, y + 32), "approach {g:?}");
        walk(sim, g, UP, y + 1);
        assert_eq!(feet(sim).0, x, "drift on approach {g:?}");
        let seen = sim.host().started.len();
        press(sim, A);
        settle(sim);
        let w = sim.world();
        assert!(
            sim.host().started[seen..]
                .iter()
                .any(|(_, key)| key == script),
            "missed A {g:?}"
        );
        assert_eq!(open(w, x, y), pass, "collision {g:?} at {who}/{level}");
        assert_ne!(button(w, at), pass, "trigger {g:?} at {who}/{level}");
        if opened != 187 {
            assert_eq!(w.story.flag(opened), pass, "flag {g:?} at {who}/{level}");
        }
        assert_eq!(w.story.chars[who as usize].rec.level, level);
        crossing(sim, g, y, pass);
    }
    if pad.is_some() {
        enter(sim, 4, 1, 152, 584);
    } else {
        enter(sim, 1, 12, 112, 136);
    }
    let mut slots = Saves::default();
    slots.set(0, Some(save_data(sim.world(), true)));
    let mut decoded = Saves::default();
    let bytes = slots.slot_bytes(0);
    if let Some(lab) = pad {
        assert!(lab.checkpoint_pad(sim.world()), "off pad {g:?}");
        let file = lab
            .encode(&bytes)
            .unwrap_or_else(|e| panic!("gate {g:?}: {e}"));
        let read = lab.decode(&file).unwrap();
        assert_eq!(read, bytes);
        decoded.set_slot_bytes(0, &read);
    } else {
        decoded.set_slot_bytes(0, &bytes);
    }
    sim.session.world.story = decoded.slot(0).unwrap().story.clone();
    assert!(!sim.world().story.flag(187));
    enter(sim, world, area, x, y + 16);
    assert_eq!(
        button(sim.world(), at),
        opened == 187,
        "return trigger {g:?}"
    );
    assert_eq!(
        open(sim.world(), x, y),
        opened != 187,
        "return collision {g:?}"
    );
    walk(sim, g, UP, y + 1);
    crossing(sim, g, y, opened != 187);
    if pad.is_some() {
        eprintln!("R2 padIII {world}-{area}.{index} {opened} {threshold}");
        return;
    }
    // A reference budget before any fight rewards. A carried build can be
    // ahead of this floor. Fusion uses the two members' mean XP.
    let initial = |slot| {
        let template = data.chars.iter().find(|c| c.index == slot).unwrap();
        let level = if slot == 0 { 60 } else { template.level };
        data.curve().at(level).unwrap()
    };
    let floor = if fighter == 5 {
        (initial(2) + initial(3)) / 2
    } else {
        initial(fighter)
    };
    let needed = data.curve().at(threshold).unwrap();
    let step = needed - data.curve().at(threshold - 1).unwrap();
    eprintln!(
        "R2 cost {}",
        serde_json::json!({
            "gate": format!("{world}-{area}.{index}"), "slot":fighter, "level":threshold,
            "base_level":data.curve().level(floor), "base_xp":floor, "target_xp":needed,
            "last_level_xp":step, "base_gap":(needed-floor).max(0), "opened":opened,
            "flags":flags,
        })
    );
    eprintln!("R2 walked {world}-{area}.{index} slot {fighter} at {threshold}, absent, reserve, below, above, return, temporary {}", opened == 187);
    eprintln!(
        "Native gate {world}-{area}.{index} fighter {fighter} level {threshold} flags {flags:?} open {opened}"
    );
}

// Stage arrivals inside the four introductory triggers and invoke the
// normal defeat handler. No edits to the handoff record or direct XP grants.
fn training(sim: &mut StorySim, trilogy: bool) {
    let w = sim.world();
    let start = &w.story.chars[0].rec;
    let threshold = w.data.curve().at(65).unwrap();
    assert_eq!(threshold - w.data.curve().at(60).unwrap(), 5125);
    eprintln!(
        "Native XP start level {} total {} target {threshold}",
        start.level, start.xp
    );
    let initial = start.xp;
    assert_eq!(third::active(w), trilogy);
    for area in 12..=15 {
        let (x, y, ty, count) = match area {
            12 => (24, 120, 86, 2),
            13 => (80, 208, 86, 3),
            14 => (40, 24, 86, 4),
            15 => (16, 120, 85, 1),
            _ => unreachable!(),
        };
        enter(sim, 1, area, x, y);
        let enemies: Vec<_> = sim
            .world()
            .live_enemies()
            .into_iter()
            .map(|i| sim.world().ents[i].id)
            .collect();
        assert_eq!(enemies.len(), count, "first training loop at 1-{area}");
        for id in enemies {
            let w = &mut sim.session.world;
            let i = w.find(id).unwrap();
            let p = w.pl_ref(w.player_idx(0).unwrap());
            assert_eq!(w.en_ref(i).ty, ty);
            let old = p.rec.xp;
            let base = if ty == 86 { 225 } else { 400 };
            assert_eq!(w.data.enemy(ty).unwrap().exp, base);
            let bonus = if trilogy && ty == 86 && p.rec.level < 65 {
                300
            } else {
                0
            };
            let reward = wf_core::progression::xp_gain(base + bonus, p.eff.xp_mult as i64);
            wf_core::enemy::scripted_defeat(w, i);
            advance(sim, 0, 30);
            settle(sim);
            // A simultaneous level-up can defer the boss callback.
            if ty == 85 {
                advance(sim, 0, 30);
                settle(sim);
            }
            let rec = &sim.world().story.chars[0].rec;
            assert_eq!(rec.xp, old + reward, "1-{area} enemy {ty}");
            assert_eq!(rec.level, sim.world().data.curve().level(rec.xp));
            eprintln!(
                "Native XP 1-{area} class {ty} bonus {bonus} gain {reward} total {} level {} trilogy {trilogy}",
                rec.xp, rec.level
            );
        }
    }
    assert!(sim.world().story.flag(10));
    let earned = sim.world().story.chars[0].rec.xp;
    if !trilogy {
        assert_eq!(earned - initial, 2425);
        assert_eq!(sim.world().story.chars[0].rec.level, 62);
        return;
    }
    assert!(
        earned >= threshold,
        "first clear fell short of the 1-15 gate"
    );
    assert!(sim.world().story.chars[0].rec.level >= 65);
    enter(sim, 1, 15, 256, 144);
    assert!(button(sim.world(), ObjRef::List(0, 2)));
    for _ in 0..60 {
        let w = sim.world();
        if w.pl_ref(w.player_idx(0).unwrap()).a.py() <= 132 {
            break;
        }
        advance(sim, UP, 1);
        if sim.host().running() {
            settle(sim)
        }
    }
    press(sim, A);
    settle(sim);
    assert!(
        sim.world().story.flag(157),
        "1-15 gate did not open after training"
    );
    assert_eq!(sim.world().story.chars[0].rec.xp, earned);
    eprintln!("Native XP 1-15 opened at {earned} on the first clear");
    // Same room and enemy after level 65. Only the standard XP remains.
    enter(sim, 1, 14, 40, 24);
    let w = &mut sim.session.world;
    let i = w.live_enemies()[0];
    assert_eq!(w.en_ref(i).ty, 86);
    let p = w.pl_ref(w.player_idx(0).unwrap());
    let ordinary = wf_core::progression::xp_gain(225, p.eff.xp_mult as i64);
    wf_core::enemy::scripted_defeat(w, i);
    advance(sim, 0, 30);
    settle(sim);
    assert_eq!(sim.world().story.chars[0].rec.xp, earned + ordinary);
    eprintln!("Native XP 1-14 after threshold +{ordinary}");
}

pub(super) fn classic(sim: &mut StorySim) {
    let start = sim.save_mem();
    training(sim, false);
    // Classic deliberately retains the original entry condition, even
    // with the 20-4 trigger's own completion bit in the opposite state.
    for other in [false, true] {
        sim.load_mem(&start);
        let s = &mut sim.session.world.story;
        s.set_flag(149, true);
        s.set_flag(185, true);
        s.set_flag(163, other);
        s.set_flag(186, !other);
        enter(sim, 20, 4, 376, 96);
        assert_eq!(open(sim.world(), 376, 80), other);
        assert_eq!(button(sim.world(), ObjRef::List(0, 1)), other);
    }
    sim.load_mem(&start);
}

// Flip each additional chapter, previous-wall or travel predicate separately.
// Check the particular button, since a different stage can occupy the same tile.
fn prerequisites(sim: &mut StorySim) {
    let start = sim.save_mem();
    let mut count = 0;
    for &(world, area, index, _, _, opened, flags) in GATES {
        let changes: &[i32] = match (opened, world, index) {
            (157, _, _) => &[10],
            (163 | 167 | 170 | 176 | 179, _, _) => &[128],
            (164, _, _) => &[163, 149, 408],
            (168, _, _) => &[167, 149, 408],
            (171, _, _) => &[170, 149, 408],
            (177, _, _) => &[176, 149, 408],
            (180, _, _) => &[179, 149, 408],
            (187, 13, 2) => &[119],
            (187, 13, 3) => &[128, 149],
            (187, 13, 4) | (186, _, _) => &[149],
            (178, _, _) => &[109],
            _ => &[],
        };
        for &flag in changes {
            sim.load_mem(&start);
            let w = &mut sim.session.world;
            for &bit in flags {
                w.story.set_flag(bit, true);
            }
            let set = !flags.contains(&flag);
            w.story.set_flag(flag, set);
            let at = ObjRef::List(0, index);
            let room = w.data.field.as_ref().unwrap().area(world, area).unwrap();
            let item = room.objects.iter().find(|o| o.at == at).unwrap();
            let ObjKind::Trigger { rect, .. } = &item.kind else {
                unreachable!()
            };
            let (x, y) = (rect.center().0, rect.y1 + 8);
            field::warp_fade_slow(w, world, area, 1, x, y);
            advance(sim, 0, 165);
            let w = sim.world();
            let here = w.field.as_ref().unwrap().area;
            assert_eq!((here.world, here.area), (world, area));
            assert_eq!(
                w.story.flag(flag),
                set,
                "stage changed {world}-{area}.{index} flag {flag}"
            );
            assert!(
                !button(w, at),
                "early {world}-{area}.{index} flag {flag}={set}"
            );
            count += 1;
        }
    }
    sim.load_mem(&start);
    eprintln!("R2 checked {count} negative story and travel conditions");
}

// The two "region" entries have no activation of their own. Exercise the
// overlapping event on the same rectangle and prove the pair retires together.
fn special(sim: &mut StorySim) {
    let start = sim.save_mem();
    for set in [false, true] {
        sim.load_mem(&start);
        sim.session.world.story.set_flag(101, set);
        enter(sim, 14, 6, 48, 128);
        for i in 0..=1 {
            assert_eq!(button(sim.world(), ObjRef::List(0, i)), !set, "pyramid {i}");
        }
        let seen = sim.host().started.len();
        press(sim, A);
        settle(sim);
        assert_eq!(
            sim.host().started[seen..].iter().any(|(_, s)| s == "s412"),
            !set
        );
        assert!(sim.world().story.flag(101));
        assert!(!button(sim.world(), ObjRef::List(0, 1)));
        eprintln!("R2 pyramid 14-6 flag 101 before {set}, after true");
    }
    for (set, who, level, pass) in [
        (false, 0, 86, false),
        (false, 1, 84, false),
        (false, 1, 85, true),
        (false, 1, 86, true),
        (true, 1, 85, false),
    ] {
        sim.load_mem(&start);
        sim.session.world.story.set_flag(75, set);
        enter(sim, 8, 17, 220, 280);
        let w = &mut sim.session.world;
        for i in 0..=1 {
            assert_eq!(button(w, ObjRef::List(0, i)), !set, "ship {i}");
        }
        w.story.current = who;
        let cs = &mut w.story.chars[who as usize];
        cs.flags |= 1;
        cs.form = w.data.chars.iter().find(|c| c.index == who).unwrap().form;
        cs.rec.level = level;
        cs.rec.xp = w.data.curve().at(level).unwrap();
        cs.rec.hp = cs.rec.max_hp;
        let i = w.player_idx(0).unwrap();
        let mut p = field::make_player(w, 0, who);
        p.a.x = 220 << 8;
        p.a.y = 280 << 8;
        *w.pl(i) = p;
        let seen = sim.host().started.len();
        for _ in 0..80 {
            advance(sim, UP, 1);
            if feet(sim).1 <= 245 || sim.host().started[seen..].iter().any(|(_, s)| s == "s324") {
                break;
            }
        }
        advance(sim, 0, 4);
        settle(sim);
        assert_eq!(
            sim.host().started[seen..].iter().any(|(_, s)| s == "s324"),
            !set,
            "ship slot {who} level {level}, position {:?}",
            feet(sim)
        );
        assert_eq!(sim.world().story.flag(154), pass);
        if pass {
            advance(sim, DOWN, 16);
            settle(sim);
            assert!(!sim.world().story.flag(154));
            assert!(sim.world().story.flag(155));
        }
        eprintln!("R2 ship 8-17 flag 75 {set}, slot {who} level {level}, raised {pass}");
    }
    sim.load_mem(&start);
    enter(sim, 4, 22, 116, 144);
    advance(sim, UP, 23);
    assert!(button(sim.world(), ObjRef::List(0, 0)));
    press(sim, A);
    advance(sim, 0, 60);
    assert!(
        matches!(sim.world().menu.stack.last(), Some(menu::Screen::MapScreen(s))
                     if s.page == menu::mapscreen::MapPage::Database),
        "computer did not open at {:?}",
        feet(sim)
    );
    press(sim, B);
    advance(sim, 0, 100);
    assert!(!menu::active(sim.world()));
    eprintln!("R2 computer 4-22 facing up opens and closes the database");
    sim.load_mem(&start);
}

fn pyramid_departure(sim: &mut StorySim) {
    let start = sim.save_mem();
    for suppressed in [false, true] {
        sim.load_mem(&start);
        let s = &mut sim.session.world.story;
        for bit in [128, 149, 166, 167, 175, 176] {
            s.set_flag(bit, true);
        }
        s.set_flag(408, suppressed);
        enter(sim, 14, 1, 152, 216);
        assert_eq!(sim.world().story.flag(408), suppressed);
        press(sim, A);
        settle(sim);
        let map = &sim.world().field.as_ref().unwrap().area;
        assert_eq!((map.world, map.area), (0, 50));
        assert!(!sim.world().story.flag(408), "pyramid visit leaked into flight");
        enter(sim, 10, 1, 256, 96);
        assert!(button(sim.world(), ObjRef::List(0, 4)));
        assert!(!open(sim.world(), 256, 72));
    }
    sim.load_mem(&start);
}

pub(super) fn checkpoint_returns(sim: &mut StorySim, lab: &lab::Lab) {
    let start = sim.save_mem();
    for &gate in GATES {
        sim.load_mem(&start);
        check_gate(sim, gate, Some(lab));
    }
    sim.load_mem(&start);
}

pub(super) fn check(sim: &mut StorySim) {
    layouts::run(sim);
    triggers::run(sim);
    breaks::run(sim);
    paths(sim, "early");
    let start = sim.save_mem();
    training(sim, true);
    sim.load_mem(&start);
    for &gate in GATES {
        check_gate(sim, gate, None);
        sim.load_mem(&start);
    }
    // The unrelated 8-2 level-100 gate may still be closed. In both
    // orders the 20-4 level-175 wall must follow its own completion bit.
    check_gate(sim, (20, 4, 1, 0, 175, 186, &[128, 149, 185]), None);
    sim.load_mem(&start);
    special(sim);
    prerequisites(sim);
    pyramid_departure(sim);
}
