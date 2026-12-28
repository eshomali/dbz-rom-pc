//! Observe the real playthrough. Only the disposable copies below have their
//! facing, position and animation set directly to probe contact and recovery.
use super::*;
use wf_core::{content::AnimRef, enemy, view};
use wf_view::{FrameSel, RenderView};

fn drawn(w: &World, entity: usize, sprite: i32) -> u16 {
    let mut screen = RenderView::default();
    view::render_view(w, &mut screen);
    let path = format!("sprites/{}", w.data.sprite(sprite).unwrap().id);
    screen
        .sprites
        .iter()
        .find_map(|s| match s.frame {
            FrameSel::Frame { index, .. } if s.entity == w.ents[entity].id && s.sheet == path => Some(index),
            _ => None,
        })
        .unwrap_or_else(|| {
            panic!(
                "Missing {path} for entity {} in {:?}",
                w.ents[entity].id,
                screen.sprites.iter().map(|s| &s.sheet).collect::<Vec<_>>()
            )
        })
}

// A prior objective's actor must leave even on a same-room handoff.
// Compare the live field entities, not just the marker in the saved ledger.
pub(super) fn actors(w: &World, render: bool) -> i32 {
    let Some(h) = legacy::hud(w) else { return 0 };
    let mut actual = w.ents.iter().enumerate().filter_map(|(i, e)| match &e.body {
        wf_core::world::Body::Npc(n) if !e.removed => Some((i, n)),
        _ => None,
    });
    if let Some(q) = h.goal.filter(|q| q.room == h.room && !h.combat && !h.won && q.icon != 0) {
        let sheet = if w.data.sprite(legacy::art::FIRST_PLAYER).is_some() {
            legacy::art::icon(q)
        } else {
            q.icon
        };
        let (i, n) = actual.next().unwrap_or_else(|| panic!("missing marker {}", q.id));
        assert_eq!(n.a.sprite, Some(sheet), "wrong actor {}", q.id);
        assert_eq!(Some((n.a.x >> 8, n.a.y >> 8)), h.at, "misplaced {}", q.id);
        assert!(actual.next().is_none(), "extra actor {}", q.id);
        if render { drawn(w, i, sheet); }
        return sheet;
    }
    assert!(actual.next().is_none(), "stale actor in room {}", h.room);
    0
}

pub(super) fn approach(w: &World, goal: &legacy::Step) {
    let i = w.player_idx(0).unwrap();
    let player = w.pl_ref(i);
    let enabled = w.data.sprite(900).is_some();
    let original = player.a.sprite.unwrap();
    let sheet = if enabled {
        legacy::art::look(&w.story, player.form).unwrap_or(original)
    } else {
        original
    };
    drawn(w, i, sheet);
    if !enabled {
        return;
    }
    match goal.id {
        "i.gregory" => assert_eq!(sheet, 1053),
        "i.swap" | "i.restore" => assert_eq!(sheet, 1046),
        "i.beam" | "i.refuge" => assert_eq!(sheet, original),
        "ii.training" | "ii.spar" | "ii.pepper" => assert_eq!(sheet, 918),
        "ii.scout" => assert!(matches!(sheet, 912 | 917)),
        "ii.dream" => assert_eq!(sheet, 903),
        "ii.perfect" => assert!(matches!(sheet, 913 | 914)),
        "ii.second.chamber" => assert_eq!(sheet, 902),
        "ii.juniors" => assert!(matches!(sheet, 900 | 905)),
        "ii.fall" => assert_eq!(sheet, 904),
        "ii.future.18" => assert!(matches!(sheet, 912 | 917)),
        _ => {}
    }
    if sheet >= 900 {
        eprintln!("body {} form {} sheet {}", goal.id, player.form, sheet);
    }
}

pub(super) fn fight(world: &World, goal: &legacy::Step) {
    if world.data.sprite(900).is_none() {
        return;
    }
    let i = world.live_enemies()[0];
    let opponent = world.en_ref(i);
    let sprite = opponent.a.sprite.unwrap();
    assert_ne!(sprite, 168, "late soldier in {}", goal.id);
    assert!(opponent.punch_anims(&world.data) > 0, "missing attack in {}", goal.id);
    assert_eq!(world.data.enemy(opponent.ty).unwrap().sprite, Some(sprite));
    let sp = world.data.sprite(sprite).unwrap();
    let player = world.player_idx(0).unwrap();
    for dir in 0..4 {
        let mut w = world.clone();
        w.en(i).a.facing = dir;
        let (cx, cy) = w.en_ref(i).a.center();
        let (px, py) = w.pl_ref(player).a.center();
        let (dx, dy) = [(0, 1), (0, -1), (-1, 0), (1, 0)][dir as usize];
        let rect = enemy::strike_rect(&mut w, i, false).unwrap();
        for distance in [8, 80] {
            w.pl(player).a.x = world.pl_ref(player).a.x + ((cx - px + distance * dx) << 8);
            w.pl(player).a.y = world.pl_ref(player).a.y + ((cy - py + distance * dy) << 8);
            let b = w.pl_ref(player).a.body_box();
            let touch = rect.x0 < b.x1 && rect.x1 > b.x0 && rect.y0 < b.y1 && rect.y1 > b.y0;
            assert_eq!(touch, distance == 8, "{} facing {dir}", goal.id);
        }
        enemy::set_anim(&mut w, i, &[AnimRef::N(4)], true, Some(false));
        let steps = sp.anim_raw(5).unwrap().steps(dir);
        assert_eq!(w.en_ref(i).ea.pos.raw, 5, "{}", goal.id);
        assert_eq!(drawn(&w, i, sprite), steps[0].frame, "{}", goal.id);
        let mut ticks = 0;
        while w.en_ref(i).ea.pos.raw == 5 && ticks < 64 {
            enemy::tick_anim(&mut w, i);
            ticks += 1;
        }
        assert_eq!(w.en_ref(i).ea.pos.raw, 1, "{} failed to return to idle", goal.id);
        if sprite >= 1000 {
            assert_eq!(ticks, 16, "{} attack length", goal.id);
        }
    }
    eprintln!("contact {} sheet {} x 4", goal.id, sprite);
}
