//! Optional individual hand-ins. Only pending pieces are stored. A completed
//! objective uses the original quest receipt on both old and new saves.
use super::*;

type Piece = (&'static str, &'static str);
const BOOKS: &[Piece] = &[
    ("i.part.book.north", "North beach magazine"),
    ("i.part.book.east", "East beach magazine"),
    ("i.part.book.house", "House magazine"),
];
const ROCKS: &[Piece] = &[
    ("i.part.stone.south", "South bridge stone"),
    ("i.part.stone.middle", "Middle bridge stone"),
    ("i.part.stone.north", "North bridge stone"),
];
const SPIRITS: &[Piece] = &[
    ("i.part.spirit.east", "Eastern spirit"),
    ("i.part.spirit.south", "Southern spirit"),
    ("i.part.spirit.west", "Western spirit"),
];
const CAPSULES: &[Piece] = &[
    ("i.part.capsule.first", "First capsule"),
    ("i.part.capsule.second", "Second capsule"),
];
const GROUPS: &[(&str, &[Piece])] = &[
    ("i.island.return", BOOKS),
    ("i.bridge.cross", ROCKS),
    ("i.spirit.guide", SPIRITS),
    ("i.detour.lab", CAPSULES),
];

fn parts(key: &str) -> &'static [Piece] {
    GROUPS.iter().find(|(id, _)| *id == key).map_or(&[], |(_, entries)| entries)
}

pub fn list(s: &Story, key: &str) -> Vec<(&'static str, bool)> {
    parts(key).iter().map(|&(id, label)| (label, eras::has(s, id))).collect()
}

pub(super) fn valid(s: &Story) -> bool {
    let Some(book) = s.ledger() else { return false };
    for id in book.events.iter().filter(|id| id.starts_with("i.part.")) {
        if !GROUPS.iter().any(|(key, pieces)| book.quests.get(*key) == Some(&Quest::Active)
            && pieces.iter().any(|p| p.0 == id) && pieces.iter().any(|p| !book.events.contains(p.0))) {
            return false;
        }
    }
    true
}

pub(super) fn finish(s: &mut Story, key: &str) {
    for &(id, _) in parts(key) {
        s.ledger_mut().unwrap().events.remove(id);
    }
}

pub(super) fn stone(s: &Story, slot: usize) -> bool {
    ROCKS.get(slot).is_some_and(|&(id, _)| eras::has(s, id))
}

pub(super) fn enter(s: &Story, goal: &Step, key: u16) -> Option<Panel> {
    let items = parts(goal.id);
    let started = items.iter().any(|p| eras::has(s, p.0));
    if items.is_empty() || key & (input::LEFT | input::RIGHT) == 0 && !(started && key & input::A != 0) {
        return None;
    }
    let choice = if key & input::LEFT != 0 {
        items.iter().rposition(|p| !eras::has(s, p.0))?
    } else {
        items.iter().position(|p| !eras::has(s, p.0))?
    };
    Some(Panel::Deliver { choice })
}

pub(super) fn tick(w: &mut World, h: &Hud, choice: usize, key: u16) -> Option<Panel> {
    let goal = h.goal?;
    let items = parts(goal.id);
    let &(id, _) = items.get(choice)?;
    if key & input::B != 0 {
        return Some(Panel::Closed);
    }
    if key & input::L != 0 && encounters::piece(w, choice, 0).is_some() {
        return Some(Panel::Piece { choice, page: 0 });
    }
    let mut next = choice;
    if key & (input::LEFT | input::RIGHT) != 0 {
        next = (choice + if key & input::LEFT != 0 { items.len() - 1 } else { 1 }) % items.len();
    } else if key & input::A != 0 && !eras::has(&w.story, id) {
        if let Some(i) = (1..items.len()).map(|i| (choice + i) % items.len())
            .find(|&i| !eras::has(&w.story, items[i].0))
        {
            next = i;
            w.story.event(id);
            if goal.id == "i.bridge.cross" {
                travel::apply_openings(w, h.room as i32 + 1);
            }
        } else {
            // The final piece commits with the regular transition and payout.
            advance(w, h);
            return None;
        }
    }
    Some(Panel::Deliver { choice: next })
}
