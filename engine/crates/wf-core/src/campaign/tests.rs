use super::*;
use crate::menu::save::{SaveData, Saves, TRILOGY};
use Fighter::*;

fn template() -> Character {
    Character {
        index: 0, name: "Test".into(), level: 60, xp: 0, hp: 150, ep: 90, str_: 27,
        pow: 27, end: 27, spd: 45, form: 2, growth: [0; 8], skills: vec![7],
        forms: vec![], equip: None, in_party: true,
    }
}

fn party() -> Story {
    let mut s = Story::default();
    s.progress.0 = Some(Box::default());
    for id in [Goku, Gohan, KidTrunks, FutureTrunks] {
        assert!(s.register(id, &template()));
    }
    assert!(s.valid_party());
    s
}

#[test]
fn identities_outlive_a_change_of_template_or_scene() {
    let mut s = party();
    s.chars[Gohan.slot()].rec.xp = 8;
    s.chars[FutureTrunks.slot()].rec.xp = 9;
    assert!(s.learn(KidTrunks, 6, Move::default()));
    assert!(!s.register(Gohan, &Character { form: 12, ..template() }));
    assert_eq!(s.chars[Gohan.slot()].rec.xp, 8);
    assert_eq!(s.chars[KidTrunks.slot()].rec.xp, 0);
    assert_eq!(s.chars[FutureTrunks.slot()].rec.xp, 9);
    assert!(!s.ledger().unwrap().available(FutureTrunks, 6));
    assert!(s.handoff(FutureTrunks, "return", false));
    assert!(!s.handoff(Goku, "gone", false));
    s.event("other");
    assert!(!s.chars[0].in_party());
    s.event("return");
    assert!(s.handoff(Goku, "gone", false));
    assert!(s.valid_party());
}

#[test]
fn locked_moves_and_forced_forms_restore_only_on_their_event() {
    let mut s = party();
    assert!(s.learn(Goku, 14, Move { event: Some("travel".into()), ..Move::default() }));
    assert!(s.learn(Goku, 20, Move { rank: 2, selected_rank: 2, event: Some("form".into()), partner: None }));
    assert!(!s.learn(Goku, 22, Move::default()));
    assert!(!s.set_loadout(Goku, &[14]));
    assert!(!s.set_loadout(Goku, &[7, 7]));
    assert!(!s.set_loadout(Goku, &[7, 20]));
    s.event("travel");
    s.event("form");
    assert!(s.set_loadout(Goku, &[14, 20]));
    s.chars[0].skill_cur[1] = 1;
    assert!(s.restrict_moves(Goku, "end", vec![14, 20], Some(5)));
    assert_eq!(s.chars[0].skills, [7]);
    assert_eq!(s.chars[0].form, 5);
    assert!(!s.restrict_moves(Goku, "other", vec![], Some(7)));
    s.event("other");
    assert_eq!(s.chars[0].form, 5);
    s.event("end");
    assert_eq!(s.chars[0].form, 2);
    assert_eq!(s.chars[0].skills, [14, 20]);
    assert_eq!(s.chars[0].skill_cur, [0, 1]);
    s.chars[0].sel = 1;
    assert!(s.handoff(Gohan, "return", true));
    assert!(s.chars[0].skills.is_empty());
    assert!(s.valid_party());
    s.event("other");
    s.event("return");
    assert_eq!(s.chars[0].sel, 1);
    assert_eq!(s.chars[0].skill_cur, [0, 1]);
    assert!(s.valid_party());
}

#[test]
fn fusion_requires_a_lesson_and_the_right_partner_in_the_party() {
    let mut s = party();
    let dance = |partner| Move { event: Some("lesson".into()), partner, ..Move::default() };
    assert!(!s.learn(KidTrunks, 12, dance(None)));
    assert!(!s.learn(KidTrunks, 12, dance(Some(FutureTrunks))));
    assert!(!s.learn(KidTrunks, 12, Move { partner: Some(Goten), ..Move::default() }));
    assert!(s.learn(KidTrunks, 12, dance(Some(Goten))));
    assert!(s.register(Goten, &template()));
    assert!(!s.set_loadout(KidTrunks, &[12]));
    s.event("lesson");
    assert!(s.set_loadout(KidTrunks, &[12]));
    assert!(s.handoff(Goten, "reunite", false));
    assert!(s.handoff(KidTrunks, "reunite", false));
    assert_eq!(s.chars[KidTrunks.slot()].skills, [7]);
    assert!(!s.set_loadout(KidTrunks, &[12]));
    s.event("reunite");
    assert_eq!(s.chars[KidTrunks.slot()].skills, [12]);
    assert!(s.valid_party());
}

#[test]
fn a_full_bag_keeps_every_worn_and_new_copy() {
    let mut s = party();
    s.add_equipment(1);
    s.chars[0].equip[0] = 1;
    s.equipment.resize(EQUIPMENT_MAX, 2);
    assert!(s.handoff(Gohan, "back", true));
    assert_eq!(s.chars[0].equip, EMPTY);
    assert_eq!(s.chars[1].equip[0], 1);
    assert_eq!(s.equipment_count(1), 1);
    assert!(s.unique_gear("first", 4));
    assert!(s.unique_gear("second", 5));
    assert!(!s.unique_gear("first", 4));
    assert_eq!(s.ledger().unwrap().storage, [4, 5]);
    assert!(s.take_equipment(2));
    assert_eq!(s.equipment_count(4), 1);
    assert_eq!(s.ledger().unwrap().storage, [5]);
    assert_eq!(s.equipment.len(), EQUIPMENT_MAX);
    s.event("back");
    s.chars[0].equip[0] = 2;
    assert!(s.handoff(Goku, "away", true));
    assert_eq!(s.chars[0].equip[0], 2);
    assert_eq!(s.equipment_count(1), 1);
    assert!(s.valid_party());
    s.chars[1].equip[0] = 1;
    assert!(!s.valid_party());
}

#[test]
fn completed_and_retired_keys_never_reopen() {
    let mut s = party();
    let l = s.ledger_mut().unwrap();
    for (key, status) in [("done", Quest::Complete), ("past", Quest::Retired)] {
        assert!(!l.finish(key, status));
        assert!(l.begin(key));
        assert!(l.finish(key, status));
        assert!(!l.begin(key));
        assert!(!l.finish(key, Quest::Complete));
    }
}

#[test]
fn slot_transport_round_trips_and_classic_has_no_extension_bytes() {
    let mut s = party();
    s.ledger_mut().unwrap().begin("goal");
    assert!(s.handoff(Gohan, "back", false));
    let mut slots = Saves::default();
    for (i, story) in [s, Story::default()].into_iter().enumerate() {
        let data = SaveData { story, world: 1, area: 2, variant: 1, x: 0, y: 0, flag: true };
        slots.set(i, Some(data.clone()));
        let bytes = slots.slot_bytes(i);
        if i == 0 {
            assert!(bytes.starts_with(TRILOGY));
        } else {
            assert_eq!(bytes, postcard::to_allocvec(&data).unwrap());
        }
        let mut loaded = Saves::default();
        loaded.set_slot_bytes(i, &bytes);
        assert_eq!(loaded.slot(i), Some(&data));
        assert_eq!(loaded.slot_bytes(i), bytes);
        loaded.set_slot_bytes(i, &bytes[..bytes.len() - 1]);
        assert!(loaded.slot(i).is_none());
    }
}
