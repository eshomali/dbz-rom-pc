//! Optional charged attacks, branched from active story objectives.
use super::*;

fn start_fight(sim: &mut Run) {
    sim.fly(1, 0);
    sim.fly(0, 0);
    for _ in 0..200 {
        if sim.hud().near {
            break;
        }
        sim.hold(RIGHT, 1);
    }
    assert!(sim.hud().near);
    sim.hold(0, 6);
    sim.press(A);
    assert_eq!(sim.hud().panel, Panel::Talk);
    sim.press(A);
    sim.ready();
    assert!(sim.hud().combat);
}

fn punch(sim: &Run) -> i32 {
    let w = sim.world();
    w.pl_ref(w.player_idx(0).unwrap()).punch_anim
}

fn demonstrate(sim: &mut Run, id: u16) -> i64 {
    let start = sim.app.sim.snapshot().unwrap();
    let offset = sim.buttons.len();
    // Approach the same active opponent with different timings. A hit
    // during wind-up cancels the punch, so require actual release damage.
    let mut releases = 0;
    for wait in [0, 8, 16, 24, 32, 48, 64, 80] {
        for approach in [0, 6, 12, 20, 28, 36, 48, 60, 72] {
            assert!(sim.app.sim.restore(&start));
            sim.buttons.truncate(offset);
            sim.hold(0, wait);
            for _ in 0..approach {
                let w = sim.world();
                let Some(&index) = w.live_enemies().first() else { break };
                let enemy = &w.en_ref(index).a;
                let (x, y) = sim.hud().hero;
                let (dx, dy) = ((enemy.x >> 8) - x, (enemy.y >> 8) - y);
                let dir = if dy.abs() > 4 && dx.abs() < 60 {
                    if dy < 0 { UP } else { DOWN }
                } else if dx < 0 { LEFT } else { RIGHT };
                sim.hold(dir, 1);
            }
            for tick in 0..42 {
                sim.hold(A, 1);
                if punch(sim) == 3 {
                    assert!(tick >= 16);
                    let before = sim.world().stats.damage_dealt;
                    sim.hold(0, 1);
                    if punch(sim) == 4 {
                        releases += 1;
                        for elapsed in 1..=24 {
                            let delta = sim.world().stats.damage_dealt - before;
                            if delta > 0 {
                                let window = match id {
                                    215 => matches!(elapsed, 8 | 16),
                                    216 => matches!(elapsed, 4 | 8 | 12 | 16),
                                    _ => matches!(elapsed, 12 | 16),
                                };
                                assert!(window, "lesson {id} hit at {elapsed}");
                                return delta;
                            }
                            if punch(sim) != 4 {
                                break;
                            }
                            sim.hold(0, 1);
                        }
                    }
                    break;
                }
            }
        }
    }
    panic!("lesson {id} made {releases} releases but none landed");
}

pub(super) fn probe(sim: &mut Run, goal: &legacy::Step, lab: &lab::Lab, route: &str) {
    let (id, slot, index) = match goal.id {
        "ii.nineteen" => (217, 4, 7),
        "ii.gero" => (216, 10, 6),
        "ii.virus" => (215, 1, 5),
        _ => return,
    };
    let start = sim.app.sim.snapshot().unwrap();
    let offset = sim.buttons.len();
    assert_eq!(sim.world().story.current, slot);
    start_fight(sim);
    sim.hold(A, 36);
    assert!(punch(sim) < 3);
    sim.hold(0, 1);
    assert!(punch(sim) < 3);
    assert!(sim.app.sim.restore(&start));
    sim.buttons.truncate(offset);
    sim.fly(1, 0);
    let room = sim.hud().room;
    optional::enter(sim, 5, index, lab);
    sim.press(A);
    optional::drill(sim, id);
    assert_eq!(sim.hud().panel, Panel::Found);
    assert!(!sim.world().story.ledger().unwrap().rewards.contains(&format!("optional.{id}")));
    optional::back(sim, A, room);
    side_paths::reload(sim, lab);
    optional::blocked(sim, 5, index);
    start_fight(sim);
    assert_eq!(sim.world().story.current, slot);
    let delta = demonstrate(sim, id);
    assert!(sim.app.sim.restore(&start));
    sim.buttons.truncate(offset);
    eprintln!("R3 lesson {route} {id} {} slot {slot} saved charged damage {delta}", goal.id);
}
