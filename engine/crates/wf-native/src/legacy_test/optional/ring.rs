use super::*;

fn arena(sim: &Run) -> &World {
    sim.app.sim.as_any().unwrap().downcast_ref::<wf_app::story::StorySim>().unwrap().ring().unwrap()
}

fn fighters(w: &World) -> [(i32, i32, i32); 2] {
    [0, 1].map(|k| {
        let p = w.pl_ref(w.player_idx(k).unwrap());
        (p.a.x >> 8, p.a.y >> 8, p.rec.hp)
    })
}

pub(super) fn win(sim: &mut Run, id: u16) {
    let before = earnings(&sim.world().story);
    sim.press(A | wf_view::buttons::L);
    drill(sim, id);
    assert_eq!(sim.hud().panel, Panel::Closed);
    assert_eq!(earnings(&sim.world().story), before);
    sim.press(A);
    let panel = Panel::Ring { id };
    assert_eq!(sim.hud().panel, panel);
    let mut view = wf_view::RenderView::default();
    sim.app.sim.view(&mut view);
    let w = arena(sim);
    let hero = w.pl_ref(w.player_idx(0).unwrap());
    assert_eq!(hero.form, if id >= 400 { 47 } else { 10 });
    let other = match id {
        212 | 400 => 1356,
        213 | 401 => 1276,
        214 | 402 => 1321,
        403 => w.pl_ref(w.player_idx(1).unwrap()).a.sprite.unwrap(),
        404 => 900,
        _ => unreachable!(),
    };
    for (slot, sheet) in [if id >= 400 { 129 } else { 900 }, other].into_iter().enumerate() {
        let fallback = match sheet { 900 => 753, 1276 => 157, _ => sheet - 500 };
        let path = format!("sprites/{}", w.data.sprite(sheet).or_else(|| w.data.sprite(fallback)).unwrap().id);
        assert!(view.sprites.iter().any(|s| s.entity == w.players[slot] && s.sheet == path), "missing {id}/{path}");
    }
    let start = sim.app.sim.snapshot().unwrap();
    let hash = sim.app.sim.state_hash();
    let at = sim.buttons.len();
    eprintln!("Journal bout {id} frame {at}: {:?}", fighters(w));
    sim.hold(LEFT, 12);
    sim.press(SELECT);
    assert_eq!(sim.hud().panel, Panel::Closed);
    assert_eq!(earnings(&sim.world().story), before);
    let abandoned = sim.app.sim.state_hash();
    assert!(!sim.app.sim.restore(&start[..start.len() - 20]));
    assert_eq!(sim.app.sim.state_hash(), abandoned);
    assert!(sim.app.sim.restore(&start));
    assert_eq!(sim.app.sim.state_hash(), hash);
    sim.buttons.truncate(at);
    if matches!(id, 212 | 400) {
        for _ in 0..3600 {
            if sim.hud().panel != panel { break; }
            sim.hold(0, 1);
        }
        assert_eq!(sim.hud().panel, Panel::Retry);
        assert_eq!(earnings(&sim.world().story), before);
        eprintln!("Journal retry {id} after {}", sim.buttons.len() - at);
        sim.press(A);
        assert_eq!(sim.hud().panel, panel);
    }
    let begin = sim.buttons.len();
    for t in 0..3600 {
        if sim.hud().panel != panel { break; }
        let [(x, y, _), (u, v, _)] = fighters(arena(sim));
        let key = if (v - y).abs() > 5 {
            if v < y { UP } else { DOWN }
        } else {
            let dir = if u < x { LEFT } else { RIGHT };
            if (x - u).abs() <= 22 && t % 6 == 0 { dir | A } else { dir }
        };
        sim.hold(key, 1);
    }
    eprintln!("Journal win {id} start {begin} ticks {}", sim.buttons.len() - begin);
    assert_eq!(sim.hud().panel, Panel::Found, "{id}");
    sim.hold(0, 5);
    assert_eq!(earnings(&sim.world().story), before);
}
