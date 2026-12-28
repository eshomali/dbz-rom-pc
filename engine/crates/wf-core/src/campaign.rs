//! Campaign-only records. Base fighter stats and the shared bag remain in Story.
//! Keys are permanent, independent of the order in which people join.
#[cfg(test)]
mod tests;

use crate::content::Character;
use crate::progression::curve::{early_record, Curve};
use crate::rng::Rng;
use crate::story::{CharState, Story, EQUIPMENT_MAX};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};
use std::hash::{Hash, Hasher};

pub const EMPTY: [i32; 4] = [0, 44, 77, 112];

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Fighter {
    Goku, Gohan, Goten, KidTrunks, Vegeta, FutureTrunks, Piccolo,
}

impl Fighter {
    pub fn slot(self) -> usize {
        match self {
            Self::Goku => 0, Self::Gohan => 1, Self::Goten => 2,
            Self::KidTrunks => 3, Self::Vegeta => 4,
            // 5..=7 are fusion records. 8 is the shared Classic guest slot.
            Self::FutureTrunks => 9, Self::Piccolo => 10,
        }
    }
}

/// No bytes enter a Classic state hash. Campaign saves and snapshots carry
/// the extension explicitly alongside the original Postcard payload.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct Extension(pub Option<Box<Ledger>>);

impl Hash for Extension {
    fn hash<H: Hasher>(&self, h: &mut H) {
        if let Some(ledger) = &self.0 {
            b"trilogy-v3".hash(h);
            ledger.hash(h);
        }
    }
}

#[derive(Clone, Debug, Default, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub struct Ledger {
    pub roster: BTreeMap<Fighter, Member>,
    pub quests: BTreeMap<String, Quest>,
    pub rewards: BTreeSet<String>,
    pub events: BTreeSet<String>,
    pub storage: Vec<i32>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Quest { Active, Complete, Retired }

#[derive(Clone, Debug, Default, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub struct Member {
    pub absent_until: Option<String>,
    pub learned: BTreeMap<i32, Move>,
    pub loadout: Vec<i32>,
    pub restriction: Option<Restriction>,
}

#[derive(Clone, Debug, Default, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub struct Move {
    pub rank: i32,
    pub selected_rank: i32,
    pub event: Option<String>,
    pub partner: Option<Fighter>,
}

impl Move {
    fn valid_for(&self, id: Fighter, skill: i32) -> bool {
        if skill <= 0 || self.partner == Some(id) || !(0..=self.rank).contains(&self.selected_rank)
            || self.event.as_ref().is_some_and(|e| e.trim().is_empty())
        {
            return false;
        }
        use Fighter::*;
        match skill {
            // The fallback must always be usable by a present fighter.
            7 => self.event.is_none() && self.partner.is_none(),
            // Fusion Dance requires both the lesson and a compatible partner.
            12 => self.event.is_some() && matches!((id, self.partner),
                (Goku, Some(Vegeta)) | (Vegeta, Some(Goku))
                | (Goten, Some(KidTrunks)) | (KidTrunks, Some(Goten))),
            // Instant Transmission and each Super Saiyan stage have story gates.
            14 | 20..=22 => self.event.is_some(),
            _ => true,
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub struct Restriction {
    pub until: String,
    pub blocked: Vec<i32>,
    pub restore_form: Option<i32>,
}

impl Ledger {
    pub fn available(&self, id: Fighter, skill: i32) -> bool {
        let Some(member) = self.roster.get(&id) else { return false };
        let Some(m) = member.learned.get(&skill) else { return false };
        member.absent_until.is_none()
            && m.event.as_ref().is_none_or(|gate| self.events.contains(gate))
            && m.partner.is_none_or(|p| p != id && self.roster.get(&p).is_some_and(|p| p.absent_until.is_none()))
            && !member.restriction.as_ref().is_some_and(|r| r.blocked.contains(&skill))
    }

    pub fn begin(&mut self, id: &str) -> bool {
        if self.quests.contains_key(id) { return false }
        self.quests.insert(id.into(), Quest::Active);
        true
    }

    pub fn finish(&mut self, id: &str, state: Quest) -> bool {
        if state == Quest::Active || self.quests.get(id) != Some(&Quest::Active) { return false }
        self.quests.insert(id.into(), state);
        true
    }
}

impl Story {
    pub fn ledger(&self) -> Option<&Ledger> {
        self.progress.0.as_deref()
    }

    pub fn ledger_mut(&mut self) -> Option<&mut Ledger> {
        self.progress.0.as_deref_mut()
    }

    /// Register once. A later appearance binds to the same character slot.
    /// The template defines base stats and an initial appearance, never identity.
    pub fn register(&mut self, id: Fighter, template: &Character) -> bool {
        self.capture_moves();
        let Some(book) = self.ledger_mut() else { return false };
        if book.roster.contains_key(&id) { return false }
        let mut member = Member::default();
        member.learned.insert(7, Move::default());
        member.loadout.push(7);
        book.roster.insert(id, member);
        if self.chars.len() <= id.slot() {
            self.chars.resize(id.slot() + 1, CharState::default());
        }
        self.chars[id.slot()] = CharState {
            rec: early_record(template, 1), form: template.form, equip: EMPTY,
            skills: vec![7], skill_levels: vec![0], skill_cur: vec![0], flags: 1,
            ..Default::default()
        };
        self.apply_party();
        true
    }

    pub fn learn(&mut self, id: Fighter, skill: i32, rule: Move) -> bool {
        let Some(m) = self.ledger_mut().and_then(|l| l.roster.get_mut(&id)) else { return false };
        if m.learned.contains_key(&skill) || !rule.valid_for(id, skill) { return false }
        m.learned.insert(skill, rule);
        true
    }

    pub fn set_loadout(&mut self, id: Fighter, moves: &[i32]) -> bool {
        self.capture_moves();
        let Some(book) = self.ledger_mut() else { return false };
        if moves.is_empty() || moves.len() > 4 || moves.iter().enumerate()
            .any(|(i, &s)| !book.available(id, s) || moves[..i].contains(&s))
        {
            return false;
        }
        book.roster.get_mut(&id).unwrap().loadout = moves.to_vec();
        self.apply_party();
        true
    }

    /// Copy any player-chosen skill ranks back before a scene removes a move.
    pub fn capture_moves(&mut self) {
        let Some(book) = self.progress.0.as_deref_mut() else { return };
        for (&id, member) in &mut book.roster {
            let cs = &self.chars[id.slot()];
            for (i, skill) in cs.skills.iter().enumerate() {
                if let Some(m) = member.learned.get_mut(skill) {
                    m.rank = cs.skill_levels.get(i).copied().unwrap_or(0);
                    m.selected_rank = cs.skill_cur(i).clamp(0, m.rank.max(0));
                }
            }
        }
    }

    /// Refresh the live list from learned moves. A scene may mask a move
    /// without erasing its rank or place in the preferred loadout.
    pub fn apply_party(&mut self) {
        let Some(book) = self.progress.0.as_deref() else { return };
        for (&id, member) in &book.roster {
            let cs = &mut self.chars[id.slot()];
            // While away the live skill list is empty. Keep the cursor in
            // preferred-loadout coordinates so a return can restore the move.
            let selected = if cs.skills.is_empty() {
                member.loadout.get(cs.sel as usize)
            } else {
                cs.skills.get(cs.sel as usize)
            }.copied();
            cs.flags = (cs.flags & !1) | u8::from(member.absent_until.is_none());
            cs.skills = member.loadout.iter().copied().filter(|&s| book.available(id, s)).collect();
            if cs.skills.is_empty() && book.available(id, 7) { cs.skills.push(7); }
            cs.skill_levels = cs.skills.iter().map(|s| member.learned[s].rank).collect();
            cs.skill_cur = cs.skills.iter().map(|s| member.learned[s].selected_rank).collect();
            let choices = if cs.in_party() { &cs.skills } else { &member.loadout };
            cs.sel = choices.iter().position(|&s| Some(s) == selected).unwrap_or(0) as i32;
        }
    }

    pub fn restrict_moves(&mut self, id: Fighter, until: &str, blocked: Vec<i32>, form: Option<i32>) -> bool {
        self.capture_moves();
        let Some(m) = self.progress.0.as_deref_mut().and_then(|b| b.roster.get_mut(&id)) else { return false };
        if m.restriction.is_some() || until.is_empty() || blocked.contains(&7) { return false }
        let cs = &mut self.chars[id.slot()];
        let restore_form = form.map(|f| std::mem::replace(&mut cs.form, f));
        m.restriction = Some(Restriction { until: until.into(), blocked, restore_form });
        self.apply_party();
        true
    }

    /// A named event lifts only its own locks. Replay the release when a
    /// revisit installs another temporary restriction with the same end event.
    pub fn event(&mut self, event: &str) {
        self.capture_moves();
        let Some(book) = self.progress.0.as_deref_mut() else { return };
        book.events.insert(event.into());
        for (&id, member) in &mut book.roster {
            if member.absent_until.as_deref() == Some(event) {
                member.absent_until = None;
            }
            if member.restriction.as_ref().is_some_and(|r| r.until == event) {
                if let Some(form) = member.restriction.take().and_then(|r| r.restore_form) {
                    self.chars[id.slot()].form = form;
                }
            }
        }
        self.apply_party();
    }

    /// The shared equipment list includes worn items. Taking gear off frees
    /// the same copy, including when the bag has no empty slots.
    pub fn handoff(&mut self, next: Fighter, until: &str, transfer: bool) -> bool {
        self.capture_moves();
        let Some(book) = self.progress.0.as_deref_mut() else { return false };
        let old = self.current as usize;
        if until.is_empty() || old == next.slot()
            || !book.roster.get(&next).is_some_and(|m| m.absent_until.is_none())
        {
            return false;
        }
        let Some((_, member)) = book.roster.iter_mut().find(|(id, _)| id.slot() == old) else { return false };
        member.absent_until = Some(until.into());
        let gear = std::mem::replace(&mut self.chars[old].equip, EMPTY);
        if transfer {
            for (i, item) in gear.into_iter().enumerate() {
                if self.chars[next.slot()].equip[i] == EMPTY[i] {
                    self.chars[next.slot()].equip[i] = item;
                }
            }
        }
        self.current = next.slot() as i32;
        self.apply_party();
        true
    }

    /// One award for this event, even if the returnee already exceeds the floor.
    pub fn catch_up(&mut self, id: Fighter, event: &str, floor: i32, curve: Curve<'_>,
                    template: &Character, rng: &mut Rng) -> bool {
        let Some(book) = self.ledger_mut() else { return false };
        if !curve.is_trilogy() || curve.at(floor).is_none() || event.is_empty()
            || !book.roster.contains_key(&id) || !book.rewards.insert(format!("catchup.{event}.{}", id.slot()))
        {
            return false;
        }
        curve.raise(&mut self.chars[id.slot()].rec, floor, template, rng)
    }

    pub fn unique_gear(&mut self, key: &str, item: i32) -> bool {
        let Some(book) = self.ledger_mut() else { return false };
        if !book.rewards.insert(format!("gear.{key}")) { return false }
        self.add_equipment(item);
        true
    }


    /// Check the projection used by field, menu and title before accepting a
    /// persisted roster. Both the bag and any worn copies count ownership once.
    pub fn valid_party(&self) -> bool {
        let Some(book) = self.ledger() else { return false };
        if self.equipment.len() > EQUIPMENT_MAX || self.chars.len() > 64
            || !self.chars.get(self.current as usize).is_some_and(CharState::in_party)
        {
            return false;
        }
        let mut worn = BTreeMap::<i32, i32>::new();
        for (i, cs) in self.chars.iter().enumerate() {
            if cs.in_party() && !book.roster.keys().any(|id| id.slot() == i) { return false }
        }
        for (&id, member) in &book.roster {
            let Some(cs) = self.chars.get(id.slot()) else { return false };
            if !(1..=200).contains(&cs.rec.level) || cs.rec.xp < 0 || cs.rec.points < 0
                || cs.in_party() != member.absent_until.is_none()
                || !cs.in_party() && cs.equip != EMPTY
                || member.loadout.is_empty() || member.loadout.len() > 4
                || !member.learned.contains_key(&7)
                || member.learned.iter().any(|(&s, m)| !m.valid_for(id, s))
                || member.loadout.iter().enumerate().any(|(i, s)|
                    !member.learned.contains_key(s) || member.loadout[..i].contains(s))
            {
                return false;
            }
            if cs.in_party() && !book.available(id, 7) { return false }
            for (slot, &item) in cs.equip.iter().enumerate() {
                if item == EMPTY[slot] { continue }
                let copies = worn.entry(item).or_default();
                *copies += 1;
                if *copies > self.equipment_count(item) { return false }
            }
        }
        let mut projected = self.clone();
        projected.apply_party();
        projected.chars == self.chars
    }

    pub fn reclaim_gear(&mut self) {
        let Some(book) = self.progress.0.as_deref_mut() else { return };
        let free = EQUIPMENT_MAX.saturating_sub(self.equipment.len());
        self.equipment.extend(book.storage.drain(..free.min(book.storage.len())));
    }
}
