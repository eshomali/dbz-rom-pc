//! Independent compositor diagnostics. These isolated draws supplement the
//! input-only trace, never count them as actions witnessed during gameplay.
use super::*;
use std::collections::{BTreeMap, BTreeSet};
use wf_view::{FrameSel, MenuLayer, MenuOp, MenuView, RenderView, SpriteDraw, SpriteEffect};

#[test]
#[ignore = "requires the mounted trilogy and a private fresh output folder"]
fn render_all() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../..")
        .canonicalize()
        .unwrap();
    let dir = std::path::PathBuf::from(std::env::var_os("WF_REPLAY_DIR").unwrap())
        .canonicalize()
        .unwrap();
    assert!(dir.starts_with(root.join("checks")) && !dir.join("saves").exists());
    let mut out = io::BufWriter::new(fs::File::create_new(dir.join("atlas.jsonl")).unwrap());
    let mut args = default_args(dir);
    args.no_mods = true;
    args.content = std::env::var_os("WF_LEGACY_TEST_CONTENT")
        .map(Into::into)
        .unwrap_or_else(|| root.join("userdata/content"));
    args.campaign = legacy::ID.into();
    args.story_launch = Some(None);
    lab::configure(&mut args).unwrap();
    let mut app = make_app(&args, load_packs(&args).unwrap()).unwrap();
    let mut v = RenderView::default();
    let renderer = &mut app.renderer;
    let packs = &app.packs;
    let bg = renderer.render(packs, &v, 0, 240, 160).to_vec();
    let mut expected = bg.clone();
    let mut totals = [0usize; 5];
    let mut unique = BTreeSet::new();
    for pack in &packs.packs {
        for path in pack.src.list() {
            if !unique.insert(path.clone()) {
                continue;
            }
            if path.starts_with("portraits/") && path.ends_with(".png") {
                let op = MenuOp::Image {
                    path: path.clone(),
                    frame: 0,
                    fw: 64,
                    fh: 64,
                    x: 16,
                    y: 64,
                    key0: true,
                };
                let layer = MenuLayer {
                    w: 240,
                    h: 160,
                    ops: vec![op],
                    ..Default::default()
                };
                let page = RenderView {
                    menu: Some(MenuView {
                        layers: vec![layer],
                        ..Default::default()
                    }),
                    ..Default::default()
                };
                let fb = renderer.render(packs, &page, 0, 240, 160);
                let colours: BTreeSet<_> = (64..128)
                    .flat_map(|y| fb[y * 240 + 16..y * 240 + 80].iter().copied())
                    .collect();
                assert!(colours.len() > 1, "Empty portrait {path}");
                writeln!(out, "{}", json!({"portrait":path,"colours":colours.len()})).unwrap();
                totals[4] += 1;
                continue;
            }
            if !path.starts_with("sprites/") || !path.ends_with("/sprite.json") {
                continue;
            }
            let meta: Value = serde_json::from_slice(&packs.read(&path).unwrap()).unwrap();
            let sheet = path.trim_end_matches("/sprite.json");
            let image =
                wf_rom::gfx::decode_png(&packs.read(&format!("{sheet}/sheet.png")).unwrap())
                    .unwrap();
            let frames = meta["frames"].as_array().unwrap();
            let animations = meta["animations"].as_object().unwrap();
            let mut rendered = BTreeMap::new();
            let mut actions = 0;
            let mut directions = 0;
            let mut steps = 0;
            for action in animations.values() {
                actions += 1;
                for track in action["directions"].as_object().unwrap().values() {
                    directions += 1;
                    for step in track.as_array().unwrap() {
                        let frame = step["frame"].as_u64().unwrap() as usize;
                        assert!(frame < frames.len());
                        rendered.insert((frame, step["flip"].as_bool().unwrap_or(false)), false);
                        steps += 1;
                    }
                }
            }
            for i in 0..frames.len() {
                rendered.entry((i, false)).or_insert(false);
            }
            let mut hidden = vec![];
            for ((i, flip), _) in &rendered {
                let f = &frames[*i];
                let num = |a: &Value| a.as_i64().unwrap() as i32;
                let (x, y, width, height) =
                    (num(&f["x"]), num(&f["y"]), num(&f["w"]), num(&f["h"]));
                let (ax, ay) = (num(&f["anchor"]["x"]), num(&f["anchor"]["y"]));
                let (left, top) = ((240 - width) / 2, (160 - height) / 2);
                assert!(left >= 0 && top >= 0);
                v.sprites.clear();
                v.sprites.push(SpriteDraw {
                    entity: 1,
                    sheet: sheet.into(),
                    frame: FrameSel::Frame {
                        index: *i as u16,
                        flip: *flip,
                    },
                    x: left + if *flip { width - ax } else { ax },
                    y: top + ay,
                    priority: 3,
                    mirror: false,
                    effect: SpriteEffect::None,
                });
                let pic = renderer.render(packs, &v, 0, 240, 160);
                expected.copy_from_slice(&bg);
                let mut opaque = 0;
                for j in 0..height {
                    for k in 0..width {
                        let [r, g, b, a] =
                            image.px[(y + j) as usize * image.w as usize + (x + k) as usize];
                        if a == 0 {
                            continue;
                        }
                        let dx = left + if *flip { width - 1 - k } else { k };
                        let at = (top + j) as usize * 240 + dx as usize;
                        expected[at] = u32::from_be_bytes([255, r, g, b]);
                        opaque += 1;
                    }
                }
                if opaque == 0 && !*flip {
                    hidden.push(i);
                }
                if let Some(n) = pic
                    .iter()
                    .zip(&expected)
                    .position(|(a, b)| (a ^ b) & 0xffffff != 0)
                {
                    panic!(
                        "{sheet} frame {i} flip {flip} at {} {} got {:x} expected {:x}",
                        n % 240,
                        n / 240,
                        pic[n],
                        expected[n]
                    );
                }
            }
            totals[0] += frames.len();
            totals[1] += actions;
            totals[2] += directions;
            totals[3] += steps;
            writeln!(
                out,
                "{}",
                json!({"sheet":meta["sprite_index"],"frames":frames.len(),"actions":actions,
                "tracks":directions,"steps":steps,"rendered":rendered.len(),"hidden":hidden})
            )
            .unwrap();
        }
    }
    assert!(renderer.errors.is_empty(), "{:?}", renderer.errors);
    eprintln!("R4 isolated [cels, actions, tracks, steps, portraits] {totals:?}");
    out.flush().unwrap();
}
