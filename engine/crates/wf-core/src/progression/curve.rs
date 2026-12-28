//! Story XP. Classic keeps its original table, wrapping gains and growth RNG.
//! The Trilogy table is built once when the campaign is installed.
use super::{level_of, level_up, Record};
use crate::content::{Character, GameData};
use crate::rng::Rng;

pub const CAP: i32 = 200;
pub const HANDOFF: i32 = 60;
const CLASSIC_START: i32 = 50;

pub fn trilogy_table(stock: &[i64]) -> Result<Vec<i64>, String> {
    if stock.len() != (CAP - CLASSIC_START + 1) as usize || stock[0] != 0
        || stock.windows(2).any(|p| p[1] <= p[0])
    {
        return Err("invalid base XP thresholds".into());
    }
    // Going from level n to n+1 costs 10*n up to the handoff.
    let mut xp: Vec<i64> = (1..=HANDOFF as i64).map(|n| 5 * n * (n - 1)).collect();
    let join = (HANDOFF - CLASSIC_START) as usize;
    let base = xp[xp.len() - 1];
    for &value in &stock[join + 1..] {
        let threshold = base.checked_add(value - stock[join])
            .filter(|&x| x <= i32::MAX as i64).ok_or("XP exceeds the menu range")?;
        xp.push(threshold);
    }
    Ok(xp)
}

#[derive(Clone, Copy)]
pub struct Curve<'a> {
    table: &'a [i64],
    first: i32,
}

impl GameData {
    pub fn curve(&self) -> Curve<'_> {
        match self.field.as_ref().and_then(|f| f.lab.as_ref()) {
            Some(lab) => Curve { table: &lab.xp, first: 1 },
            None => Curve { table: &self.xp_table, first: CLASSIC_START },
        }
    }
}

impl Curve<'_> {
    pub fn is_trilogy(self) -> bool {
        self.first == 1
    }

    pub fn at(self, level: i32) -> Option<i64> {
        let i = level.checked_sub(self.first)?;
        self.table.get(i as usize).copied()
    }

    pub fn level(self, xp: i64) -> i32 {
        if self.is_trilogy() {
            self.table.partition_point(|&t| t <= xp).max(1) as i32
        } else {
            level_of(xp, self.table)
        }
    }

    pub fn remaining(self, xp: i64) -> i32 {
        let lv = self.level(xp);
        if lv >= CAP { return 0 }
        self.at(lv + 1).map_or(0, |t| t.saturating_sub(xp).clamp(0, i32::MAX as i64) as i32)
    }

    pub fn bar(self, r: &Record) -> u8 {
        let lv = r.level.max(self.first).min(CAP);
        match (self.at(lv), self.at(lv + 1)) {
            (Some(a), Some(b)) if b > a => {
                let filled = r.xp.saturating_sub(a).clamp(0, b - a);
                ((filled as i128 * 72) / (b - a) as i128) as u8
            }
            (Some(_), None) => 72,
            _ => 0,
        }
    }

    /// Return true only when at least one level was gained. A zero or negative
    /// award cannot reset a campaign build. Classic retains its 32-bit wrap.
    pub fn award(self, rec: &mut Record, gain: i64, c: Option<&Character>, rng: &mut Rng) -> bool {
        if self.is_trilogy() {
            if gain <= 0 || c.is_none() { return false }
            rec.xp = rec.xp.saturating_add(gain).min(self.table[CAP as usize - 1]);
        } else {
            rec.xp = rec.xp.wrapping_add(gain) & 0xffff_ffff;
        }
        let target = self.level(rec.xp);
        let old = rec.level;
        if target <= old {
            if !self.is_trilogy() { rec.level = target; }
            return false;
        }
        if let Some(c) = c {
            self.grow(rec, c, target, rng);
        }
        rec.level = target;
        true
    }

    /// An explicit story level floor never spends points or takes XP away.
    pub fn raise(self, rec: &mut Record, level: i32, c: &Character, rng: &mut Rng) -> bool {
        let target = level.min(CAP);
        if target <= rec.level { return false }
        self.grow(rec, c, target, rng);
        if let Some(t) = self.at(target.max(self.first)) {
            rec.xp = if self.is_trilogy() { rec.xp.max(t) } else { t };
        }
        true
    }

    fn grow(self, r: &mut Record, c: &Character, target: i32, rng: &mut Rng) {
        if self.is_trilogy() && r.level < HANDOFF {
            let end = target.min(HANDOFF);
            let before = early_record(c, r.level);
            let after = early_record(c, end);
            // Apply only the scheduled difference. Spent points, permanent
            // bonuses and unspent balances survive multi-level grants.
            r.max_hp += after.max_hp - before.max_hp;
            r.max_ep += after.max_ep - before.max_ep;
            r.hp = r.max_hp;
            r.ep = r.max_ep;
            r.str_ += after.str_ - before.str_;
            r.pow += after.pow - before.pow;
            r.end += after.end - before.end;
            r.points += after.points - before.points;
            r.level = end;
        }
        if target > r.level {
            level_up(r, &c.growth, r.level, target, rng);
        }
    }
}

/// One point at creation and one every third level through 60, paid for
/// from the three reference stats. Equal spending reaches the reference
/// exactly. HP and EP start at one third. Movement speed stays unchanged.
pub fn early_record(c: &Character, level: i32) -> Record {
    let level = level.clamp(1, HANDOFF);
    let scale = |goal: i32| {
        let start = (goal / 3).max(1);
        start + (goal - start) * (level - 1) / (HANDOFF - 1)
    };
    let hp = scale(c.hp);
    let ep = scale(c.ep);
    Record {
        level, xp: 5 * i64::from(level) * i64::from(level - 1),
        hp, max_hp: hp, ep, max_ep: ep, spd: c.spd,
        str_: scale(c.str_ - 7), pow: scale(c.pow - 7), end: scale(c.end - 7),
        points: 1 + level / 3,
    }
}

#[cfg(test)]
mod tests;
