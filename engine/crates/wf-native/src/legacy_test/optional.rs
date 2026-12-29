//! Exercise the entire Journal from a normal II departure and a III revisit.
//! By default the input branches leave both recorded playthroughs intact.
//! WF_R6_JOURNAL instead keeps early claims on the full route through III.
mod guest;
mod field;
mod ring;

use super::{
    side_paths::{earnings, reload, return_home},
    *,
};
use wf_core::{
    eras,
    legacy::optional::{journal, outing, sequence, BEAT},
};

// Independent of the room table and its sorting. Reordering two labels
// must not silently remap an existing save's receipts.
const PAGES: [&[u16]; 7] = [
    &[
        206, 33, 134, 56, 218, 219, 220, 221, 222, 223, 224, 225, 226, 227, 228, 229, 230, 231, 232, 233, 234, 235,
        236, 237, 238, 239, 240, 241, 242, 1,
    ],
    &[211, 291, 292, 293, 294, 295, 296, 297, 298],
    &[212, 213, 214],
    &[302, 303, 305, 306, 400, 401, 402, 403, 404, 196],
    &[4, 48, 34, 57, 58, 62, 65, 66, 23, 24, 22, 208, 210],
    &[144, 154, 156, 157, 45, 215, 216, 217, 195],
    &[91, 97, 112, 114, 117, 115, 118, 1116, 119, 123],
];

fn select(sim: &mut Run, page: usize, index: usize) {
    assert_eq!(sim.hud().panel, Panel::Closed);
    sim.press(SELECT);
    sim.press(UP);
    sim.press(A);
    assert_eq!(sim.hud().panel, Panel::Journal { page: 0, index: 0 });
    for _ in 0..page {
        sim.press(RIGHT);
    }
    for _ in 0..index {
        sim.press(DOWN);
    }
    assert_eq!(sim.hud().panel, Panel::Journal { page, index });
    let entry = journal(&sim.world().story, page, index);
    assert_eq!((entry.id, entry.count), (PAGES[page][index], PAGES[page].len()));
}

pub(super) fn blocked(sim: &mut Run, page: usize, index: usize) {
    let before = earnings(&sim.world().story);
    let room = sim.hud().room;
    select(sim, page, index);
    sim.press(A);
    assert_eq!(
        sim.hud().panel,
        Panel::Journal { page, index },
        "{}",
        PAGES[page][index]
    );
    sim.press(B);
    assert_eq!(sim.hud().panel, Panel::Closed);
    assert_eq!(sim.hud().room, room);
    assert_eq!(earnings(&sim.world().story), before);
}

pub(super) fn enter(sim: &mut Run, page: usize, index: usize, lab: &lab::Lab) {
    select(sim, page, index);
    let id = PAGES[page][index];
    if !eras::has(&sim.world().story, eras::SECOND) && matches!(id, 33 | 230 | 295 | 212 | 400) {
        eprintln!("Journal open page {page} index {index} frame {}", sim.buttons.len());
    }
    sim.press(A);
    sim.ready();
    let h = sim.hud();
    assert!(h.room >= 600 && h.at.is_some(), "failed to launch {id}: {:?}", h.panel);
    assert_eq!(h.panel, Panel::Closed);
    assert_eq!(outing(&sim.world().story, h.room).id, id);
    assert_eq!(h.near, sim.world().story.ledger().unwrap().rewards.contains("optional.1"),
               "improved landing for {id}");
    // A temporary pickup room must never become a Continue destination.
    let mut saves = Saves::default();
    saves.set(0, Some(save_data(sim.world(), true)));
    assert!(lab.encode(&saves.slot_bytes(0)).is_err(), "outing {id} was saveable");
    for _ in 0..200 {
        if sim.hud().near {
            break;
        }
        sim.hold(RIGHT, 1);
    }
    sim.hold(0, 6);
    assert!(sim.hud().near, "cannot reach {id}");
}

pub(super) fn back(sim: &mut Run, key: u16, room: usize) {
    sim.press(key);
    sim.ready();
    let h = sim.hud();
    assert_eq!(h.panel, Panel::Closed);
    assert_eq!(h.room, room);
    assert_eq!(h.hero, h.pad);
}

fn cancel(sim: &mut Run, lab: &lab::Lab) {
    let room = sim.hud().room;
    let before = earnings(&sim.world().story);
    enter(sim, 0, 0, lab);
    back(sim, B, room);
    enter(sim, 0, 0, lab);
    sim.press(A);
    assert_eq!(sim.hud().panel, Panel::Found);
    back(sim, B, room);
    assert_eq!(earnings(&sim.world().story), before);
    reload(sim, lab);
}

pub(super) fn drill(sim: &mut Run, id: u16) {
    let keys = sequence(id);
    assert!(keys.len() >= 2);
    assert!(matches!(sim.hud().panel, Panel::Drill { step: 0, .. }));
    if id == 212 {
        let before = earnings(&sim.world().story);
        sim.press(keys[0]);
        assert!(matches!(sim.hud().panel, Panel::Drill { step: 1, .. }));
        sim.press(B);
        assert_eq!(sim.hud().panel, Panel::Closed);
        sim.press(A | wf_view::buttons::L);
        sim.press(UP); // Round one begins with Left.
        assert_eq!(sim.hud().panel, Panel::Closed);
        sim.press(A | wf_view::buttons::L);
        sim.hold(0, BEAT as usize);
        assert_eq!(sim.hud().panel, Panel::Closed);
        assert!(sim.hud().near);
        assert_eq!(earnings(&sim.world().story), before);
        sim.press(A | wf_view::buttons::L);
    }
    for (i, &key) in keys.iter().enumerate() {
        assert!(
            matches!(sim.hud().panel, Panel::Drill { step, .. } if step == i),
            "drill {id} step {i}"
        );
        sim.press(key);
    }
}

fn reject_forged(sim: &Run, lab: &lab::Lab) {
    for key in [
        "optional.0206",
        "optional.66",
        "optional.123",
        "optional.93",
        "optional.210",
        "optional.45",
        "optional.156",
        "optional.999",
        "optional.1",
        "optional.298",
        "optional.214",
        "optional.196",
    ] {
        let mut d = save_data(sim.world(), true);
        d.story.ledger_mut().unwrap().rewards.insert(key.to_owned());
        let mut saves = Saves::default();
        saves.set(0, Some(d));
        assert!(lab.encode(&saves.slot_bytes(0)).is_err(), "accepted {key}");
    }
}

// Slot compatibility checks use detached data. The playthrough itself earns
// every receipt via controls and never loads a fabricated progress state.
fn old_relay(sim: &Run, lab: &lab::Lab) {
    for (ids, accepted) in [
        (&[91, 116][..], true), (&[91, 116, 117], true), (&[91, 116, 93, 123], true),
        (&[91, 114, 115], false), (&[91, 114, 118], false), (&[91, 116, 1116], false),
        (&[91, 116, 93, 117], false), (&[91, 114, 117, 123], false),
    ] {
        let mut d = save_data(sim.world(), true);
        for id in ids {
            d.story.ledger_mut().unwrap().rewards.insert(format!("optional.{id}"));
        }
        if accepted {
            for index in [3, 5, 7] {
                assert_eq!(journal(&d.story, 6, index).locked, Some("Complete"));
                let fitted = ids.contains(&93) || ids.contains(&(117 + (index - 3) as i32 / 2));
                assert_eq!(journal(&d.story, 6, index + 1).locked, fitted.then_some("Complete"));
            }
        }
        let mut saves = Saves::default();
        saves.set(0, Some(d));
        assert_eq!(lab.encode(&saves.slot_bytes(0)).is_ok(), accepted, "relay receipts {ids:?}");
    }
}

// The four original pages are still replayed separately by tests/journal.py.
// Branch here so the added inputs never change that recording or its slot.
fn visit_pages(sim: &mut Run, lab: &lab::Lab, post: bool) {
    let start = sim.app.sim.snapshot().unwrap();
    let offset = sim.buttons.len();
    let room = sim.hud().room;
    old_relay(sim, lab);
    for (page, index) in [(4, 2), (4, 3), (4, 4), (4, 5), (4, 6), (4, 7), (4, 9), (4, 10),
                          (4, 11), (4, 12), (5, 2), (5, 3), (5, 4), (6, 1), (6, 2),
                          (6, 3), (6, 4), (6, 5), (6, 6), (6, 7), (6, 8), (6, 9)] {
        blocked(sim, page, index);
    }
    for (page, ids) in PAGES.iter().enumerate().skip(4) {
        assert!(legacy::optional::PAGES[page].starts_with("Memories of "));
        let mut order = (0..ids.len()).collect::<Vec<_>>();
        // The three generators may be shut off in any order.
        if post && page == 6 {
            order = vec![0, 7, 8, 3, 4, 5, 6, 9, 2, 1];
        }
        for index in order {
            let id = ids[index];
            if !post && (215..=217).contains(&id) {
                let choice = (id - 215) as usize;
                assert_ne!(sim.world().story.current, [1, 10, 4][choice]);
                blocked(sim, page, index);
                sim.fly(4, choice);
                assert_eq!(sim.world().story.current, [1, 10, 4][choice]);
            }
            let before = sim.world().story.clone();
            let entry = journal(&before, page, index);
            assert_eq!(entry.locked, None, "visit {id}");
            if matches!(id, 97 | 112 | 123) {
                let last = if post { id == 97 } else { id == 123 };
                assert_eq!(entry.result.contains("barrier came down"), last);
            }
            assert!(entry.result.lines().count() <= 2);
            assert!(entry.result.lines().all(|s| s.len() <= 33));
            enter(sim, page, index, lab);
            assert!(!legacy::optional::guest(sim.hud().room));
            sim.press(A);
            if !sequence(id).is_empty() {
                drill(sim, id);
            }
            assert_eq!(sim.hud().panel, Panel::Found);
            assert_eq!(earnings(&sim.world().story), earnings(&before));
            if matches!(id, 4 | 66 | 217 | 114 | 115 | 1116 | 117..=119) {
                back(sim, B, room);
                assert_eq!(earnings(&sim.world().story), earnings(&before));
                enter(sim, page, index, lab);
                sim.press(A);
                if !sequence(id).is_empty() {
                    drill(sim, id);
                }
            }
            back(sim, A, room);
            let mut expected = before;
            assert!(expected.ledger_mut().unwrap().rewards.insert(format!("optional.{id}")));
            let after = &sim.world().story;
            assert_eq!(after.current, expected.current);
            assert_eq!(after.ledger().unwrap().quests, expected.ledger().unwrap().quests);
            assert_eq!(earnings(after), earnings(&expected), "duplicate payout at {id}");
            assert_eq!(journal(after, page, index).locked, Some("Complete"));
            if page == 6 {
                let count = [97, 112, 123].into_iter().filter(|id| {
                    expected.ledger().unwrap().rewards.contains(&format!("optional.{id}"))
                }).count();
                assert_eq!(journal(after, page, index).progress, format!("{count}/3 off"));
            }
            reload(sim, lab);
            blocked(sim, page, index);
            if matches!(id, 114 | 115 | 1116) {
                for other in [3, 5, 7] {
                    if other != index {
                        blocked(sim, 6, other);
                        blocked(sim, 6, other + 1);
                    }
                }
                blocked(sim, 6, 9);
                assert_eq!(journal(&sim.world().story, 6, index + 1).locked, None);
            }
            eprintln!("R3 visit {id} map {} postgame {post} slot {} saved once", entry.map, expected.current);
        }
    }
    assert!(sim.app.sim.restore(&start));
    sim.buttons.truncate(offset);
}

fn tracing() -> bool {
    std::env::var_os("WF_R6_JOURNAL").is_some()
}

// Generate inputs from the real Epilogue save. The release executable
// plays the resulting stream in its own campaign and must save the same rewards.
#[test]
#[ignore = "requires the earned West City profile from tests/r6_continuous.py"]
fn earned_return() {
    use std::{fs, path::Path};
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..").canonicalize().unwrap();
    let dir = Path::new(&std::env::var_os("WF_R6_EPILOGUE").unwrap()).canonicalize().unwrap();
    assert!(dir.starts_with(root.join("checks")) && tracing());
    let mut a = default_args(dir.clone());
    a.no_mods = true;
    a.content = root.join("userdata/content");
    a.campaign = legacy::ID.into();
    a.story_launch = Some(Some(0));
    lab::configure(&mut a).unwrap();
    let lab = a.profile.lab.as_ref().unwrap();
    let app = make_app(&a, load_packs(&a).unwrap()).unwrap();
    let mut sim = revisit(app, lab);
    assert!(eras::has(&sim.world().story, legacy::third::CREDITS));
    sim.fly(3, 0);
    sim.fly(1, 0);
    assert_eq!(claims(&mut sim, lab, 0..4, "deferred"), 52);
    return_home(&mut sim);
    sim.fly(1, 0);
    blocked(&mut sim, 3, 9);
    trace(&sim, "returned", 0);
    assert_eq!(sim.hud().hero, sim.hud().pad);
    let previous = sim.world().saves.generation;
    sim.hold(A, 3);
    sim.hold(0, 172);
    sim.hold(A, 3);
    sim.hold(0, 150);
    assert_ne!(sim.world().saves.generation, previous);
    let saved = sim.world().saves.slot(0).unwrap();
    assert_eq!(earnings(&saved.story), earnings(&sim.world().story));
    fs::write(dir.join("return.txt"), sim.script()).unwrap();
}

const TEAM: [usize; 5] = [0, 1, 4, 9, 10];

fn trace(sim: &Run, step: &str, id: u16) {
    let s = &sim.world().story;
    let row = serde_json::json!({
        "step": step, "id": id, "frame": sim.buttons.len(), "z": s.zenie,
        "xp": TEAM.map(|i| s.chars[i].rec.xp), "levels": TEAM.map(|i| s.chars[i].rec.level),
        "points": TEAM.map(|i| s.chars[i].rec.points),
        "receipts": s.ledger().unwrap().rewards.iter().filter(|k| k.starts_with("optional.")).count()
    });
    eprintln!("R6 journal {row}");
}

pub(super) fn early(sim: &mut Run, lab: &lab::Lab, goal: &str) {
    if !tracing() || eras::has(&sim.world().story, eras::SECOND) {
        return;
    }
    let page = match goal {
        "ii.yamcha" => 2,
        "ii.absorb18" if sim.world().story.ledger().unwrap().quests.contains_key("ii.yamcha") => 0,
        "ii.ship" => 1,
        legacy::second::EXIT => 3,
        _ => return,
    };
    // Outings return to the current objective. Keep spending and travel
    // inputs in the recording, including the switch back to Trunks.
    sim.fly(0, 0);
    sim.fly(1, 0);
    let leader = sim.world().story.current;
    claims(sim, lab, page..page + 1, goal);
    if page == 3 {
        sim.fly(4, 3);
        reload(sim, lab);
        for (page, index) in [(0, 29), (1, 8), (2, 0), (2, 1), (2, 2), (3, 9)] {
            blocked(sim, page, index);
        }
    }
    assert_eq!(sim.world().story.current, leader);
    assert_eq!(sim.hud().goal.unwrap().id, goal);
}

pub(super) fn crossed(sim: &Run) {
    let s = &sim.world().story;
    if tracing() && s.ledger().unwrap().quests.contains_key("ii.cooler") {
        for &id in PAGES.iter().take(4).flat_map(|page| page.iter()) {
            assert!(s.ledger().unwrap().rewards.contains(&format!("optional.{id}")));
        }
        trace(sim, "crossing", 0);
    }
}

fn claims(sim: &mut Run, lab: &lab::Lab, pages: std::ops::Range<usize>, step: &str) -> usize {
    let s = &sim.world().story;
    let post = eras::has(s, eras::SECOND);
    let quests = s.ledger().unwrap().quests.clone();
    let mut expected = s.ledger().unwrap().rewards.clone();
    let room = sim.hud().room;
    if tracing() {
        trace(sim, step, 0);
    }
    let mut count = 0;
    for page in pages {
        let ids = PAGES[page];
        for (index, &id) in ids.iter().enumerate() {
            match id {
                33 => blocked(sim, 0, 4),
                134 => blocked(sim, 0, 3),
                56 => blocked(sim, 0, 5),
                242 => blocked(sim, 0, 29),
                297 => blocked(sim, 1, 8),
                306 => blocked(sim, 3, 4),
                404 => blocked(sim, 3, 9),
                _ => {}
            }
            // Before the absorption scene, capsule 234 also needs Vegeta.
            let required = match id {
                228 => Some((1, 0)),
                234 if step == "ii.absorb18" => Some((4, 2)),
                _ => None,
            };
            let switch = required.filter(|&(slot, _)| !post && sim.world().story.current != slot);
            let prior = if let Some((_, choice)) = switch {
                blocked(sim, page, index);
                let old = [1, 10, 4, 9].iter().position(|&slot| slot == sim.world().story.current).unwrap();
                sim.fly(4, choice);
                Some(old)
            } else {
                None
            };
            if id == 404 {
                travel::guest_wait(sim.world(), lab);
            }
            if id == 196 {
                travel::guest(sim.world(), lab);
            }
            if page == 3 && index < 4 {
                // The Party order differs from the Journal's trophy order.
                let (choice, slot) = [(0, 1usize), (1, 10), (3, 9), (2, 4)][index];
                assert!(sim.world().story.chars[slot].rec.level >= 50);
                if !post {
                    assert_ne!(sim.world().story.current as usize, slot);
                    blocked(sim, page, index);
                    sim.fly(4, choice);
                    assert_eq!(sim.world().story.current as usize, slot);
                }
            }
            let s = &sim.world().story;
            let before = earnings(s);
            let leader = s.current;
            let cash = s.zenie;
            let xp = TEAM.map(|i| s.chars[i].rec.xp);
            let points = TEAM.map(|i| (s.chars[i].rec.level, s.chars[i].rec.points));
            let extra = std::env::var_os("WF_R7_ROAM").is_some();
            if extra && id == 211 && post { field::lobby(sim, lab); }
            if extra && matches!(id, 400 | 196) { field::explore(sim,id,post); }
            if extra && legacy::contacts::physical(id) {
                travel::normal_contact(sim.world(), journal(&sim.world().story, page, index).map, id);
            }
            enter(sim, page, index, lab);
            field::check(sim,id);
            if matches!(id, 400..=404 | 196) {
                guest::circuit(sim, id, post);
            }
            if !post && matches!(id, 400 | 196) {
                eprintln!("Hercule field {id} frame {}", sim.buttons.len());
            }
            if page == 2 || page == 3 && (4..=8).contains(&index) {
                ring::win(sim, id);
            } else {
                sim.press(A);
                if id == 196 {
                    for page in 0..legacy::optional::FINALE.len() {
                        assert_eq!(sim.hud().panel, Panel::Finale { page });
                        sim.app.sim.view(&mut sim.app.view);
                        let guests = sim.app.view.sprites.iter()
                            .filter(|s| (u32::MAX-83..=u32::MAX-80).contains(&s.entity)).count();
                        assert_eq!(guests, if page == 2 { 4 } else { 0 });
                        if page == 2 {
                            let cameo = sim.app.view.sprites.iter().find(|s| s.entity == u32::MAX - 81).unwrap();
                            assert!(cameo.sheet.ends_with("_piccolo"), "wrong guest {}", cameo.sheet);
                        }
                        sim.hold(0, 45);
                        sim.press(A);
                    }
                }
            }
            assert_eq!(sim.hud().panel, Panel::Found, "{id}");
            if !post && id == 196 {
                eprintln!("Hercule ending frame {}", sim.buttons.len());
            }
            assert_eq!(earnings(&sim.world().story), before, "early payout for {id}");
            back(sim, A, room);
            let s = &sim.world().story;
            assert_eq!(s.current, leader);
            let payment = match id {
                1 | 298 => 250,
                196 => 500,
                _ => 0,
            };
            assert_eq!(s.zenie, cash + payment);
            assert_eq!(
                TEAM.map(|i| s.chars[i].rec.xp),
                xp.map(|value| value + if page == 2 { 500 } else { 0 }),
                "training payout {id}"
            );
            for (slot, (level, prior)) in TEAM.into_iter().zip(points) {
                let r = &s.chars[slot].rec;
                let normal = |lv: i32| lv.min(60) / 3 + (lv - 60).max(0) * 3;
                let added = if page == 2 && slot == 1 { 3 } else { 0 };
                assert_eq!(r.points - prior, normal(r.level) - normal(level) + added, "{slot}/{id}");
            }
            assert_eq!(s.ledger().unwrap().quests, quests);
            assert!(expected.insert(format!("optional.{id}")));
            assert_eq!(s.ledger().unwrap().rewards, expected, "receipt {id}");
            assert_eq!(journal(s, page, index).locked, Some("Complete"));
            if index == ids.len() / 2 || index + 1 == ids.len() {
                reload(sim, lab);
            }
            blocked(sim, page, index);
            if tracing() {
                trace(sim, step, id);
            }
            eprintln!("R3 outing {id} map {} postgame {post} paid {payment} once", journal(&sim.world().story, page, index).map);
            if let Some(old) = prior {
                sim.fly(4, old);
            }
            count += 1;
        }
    }
    count
}

pub(super) fn probe(sim: &mut Run, lab: &lab::Lab) {
    let post = eras::has(&sim.world().story, eras::SECOND);
    if tracing() && !post {
        early(sim, lab, legacy::second::EXIT);
        return;
    }
    let start = sim.app.sim.snapshot().unwrap();
    let hash = sim.app.sim.state_hash();
    let offset = sim.buttons.len();
    let s = &sim.world().story;
    if !post {
        guest::dojo(sim.world());
    }
    let quests = s.ledger().unwrap().quests.clone();
    assert!(!s.ledger().unwrap().rewards.iter().any(|r| r.starts_with("optional.")));
    // Outings return to the active objective or Kame Island in free play.
    sim.fly(if post { 3 } else { 0 }, 0);
    sim.fly(1, 0);
    reject_forged(sim, lab);
    for (page, index) in [(0, 1), (1, 1), (2, 1), (3, 4), (3, 5), (3, 9)] {
        blocked(sim, page, index);
    }
    cancel(sim, lab);
    let count = claims(sim, lab, 0..4, "deferred");
    assert_eq!(count, 52);
    visit_pages(sim, lab, post);
    if post {
        // Keep the paid collection through West City and the return to
        // Kame Island, including the first legal save after the crossing.
        let paid = earnings(&sim.world().story);
        return_home(sim);
        assert_eq!(sim.hud().room, 0);
        reload(sim, lab);
        assert_eq!(earnings(&sim.world().story), paid);
        assert_eq!(sim.world().story.ledger().unwrap().quests, quests);
        blocked(sim, 3, 9);
        if tracing() {
            trace(sim, "returned", 0);
        }
    } else {
        let file = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../../../checks")
            .join(format!("legacy-run-{}", std::process::id()))
            .join("journal.txt");
        std::fs::write(file, sim.script()).unwrap();
    }
    assert!(sim.app.sim.restore(&start));
    assert_eq!(sim.app.sim.state_hash(), hash);
    sim.buttons.truncate(offset);
    // Keep the historical warm-up marker consumed by the earlier audits.
    eprintln!("Journal: {count} claims, 8 drills, postgame {post}");
    eprintln!("R7 Journal: 8 bouts won and finale accepted, postgame {post}");
}
