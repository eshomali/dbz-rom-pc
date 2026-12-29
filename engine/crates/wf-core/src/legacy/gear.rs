//! One optional training reward in I. The other item can be bought in II.
//! Persist receipts so a revisit, sale or handoff never creates a second gift.
use super::{done, eras, journey, second, Change, Story};
use crate::{campaign::EMPTY, story::EQUIPMENT_MAX};

pub(super) const GLOVES: i32 = 48;
pub(super) const TABI: i32 = 82;
const PRICE: u32 = 100;
const GEAR: [(i32, usize, &str, &str, &str); 2] = [
    (GLOVES, 1, "training.gloves", "Gloves STR +1 Free", "Gloves STR +1 100 Z"),
    (TABI, 2, "training.tabi", "Tabi SPD +1 Free", "Tabi SPD +1 100 Z"),
];
type Entry = (&'static str, Change, usize);

fn owned(s: &Story, key: &str) -> bool {
    s.ledger().is_some_and(|b| b.rewards.contains(&format!("gear.{key}")))
}

pub(super) fn offers(s: &Story, room: usize) -> Option<(Vec<Entry>, &'static str)> {
    if !done(s, "i.gregory") || eras::has(s, eras::SECOND)
        || eras::has(s, second::JOURNEY) && !journey::open(s)
    {
        return None;
    }
    let paid = GEAR.iter().any(|g| owned(s, g.2));
    if paid && (!journey::open(s) || GEAR.iter().all(|g| owned(s, g.2))) {
        return None;
    }
    if s.equipment.len() >= EQUIPMENT_MAX {
        return Some((vec![], "Gear bag full"));
    }
    if paid && s.zenie < PRICE {
        return Some((vec![], "Need 100 Z"));
    }
    let leader = s.chars.get(s.current as usize)?;
    let mut rows = vec![];
    for (n, &(_, slot, key, gift, sale)) in GEAR.iter().enumerate() {
        if !owned(s, key) && leader.equip[slot] == EMPTY[slot] {
            rows.push((if paid { sale } else { gift }, Change::Gear(n), room));
        }
    }
    Some((rows, "Remove worn gear"))
}

pub(super) fn claim(s: &mut Story, index: usize) {
    let Some((rows, _)) = offers(s, 0) else { return };
    if !rows.iter().any(|row| row.1 == Change::Gear(index)) {
        return;
    }
    let (item, slot, key, ..) = GEAR[index];
    let paid = GEAR.iter().any(|g| owned(s, g.2));
    if s.unique_gear(key, item) {
        if paid {
            s.add_zenie(-i64::from(PRICE));
        }
        s.chars[s.current as usize].equip[slot] = item;
    }
}
