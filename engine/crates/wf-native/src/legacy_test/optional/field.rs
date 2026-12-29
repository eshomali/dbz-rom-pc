//! Exercise real guest trips in the campaign, and inspect each composed stop.
//! The separate normal-map branches are staged just outside interaction range.
use super::*;
use wf_core::{
    input::{L, R},
    legacy::{contacts, excursion, optional},
};

pub(super) fn check(sim: &mut Run, id: u16) {
    if !contacts::physical(id) {
        return;
    }
    let c = contacts::near(sim.world(), &sim.hud()).unwrap();
    assert_eq!(c.id, id);
    sim.app.sim.view(&mut sim.app.view);
    sim.app.render(0, 240, 160);
    if matches!(id, 302 | 303 | 305 | 306) {
        // The rim of the trophy is painted above the base scene.
        let view = &sim.app.renderer;
        let (vx, vy, _, _) = view.origin;
        let x = (c.at.0 + 7 - vx) as usize;
        let y = (c.at.1 - 14 - vy) as usize;
        assert_eq!(view.fb[(y - 7) * view.w + x], 0xffffd158, "trophy {id} rim");
        assert_eq!(
            view.fb[(y - 5) * view.w + x - 3],
            0xfffffcf0,
            "trophy {id} highlight"
        );
        assert_eq!(
            view.fb[(y + 5) * view.w + x],
            0xffffd158,
            "trophy {id} foot"
        );
    } else {
        let sprite = sim
            .app
            .view
            .sprites
            .iter()
            .find(|s| s.entity == c.entity())
            .unwrap_or_else(|| panic!("missing physical actor {id}"));
        assert_eq!(sprite.sheet.starts_with("sprites/"), contacts::talk(id));
    }
    eprintln!("R7 physical {id} at {:?} frame {}", c.at, sim.buttons.len());
}

fn walk(sim: &mut Run, point: (i32, i32)) -> bool {
    let Some(path) = travel::ground::path(sim.world(), sim.hud().hero, point) else {
        return false;
    };
    for (x, y) in path {
        let mut budget = 1200;
        loop {
            let (u, v) = sim.hud().hero;
            let (a, b) = (x - u, y - v);
            if a.abs().max(b.abs()) <= 1 {
                break;
            }
            if budget == 0 {
                return false;
            }
            budget -= 1;
            let key = if a.abs() > 1 {
                if a > 0 {
                    RIGHT
                } else {
                    LEFT
                }
            } else if b > 0 {
                DOWN
            } else {
                UP
            };
            sim.hold(key | L, 1);
        }
    }
    sim.hold(0, 5);
    true
}

fn fish_trade(sim: &mut Run, lab: &lab::Lab) {
    use legacy::forage::{fish, stock, Note, TOWER, TRADE};
    let visit = |sim: &mut Run, area| {
        let room = legacy::second::AREAS
            .iter()
            .position(|a| a.0 == area)
            .unwrap()
            + legacy::NAMES.len();
        sim.fly(3, room);
        assert_eq!(sim.hud().room, room);
    };
    let exchange = |sim: &mut Run, expected| {
        visit(sim, 265);
        assert!(walk(sim, TOWER), "tower approach {:?}", sim.hud().hero);
        sim.press(R | B);
        assert_eq!(
            sim.hud().panel,
            Panel::Satchel {
                choice: TRADE,
                note: Note::Ready
            }
        );
        sim.press(A);
        assert_eq!(
            sim.hud().panel,
            Panel::Satchel {
                choice: TRADE,
                note: expected
            }
        );
        sim.press(B);
    };
    assert_eq!(fish(&sim.world().story), 0);
    let beans = stock(&sim.world().story).1;
    exchange(sim, Note::NeedFish);
    for n in 0..4 {
        visit(sim, 229);
        let positions = legacy::field_opponents(&sim.world().data);
        'find: for row in positions
            .iter()
            .filter(|r| r[0] == 2 && r[1] == 229 && r[2] < 3)
        {
            for (u, v) in [(-40, 0), (40, 0), (0, 40), (0, -40), (-32, 24), (32, -24)] {
                if !walk(sim, (row[4] as i32 + u, row[5] as i32 + v)) {
                    continue;
                }
                sim.hold(RIGHT, 2);
                if !sim.world().live_enemies().is_empty() {
                    break 'find;
                }
            }
        }
        assert!(!sim.world().live_enemies().is_empty(), "ice shelf patrol");
        for frame in 0..900 {
            let Some(&i) = sim.world().live_enemies().first() else {
                break;
            };
            let a = sim.world().actor(i).unwrap();
            let (x, y) = sim.hud().hero;
            let dx = (a.x >> 8) - x;
            let dy = (a.y >> 8) - y;
            let mut key = if dy.abs() > 7 {
                if dy > 0 {
                    DOWN
                } else {
                    UP
                }
            } else if dx > 0 {
                RIGHT
            } else {
                LEFT
            };
            if frame % 9 < 3 && dx.abs().max(dy.abs()) <= 32 {
                key |= A;
            }
            sim.hold(key, 1);
        }
        sim.hold(0, 120);
        assert!(sim.world().live_enemies().is_empty(), "patrol survived");
        assert_eq!(fish(&sim.world().story), (n + 1).min(3));
        if n == 1 {
            exchange(sim, Note::NeedFish);
            reload(sim, lab);
            assert_eq!(fish(&sim.world().story), 2);
        }
    }
    if beans == 3 {
        exchange(sim, Note::Full);
        assert_eq!(fish(&sim.world().story), 3);
    } else {
        exchange(sim, Note::Traded);
        reload(sim, lab);
        assert_eq!(fish(&sim.world().story), 0);
        assert_eq!(stock(&sim.world().story).1, beans + 1);
        exchange(sim, Note::NeedFish);
    }
    eprintln!("R7 four patrol victories and tower exchange, starting beans {beans}");
}

pub(super) fn lobby(sim: &mut Run, lab: &lab::Lab) {
    // A real trip from the postgame, kept separate so the Journal can still
    // exercise the same pickup from the same earned state.
    let snapshot = sim.app.sim.snapshot().unwrap();
    let offset = sim.buttons.len();
    let index = legacy::second::AREAS
        .iter()
        .position(|a| a.0 == 145)
        .unwrap()
        + legacy::NAMES.len();
    sim.fly(3, index);
    assert_eq!(sim.hud().room, index);
    let c = contacts::visible(sim.world(), &sim.hud())
        .into_iter()
        .find(|c| c.id == 211)
        .unwrap();
    assert!(
        walk(sim, c.at),
        "cannot reach lobby from {:?}",
        sim.hud().pad
    );
    sim.press(L | B);
    assert_eq!(sim.hud().panel, Panel::Contact { index: c.index });
    sim.press(B);
    assert_eq!(journal(&sim.world().story, 1, 0).locked, None);
    sim.press(L | B);
    sim.press(A);
    assert_eq!(journal(&sim.world().story, 1, 0).locked, Some("Complete"));
    assert!(contacts::near(sim.world(), &sim.hud()).is_none());
    blocked(sim, 1, 0);
    fish_trade(sim, lab);
    eprintln!(
        "R7 on foot 211 from lobby pad in {} frames",
        sim.buttons.len() - offset
    );
    assert!(sim.app.sim.restore(&snapshot));
    sim.buttons.truncate(offset);
}

pub(super) fn explore(sim: &mut Run, id: u16, post: bool) {
    let room = sim.hud().room;
    let before = earnings(&sim.world().story);
    let lead = sim.world().story.current;
    let generation = sim.world().saves.generation;
    let routes = excursion::destinations(&sim.world().story);
    assert!(!routes.is_empty());
    let level = optional::guest_level(&sim.world().story);
    assert_eq!(level, if id == 400 { 40 } else { 50 });
    select(sim, 3, 4);
    sim.press(R | A);
    let count = if post && level == 40 { routes.len() } else { 1 };
    let mut steps = 0;
    for (index, &(target, _)) in routes.iter().take(count).enumerate() {
        if index > 0 {
            sim.press(SELECT);
            sim.press(DOWN);
        }
        assert_eq!(sim.hud().panel, Panel::GuestMap { index });
        sim.press(A);
        sim.ready();
        assert_eq!(sim.hud().room, target);
        assert_eq!(sim.hud().panel, Panel::Guest);
        assert!(optional::is_guest(sim.world()));
        let start = sim.hud().hero;
        for key in [RIGHT, DOWN, LEFT, UP] {
            sim.hold(key, 6);
            if start != sim.hud().hero {
                steps += 1;
                break;
            }
        }
        sim.hold(0, 4);
        sim.app.sim.view(&mut sim.app.view);
        let entity = sim.world().players[0];
        let sheet = format!("sprites/{}", sim.world().data.sprite(129).unwrap().id);
        assert!(
            sim.app
                .view
                .sprites
                .iter()
                .any(|s| s.entity == entity && s.sheet == sheet),
            "guest body missing in {target}"
        );
    }
    assert_eq!(steps, count);
    back(sim, B, room);
    assert!(!optional::is_guest(sim.world()));
    assert_eq!(before, earnings(&sim.world().story));
    assert_eq!(lead, sim.world().story.current);
    assert_eq!(generation, sim.world().saves.generation);
    if post {
        let city_path = [((248, 496), 167), ((556, 732), 169), ((432, 1008), 169)];
        if level == 50 {
            // Let the regular party operate the switch first. The guest
            // still needs his own marker and working finale at this wall.
            let pad = routes.iter().find(|p| p.1 == "City Hall").unwrap().0;
            assert!(!eras::has(&sim.world().story, "ii.field.67"));
            sim.fly(3, pad);
            for (at, target) in city_path {
                assert!(walk(sim, at), "party approach {at:?}");
                sim.press(R | A);
                sim.ready();
                assert_eq!(sim.hud().room, target);
            }
            assert!(eras::has(&sim.world().story, "ii.field.67"));
            sim.fly(3, room);
            assert_eq!(before, earnings(&sim.world().story));
            eprintln!("R7 party opened city wall before guest");
        }
        select(sim, 3, 4);
        sim.press(R | A);
        let city = routes
            .iter()
            .position(|&(_, label)| label == "City Hall")
            .unwrap();
        for _ in 0..city {
            sim.press(DOWN);
        }
        sim.press(A);
        sim.ready();
        for (at, target) in city_path {
            assert!(
                walk(sim, at),
                "guest blocked at {:?} going to {at:?}",
                sim.hud().hero
            );
            if at == (432, 1008) && level == 50 {
                assert!(legacy::travel::markers(sim.world(), &sim.hud())
                    .any(|m| m.hint.as_deref() == Some("X  City finale")));
            }
            sim.press(A);
            sim.ready();
            if at == (432, 1008) && level == 50 {
                assert_eq!(outing(&sim.world().story, sim.hud().room).id, 196);
            } else {
                assert_eq!(sim.hud().room, target);
                assert_eq!(sim.hud().panel, Panel::Guest);
            }
        }
        back(sim, B, room);
        assert_eq!(before, earnings(&sim.world().story));
        eprintln!("R7 guest walked city gate at {level}");
    }
    select(sim, 3, 4);
    sim.press(R | A);
    sim.press(A);
    sim.ready();
    sim.press(R | A);
    sim.ready();
    assert_eq!(outing(&sim.world().story, sim.hud().room).id, id);
    back(sim, B, room);
    assert_eq!(before, earnings(&sim.world().story));
    eprintln!("R7 guest walked {steps} destinations Lv {level} linked {id} post {post}");
}
