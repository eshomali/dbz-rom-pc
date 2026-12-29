//! III visual identities. Script checkpoints and isolated battle fixtures
//! have separate goal names. Neither is a claim about an earned playthrough.
use serde_json::json;
use wf_core::{
    battle::{self, BattleConfig, FighterSetup, Phase},
    content::GFX_OFFSET,
    enemy, legacy,
    session::Session,
    view,
    world::World,
};
use wf_view::{FrameSel, RenderView};

/// Isolated fault injection. The caller restores the pre-event snapshot before
/// comparing the regular Classic and Trilogy routes. Both pairs are normally
/// on stage, so normal play skips the missing-partner branches entirely.
pub(super) fn missing_partners(sim: &mut super::StorySim) {
    use wf_core::{field, fieldcontent::Callback, world::Body};
    use wf_view::buttons::A;

    fn npc(w: &World, sprite: i32) -> Option<usize> {
        w.ents
            .iter()
            .position(|e| !e.removed && matches!(&e.body, Body::Npc(n) if n.sprite_id == sprite))
    }
    field::queue_run(
        &mut sim.session.world,
        Callback::Event("s218".into()),
        field::Cause::Menu,
    );
    for (node, event, sprite) in [(15, 502, 269), (69, 501, 123)] {
        let mut absent = None;
        let mut replacement = None;
        for t in 0..20000 {
            super::advance(sim, if t % 4 == 1 { A } else { 0 }, 1);
            let nodes = sim.host().trace_nodes();
            let w = &mut sim.session.world;
            if absent.is_none() && nodes.contains(&(218, node)) && npc(w, 123).is_some() {
                let i = npc(w, sprite).expect("missing original s218 partner");
                absent = Some(w.ents[i].id);
                w.ents[i].removed = true;
                assert!(npc(w, sprite).is_none());
            } else if absent.is_some() && nodes.iter().any(|&(id, _)| id == event) {
                if let Some(i) = npc(w, sprite) {
                    replacement = Some(w.ents[i].id);
                    break;
                }
            }
        }
        assert!(
            absent.is_some() && replacement.is_some(),
            "s{event} did not restore partner {sprite}"
        );
        assert_ne!(replacement, absent);
        eprintln!("R4 staged s{event} restored absent NPC {sprite}: {absent:?} -> {replacement:?}");
    }
}

fn record(w: &World, i: usize, goal: String, role: &str, sheet: i32, form: Option<i32>) -> Option<u16> {
    let mut screen = RenderView::default();
    view::render_view(w, &mut screen);
    let path = format!("sprites/{}", w.data.sprite(sheet).unwrap().id);
    let frame = screen.sprites.iter().find_map(|s| match s.frame {
        FrameSel::Frame { index, .. } if s.entity == w.ents[i].id && s.sheet == path => Some(index),
        _ => None,
    })?;
    let row = json!({
        "goal":goal, "room":w.field.as_ref().map_or(90, |f| f.area.area),
        "world":w.field.as_ref().map_or(0, |f| f.area.world), "stage":1,
        "role":role, "sheet":sheet, "frame":frame, "form":form,
        "era":w.data.sprite(legacy::art::FIRST_PLAYER).is_some(), "probe":true
    });
    eprintln!("R4 draw {row}");
    Some(frame)
}

pub(super) fn scene(w: &World, scene: u16) {
    let Some(i) = w.player_idx(0) else { return };
    let p = w.pl_ref(i);
    let Some(sheet) = p.a.sprite else { return };
    if record(w, i, format!("iii.scene.{scene}"), "scene", sheet, Some(p.form)).is_none() {
        // Scene changes may end during an offstage or hidden animation.
        return;
    }
    if w.story.current == 3 {
        assert!((21..=25).contains(&p.form));
        assert!((260..=262).contains(&sheet));
    }
    assert!(!matches!(p.form, 55 | 56), "Future Trunks on stage in III scene {scene}");
}

pub(super) fn check(source: &World) {
    let d = &source.data;
    for (id, slot, _, forms, _) in battle::FIGHTERS {
        for &form in *forms {
            let f = d.form(form).unwrap();
            assert_eq!(f.char_, *slot, "wrong slot for form {form}");
            if form == 45 {
                // Its eight different bodies are checked in the Dojo probe.
                assert_eq!((f.gfx, f.portraits), (0, [0; 6]));
                continue;
            }
            let cfg = BattleConfig {
                arena: "dojo".into(),
                players: vec![FighterSetup { fighter: (*id).into(), form, ..Default::default() }],
                phases: vec![],
                ..Default::default()
            };
            let w = battle::create(d.clone(), &cfg);
            let i = w.player_idx(0).unwrap();
            let p = w.pl_ref(i);
            let sheet = f.gfx - GFX_OFFSET;
            assert_eq!((p.form, p.a.sprite), (form, Some(sheet)));
            if (21..=25).contains(&form) {
                let n = (form - 21) as usize;
                assert_eq!(sheet, [260, 261, 262, 260, 261][n]);
                assert_eq!(f.portraits[0] - 8, [129, 132, 133, 129, 132][n]);
            }
            if form == 47 {
                assert_eq!((sheet, f.portraits[0] - 8), (129, 68));
            }
            record(&w, i, format!("iii.form.{form}"), "body", sheet, Some(form)).expect("missing III body");
        }
    }
    hidden_poses(source);
}

fn hidden_poses(source: &World) {
    let d = &source.data;
    for (sheet, blank, raws) in [(141, 0, &[1][..]), (142, 0, &[1, 2][..]), (192, 55, &[19][..])] {
        let sprite = d.sprite(sheet).unwrap();
        for &raw in raws {
            assert!(sprite.anim_raw(raw).is_some());
        }
        for anim in &sprite.anims {
            for step in anim.dirs.iter().flatten() {
                assert_eq!(step.frame == blank, raws.contains(&anim.raw), "blank {sheet} in {}", anim.raw);
            }
        }
    }
    // Type 80 is the placed boss. Its unplaced disguise variant borrows
    // the sheet and starts in a different state. Exercise the reveal too.
    let boss = d.enemy(80).unwrap();
    let disguise = d.enemy(81).unwrap();
    assert_eq!((boss.sprite, boss.ai), (Some(192), 408));
    assert_eq!((disguise.sprite, disguise.ai), (Some(192), 418));
    assert!(disguise.spawns.is_empty());
    let fixture = |ty: i32| Session::new(d.clone(), BattleConfig {
        arena: "dojo".into(),
        players: vec![FighterSetup { level: 200, ..Default::default() }],
        phases: vec![Phase { enemy: format!("t{ty}"), count: 1 }],
        spawn_near: Some(40),
        ..Default::default()
    });
    for (ty, sheet, blank) in [(81, 192, 55), (57, 142, 0)] {
        let mut sim = fixture(ty);
        let id = sim.world.enemies[0];
        let mut hidden = false;
        let mut shown = false;
        let mut reset = false;
        for _ in 0..1200 {
            let w = &sim.world;
            let i = w.find(id).unwrap();
            let Some((frame, _, _)) = view::actor_cel(w, i) else { panic!("missing pose for type {ty}") };
            let goal = if frame == blank && !hidden {
                hidden = true;
                Some(format!("iii.blank.{sheet}.{blank}"))
            } else if hidden && !shown && frame != blank {
                shown = true;
                Some(format!("iii.reveal.{sheet}"))
            } else if shown && frame == blank {
                reset = true;
                Some(format!("iii.reset.{sheet}"))
            } else {
                None
            };
            if let Some(goal) = goal {
                assert_eq!(record(w, i, goal, "opponent", sheet, None), Some(frame));
            }
            if shown && (ty == 81 || reset) {
                break;
            }
            sim.step(&[0]);
        }
        assert!(hidden && shown && (ty == 81 || reset), "incomplete reveal for type {ty}");
    }
    // The strike hand has no active idle draw. Its constructor takes one
    // of two visible tracks immediately, then its owner removes the hand.
    let mut sim = fixture(51);
    let w = &mut sim.world;
    let boss = w.find(w.enemies[0]).unwrap();
    for side in [false, true] {
        let entity = enemy::hand_strike(w, boss, side).unwrap();
        let i = w.find(entity).unwrap();
        let frame = record(w, i, format!("iii.strike.{side}"), "opponent", 141, None).unwrap();
        assert!(if side { (7..=12).contains(&frame) } else { (1..=6).contains(&frame) });
    }
}
