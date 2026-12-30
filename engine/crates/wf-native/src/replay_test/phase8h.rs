//! One process per campaign. Start from the launcher, measure every simulation step,
//! and validate the saves written by the normal storage path against a separate player run.
use super::{fs, io, json, App, Path, StorySim, Value, Write};
use crate::{apply_choice, controls, default_args, lab, load_packs, make_app, new_launcher,
            now_unix, storage, sys_setup, Bindings, Control, Hotkeys};
use std::time::Instant;
use wf_app::sysmenu::SysAction;
use wf_core::menu::Screen;

#[derive(Default)]
struct Meter {
    empty: bool,
    title: bool,
    credits: bool,
    clear: bool,
    deaths: Vec<Value>,
    titles: Vec<usize>,
    endings: Vec<usize>,
    clears: Vec<usize>,
    wall: bool,
    approaches: Vec<Value>,
    exhibits: Vec<u8>,
    items: Vec<Value>,
    equipment: Vec<i32>,
    flags: Vec<u8>,
    orders: Vec<i32>,
    trades: Vec<Value>,
    visits: std::collections::BTreeSet<(i32, i32, i32)>,
    slowest: (u128, usize),
}

impl Meter {
    fn watch(&mut self, app: &App, frame: usize, us: u128) {
        let sim = app.sim.as_any().unwrap().downcast_ref::<StorySim>().unwrap();
        assert!(sim.errors.is_empty(), "step {frame}: {:?}", sim.errors);
        let w = sim.world();
        let empty = w.player_idx(0).is_some_and(|i| w.pl_ref(i).rec.hp == 0);
        let title = matches!(w.menu.stack.last(), Some(Screen::Title(_)));
        let credits = matches!(w.menu.stack.last(), Some(Screen::Credits(_)));
        let clear = w.story.flag(149);
        if let Some(f) = &w.field {
            let area = (f.area.world, f.area.area, f.area.variant);
            self.visits.insert(area);
            let gate = sim.host().running() && sim.host().trace_nodes().iter()
                .any(|(id, _)| matches!(id, 517 | 518));
            if gate && !self.wall {
                let levels: Vec<_> = w.story.chars.iter().map(|c| c.rec.level).collect();
                self.approaches.push(json!([frame, area, w.story.current, levels]));
            }
            self.wall = gate;
            // Record the inventory and only the quest bits needed to distinguish
            // a shop purchase, enemy drop and two-visit Capsule Corp. exchange.
            let changed = self.equipment != w.story.equipment;
            if self.flags != w.story.flags || changed {
                let orders: Vec<_> = (371..=387).filter(|&n| w.story.flag(n)).collect();
                if changed || self.orders != orders || self.trades.is_empty() {
                    let events: Vec<_> = sim.host().trace_nodes().iter().map(|(n, _)| *n).collect();
                    self.trades.push(json!([frame, area, events, w.story.flag(153),
                                            orders, w.story.equipment]));
                    self.orders = orders;
                    self.equipment.clone_from(&w.story.equipment);
                }
                self.flags.clone_from(&w.story.flags);
            }
            if let Some(items) = w.story.supplies.get(43..83) {
                if !self.exhibits.is_empty() && self.exhibits != items {
                    for (i, (a, b)) in self.exhibits.iter().zip(items).enumerate() {
                        if a != b {
                            self.items.push(json!([frame, area, i + 43, a, b]));
                        }
                    }
                }
                if self.exhibits.is_empty() {
                    self.exhibits.extend_from_slice(items);
                } else {
                    self.exhibits.copy_from_slice(items);
                }
            }
        }
        if empty && !self.empty {
            let area = w.field.as_ref().map(|f| [f.area.world, f.area.area, f.area.variant]);
            self.deaths.push(json!([frame, w.story.current, area]));
        }
        if title && !self.title {
            self.titles.push(frame);
        }
        if credits && !self.credits {
            self.endings.push(frame);
        }
        if clear && !self.clear {
            self.clears.push(frame);
        }
        (self.empty, self.title, self.credits, self.clear) = (empty, title, credits, clear);
        if us > self.slowest.0 {
            self.slowest = (us, frame);
        }
        assert!(us < 10_000_000, "gameplay stall at {frame}");
    }
}

#[test]
#[ignore = "requires a private 8H controller route and installed packs"]
fn campaign() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..").canonicalize().unwrap();
    let dir = Path::new(&std::env::var_os("WF_8H_RUN").unwrap()).canonicalize().unwrap();
    assert!(dir.starts_with(root.join("checks")) && dir != root.join("checks"));
    let profile = dir.join("observer");
    fs::create_dir(&profile).unwrap();
    let plan: Value = serde_json::from_slice(&fs::read(dir.join("run.json")).unwrap()).unwrap();
    let mut log = io::BufWriter::new(fs::File::create_new(profile.join("meter.jsonl")).unwrap());
    let mut a = default_args(profile.clone());
    a.content = root.join("userdata/content");
    a.campaign = wf_core::legacy::ID.into();
    a.no_mods = true;
    lab::configure(&mut a).unwrap();
    let slot = a.profile.root.join("slot1.sav");
    assert!(!slot.exists());
    let mut total = 0;
    for (index, leg) in plan["legs"].as_array().unwrap().iter().enumerate() {
        let name = leg["name"].as_str().unwrap();
        assert!(!name.is_empty() && name.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'-'));
        let part = dir.join(name);
        let entered = Instant::now();
        // Independently reload for comparison against the player's one-mount launch.
        let (mut launcher, _) = new_launcher(&a, &load_packs(&a).unwrap());
        assert!(launcher.saves_error.is_none());
        let downs = if index == 0 { 4 } else { 1 };
        for key in std::iter::once("Enter").chain(std::iter::repeat_n("ArrowDown", downs)) {
            let choice = launcher.key(controls::scripted_launcher(key).unwrap());
            assert!(!apply_choice(&mut a, &launcher, &choice));
        }
        let choice = launcher.key(controls::scripted_launcher("Enter").unwrap());
        assert!(apply_choice(&mut a, &launcher, &choice));
        assert_eq!(a.story_launch, Some((index > 0).then_some(0)));
        let mut app = make_app(&a, load_packs(&a).unwrap()).unwrap();
        app.mode = a.mode;
        app.original_pacing = a.original_pacing;
        app.auto_zoom.max = a.auto_zoom_max;
        let mut saves = storage::Writer::new(&app);
        let mut ctl = Control::new(&mut app, Hotkeys::default(), now_unix());
        ctl.end_screen = true;
        sys_setup(&mut ctl, &a.data, &Bindings::default(), false);
        let mut s = wf_app::session::Session::new(app, None);
        let mut meter = Meter::default();
        let mut frame = 0;
        let buttons = fs::read_to_string(part.join("masks.txt")).unwrap();
        let start = Instant::now();
        let load_ms = entered.elapsed().as_millis();
        for command in buttons.split_whitespace() {
            let (mask, count) = command.split_once(',').unwrap();
            let mask: u16 = mask.parse().unwrap();
            let count: usize = count.parse().unwrap();
            assert!(mask < 1024 && (1..=100_000).contains(&count));
            for _ in 0..count {
                let step = Instant::now();
                ctl.tick_hint(1.0 / wf_view::GBA_FPS);
                if ctl.enabled {
                    assert!(ctl.step(&mut s.app, &[mask]));
                    s.after_step();
                } else {
                    s.step(&[mask]);
                }
                saves.flush(&a.profile, &s.app).unwrap();
                frame += 1;
                meter.watch(&s.app, frame, step.elapsed().as_micros());
                if frame % 50000 == 0 {
                    println!("8H {name} {frame} frames, {} ms", start.elapsed().as_millis());
                }
            }
        }
        assert_eq!(leg["frames"].as_u64().unwrap() as usize, frame);
        let game_ms = start.elapsed().as_millis();
        for key in ["Escape", "ArrowUp", "ArrowUp", "Enter"] {
            for down in [true, false] {
                ctl.key(&mut s.app, key, Default::default(), down, false, true);
            }
        }
        assert!(matches!(ctl.take_sys_action(), Some(SysAction::QuitToLauncher)));
        assert!(ctl.take_sys_action().is_none());
        drop(s);
        // The reference is read only after playing. Never seed the profile from it.
        let expected = fs::read(part.join("result.sav")).unwrap();
        assert!(fs::read(&slot).unwrap() == expected, "slot diverged at {name}");
        total += frame;
        let result = json!({"leg":name, "frames":frame, "total":total, "load_ms":load_ms,
                            "game_ms":game_ms, "slowest_us_frame":meter.slowest,
                            "zero_hp":meter.deaths, "titles":meter.titles, "credits":meter.endings,
                            "clear":meter.clears, "walls":meter.approaches, "visits":meter.visits,
                            "exhibits":meter.items, "trades":meter.trades});
        writeln!(log, "{result}").unwrap();
        log.flush().unwrap();
        println!("8H matched {name} at {total} frames");
    }
    assert!(total > 0);
}
