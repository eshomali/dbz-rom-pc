//! Fail each phase from the same earned pre-fight save. Only the outer
//! harness fork is discarded. Death, Continue and the rematch all use input.
use super::*;
use wf_core::{legacy::combat::{phase, stages}, menu::title, player::PState};
use wf_view::buttons::R;

fn approach(sim: &mut Run) {
    sim.fly(0, 0);
    for _ in 0..200 {
        if sim.hud().near { break }
        sim.hold(RIGHT, 1);
    }
    assert!(sim.hud().near);
    sim.hold(0, 6);
    sim.press(A);
    assert_eq!(sim.hud().panel, Panel::Talk);
}

fn confirm(sim: &mut Run, wait: usize) {
    sim.hold(A, 3);
    sim.hold(0, wait);
}

pub(super) fn retry(sim: &mut Run, goal: &legacy::Step, lab: &lab::Lab) {
    let id = goal.id;
    let start = sim.app.sim.snapshot().unwrap();
    let offset = sim.buttons.len();
    let generation = sim.world().saves.generation;
    assert_eq!(sim.hud().hero, sim.hud().pad);
    confirm(sim, 172);
    confirm(sim, 60);
    let w = sim.world();
    assert_ne!(generation, w.saves.generation, "save at {id}");
    let bytes = w.saves.slot_bytes(0);
    assert_eq!(lab.decode(&lab.encode(&bytes).unwrap()).unwrap(), bytes);
    let saved = w.saves.slot(0).unwrap().clone();
    let prior = &saved.story;
    assert_eq!(prior.current, w.story.current);
    assert_eq!(prior.ledger(), w.story.ledger());
    for lost in 0..stages(id) {
        eprintln!("R5 attempt {id}/{lost}");
        approach(sim);
        let initial = sim.world().story.current;
        sim.press(A);
        sim.ready();
        for n in 0..lost {
            let i = combat::check_spawn(sim.world(), goal, n, initial);
            sim.win_stage(id, n, i);
            sim.settle(id, n);
        }
        let w = sim.world();
        let i = combat::check_spawn(w, goal, lost, initial);
        let foe = w.en_ref(i).ty;
        let leader = w.story.current as usize;
        let p = w.pl_ref(w.player_idx(0).unwrap());
        let (hp, ep, xp, form) = (p.rec.hp, p.rec.ep, p.rec.xp, p.form);
        let damage = w.stats.damage_taken;
        let mut guard = 0;
        let mut ticks = 0;
        // Hold a guard, then release it and take the loss. If separated,
        // close the distance using movement alone.
        // The first spar pays fractional damage. Even with no healing it
        // takes over 64,000 ticks for a 45 HP fighter to go down.
        for frame in 0..160000 {
            let w = sim.world();
            if w.story.chars[leader].rec.hp <= 0 { break }
            let dir = if frame < 130 {
                R
            } else if frame < 2400 || frame % 600 < 480 {
                0
            } else {
                let a = &w.en_ref(i).a;
                let (x, y) = sim.hud().hero;
                let (dx, dy) = ((a.x >> 8) - x, (a.y >> 8) - y);
                if dy.abs() > 3 {
                    if dy < 0 { UP } else { DOWN }
                } else if dx < 0 { LEFT } else { RIGHT }
            };
            let pl = w.pl_ref(w.player_idx(0).unwrap());
            guard += usize::from(pl.state == PState::Block);
            sim.hold(dir, 1);
            ticks += 1;
        }
        let w = sim.world();
        assert_eq!(w.story.chars[leader].rec.hp, 0, "no KO at {id}/{lost}");
        assert!(!sim.hud().won);
        assert_eq!(w.saves.slot_bytes(0), bytes);
        assert_eq!(prior.ledger().unwrap().rewards, w.story.ledger().unwrap().rewards);
        let hits = w.stats.damage_taken - damage;
        let death_at = sim.buttons.len();
        sim.hold(0, 520);
        confirm(sim, 390);
        assert!(title::on_title(sim.world()), "death screen {id}/{lost}");
        confirm(sim, 70);
        confirm(sim, 60);
        confirm(sim, 155);
        let w = sim.world();
        let s = &w.story;
        let h = sim.hud();
        assert_eq!(h.goal.map(|g| g.id), Some(id));
        assert_eq!(h.hero, (saved.x, saved.y));
        assert_eq!(h.panel, Panel::Closed);
        assert!(legacy::safe(s) && !h.won && !h.combat);
        assert_eq!(phase(s), 0);
        assert_eq!(s.current, prior.current);
        assert_eq!(s.ledger(), prior.ledger());
        assert_eq!(s.zenie, prior.zenie);
        assert_eq!(s.equipment, prior.equipment);
        assert_eq!(s.supplies, prior.supplies);
        eprintln!("R6 recovery {id}/{lost} ticks {}", sim.buttons.len() - death_at);
        for (now, then) in s.chars.iter().zip(&prior.chars) {
            assert_eq!(now.rec, then.rec, "fighter after Continue {id}/{lost}");
            assert_eq!(now.form, then.form, "form after Continue {id}/{lost}");
            assert_eq!(now.equip, then.equip);
        }
        eprintln!("R5 continue {id}/{lost} leader={leader} form={form} foe={foe} hp={hp} ep={ep} xp={xp} damage={hits} guard={guard} ticks={ticks} loaded={} zenie={}", s.current, s.zenie);
    }
    approach(sim);
    sim.fight(goal, lab);
    let s = &sim.world().story;
    eprintln!("R5 rematch {id} leader={} zenie={}", s.current, s.zenie);
    assert!(sim.app.sim.restore(&start));
    sim.buttons.truncate(offset);
}
