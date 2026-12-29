//! Private-content integration checks. Start from a real III slot, then
//! exercise individual native events. These are not a timed longplay.
mod bridge;
mod economy;
mod exhibits;
mod gates;
mod identity;
mod pads;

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
        assert!(sim.errors.is_empty(), "script errors: {:?}, area {:?}, leader {}, players {:?}, trace {}",
            sim.errors, sim.world().field.as_ref().map(|f| f.area), sim.world().story.current,
            sim.world().players, sim.host().thread_summary());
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
    } else if num == 342 {
        // Stage an arrival through the normal fade so the room's entry
        // script runs before Vegeta tries the passage.
        field::warp_fade_slow(&mut sim.session.world, 8, 16, 1, 48, 96);
        advance(sim, 0, 200);
        let w = sim.world();
        assert_eq!(w.field.as_ref().unwrap().area, field::AreaId { world: 8, area: 16, variant: 1 });
        assert!(w.player_idx(0).is_some(), "missing player in the passage");
        assert!(!sim.host().running(), "still entering the passage");
        press(sim, A);
        assert!(sim.host().running(), "missing passage trigger");
    } else if matches!(num, 325 | 338 | 340 | 341 | 344) {
        // Use the actual defeat callbacks. The duel replaces the boss's
        // map object three times before control passes to Vegeta.
        let w = &mut sim.session.world;
        let foes = w.live_enemies();
        let ty = if num == 344 { 27 } else { 70 };
        let boss = foes.iter().copied().find(|&i| w.en_ref(i).ty == ty);
        assert!(w.player_idx(0).is_some(), "missing player before {num}");
        wf_core::enemy::scripted_defeat(w, boss.expect("missing boss"));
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
            && (!matches!(num, 325 | 338 | 340 | 341 | 344) || t > 100)
            && (num != 344 || (w.story.flag(75) && w.story.current == 0))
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

// Run the same scripted checkpoints from an independent Classic New Game.
// Compare only the original nine slots and the low story flag bank. Reserve
// stats, quest receipts, earned ranks and map visit history belong to each run.
fn compare(trilogy: &StorySim, classic: &StorySim, scene: u16) {
    let story = |sim: &StorySim| {
        let s = &sim.world().story;
        let party: Vec<_> = s.chars.iter().take(9).enumerate()
            .filter_map(|(i, c)| c.in_party().then_some(i)).collect();
        let flags: Vec<_> = (0..512).filter(|&i| s.flag(i)).collect();
        serde_json::json!({"leader": s.current, "party": party, "flags": flags})
    };
    let actual = story(trilogy);
    let reference = story(classic);
    assert_eq!(actual, reference, "Classic party or story flag drift at scene {scene}");
    identity::scene(trilogy.world(), scene);
    let s = &trilogy.world().story;
    let goku = &s.ledger().unwrap().roster[&wf_core::campaign::Fighter::Goku];
    if !s.chars[0].skills.is_empty() {
        assert_eq!(goku.loadout, s.chars[0].skills, "stale Goku loadout after {scene}");
    }
    assert!(goku.learned.contains_key(&20), "lost Super Saiyan at {scene}");
    eprintln!("R3 classic {}", serde_json::json!({
        "scene": scene, "guided": actual, "classic": reference,
    }));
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
    let mut packs = load_packs(&a).unwrap();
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
    bridge::check(sim.world(), lab);
    identity::check(sim.world());
    let stored = before.chars[9].clone();
    let pending = before.ledger().unwrap().quests.len() < legacy::all_steps().count();
    // Goku starts with his training transformation off the active list.
    // The tournament restores it before the native time jump.
    assert_eq!(before.current, 0);
    assert!(before.chars[0].in_party());
    assert!(before.chars.iter().skip(1).all(|c| !c.in_party()));
    let mut misplaced = save_data(sim.world(), true);
    misplaced.story.current = 1;
    let mut bad = Saves::default();
    bad.set(0, Some(misplaced));
    assert!(lab.encode(&bad.slot_bytes(0)).is_err(), "early Earth leader");
    gates::check(&mut sim);
    assert_eq!(sim.world().story, before);
    let mut reference = launcher::story_sim(&packs, &[], None, a.seed).unwrap();
    compare(&sim, &reference, 38);
    event(&mut sim, 102);
    event(&mut reference, 102);
    compare(&sim, &reference, 102);
    assert_eq!(sim.world().story.chars[0].skills.iter().filter(|&&m| m == 20).count(), 1);
    event(&mut sim, 103);
    event(&mut reference, 103);
    compare(&sim, &reference, 103);
    let s = &sim.world().story;
    assert!(s.flag(13) && eras::has(s, third::YEARS));
    assert_eq!(s.current, 1);
    assert!(s.chars[1].in_party() && !s.chars[0].in_party());
    assert_eq!(s.chars[1].rec.level, before.chars[1].rec.level);
    assert_eq!(s.chars[1].rec.points, before.chars[1].rec.points);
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
    // The two foes in the Earth encounter each jump into the same
    // conditional script (128). Only the second defeat restores Goku's
    // transformation. The Majin victory (344) chains to Goku's return.
    let seq = [
        125, 126, 127, 191, 192, 260, 314, 327, 339, 325, 338, 340, 341, 342, 344, 214,
        455, 455, 457, 458, 470, 476, 478, 482, 489, 463,
    ];
    let mut trained = None;
    for n in seq {
        if n == 342 {
            // The original 8-16 passage trigger requires these two flags.
            // Stage the arrival without walking across the intervening maps.
            let s = &sim.world().story;
            assert!(s.flag(73) && !s.flag(74));
            assert!(sim.world().player_idx(0).is_some());
        }
        let level = sim.world().story.chars[1].rec.level;
        event(&mut sim, n);
        event(&mut reference, n);
        compare(&sim, &reference, n);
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
            125 | 126 => {
                assert!(!s.flag(18));
                assert_eq!(s.flag(16), n == 126);
                assert!(!s.chars[0].skills.contains(&20));
            }
            127 => {
                assert!(s.flag(16) && s.flag(17) && s.flag(18));
                assert_eq!(s.chars[0].skills.iter().filter(|&&m| m == 20).count(), 1);
            }
            191 => {
                assert_eq!(s.current, 3);
                assert_eq!(s.chars[3].form, 25)
            }
            192 => {
                assert!(s.flag(44));
                assert_eq!(s.chars[3].form, 21);
            }
            260 => {
                assert!(s.flag(50) && s.chars[0].in_party());
                assert_eq!(s.current, 0);
                assert!(s.chars[0].skills.contains(&20));
            }
            314 => {
                assert!(s.flag(54));
                assert!(s.chars[0].in_party() && s.chars[1].in_party() && s.chars[4].in_party());
            }
            339 => assert_eq!(s.current, 0),
            342 => assert!(s.flag(74)),
            341 => {
                assert!(s.flag(73));
                assert_eq!(s.chars[4].form, 30);
                assert!(s.chars[4].skills.contains(&21) && !s.chars[4].skills.contains(&20));
            }
            344 => {
                assert!(s.flag(75));
                assert_eq!(s.current, 0);
                assert_eq!(s.chars[4].flags & 2, 0);
                assert!(s.chars[4].skills.contains(&20) && !s.chars[4].skills.contains(&21));
            }
            214 => {
                assert_eq!(s.current, 2);
                let saved = sim.save_mem();
                let other = reference.save_mem();
                if std::env::var("WF_R4_SCRIPTS").as_deref() == Ok("probes") {
                    identity::missing_partners(&mut sim);
                    sim.load_mem(&saved);
                }
                event(&mut sim, 218);
                event(&mut reference, 218);
                compare(&sim, &reference, 218);
                reference.load_mem(&other);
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
                assert!(s.flag(132));
                let rec = &s.chars[1].rec;
                let stats = (rec.str_, rec.pow, rec.end, rec.spd, rec.points);
                let expected = *trained.get_or_insert(((level + 25).min(200), stats));
                assert_eq!((rec.level, stats), expected, "duplicate Elder training grant");
            }
            457 => assert!(s.chars[0].skills.contains(&21) && !s.chars[0].skills.contains(&20)),
            458 => assert!(s.chars[0].skills.contains(&20) && !s.chars[0].skills.contains(&21)),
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
    drop(reference);
    // Endgame fixture. The two campaigns run the same unedited ending.
    for trilogy in [false, true] {
        let mut stock;
        let run = if trilogy {
            &mut sim
        } else {
            stock = launcher::story_sim(&packs, &[], None, a.seed).unwrap();
            gates::classic(&mut stock);
            exhibits::classic(&mut stock);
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
        assert!(clear.story.chars[0].skills.contains(&20));
        assert!(clear.story.chars[4].skills.contains(&20));
        assert!(clear.story.chars[0..5].iter().all(|c| c.in_party()));
        let chosen = clear.story.current;
        run.session.world.saves.pending = Some(Boot::Continue { slot: 0, chosen });
        advance(run, 0, 155);
        assert!(third::at_gate(run.world()));
        gates::paths(run, "return");
        gates::checkpoint_returns(run,lab);
        exhibits::check(run, &mut packs, lab);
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
