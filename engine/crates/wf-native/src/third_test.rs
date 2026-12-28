//! Private-content integration checks. Start from a real III slot, then
//! exercise individual native events. These are not a timed longplay.
use super::{default_args, lab, load_packs};
use std::{path::Path, sync::Arc};
use wf_app::{launcher, story::StorySim};
use wf_core::{
    eras,
    field::{self, Cause},
    fieldcontent::Callback,
    legacy::{self, third},
    menu::{
        self,
        save::{save_data, Saves},
        title::Boot,
    },
};
use wf_view::{
    buttons::{A, B, DOWN, LEFT, RIGHT, SELECT, UP},
    Sim,
};

fn advance(sim: &mut StorySim, key: u16, n: usize) {
    for _ in 0..n {
        sim.step(&[key], &mut Vec::new());
        assert!(sim.errors.is_empty(), "script errors: {:?}", sim.errors);
    }
}

fn press(sim: &mut StorySim, key: u16) {
    advance(sim, key, 2);
    advance(sim, 0, 5);
}

fn event(sim: &mut StorySim, num: u16) -> bool {
    if num == 190 {
        // The flag-gated lobby trigger must be live after the final battle.
        for _ in 0..50 {
            advance(sim, UP, 1);
            if sim.host().running() {
                break;
            }
        }
        assert!(sim.host().running(), "no ending trigger in the lobby");
    } else {
        field::queue_run(
            &mut sim.session.world,
            Callback::Event(format!("s{num:03}")),
            Cause::Menu,
        );
    }
    let mut roll = 0;
    for t in 0..60000 {
        let key = match sim.world().menu.stack.last() {
            Some(menu::Screen::Minigame(m)) if m.watch.is_some() => {
                let watch = m.watch.as_ref().unwrap();
                if watch.state == menu::minigame::WState::Input && t % 4 == 1 {
                    [A, B, RIGHT, LEFT, UP, DOWN][watch.seq[watch.i as usize] as usize]
                } else {
                    0
                }
            }
            _ if t % 4 == 1 => A,
            _ => 0,
        };
        advance(sim, key, 1);
        let w = sim.world();
        if matches!(w.menu.shown.as_deref(), Some(menu::Screen::Credits(_)))
            || matches!(w.menu.stack.last(), Some(menu::Screen::Credits(_)))
        {
            roll += 1;
        }
        let title = menu::title::on_title(w);
        if t > 8
            && (title || (!sim.host().running() && !menu::active(w) && !w.field.as_ref().is_some_and(|f| f.busy)))
        {
            eprintln!(
                "Event {num} in {t} ticks, leader {}, area {:?}, credits {roll}, title {title}",
                w.story.current,
                w.field.as_ref().map(|f| f.area)
            );
            return roll > 100 && title;
        }
    }
    eprintln!("script host {}", sim.host().thread_summary());
    panic!(
        "event {num} timed out at {:?}, busy {}, menu {}, credits {roll}",
        sim.world().field.as_ref().map(|f| f.area),
        sim.host().running(),
        menu::active(sim.world())
    )
}

fn roundtrip(lab: &lab::Lab, bytes: Vec<u8>) {
    let encoded = lab.encode(&bytes).unwrap();
    assert_eq!(lab.decode(&encoded).unwrap(), bytes);
}

#[test]
#[ignore = "requires installed packs for Classic and both Legacy campaigns"]
fn play_third() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../..")
        .canonicalize()
        .unwrap();
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_millis();
    let sandbox = root
        .join("checks")
        .join(format!("third-run-{now}-{}", std::process::id()));
    std::fs::create_dir_all(&sandbox).unwrap();
    eprintln!("Trilogy test output {}", sandbox.display());
    let mut a = default_args(sandbox.clone());
    a.content = root.join("userdata/content");
    a.campaign = legacy::ID.into();
    a.story_launch = Some(Some(0));
    lab::configure(&mut a).unwrap();
    let lab = a.profile.lab.as_ref().unwrap();
    let packs = load_packs(&a).unwrap();
    let old = if let Some(file) = std::env::var_os("WF_THIRD_TEST_SLOT") {
        std::fs::read(file).unwrap()
    } else {
        a.story_launch = Some(None);
        let bytes = super::legacy_test::direct(super::make_app(&a, load_packs(&a).unwrap()).unwrap(), lab);
        std::fs::write(sandbox.join("start.sav"), &bytes).unwrap();
        bytes
    };
    let raw = lab.decode(&old).unwrap();
    // Exercise the same writer and backup path as the native window.
    let slot = a.profile.root.join("slot1.sav");
    std::fs::create_dir_all(&a.profile.root).unwrap();
    std::fs::write(&slot, &old).unwrap();
    a.story_launch = Some(Some(0));
    let mut writer = super::storage::Writer::new(&super::make_app(&a, load_packs(&a).unwrap()).unwrap());
    let mut sim = launcher::title_sim(&packs, &[raw], a.seed).unwrap();
    lab.pack.install(Arc::make_mut(&mut sim.session.data)).unwrap();
    let w = &mut sim.session.world;
    w.data = Arc::clone(&sim.session.data);
    w.saves.pending = Some(Boot::Continue { slot: 0, chosen: 0 });
    advance(&mut sim, 0, 160);
    let before = sim.world().story.clone();
    assert!(eras::has(&before, eras::SECOND));
    assert_eq!(sim.world().data.form(21).unwrap().char_, 3);
    assert_eq!(sim.world().data.form(55).unwrap().char_, 9);
    let stored = before.chars[9].clone();
    let pending = before.ledger().unwrap().quests.len() < legacy::all_steps().count();
    // Start at the time jump and play the scene in the installed VM.
    event(&mut sim, 103);
    let s = &sim.world().story;
    assert!(s.flag(13) && eras::has(s, third::YEARS));
    assert_eq!(s.current, 1);
    assert_eq!(s.chars[1].rec.level, before.chars[1].rec.level);
    assert!(s.chars[1].skills.contains(&17));
    let mut saves = Saves::default();
    let field = save_data(sim.world(), true);
    assert_eq!((field.world, field.area), (2, 1));
    assert!(sim.world().player_idx(0).is_some(), "missing Gohan on Earth");
    let mut check = field.clone();
    check.world = 2;
    check.area = 8;
    check.x = 155;
    check.y = 290;
    saves.set(0, Some(check.clone()));
    std::fs::write(sandbox.join("earth.sav"), lab.encode(&saves.slot_bytes(0)).unwrap()).unwrap();
    check.x = 0;
    saves.set(0, Some(check));
    assert!(lab.encode(&saves.slot_bytes(0)).is_err());
    for pad in &lab.pads {
        let mut d = field.clone();
        (d.world, d.area, d.variant) = pad.loc;
        let [x, y, width, height] = pad.rect;
        d.x = x + width / 2;
        d.y = y + height / 2;
        d.flag = pad.party;
        saves.set(0, Some(d));
        roundtrip(lab, saves.slot_bytes(0));
    }
    eprintln!("Validated {} pad positions", lab.pads.len());
    // Stage distinct native scenes, including a repeat visit to the Elder.
    let seq = [191, 214, 314, 327, 455, 455, 457, 458, 470, 476, 478, 482, 489, 463];
    let mut trained = None;
    for n in seq {
        let level = sim.world().story.chars[1].rec.level;
        event(&mut sim, n);
        let s = &sim.world().story;
        assert_eq!(s.chars[9], stored);
        assert!(
            legacy::valid(
                &save_data(sim.world(), true).story,
                0,
                &sim.world().data.field.as_ref().unwrap().lab.as_ref().unwrap().xp
            ),
            "invalid party after {n}"
        );
        match n {
            191 => {
                assert_eq!(s.current, 3);
                assert_eq!(s.chars[3].form, 25)
            }
            214 => {
                assert_eq!(s.current, 2);
                let saved = sim.save_mem();
                event(&mut sim, 218);
                let s = &sim.world().story;
                assert_eq!(s.current, 5);
                assert!(s.chars[2].skills.contains(&12) && s.chars[3].skills.contains(&12));
                sim.load_mem(&saved);
            }
            327 => {
                assert_eq!(s.current, 4);
                assert!(s.chars[4].rec.level >= 75)
            }
            455 => {
                let expected = *trained.get_or_insert((level + 25).min(200));
                assert_eq!(s.chars[1].rec.level, expected);
            }
            476 => {
                assert_eq!(s.current, 6);
                assert_eq!(s.chars[6].fusion & 0xff, 4, "expected Goku and Vegeta");
                assert_eq!(s.chars[6].fusion_time, -1);
            }
            482 => assert!(s.chars[0].in_party() && s.chars[4].in_party() && !s.chars[6].in_party()),
            463 => assert!(s.flag(third::CLEAR)),
            _ => {}
        }
    }
    // Endgame fixture. The two campaigns run the same unedited ending.
    for trilogy in [false, true] {
        let mut stock;
        let run = if trilogy {
            &mut sim
        } else {
            stock = launcher::story_sim(&packs, &[], None, a.seed).unwrap();
            &mut stock
        };
        let w = &mut run.session.world;
        if trilogy {
            assert!(w.story.flag(third::CLEAR));
            assert_eq!(w.story.current, 0);
            assert!(!eras::has(&w.story, third::CREDITS));
        } else {
            // Isolated Classic fixture has no Trilogy progress.
            w.story.set_flag(third::CLEAR, true);
        }
        let mut d = save_data(w, true);
        d.world = 4;
        d.area = 21;
        d.variant = 1;
        d.x = 110;
        d.y = 108;
        let original_slots = w.saves.clone();
        w.saves.set(0, Some(d));
        w.saves.pending = Some(Boot::Continue { slot: 0, chosen: 0 });
        let data = Arc::clone(&w.data);
        *w = menu::title::boot(&data, w).unwrap();
        // The lobby is only a fixture, not the on-disk slot.
        w.saves = original_slots;
        advance(run, 0, 150);
        let original = run.world().saves.slot_bytes(0);
        eprintln!(
            "Starting ending, trilogy {trilogy}, area {:?}, current {} party valid {}",
            run.world().field.as_ref().map(|f| f.area),
            run.world().story.current,
            !trilogy
                || legacy::valid(
                    &save_data(run.world(), true).story,
                    0,
                    &run.world().data.field.as_ref().unwrap().lab.as_ref().unwrap().xp
                )
        );
        assert!(event(run, 190), "ending did not reach credits and title");
        let bytes = run.world().saves.slot_bytes(0);
        if !trilogy {
            assert_eq!(bytes, original);
            continue;
        }
        roundtrip(lab, bytes.clone());
        let clear = run.world().saves.slot(0).unwrap();
        assert!(eras::has(&clear.story, third::CREDITS));
        assert_eq!((clear.world, clear.area), (4, 1));
        assert_eq!(clear.story.chars[9], stored);
        let chosen = clear.story.current;
        run.session.world.saves.pending = Some(Boot::Continue { slot: 0, chosen });
        advance(run, 0, 155);
        assert!(third::at_gate(run.world()));
        press(run, SELECT);
        advance(run, 0, 150);
        assert_eq!(legacy::hud(run.world()).unwrap().room, 0);
        press(run, SELECT);
        for _ in 0..4 {
            press(run, DOWN)
        }
        press(run, A);
        advance(run, 0, 150);
        assert!(third::at_gate(run.world()));
        assert!(eras::has(&run.world().story, third::CREDITS));
    }
    let app = wf_app::App::new(packs, Box::new(sim));
    writer.flush(&a.profile, &app).unwrap();
    let published = std::fs::read(&slot).unwrap();
    assert_eq!(std::fs::read(slot.with_extension("sav.bak")).unwrap(), old);
    assert_eq!(
        lab.decode(&published).unwrap(),
        wf_app::story::lab_world(&app).unwrap().saves.slot_bytes(0)
    );
    std::fs::write(sandbox.join("clear.sav"), published).unwrap();
    if pending {
        super::legacy_test::deferred(app, lab)
    }
}
