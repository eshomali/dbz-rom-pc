//! Probe every installed threshold on disposable copies of the cleared
//! campaign. Gameplay tests cover getting to and from doors without staging.
use super::*;
use wf_core::{
    battle::Outcome,
    field::{self, AreaId},
    input,
    session::Session,
    world::Layer,
};

pub(super) fn check(world: &World, lab: &lab::Lab) {
    let extras = legacy::travel::extra_maps(&lab.pack).unwrap();
    let expanded = lab.pack.source.last().unwrap().get("travel").is_some();
    assert_eq!(extras.len(), if expanded { 124 } else { 0 });
    let mut checked = [0, 0];
    let mut blocked = 0;
    let mut transit = 0;
    let fd = world.data.field.as_ref().unwrap();
    let pads = &fd.lab.as_ref().unwrap().pads;
    for &(id, area) in fd.areas.keys() {
        if id != 99 {
            continue;
        }
        let room = area as usize - 1;
        let mut view = legacy::hud(world).unwrap();
        view.room = room;
        let links = legacy::travel::markers(world, &view).collect::<Vec<_>>();
        if legacy::travel::passage(room) {
            assert!(!links.is_empty());
            transit += 1;
        }
        // Rebuild each known room from the encoded/decoded slot before
        // probing its doors. Passage IDs must be rejected by this codec.
        let mut restored = world.clone();
        let map = AreaId {
            world: id,
            area,
            variant: 1,
        };
        let (x, y) = pads.get(room).copied().unwrap_or_else(|| links[0].at);
        field::load_area(&mut restored, map, x, y, None);
        let mut slots = Saves::default();
        slots.set(0, Some(save_data(&restored, true)));
        let raw = slots.slot_bytes(0);
        let stored = lab.encode(&raw);
        if legacy::travel::passage(room) {
            assert!(stored.unwrap_err().contains("unknown Trilogy room"));
        } else {
            let bytes = lab.decode(&stored.unwrap()).unwrap();
            assert_eq!(bytes, raw);
            slots.set_slot_bytes(0, &bytes);
            let save = slots.slot(0).unwrap();
            assert_eq!((save.world, save.area, save.variant), (id, area, 1));
            restored.story = save.story.clone();
            field::load_area(&mut restored, map, save.x, save.y, None);
            assert_eq!(legacy::hud(&restored).unwrap().room, room);
        }
        for link in &links {
            let mut sim = Session {
                data: world.data.clone(),
                world: restored.clone(),
                config: Default::default(),
                prev: Default::default(),
                outcome: Outcome::Running,
                hook: None,
                presenter: Default::default(),
            };
            let (x, y) = link.at;
            field::load_area(
                &mut sim.world,
                AreaId {
                    world: id,
                    area,
                    variant: 1,
                },
                x,
                y,
                None,
            );
            for _ in 0..4 {
                sim.step(&[0]);
            }
            let start = legacy::hud(&sim.world).unwrap();
            let target = link.destination;
            let what = format!("{room} at {x},{y} to {target}");
            assert_eq!(start.room, room, "{what}");
            assert!(
                sim.world.col.as_ref().unwrap().test(Layer::Walk, x, y, x + 16, y + 8),
                "blocked trigger {what}"
            );
            if legacy::travel::passage(room) {
                assert!(room >= pads.len());
                assert_eq!(start.at, None);
                let menu = legacy::flight(&sim.world.story, room, 1, 0, true);
                assert!(!menu[1].value.is_empty());
            }
            let before = sim.world.story.ledger().unwrap().quests.clone();
            sim.step(&[input::A | input::R]);
            checked[usize::from(room >= legacy::NAMES.len())] += 1;
            if link.locked {
                blocked += 1;
                assert_eq!(legacy::hud(&sim.world).unwrap().panel, Panel::Closed, "locked {what}");
                continue;
            }
            assert_eq!(
                legacy::hud(&sim.world).unwrap().panel,
                Panel::Fade(legacy::Change::Fly),
                "{what}"
            );
            for _ in 0..175 {
                sim.step(&[0]);
            }
            let end = legacy::hud(&sim.world).unwrap();
            assert_eq!(end.room, target, "{what}");
            assert_eq!(end.hero, link.arrival, "{what}");
            assert_eq!(end.panel, Panel::Closed, "{what}");
            let (x, y) = end.hero;
            assert!(
                sim.world.col.as_ref().unwrap().test(Layer::Walk, x, y, x + 16, y + 8),
                "blocked landing {what}"
            );
            assert_eq!(sim.world.story.ledger().unwrap().quests, before, "reward from {what}");
            if room >= legacy::NAMES.len() {
                assert!(
                    legacy::travel::markers(&sim.world, &end).any(|m| m.destination == room),
                    "missing return {what}"
                );
            }
        }
    }
    assert_eq!(transit, extras.len());
    assert_eq!(checked, [123, if expanded { 325 } else { 0 }]);
    assert!(blocked <= 5);
    eprintln!("Checked field links {checked:?}, {blocked} denied to this leader, {transit} connecting rooms");
}
