//! Legacy II stat capsule and physical pickup controller regression.
use super::*;
use legacy::optional::{journal, outing};
use std::{fs, path::Path};
use wf_core::{eras, story::Story};

// Independent expectations in source-flag order. The two enemy awards
// follow the 28 one-shot field flags.
const ITEMS: [u8; 30] = [
    9, 3, 2, 5, 9, 3, 9, 10, 4, 7, 3, 4, 6, 5, 8, 2, 5, 8, 2, 9, 3, 2, 6, 8, 6, 2, 3, 10, 7, 4,
];
const PAGE: usize = 7;

pub(super) fn check_ball(sim: &Run, goal: &legacy::Step) {
    let Some(n) = goal.id.strip_prefix("ii.ball.") else {
        return;
    };
    let n = n.parse::<u16>().unwrap();
    let mut view = wf_view::RenderView::default();
    sim.app.sim.view(&mut view);
    let h = sim.hud();
    let items: Vec<_> = view
        .sprites
        .iter()
        .filter_map(|p| match p.frame {
            wf_view::FrameSel::Frame { index: i @ 26..=32, .. } if p.sheet == "effects/field_items" => {
                Some((p.x, p.y, i))
            }
            _ => None,
        })
        .collect();
    if n == 4 && !h.won {
        assert!(items.is_empty(), "Tao has not been defeated");
    } else {
        let (x, y) = h.at.unwrap();
        assert_eq!(items.len(), 1, "ball {n}");
        assert_eq!((items[0].0, items[0].2), (x, 25 + n));
        assert!((8..=9).contains(&(y - items[0].1)));
    }
    eprintln!("R7 ball {n} won {} sprites {items:?}", h.won);
}

fn select(sim: &mut Run, index: usize) {
    assert_eq!(sim.hud().panel, Panel::Closed);
    for k in [SELECT, UP, A, LEFT] {
        sim.press(k);
    }
    for _ in 0..index {
        sim.press(DOWN);
    }
    assert_eq!(sim.hud().panel, Panel::Journal { page: PAGE, index });
}

fn stats(s: &Story) -> Vec<[i32; 4]> {
    s.chars
        .iter()
        .map(|c| {
            let r = &c.rec;
            [r.str_, r.pow, r.end, r.points]
        })
        .collect()
}

fn verify_placement(sim: &Run, id: u16, expected: bool) {
    let mut view = wf_view::RenderView::default();
    sim.app.sim.view(&mut view);
    let count = view
        .sprites
        .iter()
        .filter(|p| {
            p.sheet == "effects/field_items"
                && p.entity == u32::MAX - 5000 - u32::from(id)
                && matches!(p.frame, wf_view::FrameSel::Frame { index: 22, .. })
        })
        .count();
    assert_eq!(count, usize::from(expected), "pickup {id}");
}

fn collect(sim: &mut Run, index: usize, cancel: bool) {
    let id = match index {
        28 => 1190,
        29 => 190,
        _ => 244 + index as u16,
    };
    let before = sim.world().story.clone();
    let mut expected = stats(&before);
    let data = journal(&before, PAGE, index);
    assert_eq!(
        (data.id, data.count, data.locked),
        (id, ITEMS.len(), None),
        "blocked {id}"
    );
    select(sim, index);
    sim.press(A);
    sim.ready();
    assert_eq!(outing(&before, sim.hud().room).id, id);
    for _ in 0..150 {
        if sim.hud().near {
            break;
        }
        sim.hold(RIGHT, 1);
    }
    sim.hold(0, 6);
    assert!(sim.hud().near);
    verify_placement(sim, id, true);
    sim.press(A);
    verify_placement(sim, id, false);
    let active = before.current as usize;
    assert_eq!(sim.hud().panel, Panel::Allocate { slot: active });
    sim.press(LEFT);
    assert_ne!(sim.hud().panel, Panel::Allocate { slot: active });
    sim.press(RIGHT);
    assert_eq!(sim.hud().panel, Panel::Allocate { slot: active });
    for _ in 0..index % 5 {
        sim.press(RIGHT);
    }
    let Panel::Allocate { slot } = sim.hud().panel else {
        panic!("missing choice for {id}")
    };
    let preview = legacy::collect::preview(&before, id, slot);
    assert!(preview.lines().all(|s| s.len() <= 33), "{preview}");
    assert_eq!(stats(&sim.world().story), expected);
    assert_eq!(sim.world().story.ledger(), before.ledger());
    sim.press(if cancel { B } else { A });
    sim.ready();
    assert_eq!(sim.hud().hero, sim.hud().pad);
    let after = &sim.world().story;
    let mut ledger = before.ledger().unwrap().clone();
    if !cancel {
        let item = ITEMS[index];
        let axis = ((item - 2) / 3) as usize;
        let size = [1, 3, 5][((item - 2) % 3) as usize];
        let delta = if id == 190 {
            0
        } else {
            size.min((100 - expected[slot][axis]).max(0))
        };
        expected[slot][axis] += delta;
        expected[slot][3] += size - delta;
        if id == 190 {
            assert!(ledger.events.insert("ii.field.322".into()));
        } else {
            assert!(ledger.rewards.insert(format!("optional.{id}")));
        }
    }
    assert_eq!(stats(after), expected, "payout {id}");
    assert_eq!(after.ledger(), Some(&ledger), "receipt {id}");
    assert_eq!(after.current, before.current);
    assert_eq!(after.zenie, before.zenie);
    assert_eq!(after.supplies, before.supplies);
    assert_eq!(after.equipment, before.equipment);
    assert_eq!(journal(after, PAGE, index).locked, (!cancel).then_some("Complete"));
    if !cancel {
        select(sim, index);
        sim.press(A);
        assert_eq!(sim.hud().panel, Panel::Journal { page: PAGE, index });
        sim.press(B);
        assert_eq!(stats(&sim.world().story), expected);
    }
    eprintln!(
        "R7 capsule {id} item {} slot {slot} cancel {cancel} end {}",
        ITEMS[index],
        sim.buttons.len()
    );
}

#[test]
#[ignore = "uses an isolated, controller-earned II or III revisit save"]
fn capsules() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../..")
        .canonicalize()
        .unwrap();
    let dir = Path::new(&std::env::var_os("WF_R7_COLLECT").unwrap())
        .canonicalize()
        .unwrap();
    assert!(dir.starts_with(root.join("checks")));
    let mut a = default_args(dir.clone());
    a.no_mods = true;
    a.content = root.join("userdata/content");
    a.campaign = legacy::ID.into();
    a.story_launch = Some(Some(0));
    lab::configure(&mut a).unwrap();
    let app = make_app(&a, load_packs(&a).unwrap()).unwrap();
    let mut sim = Run { app, buttons: vec![] };
    sim.hold(0, 185);
    sim.ready();
    let post = eras::has(&sim.world().story, eras::SECOND);
    assert!(eras::has(&sim.world().story, "ii.patrol.322.0"));
    for i in 0..ITEMS.len() {
        let index = if post { ITEMS.len() - i - 1 } else { i };
        if matches!(index, 19 | 21 | 28 | 29) {
            collect(&mut sim, index, true);
        }
        collect(&mut sim, index, false);
        assert_eq!(
            journal(&sim.world().story, PAGE, index).progress,
            format!("{}/30 found", i + 1)
        );
    }
    let before = sim.world().saves.generation;
    sim.hold(A, 3);
    sim.hold(0, 172);
    sim.hold(A, 3);
    sim.hold(0, 170);
    assert_ne!(sim.world().saves.generation, before);
    let saved = sim.world().saves.slot(0).unwrap();
    assert_eq!(stats(&saved.story), stats(&sim.world().story));
    assert_eq!(saved.story.ledger(), sim.world().story.ledger());
    fs::write(dir.join("collect.txt"), sim.script()).unwrap();
    eprintln!("R7 collected 30 post {post} including guard, Cooler and both triggers");
}
