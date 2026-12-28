//! Opt-in end-of-era fixtures. Never installed by Classic, the lab or Legacy Trials.
//! Only the two finale results are staged. Actual transfers use eras::Crossing.
use crate::{
    campaign::{Fighter, Quest},
    content::GameData,
    eras::{self, has, Crossing},
    field::AreaId,
    lab::WORLD,
    samples,
    story::Story,
    world::World,
};

pub const ID: &str = "era-test";
pub const TRAINING: (i32, i32) = (200, 664);
pub const OPTIONAL: &str = "i.island.advice";
pub const NEXT: &str = "ii.earth.depart";
pub const LABELS: [&str; 2] = ["Ask Bulma for advice.", "Return to the house for III."];
pub const CHAPTERS: [&str; 3] = ["I  Earth", "II  Future", "II  Return"];

pub fn enabled(d: &GameData) -> bool {
    d.field
        .as_ref()
        .and_then(|f| f.lab.as_ref())
        .is_some_and(|l| l.era_test)
}
pub fn begin(s: &mut Story) {
    s.event(eras::START);
    s.add_supply(1, 2);
    s.ledger_mut().unwrap().begin(OPTIONAL);
}

/// The final outcomes are synthetic only in this harness. A full chapter will
/// earn these individually, using the same guarded crossing after its finale.
fn finale(w: &mut World, crossing: Crossing) -> bool {
    let mut s = w.story.clone();
    match crossing {
        Crossing::ToFuture => {
            if !samples::done(&s, 1) || !samples::complete(&mut s, 2) {
                return false;
            }
            s.event(eras::NAMEK);
        }
        Crossing::ToOtherWorld => {
            if !samples::done(&s, 6) || !s.ledger_mut().unwrap().finish(NEXT, Quest::Complete) {
                return false;
            }
            for outcome in eras::CELL {
                s.event(outcome)
            }
        }
    }
    if !crossing.apply(&mut s, &w.data, &mut w.rng) {
        return false;
    }
    w.story = s;
    true
}

/// Called at the midpoint of the normal fade after syncing live combat stats.
pub fn arrive(w: &mut World, from: AreaId, to: AreaId) -> bool {
    match (from.area, to.world, to.area) {
        (2, WORLD, 3) => finale(w, Crossing::ToFuture),
        (2, 1, 1) => finale(w, Crossing::ToOtherWorld),
        (3, WORLD, 1) => {
            if !samples::done(&w.story, 6) || !eras::return_to_earth(&mut w.story) {
                return false;
            }
            w.story.ledger_mut().unwrap().begin(NEXT);
            true
        }
        // A refused return reloads the training room with the same leader.
        (3, WORLD, 3) if samples::done(&w.story, 6) => true,
        (_, WORLD, _) => {
            samples::enter(w, from.area, to.area);
            true
        }
        _ => false,
    }
}

/// Use the existing stock rooms. Only the opening and the first save area
/// need a persistent entry in this proof of the two handoffs.
pub fn campaign() -> crate::lab::Campaign {
    let mut pack = samples::campaign();
    pack.id = ID.into();
    for (id, name, map, spawn) in [
        ("iii.snake_way", "Snakeway", "area_01_001", eras::SNAKE_WAY),
        ("iii.grand_kai", "Mansion", "area_01_010", (272, 338)),
    ] {
        pack.rooms.push(crate::lab::Room {
            id: id.into(),
            name: name.into(),
            map: map.into(),
            spawn,
        })
    }
    pack
}
pub fn location(index: usize) -> Option<(i32, i32)> {
    match index {
        0..=2 => Some((WORLD, index as i32 + 1)),
        3 => Some((1, 1)),
        4 => Some((1, 10)),
        _ => None,
    }
}

pub fn chapter(s: &Story) -> &'static str {
    if has(s, eras::SECOND) {
        "iii.other_world"
    } else if has(s, eras::RETURNED) {
        "ii.earth"
    } else if has(s, eras::FIRST) {
        "ii.future"
    } else {
        "i.earth"
    }
}

pub fn valid(s: &Story, index: usize) -> bool {
    let Some(book) = s.ledger() else { return false };
    if !has(s, eras::START)
        || s.chars.len() != 10
        || !s.valid_party()
        || !matches!(book.quests.get(OPTIONAL), Some(Quest::Active | Quest::Complete))
    {
        return false;
    }
    let first = has(s, eras::FIRST);
    let returned = has(s, eras::RETURNED);
    let second = has(s, eras::SECOND);
    if has(s, eras::NAMEK) != first
        || (returned && !first)
        || (second && !returned)
        || eras::CELL.iter().any(|id| has(s, id) != second)
        || book.quests.get(NEXT)
            != if second {
                Some(&Quest::Complete)
            } else if returned {
                Some(&Quest::Active)
            } else {
                None
            }
    {
        return false;
    }
    if !first {
        return index < 2 && samples::valid(s, index) && !samples::done(s, 2);
    }
    // In this short route the three fighters have only their floor levels
    // plus the sparring XP. Require XP to agree with each saved level.
    for id in book.roster.keys() {
        let rec = &s.chars[id.slot()].rec;
        let level = i64::from(rec.level);
        if !(1..=61).contains(&level) || !(5 * level * (level - 1)..5 * level * (level + 1)).contains(&rec.xp) {
            return false;
        }
    }
    let n = samples::history(s).len();
    if n < 3
        || !samples::ordered(s, n)
        || !samples::consistent(s, n)
        || !book.roster[&Fighter::Goku].learned.contains_key(&20)
        || book.roster[&Fighter::Goku].learned.contains_key(&14) != returned
        || s.chars[9].form != 21
        || s.chars[9].rec.level < 30
        || s.chars[0].rec.level < if second { 60 } else { 30 }
    {
        return false;
    }
    if n >= 5 && (s.chars[1].form != 10 || s.chars[1].rec.level < if second { 55 } else { 30 }) {
        return false;
    }
    if second {
        return n == 7
            && (3..=4).contains(&index)
            && s.current == 0
            && s.chars[0].form == 2
            && s.flag(691)
            && s.game_bits & 2 != 0
            && (index != 4 || s.flag(2));
    }
    if returned {
        return n == 7 && index < 2 && s.current == 0 && matches!(s.chars[0].form, 0 | 3);
    }
    index == 2 && s.chars[0].form == 0 && matches!((s.current, n), (9, 3 | 4 | 6 | 7) | (1, 5 | 6))
}
