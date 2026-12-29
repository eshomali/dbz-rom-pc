//! Play the stock two-pad Dojo simulation locally, without networking or a save.
use super::*;
use wf_core::world::Body;
use wf_net::{dojo::*, Game};
use wf_view::FrameSel;

#[test]
#[ignore = "requires local packs and isolated controller inputs"]
fn balanced() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../..")
        .canonicalize()
        .unwrap();
    let dir = std::path::PathBuf::from(std::env::var_os("WF_REPLAY_DIR").unwrap())
        .canonicalize()
        .unwrap();
    assert!(dir.starts_with(root.join("checks/r4finish")));
    let mut a = default_args(dir.clone());
    a.no_mods = true;
    a.content = root.join("userdata/content");
    let packs = load_packs(&a).unwrap();
    let data = wf_app::battle::game_data(&packs).unwrap();
    let mut app = make_app(&a, packs).unwrap();
    let setup = DojoSetup { mode: DojoMode::Balanced, rounds: 1 };
    let rules = DojoRules::default();
    let roster = balanced_roster();
    let pick = |i: usize| fighter_setup(&roster[i], setup.mode, &rules, &data);
    let cfg = match_config(pick(31), pick(0), 1);
    let mut game = DojoGame::new(data, cfg, setup, rules);
    let pads: Vec<(u16, u16, usize)> =
        serde_json::from_slice(&fs::read(dir.join("pads.json")).unwrap()).unwrap();
    let mut log = fs::File::create_new(dir.join("draws.jsonl")).unwrap();
    let mut captured = std::collections::BTreeSet::new();
    let mut actions = std::collections::BTreeSet::new();
    let mut history = fs::File::create_new(dir.join("positions.jsonl")).unwrap();
    let mut tick = 0;
    for (left, right, ticks) in pads {
        assert!(left < 1024 && right < 1024 && (1..=12000).contains(&ticks));
        for _ in 0..ticks {
            tick += 1;
            let w = &game.s.world;
            if tick % 60 == 1 {
                let players = [0, 1].map(|slot| {
                    let index = w.player_idx(slot).unwrap();
                    let Body::Player(p) = &w.ents[index].body else { unreachable!() };
                    (p.a.x >> 8, p.a.y >> 8, p.rec.hp, p.rec.ep, p.ap.raw, p.a.facing)
                });
                writeln!(history, "{}", json!({"tick":tick, "players":players})).unwrap();
            }
            let id = w.players[0];
            let i = w.find(id).unwrap();
            let Body::Player(actor) = &w.ents[i].body else { panic!("No fighter") };
            let (form, controller) = (actor.form, actor.ap.raw);
            let motion = wf_core::view::visible_motion(w, i);
            game.advance(&[left, right], true);
            let Some((sheet, raw, dir_idx, frame, flip)) = motion else { continue };
            actions.insert((sheet, raw));
            if sheet != 264 || captured.contains(&raw) || controller != raw {
                continue;
            }
            game.view(0, &mut app.view);
            if app.view.fade_black > 0 {
                continue;
            }
            let name = format!("sprites/{}", game.s.world.data.sprite(sheet).unwrap().id);
            let Some(index) = app.view.sprites.iter().position(|s| {
                s.entity == id && s.sheet == name
                    && matches!(s.frame, FrameSel::Frame { index, flip: f }
                        if index == frame && f ^ s.mirror == flip)
            }) else {
                continue;
            };
            assert_eq!(form, 45);
            app.render(0, 240, 160);
            let picture = app.renderer.fb.clone();
            let sprite = app.view.sprites.remove(index);
            app.render(0, 240, 160);
            app.view.sprites.insert(index, sprite);
            let mut bounds = [240, 160, 0, 0];
            let mut pixels = 0;
            for (pos, (a, b)) in picture.iter().zip(&app.renderer.fb).enumerate() {
                if a != b {
                    let (x, y) = (pos % 240, pos / 240);
                    bounds = [bounds[0].min(x), bounds[1].min(y), bounds[2].max(x + 1), bounds[3].max(y + 1)];
                    pixels += 1;
                }
            }
            if pixels > 0 {
                let file = format!("{tick}.png");
                super::super::write_png(&dir.join(&file), &picture, 240, 160);
                captured.insert(raw);
                let row = json!({"tick":tick, "sheet":sheet, "raw":raw, "controller":controller, "form":form,
                    "dir":dir_idx, "frame":frame, "flip":flip, "pixels":pixels, "file":file,
                    "label":"dojo", "kind":"player", "bounds":bounds, "ty":form, "area":null});
                writeln!(log, "{row}").unwrap();
            }
        }
    }
    let result = json!({"ticks":tick,"winner":game.result(),"actions":actions,
        "wins":game.st.wins,"end":game.st.over_at});
    fs::write(dir.join("result.json"), result.to_string()).unwrap();
    println!("{result} {captured:?}");
}
