//! Observe live opponents, including the interval between the last hit and
//! acknowledging a victory. A probe runs on a throwaway branch of the same
//! simulation. The externally replayable recording contains only winning inputs.
use super::*;
use wf_core::{
    campaign::Quest,
    legacy::combat::{enemy_type, phase, stages},
    progression::xp_gain,
    world::Body,
};

fn blocked(w: &World, lab: &lab::Lab) {
    assert!(!legacy::safe(&w.story));
    let mut saves = Saves::default();
    saves.set(0, Some(save_data(w, true)));
    assert!(lab.encode(&saves.slot_bytes(0)).is_err(), "saved during an encounter");
}

fn stage_count(id: &str) -> usize {
    match id {
        "i.vegeta" | "ii.perfect" | "ii.duel" => 2,
        "ii.seventeen" => 3,
        "ii.juniors" => 4,
        _ => 1,
    }
}

fn expected_xp(goal: &legacy::Step, n: usize) -> i64 {
    match goal.id {
        "ii.duel" | "ii.fall" | "ii.track" | "ii.virus" => 0,
        "ii.juniors" if n == 0 => 0,
        "i.vegeta" | "ii.seventeen" | "ii.perfect" if n + 1 < stage_count(goal.id) => 0,
        "i.landing" => 15,
        "i.raditz" => 70,
        "i.princess" => 50,
        "i.bubbles" => 150,
        "i.gregory" | "i.ginyu" => 90,
        "i.nappa" => 270,
        "i.vegeta" => 240,
        "i.restore" => 320,
        "i.frieza.third" => 300,
        "i.frieza.final" => 840,
        "i.detour.wing" | "i.detour.guard" => 75,
        "ii.spar" | "ii.pepper" => 150,
        "ii.scout" => 310,
        "ii.frieza" => 350,
        "ii.yamcha" => 360,
        "ii.victory" => 1070,
        id if id.starts_with("i.") || id.starts_with("ii.future.") => i64::from(10 * goal.level),
        _ => i64::from(10 + 3 * goal.level),
    }
}

pub(super) fn check_spawn(w: &World, goal: &legacy::Step, n: usize, initial: i32) -> usize {
    let id = goal.id;
    let h = legacy::hud(w).unwrap();
    assert!(h.combat && !h.won, "early win at {id}/{n}");
    assert_eq!(phase(&w.story), n, "{id}");
    let expected = match id {
        "ii.juniors" => [1, 10, 4, 9][n],
        "ii.duel" | "ii.ball.4" => 0,
        "ii.virus" | "ii.fall" | "ii.victory" => 1,
        "ii.nineteen" | "ii.second.form" | "ii.eighteen" => 4,
        "ii.perfect" | "ii.future.17" | "ii.future.18" | "ii.future.cell" => 9,
        "ii.seventeen" | "ii.imperfect" => 10,
        _ => initial,
    };
    assert_eq!(w.story.current, expected, "leader at {id}/{n}");
    let pl = w.pl_ref(w.player_idx(0).unwrap());
    assert_eq!(w.data.form(pl.form).unwrap().char_, expected, "wrong body at {id}/{n}");
    if let Some(area) = match id {
        "ii.cliff" => Some(229),
        "ii.seventeen" => Some([296, 298, 298][n]),
        "ii.duel" => Some([324, 325][n]),
        "ii.juniors" | "ii.fall" | "ii.victory" => Some(325),
        _ => None,
    } {
        assert_eq!(legacy::second::AREAS[h.room - legacy::NAMES.len()].0, area, "{id}/{n}");
    } else {
        assert_eq!(h.room, goal.room, "{id}/{n}");
    }
    let live = w.live_enemies();
    assert_eq!(live.len(), 1, "wrong spawn count at {id}/{n}");
    let foe = w.en_ref(live[0]);
    let index = legacy::all_steps().position(|g| g.id == id).unwrap();
    assert_eq!(foe.ty, enemy_type(index, n), "{id}/{n}");
    assert_eq!(w.data.enemy(foe.ty).unwrap().exp, expected_xp(goal, n), "{id}/{n}");
    assert_eq!(foe.hp1024, foe.max_hp1024, "wounded opponent at {id}/{n}");
    let mut view = wf_view::RenderView::default();
    wf_core::view::render_view(w, &mut view);
    assert_eq!(view.boss_bars.len(), 1, "meter at {id}/{n}");
    assert_eq!(view.boss_bars[0].fill, 53, "empty meter at {id}/{n}");
    if w.data.sprite(900).is_some() {
        let sheet = match id {
            "i.vegeta" => Some([1103, 1104][n]),
            "ii.cliff" => Some(1214),
            "ii.seventeen" => Some(1209),
            "ii.juniors" if n != 0 => Some(1231),
            "ii.duel" | "ii.perfect" | "ii.juniors" | "ii.fall" | "ii.victory" => Some(1230),
            _ => None,
        };
        if let Some(sprite) = sheet {
            assert_eq!(foe.a.sprite, Some(sprite), "unexpected opponent art at {id}/{n}");
        }
    }
    art::fight(w, goal);
    live[0]
}

impl Run {
    pub(super) fn fight(&mut self, goal: &legacy::Step, lab: &lab::Lab) {
        let id = goal.id;
        let count = stage_count(id);
        assert_eq!(stages(id), count, "{id}");
        let s = &self.world().story;
        let initial = s.current;
        let history = s.ledger().unwrap().clone();
        let mut earned: Vec<_> = s.chars.iter().map(|c| c.rec.xp).collect();
        assert_eq!(history.quests[id], Quest::Active);
        let wallet = s.zenie;
        self.press(A);
        self.ready();
        story::flash(self, id);
        for n in 0..count {
            let w = self.world();
            let i = check_spawn(w, goal, n, initial);
            let who = w.story.current as usize;
            let foe = w.en_ref(i).ty;
            let pl = w.pl_ref(w.player_idx(0).unwrap());
            let xp = pl.rec.xp;
            eprintln!("Level {id} {n} {who} {} {} {xp}", goal.level, pl.rec.level);
            let gain = xp_gain(expected_xp(goal, n), i64::from(pl.eff.xp_mult));
            let kills = w.stats.kills;
            let hp = pl.rec.hp;
            let damage = w.stats.damage_taken;
            let cost = w.stats.ep_spent;
            assert_eq!(xp, earned[who], "unearned XP on entry at {id}/{n}");
            assert!(pl.rec.level >= goal.level, "under target at {id}/{n}");
            earned[who] += gain;
            let book = w.story.ledger().unwrap();
            assert_eq!(book.quests, history.quests, "early completion at {id}/{n}");
            assert_eq!(book.rewards, history.rewards, "early reward at {id}/{n}");
            assert_eq!(book.events, history.events, "early event at {id}/{n}");
            blocked(w, lab);
            if std::env::var_os("WF_R6_FIGHTS").is_some() {
                balance::measure(self, id, n);
            }
            let offset = self.buttons.len();
            let (swing, shot, tries) = self.win_stage(id, n, i);
            let duration = self.buttons.len() - offset;
            let lost = self.world().stats.damage_taken - damage;
            let spent = self.world().stats.ep_spent - cost;
            self.settle(id, n);
            let w = self.world();
            let s = &w.story;
            let final_hit = n + 1 == count;
            let h = self.hud();
            assert_eq!(h.goal.map(|g| g.id), Some(id));
            assert_eq!((h.combat, h.won), (!final_hit, final_hit), "{id}/{n}");
            assert_eq!(w.stats.kills, kills + 1, "{id}/{n}");
            assert_eq!(s.ledger().unwrap().quests, history.quests, "quest advanced at {id}/{n}");
            assert_eq!(s.chars[who].rec.xp, xp + gain, "wrong XP at {id}/{n} for {who}");
            assert_eq!(s.zenie, wallet, "early payment at {id}/{n}");
            eprintln!(
                "Combat {id} stage {}/{count} leader {who} type {foe} ticks {duration} hp {hp} lost {lost} ep {spent} xp +{gain} tries {tries} probe swing={swing} shot={shot}",
                n + 1
            );
        }
        let w = self.world();
        assert_eq!(phase(&w.story), 0);
        assert!(w.live_enemies().is_empty());
        blocked(w, lab);
        let book = w.story.ledger().unwrap();
        assert_eq!(book.rewards, history.rewards, "unconfirmed reward at {id}");
        assert_eq!(book.events, history.events, "unconfirmed event at {id}");
        let points = match id {
            "ii.tien" => Some((4usize, 1)),
            "ii.cooler" => Some((10usize, 2)),
            _ => None,
        }
        .map(|(slot, add)| (slot, w.story.chars[slot].rec.points + add));
        collect::check_ball(self, goal);
        self.press(A);
        self.ready();
        let s = &self.world().story;
        assert!(legacy::safe(s));
        let now = s.ledger().unwrap();
        assert_eq!(now.quests[id], Quest::Complete, "missing completion at {id}");
        for (key, state) in &now.quests {
            if key != id && *state == Quest::Complete {
                assert_eq!(history.quests.get(key), Some(state), "extra completion {key} at {id}");
            }
        }
        let payout = match id {
            "i.frieza.final" => 40,
            "ii.tien" | "ii.cooler" => 125,
            _ => 0,
        };
        assert_eq!(s.zenie, wallet + payout, "payment at {id}");
        if let Some((slot, expected)) = points {
            assert_eq!(s.chars[slot].rec.points, expected, "training points at {id}");
        }
        match id {
            "ii.juniors" | "ii.duel" => assert_eq!(s.current, 1),
            "ii.eighteen" | "ii.nineteen" => assert_eq!(s.current, 10),
            "ii.seventeen" | "ii.second.form" => {
                let slot = if id == "ii.seventeen" { 10 } else { 9 };
                assert_eq!(s.current, slot);
                let r = &s.chars[slot as usize].rec;
                assert_eq!((r.hp, r.ep), (r.max_hp, r.max_ep));
            }
            "ii.victory" => {
                assert_eq!(s.current, 10);
                assert_eq!(s.chars[1].form, 10);
            }
            _ => {}
        }
    }

    // Let the enemy attack without interference. Exercise an actual KO at
    // Raditz, then restore the fighter, enemy, ledger and random stream.
    pub(super) fn win_stage(&mut self, id: &str, n: usize, i: usize) -> (bool, bool, usize) {
        let start = self.app.sim.snapshot().unwrap();
        let hash = self.app.sim.state_hash();
        let offset = self.buttons.len();
        let enemy = self.world().ents[i].id;
        let mut swing = false;
        let mut seen = std::collections::BTreeSet::new();
        let mut shot = false;
        let probe_ko = id == "i.raditz";
        // Early fractional hits can take several swings to remove one whole HP.
        let limit = if probe_ko { 24000 } else { 480 };
        for frame in 0..limit {
            // SELECT must not open either Flight or the Classic map here.
            self.hold(if frame == 0 { SELECT } else { 0 }, 1);
            let w = self.world();
            assert_eq!(w.story.ledger().unwrap().quests[id], Quest::Active);
            if w.story.chars[w.story.current as usize].rec.hp == 0 {
                break;
            }
            let h = self.hud();
            assert!(h.combat && !h.won && h.panel == Panel::Closed, "escaped {id}/{n}");
            if frame == 0 {
                assert!(!wf_core::menu::active(w), "map opened in {id}/{n}");
            }
            let (idx, e) = w.enemy_by_id(enemy).unwrap();
            art::cue(w, idx, id, n, &mut seen);
            // MeleeAttack picks one of the available punch animations.
            swing |= (5..=7).contains(&e.ea.pos.raw);
            shot |= w
                .ents
                .iter()
                .any(|a| matches!(&a.body, Body::Shot(p) if p.owner == enemy));
            if !probe_ko && swing && shot {
                break;
            }
        }
        assert!(swing || shot, "no attack at {id}/{n}");
        if probe_ko {
            assert_eq!(self.world().story.chars[0].rec.hp, 0, "idle Raditz KO");
        }
        let tactics = [
            (75, 0),
            (150, 0),
            (26, 5),
            (0, 12),
            (104, 17),
            (208, 8),
            (52, 3),
            (75, 10),
            (250, 0),
            (180, 21),
            (0, 0),
            (230, 35),
            (25, 33),
            (120, 45),
            (92, 4),
            (39, 14),
        ];
        for (attempt, (ranged, delay)) in tactics.into_iter().enumerate() {
            assert!(self.app.sim.restore(&start));
            assert_eq!(self.app.sim.state_hash(), hash, "restore diverged at {id}/{n}");
            self.buttons.truncate(offset);
            if self.attempt(ranged, delay) {
                return (swing, shot, attempt + 1);
            }
            assert_eq!(self.world().story.ledger().unwrap().quests[id], Quest::Active);
            eprintln!("Retry {id}/{n} ranged={ranged}, delay={delay}");
        }
        panic!("No winning inputs at {id}/{n}")
    }

    pub(super) fn settle(&mut self, id: &str, n: usize) {
        self.hold(0, 36);
        // Allow the next phase to arrive and dismiss the stock level-up
        // messages. Never acknowledge a victory while waiting for the fade.
        for _ in 0..if id == "ii.seventeen" && n == 0 { 1200 } else { 600 } {
            let w = self.world();
            let field = w.field.as_ref().unwrap();
            if field.journey == (Panel::Island { tick: legacy::combat::island::READY }) {
                assert_eq!((id, n), ("ii.seventeen", 0));
                assert!(w.live_enemies().is_empty());
                let before = (w.story.current, w.story.chars[10].rec.clone());
                self.hold(0, 90);
                self.hold(RIGHT, 8);
                assert_eq!(self.hud().hero, (336, 88));
                assert_eq!(self.hud().room, legacy::combat::island::ROOM);
                assert_eq!(before, (10, self.world().story.chars[10].rec.clone()));
                self.press(A);
                eprintln!("R5 Island pursuit launched {id} at {}", self.buttons.len());
                continue;
            }
            let busy = field.busy || wf_core::menu::active(w);
            if !busy
                && matches!(field.mode, Mode::Normal)
                && field.arrival.is_none()
                && (self.hud().won || !w.live_enemies().is_empty())
            {
                self.hold(0, 12);
                return;
            }
            if busy {
                self.press(A);
                self.hold(0, 10);
            } else {
                self.hold(0, 1);
            }
        }
        panic!("stuck after defeat at {id}/{n}");
    }
}
