//! R8 private controller checks. Each branch begins with a fresh load of
//! an earned profile. Most native approaches are staged in the target room.
use super::*;
use std::fs;
use wf_app::story::StoryState;
use wf_core::field::{AreaId, Mode};

type Loc = (i32, i32, i32);
fn loc(sim: &StorySim) -> Loc {
    let a = sim.world().field.as_ref().unwrap().area;
    (a.world, a.area, a.variant)
}

fn ready(sim: &StorySim) -> bool {
    let w = sim.world();
    w.player_idx(0).is_some()
        && !sim.host().running()
        && !menu::active(w)
        && w.field
            .as_ref()
            .is_some_and(|f| f.arrival.is_none() && !f.busy && matches!(f.mode, Mode::Normal))
}

fn resume(sim: &mut StorySim, start: &StoryState, raw: &[u8]) {
    sim.load_mem(start);
    let slots = &mut sim.session.world.saves;
    slots.set_slot_bytes(0, raw);
    let chosen = slots.slot(0).unwrap().story.current;
    slots.pending = Some(Boot::Continue { slot: 0, chosen });
    // Enemy AI is already active after Continue. Compare at the end of
    // the fade, before idling can allow further hits and knockback.
    for _ in 0..200 {
        advance(sim, 0, 1);
        if ready(sim) {
            return;
        }
    }
    assert!(
        ready(sim),
        "continue failed in {:?}: {}",
        loc(sim),
        sim.host().thread_summary()
    );
}

fn write_slot(sim: &mut StorySim, lab: &lab::Lab, target: Loc, party: bool) -> Vec<u8> {
    assert!(ready(sim));
    assert_eq!(loc(sim), target);
    let generation = sim.world().saves.generation;
    let elapsed = sim.world().story.play_frames;
    let mut seen = false;
    for frame in 0..650 {
        if sim
            .world()
            .menu
            .stack
            .iter()
            .any(|m| matches!(m, menu::Screen::Save(_)))
        {
            seen = true;
        }
        if sim.world().saves.generation != generation {
            break;
        }
        if frame == 1 {
            // An A press must enter the interaction through a real trigger.
            assert!(
                sim.host().running() || menu::active(sim.world()),
                "no pad trigger {target:?}"
            );
        }
        advance(sim, if frame % 9 == 0 { A } else { 0 }, 1);
    }
    let slots = &sim.world().saves;
    assert!(seen, "no save menu {target:?}");
    assert_eq!(slots.generation, generation + 1, "{target:?}");
    let d = slots.slot(0).unwrap();
    assert_eq!((d.world, d.area, d.variant), target);
    assert_eq!(d.flag, party, "wrong save type at {target:?}");
    assert!(d.story.play_frames >= elapsed);
    let raw = slots.slot_bytes(0);
    let encoded = lab
        .encode(&raw)
        .unwrap_or_else(|err| panic!("encode {target:?}: {err}"));
    assert_eq!(lab.decode(&encoded).unwrap(), raw);
    raw
}

fn check_twice(sim: &mut StorySim, title: &StoryState, lab: &lab::Lab, target: Loc, party: bool) {
    for _ in 0..2 {
        let saved = write_slot(sim, lab, target, party);
        let d = sim.world().saves.slot(0).unwrap().clone();
        resume(sim, title, &saved);
        assert_eq!(loc(sim), target);
        let actual = save_data(sim.world(), party);
        assert_eq!(
            (actual.x, actual.y),
            (d.x, d.y),
            "moved on Continue {target:?}"
        );
        assert!(actual.story.play_frames >= d.story.play_frames);
        assert_eq!(actual.story.zenie, d.story.zenie);
        assert_eq!(actual.story.equipment, d.story.equipment);
        assert_eq!(actual.story.supplies, d.story.supplies);
        assert!(
            actual.story.ledger() == d.story.ledger(),
            "ledger changed at {target:?}"
        );
    }
    eprintln!(
        "R8 pad {} {} {} {}",
        target.0,
        target.1,
        target.2,
        u8::from(party)
    );
}

#[test]
#[ignore = "requires private R8 pad profiles"]
fn save_points() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../..")
        .canonicalize()
        .unwrap();
    let dir = Path::new(&std::env::var_os("WF_R8_PADS").unwrap())
        .canonicalize()
        .unwrap();
    assert!(dir.starts_with(root.join("checks")));
    let mut a = default_args(dir.clone());
    a.content = root.join("userdata/content");
    a.campaign = legacy::ID.into();
    a.story_launch = Some(Some(0));
    lab::configure(&mut a).unwrap();
    let lab = a.profile.lab.as_ref().unwrap();
    let load = |key: &str| {
        lab.decode(&fs::read(dir.join(format!("{key}.sav"))).unwrap())
            .unwrap()
    };
    let revisit = load("revisit");
    let pre = load("early");
    let late = load("late");
    let packs = load_packs(&a).unwrap();
    let mut sim = launcher::title_sim(&packs, &[], a.seed).unwrap();
    lab.pack
        .install(Arc::make_mut(&mut sim.session.data))
        .unwrap();
    sim.session.world.data = Arc::clone(&sim.session.data);
    let title = sim.save_mem();
    for pad in &lab.pads {
        let (world, area, variant) = pad.loc;
        // The earned 10-30 arrival is particularly important. A nearby foe
        // attacks during idle time, including the end of the Continue fade.
        let early = world == 12 || pad.loc == (10, 30, 1);
        resume(&mut sim, &title, if early { &pre } else { &late });
        assert_eq!(loc(&sim), if early { (10, 30, 1) } else { (4, 1, 1) });
        if loc(&sim) != pad.loc {
            let [x, y, w, h] = pad.rect;
            let (x, y) = (x + w / 2, y + h / 2);
            field::load_area(
                &mut sim.session.world,
                AreaId {
                    world,
                    area,
                    variant,
                },
                x,
                y,
                None,
            );
            field::finish_arrival(&mut sim.session.world);
            advance(&mut sim, 0, 12);
        }
        assert_eq!(
            lab.checkpoint_pad(sim.world()),
            pad.party,
            "checkpoint {:?}",
            pad.loc
        );
        check_twice(&mut sim, &title, lab, pad.loc, pad.party);
        let mut d = save_data(sim.world(), pad.party);
        if matches!((world, area), (6, 1) | (12, 1 | 27)) {
            // A closed pad must fail even with a freshly encoded slot.
            if world == 6 {
                d.story.set_flag(131, true);
                d.story.set_flag(132, false);
            } else {
                d.story.set_flag(95, true);
            }
            let mut invalid = Saves::default();
            invalid.set(0, Some(d));
            assert!(
                lab.encode(&invalid.slot_bytes(0)).is_err(),
                "disabled pad {:?}",
                pad.loc
            );
        }
    }
    assert_eq!(lab.pack.rooms.len(), 102);
    for room in 0..lab.pack.rooms.len() {
        resume(&mut sim, &title, &revisit);
        assert_eq!(loc(&sim), (99, 1, 1));
        press(&mut sim, SELECT);
        for _ in 0..3 {
            press(&mut sim, DOWN);
        }
        for _ in 0..room.min(102 - room) {
            press(&mut sim, if room <= 51 { RIGHT } else { LEFT });
        }
        press(&mut sim, A);
        advance(&mut sim, 0, 160);
        check_twice(&mut sim, &title, lab, (99, room as i32 + 1, 1), true);
    }
}
