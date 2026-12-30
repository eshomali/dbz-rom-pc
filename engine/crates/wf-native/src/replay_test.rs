//! Read-only observations of a real Story session. The only control is a
//! controller mask and a duration. See tests/tournament.py for the driver.
use super::{default_args, lab, load_packs, make_app, storage, App};
use serde_json::{json, Value};
use std::{
    fs,
    io::{self, BufRead, Write},
    path::Path,
};
use wf_app::story::StorySim;
use wf_core::{content::GRID, legacy};
mod atlas;
mod branches;
mod impacts;
mod dojo;
mod pixels;
mod phase8h;
mod scans;

// Keep the original frame stream byte-for-byte comparable. The small
// change log preserves the persistent party even during temporary removals.
#[derive(Default)]
struct Carry {
    credits: bool,
    last: Option<(i32, Vec<i32>, Vec<i32>, Vec<i32>, wf_core::story::CharState)>,
}
impl Carry {
    fn record(&mut self, app: &App, frame: usize, file: &mut impl Write) {
        let sim = app.sim.as_any().unwrap().downcast_ref::<StorySim>().unwrap();
        let s = &sim.world().story;
        let Some(member) = s.ledger().and_then(|b| b.roster.get(&wf_core::campaign::Fighter::Goku)) else {
            return;
        };
        let Some(future) = s.chars.get(9) else { return };
        let points = s.chars[1].rec.points;
        let visible = &s.chars[0].skills;
        let known = || member.learned.keys().copied();
        let credits = wf_core::eras::has(s, legacy::third::CREDITS);
        if self.credits == credits && self.last.as_ref().is_some_and(|(p, v, l, k, f)|
            *p == points && v == visible && l == &member.loadout
                && k.iter().copied().eq(known()) && f == future)
        {
            return;
        }
        let skills = known().collect::<Vec<_>>();
        let row = json!({
            "frame": frame, "gohan_points": points, "goku_visible": visible,
            "goku_loadout": member.loadout, "goku_known": skills, "future": future, "credits": credits,
        });
        writeln!(file, "{row}").unwrap();
        self.credits = credits;
        self.last = Some((points, visible.clone(), member.loadout.clone(), skills, future.clone()));
    }
}

fn observe(app: &App, frame: usize, mask: u16, prev: u16) -> Value {
    let sim = app
        .sim
        .as_any()
        .unwrap()
        .downcast_ref::<StorySim>()
        .unwrap();
    assert!(sim.errors.is_empty(), "frame {frame}: {:?}", sim.errors);
    let w = sim.world();
    let h = sim.host();
    let field = w.field.as_ref();
    let party: Vec<_> = w
        .story
        .chars
        .iter()
        .enumerate()
        .map(|(i, c)| (i, c.flags, c.form, c.rec.level, c.rec.xp))
        .collect();
    let player = w.player_idx(0).map(|i| {
        let p = w.pl_ref(i);
        (
            p.a.x >> 8,
            p.a.y >> 8,
            p.rec.hp,
            p.rec.ep,
            p.form,
            p.a.facing as i32,
            p.rec.level,
            p.rec.xp,
        )
    });
    let collision = w.col.as_ref().zip(player).map(|(col, p)| {
        let walk = col.walk.as_deref().unwrap_or(&col.map.walk);
        let (x, y) = (p.0 >> 3, p.1 >> 3);
        [(0, 0), (0, -1), (1, 0), (0, 1), (-1, 0)].map(|(dx, dy)| {
            if (x + dx) as usize >= GRID || (y + dy) as usize >= GRID {
                return None;
            }
            walk.get((y + dy) as usize * GRID + (x + dx) as usize)
                .copied()
        })
    });
    let enemies: Vec<_> = w
        .live_enemies()
        .into_iter()
        .map(|i| {
            let e = w.en_ref(i);
            (i, e.ty, e.a.x >> 8, e.a.y >> 8, e.hp1024)
        })
        .collect();
    let flags: Vec<_> = (0..=13).chain([157]).filter(|&i| w.story.flag(i)).collect();
    let story_flags: Vec<_> = (0..512).filter(|&i| w.story.flag(i)).collect();
    let menu = w.menu.stack.last().map(|m| {
        format!("{m:?}")
            .split(['(', ' ', '{'])
            .next()
            .unwrap()
            .to_string()
    });
    json!({
        "frame":frame, "tick":w.frame, "held":mask, "press":mask & !prev, "release":prev & !mask,
        "area":field.map(|f| (f.area.world, f.area.area, f.area.variant)),
        "fade":field.map(|f| &f.mode), "arrival":field.is_some_and(|f| f.arrival.is_some()),
        "busy":field.is_some_and(|f| f.busy), "running":h.running(), "nodes":h.trace_nodes(),
        "last":h.started.last(), "menu":menu, "rng":[w.rng.a,w.rng.b,w.rng.calls],
        "years":wf_core::eras::has(&w.story, legacy::third::YEARS),
        "current":w.story.current, "party":party, "player":player,
        "collision":collision, "enemies":enemies, "flags":flags,
        "story_flags":story_flags, "flight":field.and_then(|f|f.flight.as_ref()),
        "state":w.player_idx(0).map(|i|format!("{:?}",w.pl_ref(i).state)),
    })
}

// Query real geometry, actors and the visible menu without advancing a frame.
// Replies stay separate from the compact controller trace.
fn details(app: &App, mut row: Value) -> Value {
    let w = app
        .sim
        .as_any()
        .unwrap()
        .downcast_ref::<StorySim>()
        .unwrap()
        .world();
    let npcs: Vec<_> = w
        .ents
        .iter()
        .filter_map(|e| match &e.body {
            wf_core::world::Body::Npc(n) => {
                Some((n.tag, n.sprite_id, n.a.x >> 8, n.a.y >> 8, n.talk))
            }
            _ => None,
        })
        .collect();
    let grid = w.col.as_ref().map(|c| {
        let tiles = c.walk.as_deref().unwrap_or(&c.map.walk);
        tiles
            .chunks(GRID)
            .map(|r| {
                r.iter()
                    .map(|b| if *b == 0 { '0' } else { '1' })
                    .collect::<String>()
            })
            .collect::<Vec<_>>()
    });
    row["walk"] = json!(grid);
    row["npcs"] = json!(npcs);
    row["pickups"] = json!(w
        .ents
        .iter()
        .filter_map(|e| match &e.body {
            wf_core::world::Body::Pickup(p) => Some((&p.kind, p.x >> 8, p.y >> 8, p.landed)),
            _ => None,
        })
        .collect::<Vec<_>>());
    row["triggers"] = json!(w.field.as_ref().map(|f| &f.triggers));
    row["screen"] = json!(w.menu.stack.last().map(|m| format!("{m:?}")));
    if std::env::var_os("WF_R8_BRIDGE").is_some() {
        row["path_stagger"] = json!(w.g.path_stagger);
        row["story"] = json!(&w.story);
        row["progress"] = json!(w.story.ledger());
    }
    if std::env::var_os("WF_R6_DIALOG").is_some() {
        row["dialog"] = json!(w.scene.dialog.as_ref().map(|d| &d.text));
    }
    if let Some(i) = w.player_idx(0) {
        let p = w.pl_ref(i);
        row["raw_xy"] = json!([p.a.x, p.a.y]);
        row["skills"] = json!(&p.skills);
        row["selected"] = json!(p.sel);
        row["record"] = json!(&p.rec);
    }
    row
}

fn inventory(app: &App, mut row: Value) -> Value {
    let sim = app.sim.as_any().unwrap().downcast_ref::<StorySim>().unwrap();
    let w = sim.world();
    let s = &w.story;
    // A transformed fighter may spend from a different gauge while the
    // ordinary EP record remains full. Report the active gauge separately.
    if let Some(i) = w.player_idx(0) {
        let p = w.pl_ref(i);
        let (ss, ss3) = p.gauge_kind(w);
        let (kind, value) = if ss3 {
            ("ss3", p.ss3_gauge >> 16)
        } else if ss {
            ("ss", i64::from(p.ss_gauge))
        } else {
            ("ep", i64::from(p.rec.ep))
        };
        row["energy"] = json!([kind, value]);
    }
    row["supplies"] = json!(&s.supplies);
    row["equipment"] = json!(&s.equipment);
    row["zenie"] = json!(s.zenie);
    let timers = &sim.world().scene.timers;
    row["stopwatch"] = json!([timers.stopwatch_on, timers.stopwatch]);
    row
}

#[test]
#[ignore = "requires imported packs and a private profile, see tests/tournament.py"]
fn trace_story() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../..")
        .canonicalize()
        .unwrap();
    let dir = Path::new(&std::env::var_os("WF_REPLAY_DIR").unwrap())
        .canonicalize()
        .unwrap();
    let checks = root.join("checks");
    assert!(dir != checks && dir.starts_with(&checks));
    assert!(
        !dir.join("saves").exists() && !dir.join("trace.jsonl").exists(),
        "use a fresh test profile"
    );
    let mut a = default_args(dir.clone());
    a.no_mods = true;
    a.content = root.join("userdata/content");
    let mut impacts = std::env::var_os("WF_R5_IMPACTS").map(|_| impacts::Sample::new(&dir));
    let pixel_mode = std::env::var_os("WF_R4_PIXELS").is_some();
    let mut pixels = (pixel_mode && impacts.is_none()).then(|| pixels::Sample::new(&dir));
    if std::env::var_os("WF_CLASSIC").is_some() {
        a.profile.root = dir.join("saves");
        fs::create_dir_all(&a.profile.root).unwrap();
        a.title_launch = true;
    } else {
        a.campaign = legacy::ID.into();
        let cold_start = pixel_mode && !dir.join("start.sav").exists();
        a.story_launch = Some((!cold_start).then_some(0));
        if pixel_mode {
            if let Some(content) = std::env::var_os("WF_LEGACY_TEST_CONTENT") {
                a.content = content.into();
            }
        }
        lab::configure(&mut a).unwrap();
        fs::create_dir_all(&a.profile.root).unwrap();
        if !cold_start {
            fs::copy(dir.join("start.sav"), a.profile.root.join("slot1.sav")).unwrap();
        }
    }
    let mut app = make_app(&a, load_packs(&a).unwrap()).unwrap();
    let mut writer = storage::Writer::new(&app);
    let mut log = io::BufWriter::new(fs::File::create_new(dir.join("trace.jsonl")).unwrap());
    let mut carry = Carry::default();
    let mut history = io::BufWriter::new(fs::File::create_new(dir.join("r3.jsonl")).unwrap());
    let (mut frame, mut prev) = (0, 0);
    let mut row = observe(&app, 0, 0, 0);
    let pilot = std::env::var_os("WF_MUSEUM_PILOT").is_some();
    let museum = pilot || std::env::var_os("WF_MUSEUM").is_some();
    let mut bookmarks = std::collections::BTreeMap::new();
    if museum {
        row = inventory(&app, row);
    }
    println!("R1 {row}");
    io::stdout().flush().unwrap();
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        if let Some(label) = line.strip_prefix("impact ") {
            impacts.as_mut().expect("Enable WF_R5_IMPACTS").select(label);
        } else if pilot && line.starts_with("mark ") {
            bookmarks.insert(line[5..].to_owned(), (app.sim.snapshot().unwrap(), frame, prev, row.clone()));
        } else if pilot && line.starts_with("back ") {
            let (snapshot, t, p, state) = &bookmarks[&line[5..]];
            assert!(app.sim.restore(snapshot));
            (frame, prev, row) = (*t, *p, state.clone());
        } else if line == "details" {
            println!("R1 {}", details(&app, row.clone()));
            io::stdout().flush().unwrap();
            continue;
        } else if line == "picture" {
            app.sim.view(&mut app.view);
            let fit = app.render(0, 240, 160);
            super::write_png(
                &dir.join("frame.png"),
                &app.renderer.fb,
                fit.view_w as usize,
                fit.view_h as usize,
            );
        } else {
            for command in line.split_whitespace() {
                let (mask, count) = command.split_once(',').unwrap();
                let mask: u16 = mask.parse().unwrap();
                let count: usize = count.parse().unwrap();
                assert!(mask < 1024 && count > 0 && count <= 100_000 && frame + count <= 6_000_000);
                for _ in 0..count {
                    if let Some(sample) = impacts.as_ref() {
                        sample.start_step(&app);
                    }
                    app.sim.step(&[mask], &mut Vec::new());
                    frame += 1;
                    writer.flush(&a.profile, &app).unwrap();
                    if let Some(sample) = impacts.as_mut() {
                        sample.observe(&mut app, frame, mask);
                    }
                    if let Some(sample) = pixels.as_mut() {
                        sample.observe(&mut app, frame);
                    }
                    if pilot {
                        prev = mask;
                        continue;
                    }
                    row = observe(&app, frame, mask, prev);
                    if museum {
                        row = inventory(&app, row);
                    }
                    carry.record(&app, frame, &mut history);
                    writeln!(log, "{row}").unwrap();
                    prev = mask;
                }
            }
        }
        if pilot {
            row = inventory(&app, observe(&app, frame, prev, prev));
        }
        log.flush().unwrap();
        history.flush().unwrap();
        println!("R1 {row}");
        io::stdout().flush().unwrap();
    }
}
