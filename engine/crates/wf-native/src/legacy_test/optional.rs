//! Exercise the entire Journal from a normal II departure and a III revisit.
//! These input branches leave both recorded playthroughs exactly as found.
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
const PAGES: [&[u16]; 4] = [
    &[
        206, 33, 134, 56, 218, 219, 220, 221, 222, 223, 224, 225, 226, 227, 228, 229, 230, 231, 232, 233, 234, 235,
        236, 237, 238, 239, 240, 241, 242, 1,
    ],
    &[211, 291, 292, 293, 294, 295, 296, 297, 298],
    &[212, 213, 214],
    &[302, 303, 305, 306, 400, 401, 402, 403, 404, 196],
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

fn blocked(sim: &mut Run, page: usize, index: usize) {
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

fn enter(sim: &mut Run, page: usize, index: usize, lab: &lab::Lab) {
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
    assert_eq!(h.near, page != 0, "improved landing for {id}");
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

fn back(sim: &mut Run, key: u16, room: usize) {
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

fn drill(sim: &mut Run, id: u16) {
    let keys = sequence(id);
    assert!(keys.len() >= 2);
    assert!(matches!(sim.hud().panel, Panel::Drill { step: 0, .. }));
    if id == 212 {
        let before = earnings(&sim.world().story);
        sim.press(keys[0]);
        assert!(matches!(sim.hud().panel, Panel::Drill { step: 1, .. }));
        sim.press(B);
        assert_eq!(sim.hud().panel, Panel::Closed);
        sim.press(A);
        sim.press(UP); // Round one begins with Left.
        assert_eq!(sim.hud().panel, Panel::Closed);
        sim.press(A);
        sim.hold(0, BEAT as usize);
        assert_eq!(sim.hud().panel, Panel::Closed);
        assert!(sim.hud().near);
        assert_eq!(earnings(&sim.world().story), before);
        sim.press(A);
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

pub(super) fn probe(sim: &mut Run, lab: &lab::Lab) {
    let start = sim.app.sim.snapshot().unwrap();
    let hash = sim.app.sim.state_hash();
    let offset = sim.buttons.len();
    let s = &sim.world().story;
    let post = eras::has(s, eras::SECOND);
    let quests = s.ledger().unwrap().quests.clone();
    let mut expected = s.ledger().unwrap().rewards.clone();
    assert!(!expected.iter().any(|r| r.starts_with("optional.")));
    // Outings return to the active objective or Kame Island in free play.
    sim.fly(if post { 3 } else { 0 }, 0);
    sim.fly(1, 0);
    let room = sim.hud().room;
    reject_forged(sim, lab);
    for (page, index) in [(0, 1), (1, 1), (2, 1), (3, 4), (3, 5), (3, 9)] {
        blocked(sim, page, index);
    }
    cancel(sim, lab);
    let mut count = 0;
    for (page, ids) in PAGES.iter().enumerate() {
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
            let prior = if id==228 && !post && sim.world().story.current!=1 {
                blocked(sim,page,index);
                let old = [1,10,4,9].iter().position(|&slot|slot==sim.world().story.current).unwrap();
                sim.fly(4,0);
                Some(old)
            } else {None};
            if id==404 { travel::guest_wait(sim.world(),lab); }
            if id==196 { travel::guest(sim.world(),lab); }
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
            let xp = [0usize, 1, 4, 9, 10].map(|i| s.chars[i].rec.xp);
            let points = s.chars[1].rec.points;
            enter(sim, page, index, lab);
            if !post && matches!(id, 400 | 196) {
                eprintln!("Hercule field {id} frame {}", sim.buttons.len());
            }
            sim.press(A);
            if !post && id == 400 {
                eprintln!("Hercule drill frame {}", sim.buttons.len());
            }
            if page == 2 || page == 3 && (4..=8).contains(&index) {
                drill(sim, id);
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
                [0usize, 1, 4, 9, 10].map(|i| s.chars[i].rec.xp),
                xp.map(|value| value + if page == 2 { 500 } else { 0 }),
                "training payout {id}"
            );
            if page == 2 {
                assert!(s.chars[1].rec.points >= points + 3);
            }
            assert_eq!(s.ledger().unwrap().quests, quests);
            assert!(expected.insert(format!("optional.{id}")));
            assert_eq!(s.ledger().unwrap().rewards, expected, "receipt {id}");
            assert_eq!(journal(s, page, index).locked, Some("Complete"));
            if index == ids.len() / 2 || index + 1 == ids.len() {
                reload(sim, lab);
            }
            blocked(sim, page, index);
            if let Some(old)=prior {sim.fly(4,old);}
            count += 1;
        }
    }
    assert_eq!(count, 52);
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
    eprintln!("Journal: {count} claims, 8 drills, postgame {post}");
}
