//! Real-input fork from the earned North Pass objective. The normal full
//! campaign continues from the original state after these isolated runs.
use super::*;
use wf_core::{campaign::Quest, progression::xp_gain};
use wf_view::buttons::L;

fn check_goal(sim: &Run, id: &str) {
    let h = sim.hud();
    let goal = h.goal.unwrap();
    assert_eq!((goal.id, goal.room, h.panel), (id, h.room, Panel::Closed));
    assert_eq!(sim.world().story.ledger().unwrap().quests[id], Quest::Active);
    assert!(!h.won && !h.combat && legacy::safe(&sim.world().story));
}

fn xp(sim: &Run) -> [i64; 5] {
    [0, 1, 4, 9, 10].map(|slot| sim.world().story.chars[slot].rec.xp)
}

pub(super) fn both(sim: &mut Run, lab: &lab::Lab) {
    let start = sim.app.sim.snapshot().unwrap();
    let offset = sim.buttons.len();
    let mut result = None;
    for first in ["ii.cliff", "ii.trail"] {
        assert!(sim.app.sim.restore(&start));
        sim.buttons.truncate(offset);
        let other = if first == "ii.cliff" { "ii.trail" } else { "ii.cliff" };
        let leader = sim.world().story.current as usize;
        let owner = [0, 1, 4, 9, 10].iter().position(|&s| s == leader).unwrap();
        let mut expected = xp(sim);
        for (i, id) in ["ii.track", first, other].into_iter().enumerate() {
            check_goal(sim, id);
            side_paths::reload(sim, lab);
            let goal = sim.hud().goal.unwrap();
            let s = &sim.world().story;
            assert_eq!(s.current as usize, leader);
            let bonus = legacy::balance::upcoming(s, id);
            assert_eq!(bonus, (i == 2).then_some(legacy::balance::Training::Team(390)));
            sim.fly(0, 0);
            assert!(sim.hud().near);
            sim.hold(0, 6);
            sim.press(A);
            assert_eq!(sim.hud().panel, Panel::Talk);
            let w = sim.world();
            let mult = w.pl_ref(w.player_idx(0).unwrap()).eff.xp_mult;
            let enter = sim.app.sim.snapshot().unwrap();
            let before = sim.buttons.len();
            sim.fight(goal, lab);
            // Reuse the identical winning controls up to the confirmation.
            if i == 0 && first == "ii.trail" {
                let confirm = sim.buttons.iter().rposition(|&k| k == A).unwrap() - 1;
                let keys = sim.buttons[before..confirm].to_vec();
                assert!(sim.app.sim.restore(&enter));
                sim.buttons.truncate(before);
                for key in keys {
                    sim.hold(key, 1);
                }
                assert!(sim.hud().won);
                sim.press(L | A);
                sim.ready();
            }
            if i > 0 {
                expected[owner] += xp_gain(127, i64::from(mult));
            }
            if i == 2 {
                expected = expected.map(|v| v + 390);
            }
            let s = &sim.world().story;
            assert_eq!(s.ledger().unwrap().quests[id], Quest::Complete);
            assert_eq!(xp(sim), expected);
            eprintln!("R5 Gero {first} won {id} leader {leader} XP {expected:?} frame {}", sim.buttons.len());
        }
        check_goal(sim, "ii.wake");
        side_paths::reload(sim, lab);
        if let Some(prior) = result {
            assert_eq!(xp(sim), prior);
        }
        result = Some(xp(sim));
        let dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../../../checks")
            .join(format!("legacy-run-{}", std::process::id()));
        std::fs::write(dir.join(format!("gero-{first}.txt")), sim.script()).unwrap();
    }
    assert!(sim.app.sim.restore(&start));
    sim.buttons.truncate(offset);
}
