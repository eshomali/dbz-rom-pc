//! Assert party and progression at real arrivals. Negative probes mutate
//! temporary snapshots only, never the world supplying the input recording.
use super::*;
use wf_core::campaign::Quest;
use wf_core::story::Story;

fn reject(sim: &Run, lab: &lab::Lab, edit: impl FnOnce(&mut Story)) {
    let mut d = save_data(sim.world(), true);
    edit(&mut d.story);
    let mut copies = Saves::default();
    copies.set(0, Some(d));
    assert!(lab.encode(&copies.slot_bytes(0)).is_err());
}

pub(super) fn town(sim: &Run, key: &str) {
    let s = &sim.world().story;
    let q = &s.ledger().unwrap().quests;
    if key == "i.crater" {
        for id in ["i.rescue.home", "i.detour.sail", "i.detour.sue", "i.detour.pet"] {
            assert_eq!(q.get(id), Some(&Quest::Complete));
        }
    } else if key.starts_with("i.detour.") {
        let rows = legacy::flight(s, sim.hud().room, 3, 0, true);
        for index in 0..rows[3].count {
            assert_ne!(legacy::flight(s, sim.hud().room, 3, index, true)[3].value, legacy::NAMES[9]);
        }
    }
    if matches!(key, "i.yemma" | "i.beam" | "i.restore") {
        assert_eq!(legacy::flight(s, sim.hud().room, 2, 0, true)[2].count, 0);
    }
}

pub(super) fn review(sim: &Run, lab: &lab::Lab, key: &str, choices: &[&str]) {
    let s = &sim.world().story;
    let book = s.ledger().unwrap();
    let done = |id: &str| book.quests.get(id) == Some(&Quest::Complete);
    if done("ii.home") && !done("ii.mastery") || done("ii.sacrifice") {
        assert!(!choices.contains(&"Goku"), "{key}");
    }
    if !done("ii.city") {
        assert!(!choices.contains(&"Piccolo"), "{key}");
    }
    if !done("ii.cargo") {
        assert!(!choices.contains(&"Vegeta"), "{key}");
    }
    if done("ii.games") && !done("ii.victory") {
        let rows = legacy::flight(s, sim.hud().room, 2, 0, true);
        assert_eq!((rows[2].count, rows[3].count), (0, 0));
    }
    match key {
        "ii.virus" | "ii.pass" | "ii.awaken" | "ii.sacrifice" | "ii.victory" => {
            assert_eq!(choices, ["Gohan"]);
        }
        "ii.dende" | "ii.ball.4" | "ii.wishes" | "ii.games" | "ii.duel" => {
            assert_eq!(choices, ["Goku"]);
        }
        _ => {}
    }
    match key {
        "ii.mastery" => reject(sim, lab, |s| s.chars[1].form = 16),
        "ii.awaken" => reject(sim, lab, |s| s.chars[1].form = 17),
        "ii.ball.1" => reject(sim, lab, |s| {
            s.ledger_mut().unwrap().events.remove("ii.radar");
        }),
        "ii.wishes" => {
            for i in 1..=7 {
                let id = format!("ii.ball.{i}");
                assert!(done(&id));
                reject(sim, lab, |s| {
                    s.ledger_mut().unwrap().rewards.remove(&format!("collect.{id}"));
                });
            }
        }
        "ii.games" => {
            assert!(s.chars[0].rec.level >= 40 && done("ii.wishes"));
            reject(sim, lab, |s| {
                s.ledger_mut().unwrap().events.remove("ii.balls.returned");
            });
        }
        _ => {}
    }
}
