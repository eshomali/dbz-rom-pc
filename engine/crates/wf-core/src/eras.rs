//! Party and progression changes at the two irreversible chapter boundaries.
//! Chapter outcomes are inputs. The playable test supplies them in era_test.
use crate::campaign::{
    Fighter::{self, FutureTrunks, Gohan, Goku},
    Move,
};
use crate::content::GameData;
use crate::rng::Rng;
use crate::story::Story;

pub const NAMEK: &str = "i.namek.frieza_defeated";
pub const RETURNED: &str = "ii.goku.return";
pub const CELL: [&str; 4] = [
    "ii.cell.games",
    "ii.gohan.victory",
    "ii.goku.sacrifice",
    "ii.future.resolved",
];
pub const FIRST: &str = "era.i-to-ii";
pub const SECOND: &str = "era.ii-to-iii";
pub const START: &str = "era.i";
pub const SNAKE_WAY: (i32, i32) = (144, 152);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Crossing {
    ToFuture,
    ToOtherWorld,
}

pub fn has(story: &Story, key: &str) -> bool {
    story.ledger().is_some_and(|book| book.events.contains(key))
}

pub fn stage(s: &Story) -> i32 {
    i32::from(has(s, FIRST)) + i32::from(has(s, SECOND))
}

pub fn history(s: &Story) -> Vec<&'static str> {
    [FIRST, SECOND].into_iter().filter(|k| has(s, k)).collect()
}

impl Crossing {
    pub fn ready(self, s: &Story) -> bool {
        if !has(s, START) || !has(s, NAMEK) || s.current != 0 || has(s, SECOND) {
            return false;
        }
        match self {
            Self::ToFuture => !has(s, FIRST) && !has(s, RETURNED) && CELL.iter().all(|id| !has(s, id)),
            Self::ToOtherWorld => has(s, FIRST) && has(s, RETURNED) && CELL.iter().all(|id| has(s, id)),
        }
    }

    /// Build a complete candidate. Insufficient prerequisites, a missing template
    /// or a replay leaves the live story, its random stream and wallet alone.
    pub fn apply(self, s: &mut Story, data: &GameData, rng: &mut Rng) -> bool {
        if !self.ready(s) || !s.valid_party() || !data.curve().is_trilogy() {
            return false;
        }
        let mut candidate = s.clone();
        let mut stream = *rng;
        if !self.prepare(&mut candidate, data, &mut stream) || !candidate.valid_party() {
            return false;
        }
        *s = candidate;
        *rng = stream;
        true
    }

    fn prepare(self, s: &mut Story, data: &GameData, rng: &mut Rng) -> bool {
        let template = |id: Fighter| data.chars.iter().find(|c| c.index == id.slot() as i32);
        let Some(goku) = template(Goku) else { return false };
        match self {
            Self::ToFuture => {
                let Some(trunks) = template(FutureTrunks) else {
                    return false;
                };
                if s.chars[Goku.slot()].rec.level < 30 {
                    s.catch_up(Goku, FIRST, 30, data.curve(), goku, rng);
                }
                s.learn(Goku, 15, Move::default());
                s.learn(Goku, 20, gated(NAMEK));
                if !s.set_loadout(Goku, &[7, 20, 15]) || !s.register(FutureTrunks, trunks) {
                    return false;
                }
                s.catch_up(FutureTrunks, FIRST, 30, data.curve(), trunks, rng);
                if s.chars[Goku.slot()].rec.level < 30 || s.chars[FutureTrunks.slot()].rec.level < 30 {
                    return false;
                }
                s.learn(FutureTrunks, 4, Move::default());
                if !s.set_loadout(FutureTrunks, &[7, 4]) || !s.handoff(FutureTrunks, RETURNED, true) {
                    return false;
                }
                s.add_zenie(40);
                s.event(FIRST);
            }
            Self::ToOtherWorld => {
                let Some(gohan) = template(Gohan) else { return false };
                if !s
                    .ledger()
                    .is_some_and(|b| b.roster.contains_key(&Gohan) && b.roster.contains_key(&FutureTrunks))
                {
                    return false;
                }
                if s.chars[Gohan.slot()].rec.level < 55 {
                    s.catch_up(Gohan, SECOND, 55, data.curve(), gohan, rng);
                }
                if s.chars[Goku.slot()].rec.level < 60 {
                    s.catch_up(Goku, SECOND, 60, data.curve(), goku, rng);
                }
                // The opening removes the transformation from the active list.
                // Keep its unlock and rank on the persistent fighter.
                if s.chars[Goku.slot()].rec.level < 60
                    || s.chars[Gohan.slot()].rec.level < 55
                    || !s.set_loadout(Goku, &[7, 15, 14])
                {
                    return false;
                }
                s.chars[0].form = 2;
                s.chars[0].ss_gauge = 0;
                s.chars[0].ss3_gauge = 0;
                s.chars[0].ss_cooldown = 0;
                // The field loader sets the visited flag on entry. World flags
                // and script registers are local to this era. The roster, bag,
                // clock and cross-era journal stay in the same Story.
                s.flags.clear();
                s.flags.resize(crate::story::FLAG_BYTES, 0);
                s.l = [0; 4];
                s.g = [0; 4];
                s.game_bits = 2;
                s.variant_byte = 0;
                s.quests.fill(Default::default());
                s.add_zenie(100);
                s.event(SECOND);
            }
        }
        true
    }
}

fn gated(event: &str) -> Move {
    Move {
        event: Some(event.into()),
        ..Default::default()
    }
}

pub fn return_to_earth(s: &mut Story) -> bool {
    if !has(s, FIRST) || has(s, RETURNED) || has(s, SECOND) || s.current != FutureTrunks.slot() as i32 {
        return false;
    }
    let mut next = s.clone();
    next.event(RETURNED);
    next.learn(Goku, 14, gated(RETURNED));
    if !next.handoff(Goku, "ii.future.revisit", true)
        || !next.set_loadout(Goku, &[7, 20, 15, 14])
        || !next.valid_party()
    {
        return false;
    }
    *s = next;
    true
}

#[cfg(test)]
mod tests {
    use super::*;
    use Crossing::{ToFuture, ToOtherWorld};

    #[test]
    fn crossings_require_ordered_outcomes_and_cannot_repeat() {
        let mut s = Story::default();
        s.progress.0 = Some(Box::default());
        s.event(START);
        assert!(!ToFuture.ready(&s));
        s.event(NAMEK);
        assert!(ToFuture.ready(&s));
        assert!(!ToOtherWorld.ready(&s));
        s.event(FIRST);
        assert!(!ToFuture.ready(&s));
        s.event(RETURNED);
        for event in CELL {
            assert!(!ToOtherWorld.ready(&s));
            s.event(event);
        }
        s.current = 9;
        assert!(!ToOtherWorld.ready(&s));
        s.current = 0;
        assert!(ToOtherWorld.ready(&s));
        s.event(SECOND);
        assert!(!ToFuture.ready(&s) && !ToOtherWorld.ready(&s));
        assert_eq!(history(&s), vec![FIRST, SECOND]);
    }
}
