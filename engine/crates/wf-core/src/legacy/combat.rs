//! Guided combat. The active quest survives every round. Only the final
//! placed enemy unlocks the confirmation that commits the quest.
use super::{
    all_steps, battle, current, enemy_key, fade, heal, journey, second, Anchor, Change, GameData, ObjRef, Step,
    Story, World, COMBAT, WON,
};
use crate::campaign::Fighter::{self, *};

mod tactics;
pub mod island;
pub(crate) use tactics::action_pose;

const NEXT: i32 = 10102;
const EXTRA: i32 = 10103;

#[derive(Clone, Copy)]
pub(super) struct Round {
    pub id: &'static str,
    pub room: usize,
    pub object: usize,
    pub class: Option<u64>,
    pub icon: i32,
    leader: Fighter,
}

// Each row has its own area-object slot and transient activation flag. The
// three Juniors share coordinates and class but have distinct defeat chains.
const fn round(id: &'static str, area: usize, object: usize, class: u64, icon: i32, leader: Fighter) -> Round {
    Round {
        id,
        room: second::room(area),
        object,
        class: Some(class),
        icon,
        leader,
    }
}
pub(super) const ROUNDS: &[Round] = &[
    Round {
        id: "i.vegeta",
        room: 23,
        object: 4,
        class: None,
        icon: 504,
        leader: Goku,
    },
    round("ii.seventeen", 298, 0, 3, 709, Piccolo),
    round("ii.seventeen", 298, 4, 3, 709, Piccolo),
    round("ii.perfect", 304, 1, 79, 730, FutureTrunks),
    round("ii.duel", 325, 0, 22, 730, Goku),
    round("ii.juniors", 325, 8, 26, 731, Piccolo),
    round("ii.juniors", 325, 9, 26, 731, Vegeta),
    round("ii.juniors", 325, 10, 26, 731, FutureTrunks),
];

pub fn stages(id: &str) -> usize {
    1 + ROUNDS.iter().filter(|r| r.id == id).count()
}
pub(super) fn extra(id: &str, stage: usize) -> Option<usize> {
    ROUNDS
        .iter()
        .enumerate()
        .filter(|(_, r)| r.id == id)
        .nth(stage.checked_sub(1)?)
        .map(|(i, _)| i)
}
pub fn phase(s: &Story) -> usize {
    let Some(j) = ROUNDS.iter().enumerate().position(|(n, _)| s.flag(EXTRA + n as i32)) else {
        return 0;
    };
    ROUNDS[..=j].iter().filter(|r| r.id == ROUNDS[j].id).count()
}
pub(super) fn clear(s: &Story) -> bool {
    !s.flag(NEXT) && phase(s) == 0
}
pub const fn enemy_type(i: usize, stage: usize) -> i32 {
    500 + i as i32 + 200 * stage as i32
}
pub(super) fn placement(i: usize, id: &str, stage: usize) -> (i32, u16) {
    match extra(id, stage) {
        Some(n) => (EXTRA + n as i32, 500 + n as u16),
        None => (battle(i), enemy_key(i)),
    }
}
pub(super) fn step(base: &Step, stage: usize) -> Step {
    let Some(n) = extra(base.id, stage) else { return *base };
    let r = ROUNDS[n];
    Step {
        room: r.room,
        anchor: Anchor::Actor(r.object),
        icon: r.icon,
        ..*base
    }
}
pub(super) fn experience(goal: &Step, stage: usize) -> i64 {
    match goal.id {
        "ii.track" | "ii.virus" | "ii.duel" | "ii.fall" => 0,
        "ii.juniors" if stage > 0 => i64::from(10 + goal.level * 3),
        _ if stage + 1 < stages(goal.id) => 0,
        _ => super::balance::enemy(goal.id, goal.level),
    }
}
pub(super) fn install(data: &mut GameData) -> Result<(), String> {
    tactics::install(data)
}
pub(super) fn ai(goal: &Step, stage: usize) -> u16 {
    tactics::start(goal.id, stage)
}
pub(crate) fn casting(w: &World, i: usize) -> bool {
    w.story.flag(COMBAT) && super::enabled(&w.data) && w.en_ref(i).ty >= 500
}

/// The imported hurt box can be wider than a fighter's current cel.
/// Bridge the last few pixels only when the damage receiver accepted
/// the attack. A ranged attack starts at its projectile, never its owner.
pub(crate) fn show_impact(w: &mut World, i: usize, msg: &crate::world::HitMsg, guard: bool) {
    use crate::world::Body;
    if !w.story.flag(COMBAT) || (msg.dmg <= 0 && !guard) {
        return;
    }
    let Some(j) = w.find(msg.attacker) else { return };
    let (to, from) = match (&w.ents[i].body, &w.ents[j].body) {
        (Body::Enemy(e), Body::Player(p)) if casting(w, i) => (&e.a, &p.a),
        (Body::Player(p), Body::Enemy(e)) if casting(w, j) => (&p.a, &e.a),
        _ => return,
    };
    let at = (to.px(), to.py() + to.z - 13);
    let from = match w.find(msg.source).map(|k| &w.ents[k].body) {
        Some(Body::Shot(s)) => (s.px(), s.py()),
        _ => (from.px(), from.py() + from.z - 13),
    };
    let from = if (at.0 - from.0).abs().max((at.1 - from.1).abs()) > 48 {
        msg.rect.center()
    } else {
        from
    };
    w.guided_impacts.push(wf_view::GuidedImpact { from, at, guard, age: 0 });
}

pub(super) fn start(w: &mut World, i: usize, stage: usize) {
    let q = all_steps().nth(i).unwrap();
    let s = &mut w.story;
    let (flag, _) = placement(i, q.id, stage);
    if let Some(n) = extra(q.id, stage) {
        s.set_flag(placement(i, q.id, stage - 1).0, false);
        s.set_flag(NEXT, false);
        let leader = ROUNDS[n].leader;
        if s.current != leader.slot() as i32 {
            journey::select(s, leader);
            heal(s);
        }
    } else {
        s.set_flag(super::shown(i), false);
        s.set_flag(COMBAT, true);
    }
    if s.chars[s.current as usize].rec.level < q.level && !super::eras::has(s, super::balance::TRAINING) {
        let fighter = s.ledger().unwrap().roster.keys().copied()
            .find(|f| f.slot() == s.current as usize).unwrap();
        let hero = w.data.chars.iter().find(|c| c.index == s.current).unwrap();
        s.catch_up(fighter, q.id, q.level, w.data.curve(), hero, &mut w.rng);
    }
    s.set_flag(flag, true);
}

pub(super) fn defeated(w: &mut World, area: i32, obj: ObjRef) {
    let s = &mut w.story;
    if !s.flag(COMBAT) || s.flag(NEXT) {
        return;
    }
    let Some(i) = current(s) else { return };
    let q = all_steps().nth(i).unwrap();
    let stage = phase(s);
    let (flag, key) = placement(i, q.id, stage);
    if !s.flag(flag) || obj != ObjRef::List(0, key) || area != step(q, stage).room as i32 + 1 {
        return;
    }
    if stage + 1 < stages(q.id) {
        // Field kill XP still belongs to this fighter. Defer the switch
        // until the next playable tick, after any level-up message.
        s.set_flag(NEXT, true);
    } else {
        s.set_flag(flag, false);
        s.set_flag(COMBAT, false);
        s.set_flag(WON, true);
    }
}

pub(super) fn advance(w: &mut World) -> bool {
    if !w.story.flag(NEXT) || !w.story.flag(COMBAT) {
        return false;
    }
    if w.field.as_ref().is_some_and(|f| !f.xp_due.is_empty()) || w.player_idx(0).is_none_or(|p| w.pl_ref(p).dead) {
        return true;
    }
    let Some(i) = current(&w.story) else { return false };
    let goal = all_steps().nth(i).unwrap();
    if goal.id == "ii.seventeen" && phase(&w.story) == 0 && island::crossing(w) {
        return true;
    }
    let n = extra(goal.id, phase(&w.story) + 1).unwrap();
    let lab = w.data.field.as_ref().unwrap().lab.as_ref().unwrap();
    let point = lab.legacy.as_ref().unwrap().rounds[n].landing;
    w.input[0] = Default::default();
    fade(w, Change::Round, ROUNDS[n].room, point);
    true
}

#[test]
fn progression_and_xp_follow_the_last_opponent() {
    let mut keys = std::collections::BTreeSet::new();
    let mut types = std::collections::BTreeSet::new();
    let mut flags = std::collections::BTreeSet::new();
    for (i, q) in all_steps().enumerate().filter(|(_, q)| q.level > 0) {
        for stage in 0..stages(q.id) {
            let (flag, key) = placement(i, q.id, stage);
            assert!(keys.insert(key) && types.insert(enemy_type(i, stage)) && flags.insert(flag));
            if stage + 1 < stages(q.id) {
                assert_eq!(experience(q, stage) > 0, q.id == "ii.juniors" && stage != 0);
            }
        }
    }
    assert_eq!(types.len(), 64);
}
