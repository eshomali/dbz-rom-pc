//! Observe the real playthrough. Only the disposable copies below have their
//! facing, position and animation set directly to probe contact and recovery.
use super::*;
use wf_core::{content::AnimRef, enemy, view};
use wf_view::{FrameSel, RenderView};
mod menus;

fn record(w: &World, goal: &legacy::Step, role: &str, sheet: i32, frame: u16, form: Option<i32>) {
    let record = serde_json::json!({
        "goal":goal.id, "room":w.field.as_ref().unwrap().area.area, "stage":legacy::combat::phase(&w.story) + 1,
        "role":role, "sheet":sheet, "frame":frame, "form":form, "era":w.data.sprite(900).is_some(),
        "probe":false
    });
    eprintln!("R4 draw {record}");
}

fn drawn(w: &World, entity: usize, sprite: i32) -> u16 {
    let mut screen = RenderView::default();
    view::render_view(w, &mut screen);
    let path = format!("sprites/{}", w.data.sprite(sprite).unwrap().id);
    screen
        .sprites
        .iter()
        .find_map(|s| match s.frame {
            FrameSel::Frame { index, .. } if s.entity == w.ents[entity].id && s.sheet == path => {
                Some(index)
            }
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
    let mut actual = w
        .ents
        .iter()
        .enumerate()
        .filter_map(|(i, e)| match &e.body {
            wf_core::world::Body::Npc(n) if !e.removed => Some((i, n)),
            _ => None,
        });
    let marker = |q: &legacy::Step| {
        if w.data.sprite(legacy::art::FIRST_PLAYER).is_some() {
            legacy::art::icon(
                q,
                w.data.sprite(1254).is_some(),
                w.data.sprite(1000).is_some(),
            )
        } else {
            q.icon
        }
    };
    if let Some(q) = h
        .goal
        .filter(|q| q.room == h.room && !h.combat && !h.won && marker(q) != 0)
    {
        let sheet = marker(q);
        let (i, n) = actual
            .next()
            .unwrap_or_else(|| panic!("missing marker {}", q.id));
        assert_eq!(n.a.sprite, Some(sheet), "wrong actor {}", q.id);
        assert_eq!(Some((n.a.x >> 8, n.a.y >> 8)), h.at, "misplaced {}", q.id);
        assert!(actual.next().is_none(), "extra actor {}", q.id);
        if render {
            record(w, q, "marker", sheet, drawn(w, i, sheet), None);
        }
        return sheet;
    }
    assert!(actual.next().is_none(), "stale actor in room {}", h.room);
    0
}

pub(super) fn approach(w: &World, goal: &legacy::Step) {
    menus::verify(w, goal);
    let i = w.player_idx(0).unwrap();
    let player = w.pl_ref(i);
    let enabled = w.data.sprite(900).is_some();
    let original = player.a.sprite.unwrap();
    let sheet = legacy::art::resolve(w, &w.story, player.form).unwrap_or(original);
    record(
        w,
        goal,
        "body",
        sheet,
        drawn(w, i, sheet),
        Some(player.form),
    );
    if matches!(
        goal.id,
        "i.gregory" | "i.swap" | "ii.training" | "ii.pass" | "ii.perfect"
    ) && legacy::art::resolve(w, &w.story, player.form).is_some()
    {
        turn(w, i, sheet, goal.id);
    }
    if matches!(player.form, 55 | 56) {
        assert!(
            matches!(sheet, 828 | 912..=918),
            "Kid Trunks in {}",
            goal.id
        );
    }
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
        "ii.road" | "ii.parts" if player.form == 10 => assert_eq!(sheet, 901),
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

fn turn(world: &World, i: usize, sheet: i32, id: &str) {
    let mut w = world.clone();
    for dir in 0..4 {
        for raw in [1, 2, 3, 5, 6, 7, 8, 10, 15, 20] {
            let source = world
                .data
                .sprite(world.pl_ref(i).a.sprite.unwrap())
                .unwrap();
            let Some(anim) = source.anim_raw(raw) else {
                continue;
            };
            for frame in 0..anim.steps(dir).len() {
                let p = w.pl(i);
                p.a.facing = dir;
                p.ap.raw = raw;
                p.ap.frame = frame as i32;
                let cel = drawn(&w, i, sheet);
                if sheet == 1053 && (5..=7).contains(&raw) && frame <= 2 {
                    let sp = w.data.sprite(sheet).unwrap();
                    let swing = frame != 0;
                    let track = sp.anim_raw(if swing { 5 } else { 1 }).unwrap();
                    assert_eq!(cel, track.steps(dir)[frame.saturating_sub(1)].frame);
                    let mut view = RenderView::default();
                    view::render_view(&w, &mut view);
                    let halo = view
                        .sprites
                        .iter()
                        .find(|s| s.entity == w.ents[i].id && s.sheet == "effects/halo")
                        .unwrap_or_else(|| panic!("missing halo at {dir}/{raw}/{frame}"));
                    let a = &w.pl_ref(i).a;
                    let dy = if !swing {
                        -45
                    } else if dir < 2 {
                        -37
                    } else {
                        -31
                    };
                    assert_eq!((halo.x, halo.y), (a.px(), a.py() + a.z + dy));
                }
            }
        }
    }
    eprintln!("R4 turn {id} sheet {sheet} x 4");
}

pub(super) fn first_draw(w: &World) -> Option<i32> {
    let i = w.player_idx(0)?;
    let p = w.pl_ref(i);
    if p.gone || p.a.alpha <= 0 || w.field.as_ref()?.area.world != wf_core::lab::WORLD {
        return None;
    }
    let sheet = legacy::art::resolve(w, &w.story, p.form).or(p.a.sprite)?;
    let mut view = RenderView::default();
    view::render_view(w, &mut view);
    if !view
        .sprites
        .iter()
        .any(|s| s.entity == w.ents[i].id && s.sheet.starts_with("sprites/"))
    {
        return None;
    }
    drawn(w, i, sheet);
    Some(sheet)
}

// Observe naturally chosen combat animations on the no-input test branch.
// A direction may change during a move, so match the current step to its actual sheet.
pub(super) fn cue(
    w: &World,
    i: usize,
    id: &str,
    n: usize,
    seen: &mut std::collections::BTreeSet<i32>,
) {
    let e = w.en_ref(i);
    let Some(sheet) = e.a.sprite.filter(|&s| s >= 1000) else {
        return;
    };
    let sp = w.data.sprite(sheet).unwrap();
    if sp.anim_raw(23).is_none() {
        return;
    }
    let Some((frame, _, _)) = view::actor_cel(w, i) else {
        return;
    };
    for raw in [23, 24, 25, 5, 8] {
        let dir = e.a.facing;
        if sp
            .anim_raw(raw)
            .unwrap()
            .steps(dir)
            .iter()
            .any(|s| s.frame == frame)
            && seen.insert(raw)
        {
            assert_eq!(drawn(w, i, sheet), frame, "{id}");
            let (x, y) = enemy::hand_point(w, i);
            eprintln!(
                "R4 cue {}",
                serde_json::json!({
                    "goal":id,"stage":n+1,"sheet":sheet,"frame":frame,"raw":raw,"dir":dir,
                    "hand":[x-e.a.px(),y-e.a.py()]
                })
            );
        }
    }
}

pub(super) fn fight(world: &World, goal: &legacy::Step) {
    let i = world.live_enemies()[0];
    let opponent = world.en_ref(i);
    let sprite = opponent.a.sprite.unwrap();
    let source = world.data.sprite(sprite).unwrap().index;
    record(
        world,
        goal,
        "opponent",
        source,
        drawn(world, i, sprite),
        None,
    );
    if world.data.sprite(900).is_none() {
        return;
    }
    if goal.id == "ii.spar" && world.data.sprite(1254).is_some() {
        assert_eq!(sprite, 1254);
    }
    assert_ne!(sprite, 168, "late soldier in {}", goal.id);
    assert!(
        opponent.punch_anims(&world.data) > 0,
        "missing attack in {}",
        goal.id
    );
    assert_eq!(world.data.enemy(opponent.ty).unwrap().sprite, Some(sprite));
    let sp = world.data.sprite(sprite).unwrap();
    let player = world.player_idx(0).unwrap();
    for dir in 0..4 {
        let mut w = world.clone();
        // Isolate the requested animation from a live KiBlast or HeavyStrike
        // instruction in the copied AI. The unmodified branch is observed by cue().
        w.en(i).ai.stack.clear();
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
        if sprite >= 1000 && sp.anim_raw(23).is_some() {
            enemy::set_anim(&mut w, i, &[AnimRef::N(7)], true, Some(true));
            let guard = sp.anim_raw(8).unwrap().steps(dir)[0].frame;
            assert_eq!(drawn(&w, i, sprite), guard, "guard {}", goal.id);
            let a = &w.en_ref(i).a;
            let (x, y) = (a.px(), a.py());
            let (hx, hy) = enemy::hand_point(&w, i);
            let b = a.body_box();
            eprintln!(
                "R4 contact {}",
                serde_json::json!({
                    "goal":goal.id,"stage":legacy::combat::phase(&world.story)+1,"sheet":sprite,
                    "dir":dir,"guard":guard,"hand":[hx-x,hy-y],
                    "body":[b.x0-x,b.y0-y,b.x1-x,b.y1-y],
                    "strike":[rect.x0-x,rect.y0-y,rect.x1-x,rect.y1-y]
                })
            );
        }
        enemy::set_anim(&mut w, i, &[AnimRef::N(4)], true, Some(false));
        let steps = sp.anim_raw(5).unwrap().steps(dir);
        assert_eq!(w.en_ref(i).ea.pos.raw, 5, "{}", goal.id);
        assert_eq!(drawn(&w, i, sprite), steps[0].frame, "{}", goal.id);
        let mut ticks = 0;
        while w.en_ref(i).ea.pos.raw == 5 && ticks < 64 {
            if sprite >= 1000 {
                let index = w.en_ref(i).ea.pos.frame as usize;
                assert_eq!(
                    drawn(&w, i, sprite),
                    steps[index].frame,
                    "strike {}",
                    goal.id
                );
            }
            enemy::tick_anim(&mut w, i);
            ticks += 1;
        }
        assert_eq!(
            w.en_ref(i).ea.pos.raw,
            1,
            "{} failed to return to idle",
            goal.id
        );
        if sprite >= 1000 {
            assert_eq!(ticks, 16, "{} attack length", goal.id);
            assert_eq!(
                drawn(&w, i, sprite),
                sp.anim_raw(1).unwrap().steps(dir)[0].frame,
                "idle {}",
                goal.id
            );
        }
    }
    eprintln!("contact {} sheet {} x 4", goal.id, sprite);
}
