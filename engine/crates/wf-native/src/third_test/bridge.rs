//! Deliberately different synthetic profiles, built on the earned Snake Way
//! save. No staged state is fed into the event run or controller replays.
use super::*;
use wf_core::{
    campaign::{Fighter::*, Move, Quest},
    story::{Story, EQUIPMENT_MAX},
    world::World,
};

const QUEUE: [i32; 3] = [5, 8, 5];

fn fill(s: &mut Story, slot: usize) {
    let gloves = 48 + slot as i32;
    s.add_equipment(gloves);
    s.chars[0].equip[1] = gloves;
    s.zenie = 210 + 100 * slot as u32;
    s.play_frames += 600 * (slot as u64 + 1);
    s.add_supply(1, 1 + slot as i32);
    while s.equipment.len() < EQUIPMENT_MAX {
        s.add_equipment(3);
    }
    for item in QUEUE {
        s.add_equipment(item);
    }
    assert_eq!(s.ledger().unwrap().storage, QUEUE);
}

fn crossings(w: &World, slot: usize) {
    use eras::Crossing::{ToFuture, ToOtherWorld};
    let mut s = Story::default();
    let mut rng = w.rng;
    s.progress.0 = Some(Box::default());
    let template = |i| w.data.chars.iter().find(|c| c.index == i).unwrap();
    assert!(s.register(Goku, template(0)));
    s.event(eras::START);
    s.event(eras::NAMEK);
    let beam = Move { rank: slot as i32, selected_rank: (slot > 0) as i32, ..Move::default() };
    assert!(s.learn(Goku, 15, beam.clone()));
    assert!(s.set_loadout(Goku, &[7, 15]));
    s.chars[0].sel = 1;
    fill(&mut s, slot);
    let initial = s.clone();
    let check = |s: &Story, owner: usize, bonus: u32| {
        assert_eq!(s.zenie, initial.zenie + bonus);
        assert_eq!(s.play_frames, initial.play_frames);
        assert_eq!(s.equipment, initial.equipment);
        assert_eq!(s.supplies, initial.supplies);
        assert_eq!(s.ledger().unwrap().storage, QUEUE);
        assert_eq!(s.ledger().unwrap().roster[&Goku].learned[&15], beam);
        let gloves = initial.chars[0].equip[1];
        assert_eq!(s.chars[owner].equip[1], gloves);
        assert_eq!(s.chars.iter().filter(|c| c.equip[1] == gloves).count(), 1);
        assert_eq!(s.equipment_count(gloves), 1);
    };
    assert!(ToFuture.apply(&mut s, &w.data, &mut rng));
    check(&s, 9, 40);
    assert!(eras::return_to_earth(&mut s));
    check(&s, 0, 40);
    assert_eq!(s.chars[0].sel, 2);
    assert!(s.register(Gohan, template(1)));
    for event in eras::CELL {
        s.event(event);
    }
    assert!(ToOtherWorld.apply(&mut s, &w.data, &mut rng));
    check(&s, 0, 140);
    assert_eq!(s.chars[0].sel, 1);
    let complete = s.clone();
    assert!(!ToOtherWorld.apply(&mut s, &w.data, &mut rng));
    assert_eq!(s, complete);
}

fn borrowed(w: &World, lab: &lab::Lab) {
    let mut copy = w.clone();
    let mut saves = Saves::default();
    copy.story.add_equipment(48);
    copy.story.chars[0].equip[1] = 48;
    for c in 5..=7 {
        copy.story.chars[c].equip[1] = 48;
    }
    saves.set(0, Some(save_data(&copy, true)));
    roundtrip(lab, saves.slot_bytes(0));
    copy.story.chars[1].equip[1] = 48;
    saves.set(0, Some(save_data(&copy, true)));
    assert!(lab.encode(&saves.slot_bytes(0)).is_err(), "one copy equipped by two owners");
    copy.story.chars[1].equip[1] = 44;
    copy.story.add_equipment(48);
    assert_eq!(menu::shop::owned_free(&copy, 48), 1);
    copy.story.chars[0].equip[1] = 44;
    assert_eq!(menu::shop::owned_free(&copy, 48), 2);
}

pub(super) fn check(w: &World, lab: &lab::Lab) {
    borrowed(w, lab);
    let mut saves = Saves::default();
    let mut restored = Saves::default();
    for slot in 0..3 {
        crossings(w, slot);
        let mut data = save_data(w, true);
        let s = &mut data.story;
        fill(s, slot);
        let goku = &mut s.chars[0];
        assert_eq!(goku.skills, [7, 15, 14]);
        assert!(goku.rec.points >= 3);
        goku.rec.points -= slot as i32 + 1;
        goku.rec.str_ += slot as i32 + 1;
        goku.skill_levels[1] = slot as i32;
        goku.skill_cur[1] = (slot > 0) as i32;
        goku.sel = slot as i32;
        s.chars[1].sel = 1; // Masenko, not the transformation at III index 1
        s.chars[4].sel = 1;
        let book = s.ledger_mut().unwrap();
        let beam = book.roster.get_mut(&Gohan).unwrap().learned.get_mut(&6).unwrap();
        beam.rank = 2;
        beam.selected_rank = 1;
        for (n, id) in ["i.detour.egg", "i.detour.nest"].into_iter().enumerate() {
            book.quests.remove(id);
            if n < slot {
                book.quests.insert(id.into(), Quest::Complete);
            }
        }
        third::capture(s);
        saves.set(slot, Some(data));
        let bytes = saves.slot_bytes(slot);
        let encoded = lab.encode(&bytes).unwrap();
        restored.set_slot_bytes(slot, &lab.decode(&encoded).unwrap());
        assert_eq!(restored.slot(slot), saves.slot(slot));
        let mut altered = saves.slot(slot).unwrap().clone();
        let roster = &mut altered.story.ledger_mut().unwrap().roster;
        roster.get_mut(&Goku).unwrap().learned.get_mut(&15).unwrap().rank = (slot as i32 + 1) % 3;
        let mut corrupt = saves.clone();
        corrupt.set(slot, Some(altered));
        assert!(lab.encode(&corrupt.slot_bytes(slot)).is_err(), "rank drift accepted");
    }
    for slot in 0..3 {
        let mut data = restored.slot(slot).unwrap().clone();
        let mut world = w.clone();
        world.story = data.story.clone();
        for (actor, chosen) in [(1, 6), (4, 2)] {
            third::prepare(&mut world, actor);
            let c = &world.story.chars[actor as usize];
            assert_eq!(c.skills[c.sel as usize], chosen);
            if actor == 1 {
                assert_eq!((c.skill_levels[c.sel as usize], c.skill_cur(c.sel as usize)), (2, 1));
            }
            let before = world.story.clone();
            third::prepare(&mut world, actor);
            assert_eq!(world.story, before);
        }
        let s = &mut data.story;
        for (i, item) in QUEUE.into_iter().enumerate() {
            assert!(s.take_equipment(3));
            assert_eq!(s.equipment.len(), EQUIPMENT_MAX);
            assert_eq!(s.equipment.last(), Some(&item));
            assert_eq!(s.ledger().unwrap().storage, QUEUE[i + 1..]);
        }
        s.play_frames += 1;
        let mut changed = restored.clone();
        changed.set(slot, Some(data));
        roundtrip(lab, changed.slot_bytes(slot));
        for i in 0..3 {
            assert_eq!(changed.slot_bytes(i) == saves.slot_bytes(i), i != slot);
        }
    }
    eprintln!("R8 synthetic 3 slot payloads, both crossings, reserve selections, full bag and FIFO reclaim");
}
