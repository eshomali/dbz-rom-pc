//! Fixed experience for the guided campaign. Enemy XP goes through the
//! native kill handler. A quest pays its training award only when its ledger
//! entry changes from Active to Complete, including when it ends in a fade.
use super::{GameData, Story};
use crate::{
    campaign::Fighter::{self, *},
    rng::Rng,
};

// Pre-training slots can be in the middle of a chapter without its earlier
// XP. Only those slots retain the old minimum at encounter start.
pub(super) const TRAINING: &str = "legacy.earned_xp";
pub(super) const SIDE_Z: i64 = 125;

pub(super) fn enemy(id: &str, level: i32) -> i64 {
    match id {
        "i.landing" => 15,
        "i.raditz" => 70,
        "i.princess" => 50,
        "i.bubbles" => 150,
        "i.gregory" => 90,
        "i.nappa" => 270,
        "i.vegeta" => 240,
        "i.ginyu" => 90,
        "i.restore" => 320,
        "i.frieza.third" => 300,
        "i.frieza.final" => 840,
        "i.detour.wing" | "i.detour.guard" => 75,
        "ii.spar" | "ii.pepper" => 150,
        "ii.scout" => 310,
        "ii.frieza" => 350,
        "ii.yamcha" => 360,
        "ii.victory" => 1070,
        _ if id.starts_with("i.") || id.starts_with("ii.future.") => i64::from(10 * level),
        _ => i64::from(10 + 3 * level),
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Training {
    Personal(Fighter, i64),
    Team(i64),
}

pub fn training(id: &str) -> Option<Training> {
    use Training::*;
    Some(match id {
        "i.bridge.cross" | "i.detour.nest" => Personal(Goku, 5),
        "i.hfil.training" => Personal(Goku, 50),
        "i.rescue.home" => Personal(Goku, 10),
        "i.fruit" | "i.kai" => Personal(Goku, 30),
        "i.seal.east" => Personal(Goku, 70),
        "i.rage" => Personal(Goku, 210),
        "ii.return" => Personal(Goku, 610),
        // Shared practice keeps the reserves ready for forced handoffs.
        // Optional quests never supply a prerequisite for this schedule.
        "ii.dream" | "ii.city" => Team(160),
        "ii.highway" => Team(330),
        "ii.camp" => Team(340),
        "ii.gravity" => Team(350),
        "ii.training.end" => Team(730),
        "ii.nineteen" => Team(380),
        "ii.trail" => Team(390),
        "ii.union" => Team(400),
        "ii.imperfect" => Team(410),
        "ii.first.chamber" => Team(420),
        "ii.seventeen" => Team(430),
        "ii.second.form" => Team(440),
        "ii.perfect" => Team(1000),
        "ii.second.chamber" => Team(800),
        "ii.mastery" => Team(550),
        "ii.ball.1" | "ii.ball.2" | "ii.ball.3" | "ii.ball.4" | "ii.ball.5" | "ii.ball.6" | "ii.ball.7" => {
            Team(50)
        }
        "ii.wishes" => Team(200),
        "ii.ship" => Personal(Piccolo, 500),
        "optional.spar" => Team(500),
        "ii.awaken" => Personal(Gohan, 1000),
        "ii.sacrifice" => Personal(Goku, 1500),
        // Goku trains in Other World while Trunks resolves his future.
        "ii.report" => Personal(Goku, 3250),
        _ => return None,
    })
}

// In the opening training course, nine regular wins plus the last duel
// should cover the 5,125 XP between level 60 and the first level-65 door.
// Keep the stock table and multiplier. Do not boost later spawns or Classic.
pub(crate) fn training_xp(w: &super::World, ty: i32, base: i64) -> i64 {
    if ty == 86
        && base == 225
        && w.story.current == 0
        && super::third::active(w)
        && w.field
            .as_ref()
            .is_some_and(|f| f.area.world == 1 && (12..=14).contains(&f.area.area))
        && w.player_idx(0).is_some_and(|i| w.pl_ref(i).rec.level < 65)
    {
        base + 300
    } else {
        base
    }
}

pub fn upcoming(s: &Story, key: &str) -> Option<Training> {
    training(super::chase::training_key(s, key))
}

pub(super) fn grant(s: &mut Story, key: &str, data: &GameData, rng: &mut Rng) {
    let Some(award) = upcoming(s, key) else { return };
    for id in [Goku, Gohan, Vegeta, FutureTrunks, Piccolo] {
        let gain = match award {
            Training::Team(gain) => gain,
            Training::Personal(who, gain) if who == id => gain,
            _ => continue,
        };
        if !s.ledger().unwrap().roster.contains_key(&id) {
            continue;
        }
        let template = data.chars.iter().find(|c| c.index == id.slot() as i32);
        data.curve().award(&mut s.chars[id.slot()].rec, gain, template, rng);
    }
}
