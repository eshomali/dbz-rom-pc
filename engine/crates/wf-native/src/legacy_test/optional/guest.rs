//! The Journal controls a borrowed body and a separate level. Balanced
//! Dojo picks instead have real fighters, eight sharing a sprite-less form.
use super::{legacy, outing, Run, World};
use serde_json::json;
use wf_app::{wf_content::image, wf_render::font};
use wf_core::{legacy::optional, menu::link::chars::ROSTER};
use wf_net::{dojo, game::Game};
use wf_view::{FrameSel, RenderView};

fn body(w: &World, screen: &RenderView, slot: usize, sheet: i32) -> u16 {
    let entity = w.players[slot];
    let path = format!("sprites/{}", w.data.sprite(sheet).unwrap().id);
    let mut frames = screen.sprites.iter().filter_map(|s| {
        if s.entity != entity || !s.sheet.starts_with("sprites/") {
            return None;
        }
        assert_eq!(s.sheet, path);
        match s.frame {
            FrameSel::Frame { index, .. } => Some(index),
            _ => panic!("missing body frame for {sheet}"),
        }
    });
    let frame = frames.next().unwrap_or_else(|| panic!("{path} was not drawn"));
    assert!(frames.next().is_none(), "two bodies for {path}");
    frame
}

/// Check the composed portrait and level pixels as well as the body in the
/// presenter's draw list. The leader's own bars and halo must stay hidden.
pub(super) fn circuit(sim: &mut Run, id: u16, post: bool) {
    sim.app.sim.view(&mut sim.app.view);
    sim.app.render(0, 240, 160);
    let w = sim.world();
    let view = &sim.app.view;
    let rendered = &sim.app.renderer;
    let item = outing(&w.story, sim.hud().room);
    let level = if id == 196 { 50 } else { 40 + (id - 400) * 2 };
    assert_eq!(item.map, if id == 196 { 67 } else { 175 });
    assert_eq!(item.progress, format!("Hercule Lv {level}"));
    assert!(optional::is_guest(w));
    assert!(view.hud[0].hidden);
    assert!(!view.sprites.iter().any(|s| s.entity == w.players[0] && s.sheet == "effects/halo"));
    assert_eq!(optional::GUEST_FORM, 47);
    assert_eq!(w.data.form(47).unwrap().gfx, 138);
    let frame = body(w, view, 0, 129);
    assert_eq!(optional::guest_portrait(w), Some(68));
    let path = &w.data.menu.as_ref().unwrap().portraits[68];
    assert_eq!(path, "portraits/portrait_068_hercule.png");
    let face = image::decode_rgba(&sim.app.packs.read(path).unwrap()).unwrap();
    assert_eq!((face.w, face.h), (64, 64));
    let mut opaque = 0;
    for y in 0..32 {
        for x in 0..32 {
            let c = face.px[y * 128 + x * 2];
            if c >> 24 >= 128 {
                assert_eq!(rendered.fb[(4 + y) * rendered.w + 5 + x], c | 0xff00_0000, "portrait {id}");
                opaque += 1;
            }
        }
    }
    assert!(opaque > 512, "empty portrait for {id}");
    let width = font::text_width(&item.progress) as usize;
    let mut label = vec![0; width * 8];
    font::draw_text(&mut label, width, 8, 0, 0, &item.progress, 0xffff_fcf0);
    for (i, c) in label.into_iter().enumerate().filter(|(_, c)| *c != 0) {
        assert_eq!(rendered.fb[(16 + i / width) * rendered.w + 43 + i % width], c, "label {id}");
    }
    for (role, sheet, cel) in [("guest", json!(129), Some(frame)), ("portrait", json!(path), None)] {
        let row = json!({
            "goal":format!("ii.journal.{id}"), "room":w.field.as_ref().unwrap().area.area,
            "map":item.map, "role":role, "sheet":sheet, "frame":cel, "level":level, "form":47,
            "era":w.data.sprite(legacy::art::FIRST_PLAYER).is_some(), "stage":1, "probe":false, "post":post
        });
        eprintln!("R4 draw {row}");
    }
}

/// Match the picker to what the two local peers would draw in each round.
/// No network connection or changes to the story simulation are involved.
pub(super) fn dojo(source: &World) {
    let d = &source.data;
    assert_eq!(d.form(45).unwrap().gfx, 0);
    let roster = dojo::balanced_roster();
    assert_eq!(roster.len(), ROSTER.len());
    let mut dynamic = std::collections::BTreeSet::new();
    for pair in (0..roster.len()).step_by(2) {
        let rules = dojo::DojoRules::default();
        let pick = |k: usize| dojo::fighter_setup(&roster[k], dojo::DojoMode::Balanced, &rules, d);
        let cfg = dojo::match_config(pick(pair), pick(pair + 1), 0);
        let mut game = dojo::DojoGame::new(d.clone(), cfg, dojo::DojoSetup::default(), rules);
        for _ in 0..135 {
            game.advance(&[0, 0], true);
        }
        let w = &game.s.world;
        for slot in 0..2 {
            let k = pair + slot;
            let expected = ROSTER[k] - 9;
            let p = w.pl_ref(w.player_idx(slot).unwrap());
            assert!(p.link_plain);
            assert_eq!(p.form, roster[k].form);
            assert_eq!(p.a.sprite, Some(expected));
            assert_eq!(p.form == 45, k >= 24);
            if p.form == 45 {
                assert!(dynamic.insert(expected));
                assert_ne!(expected, 129);
            }
            if k == 21 {
                assert_eq!((p.form, expected), (47, 129));
            }
            let mut view = RenderView::default();
            game.view(slot as u8, &mut view);
            let frame = body(w, &view, slot, expected);
            let row = json!({
                "goal":format!("iii.dojo.{k}"), "room":90, "role":"guest", "sheet":expected,
                "frame":frame, "form":p.form, "era":d.sprite(legacy::art::FIRST_PLAYER).is_some(),
                "stage":1, "probe":true
            });
            eprintln!("R4 draw {row}");
        }
    }
    assert_eq!(dynamic.len(), 8);
}
