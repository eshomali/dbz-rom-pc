//! Probe field gates on clones of the main, completionist and cleared
//! campaigns. Tests stage threshold positions and use buttons for crossing.
use super::*;
pub(super) mod ground;
mod r2_first;
mod r2_second;
pub(super) use r2_second::normal_contact;
pub(super) fn guest_wait(w: &World, lab: &lab::Lab) {
    if lab.pack.source.last().and_then(|v| v.get("travel")).is_some() {
        r2_second::guest_wait(w);
    }
}
pub(super) fn guest(w: &World, lab: &lab::Lab) {
    if lab
        .pack
        .source
        .last()
        .and_then(|v| v.get("travel"))
        .is_some()
    {
        r2_second::guest(w, lab);
    }
}
use wf_core::{
    battle::Outcome,
    campaign::Fighter::{self, FutureTrunks, Gohan, Goku, Piccolo},
    field::{self, AreaId},
    input,
    session::Session,
    world::Layer,
};

// All five live gates have passages on both sides. Use cartridge IDs in
// the expectations so changing the guided room order cannot change them.
#[derive(Clone, Copy, Debug)]
struct Door(usize, usize, Fighter, i32);
const DOORS: [Door; 5] = [
    Door(55, 56, Goku, 35),
    Door(98, 107, FutureTrunks, 50),
    Door(173, 174, Piccolo, 50),
    Door(184, 196, Gohan, 15),
    Door(317, 318, Goku, 40),
];

fn session(w: &World) -> Session {
    Session {
        data: w.data.clone(),
        world: w.clone(),
        config: Default::default(),
        prev: Default::default(),
        outcome: Outcome::Running,
        hook: None,
        presenter: Default::default(),
    }
}

fn press(s: &mut Session, button: u16) {
    s.step(&[button]);
    s.step(&[0]);
}

fn settle(s: &mut Session) {
    for _ in 0..175 {
        s.step(&[0]);
    }
    assert_eq!(legacy::hud(&s.world).unwrap().panel, Panel::Closed);
}

fn choices(w: &World, row: usize) -> Vec<&'static str> {
    let room = legacy::hud(w).unwrap().room;
    let item = |i| legacy::flight(&w.story, room, row, i, true)[row];
    (0..item(0).count).map(|i| item(i).value).collect()
}

fn fly(s: &mut Session, row: usize, value: &str) {
    fly_matching(s, row, value, None);
}

fn fly_matching(s: &mut Session, row: usize, value: &str, destination: Option<usize>) {
    let list = choices(&s.world, row);
    let room = legacy::hud(&s.world).unwrap().room;
    let choice = list
        .iter()
        .enumerate()
        .position(|(i, &v)| {
            v == value && destination.is_none_or(|pad| {
                legacy::flight(&s.world.story, room, row, i, true)[row].destination() == Some(pad)
            })
        })
        .unwrap_or_else(|| panic!("{value} to {destination:?} not in {list:?}"));
    press(s, input::SELECT);
    for _ in 0..row {
        press(s, input::DOWN);
    }
    for _ in 0..choice {
        press(s, input::RIGHT);
    }
    assert_eq!(
        legacy::hud(&s.world).unwrap().panel,
        Panel::Flight { row, choice }
    );
    press(s, input::A);
    settle(s);
}

fn passage(id: usize) -> usize {
    legacy::NAMES.len() + legacy::second::AREAS.len() + id
}

fn marker(w: &World, from: usize, to: usize) -> legacy::travel::Marker {
    let mut hud = legacy::hud(w).unwrap();
    hud.room = passage(from);
    let link = legacy::travel::markers(w, &hud)
        .find(|m| m.destination == passage(to))
        .unwrap_or_else(|| panic!("Missing passage {from} to {to}"));
    link
}

// Place the cloned walker on the threshold, then use the real field code
// for the interaction, facing, fade and return. No quest changes allowed.
fn cross(w: &World, door: Door, locked: bool) {
    let mut s = session(w);
    let before = &w.story.ledger().unwrap().quests;
    for (from, to) in [(door.0, door.1), (door.1, door.0)] {
        let link = marker(&s.world, from, to);
        assert_eq!(
            link.locked, locked,
            "{door:?} {from}->{to} as {}",
            w.story.current
        );
        let map = AreaId {
            world: 99,
            area: passage(from) as i32 + 1,
            variant: 1,
        };
        field::load_area(&mut s.world, map, link.at.0, link.at.1, None);
        for _ in 0..4 {
            s.step(&[0]);
        }
        let marker = marker(&s.world, from, to);
        assert_eq!(marker.locked, locked, "{door:?} after loading {from}");
        let hint = marker.hint.unwrap();
        if from == door.0 && matches!(door.2, Piccolo | FutureTrunks) && !locked {
            assert_eq!(
                hint.contains("helps"),
                wf_core::eras::has(&w.story, wf_core::eras::SECOND)
            );
        }
        s.step(&[input::A | input::R]);
        let h = legacy::hud(&s.world).unwrap();
        assert_eq!(s.world.story.current, w.story.current);
        if locked {
            assert_eq!(h.panel, Panel::Closed, "{door:?} {hint}");
            assert_eq!(h.room, passage(from));
            return;
        }
        assert_eq!(h.panel, Panel::Fade(legacy::Change::Fly), "{door:?} {hint}");
        settle(&mut s);
        let end = legacy::hud(&s.world).unwrap();
        assert_eq!((end.room, end.hero), (passage(to), link.arrival));
        assert_eq!(&s.world.story.ledger().unwrap().quests, before);
        assert_eq!(s.world.story.current, w.story.current);
    }
}

fn set_level(w: &mut World, door: Door, level: i32) {
    let xp = w.data.curve().at(level).unwrap();
    let rec = &mut w.story.chars[door.2.slot()].rec;
    rec.level = level;
    rec.xp = xp;
    // Loading a map writes back the active player's live record.
    if w.story.current as usize == door.2.slot() {
        let idx = w.player_idx(0).unwrap();
        let player = w.pl(idx);
        player.rec.level = level;
        player.rec.xp = xp;
    }
}

fn exercise(w: &World, lab: &lab::Lab, door: Door) {
    let mut sim = session(w);
    let name = match door.2 {
        Goku => "Goku",
        Gohan => "Gohan",
        FutureTrunks => "Trunks",
        Piccolo => "Piccolo",
        _ => unreachable!(),
    };
    let party = choices(w, 4);
    let level = w.story.chars[door.2.slot()].rec.level;
    let goal = legacy::hud(w).unwrap().goal.unwrap().id;
    eprintln!(
        "Gate {}->{} {goal} {party:?} {name} {level}/{}",
        door.0, door.1, door.3
    );
    fly(&mut sim, 4, name);
    assert_eq!(sim.world.story.current as usize, door.2.slot());
    assert_eq!(sim.world.story.chars[door.2.slot()].rec.level, level);
    // Round-trip the legal anchor. Temporary passages have no save pads.
    let mut slots = Saves::default();
    slots.set(0, Some(save_data(&sim.world, true)));
    let bytes = lab
        .decode(&lab.encode(&slots.slot_bytes(0)).unwrap())
        .unwrap();
    slots.set_slot_bytes(0, &bytes);
    sim.world.story = slots.slot(0).unwrap().story.clone();
    assert!(level >= door.3, "{door:?}: only level {level} at {goal}");
    cross(&sim.world, door, false);
    if matches!(door.0, 173 | 317) {
        r2_second::act(&sim.world, lab, door.0, door.1, name);
    }

    // Only the boundary probes use artificial levels. Never feed them
    // back into the player recording, the XP trace or a save slot.
    let mut wrong = session(w);
    fly(
        &mut wrong,
        4,
        party.iter().copied().find(|v| *v != name).unwrap(),
    );
    set_level(&mut wrong.world, door, door.3 + 1);
    cross(&wrong.world, door, true);
    for n in [door.3 - 1, door.3, door.3 + 1] {
        set_level(&mut sim.world, door, n);
        cross(&sim.world, door, n < door.3 && matches!(door.3, 35 | 50));
    }
}

// I uses quest conditions rather than numeric level checks. Compare all
// three quest-added exits and nine scene crossings on either side of the
// relevant story change, including the mandatory errands before the crater.
fn first(w: &World, goal: &str) {
    r2_first::observe(w, goal);
    for (from, to, before, after) in [
        (0, 2, "i.island.return", "i.landing"),
        (6, 9, "i.rescue.home", "i.crater"),
        (29, 29, "i.seal.east", "i.recoome"),
        (9, 10, "i.raditz", "i.yemma"),
        (11, 12, "i.princess", "i.spirit.east"),
        (12, 3, "i.fruit", "i.summit"),
        (3, 13, "i.summit", "i.kai"),
        (13, 15, "i.beam", "i.revive"),
        (23, 24, "i.vegeta", "i.namek"),
        (30, 31, "i.restore", "i.refuge"),
        (37, 40, "i.tank", "i.frieza.first"),
        (40, 41, "i.rage", "i.frieza.final"),
    ] {
        if goal == before || goal == after {
            let mut view = legacy::hud(w).unwrap();
            view.room = from;
            // Area 29 has many ordinary same-room warps in addition to the quest exit.
            let open = legacy::travel::markers(w, &view)
                .filter(|m| m.destination == to)
                .map(|m| !m.locked)
                .reduce(|a, b| a && b)
                .unwrap_or_else(|| panic!("Missing {from}->{to}"));
            assert_eq!(open, goal == after, "{from}->{to} at {goal}");
        }
    }
}

// Both button routes call this before interacting with the current goal.
// Probe the same entrances again during confinement and the time jump.
pub(super) fn observe(w: &World, lab: &lab::Lab, goal: &str) {
    if goal.starts_with("i.") && !wf_core::eras::has(&w.story, wf_core::eras::SECOND) {
        return first(w, goal);
    }
    if lab
        .pack
        .source
        .last()
        .and_then(|v| v.get("travel"))
        .is_some()
    {
        r2_second::observe(w, lab, goal);
    }
    if !matches!(
        goal,
        "ii.ball.5" | "ii.duel" | "ii.future.18" | legacy::second::EXIT
    ) || lab
        .pack
        .source
        .last()
        .and_then(|v| v.get("travel"))
        .is_none()
    {
        return;
    }
    let full = w.story.ledger().unwrap().quests.contains_key("ii.cooler");
    match goal {
        "ii.ball.5" => {
            exercise(w, lab, DOORS[0]);
            exercise(w, lab, DOORS[3]);
            if full {
                // The recorded run keeps this side quest until Goku is
                // unavailable. Branch here while he can still lead instead.
                let mut side = session(w);
                fly(&mut side, 2, "Snow rescue");
                assert_eq!(
                    legacy::hud(&side.world).unwrap().goal.unwrap().id,
                    "ii.tracks"
                );
                fly(&mut side, 0, "Highlands");
                press(&mut side, input::A);
                assert_eq!(legacy::hud(&side.world).unwrap().panel, Panel::Talk);
                press(&mut side, input::A);
                settle(&mut side);
                assert_eq!(
                    legacy::hud(&side.world).unwrap().goal.unwrap().id,
                    "ii.rescue"
                );
                exercise(&side.world, lab, DOORS[4]);
            }
        }
        legacy::second::EXIT => {
            for gate in [DOORS[1], DOORS[2]] {
                if full || gate.0 == 98 {
                    exercise(w, lab, gate);
                } else {
                    assert!(marker(w, gate.0, gate.1).locked);
                }
            }
            assert!(!choices(w, 4).contains(&"Goku"));
            for gate in [DOORS[0], DOORS[4]] {
                assert!(marker(w, gate.0, gate.1).locked);
            }
        }
        _ => {
            for gate in DOORS {
                let mut view = legacy::hud(w).unwrap();
                view.room = passage(gate.0);
                view.hero = marker(w, gate.0, gate.1).at;
                let link = legacy::travel::markers(w, &view)
                    .find(|m| m.destination == passage(gate.1))
                    .unwrap();
                assert!(
                    link.locked && link.hint.unwrap().contains("Story locked"),
                    "{gate:?} at {goal}"
                );
            }
        }
    }
}

fn reserves(w: &World) {
    for door in [DOORS[1], DOORS[2]] {
        let actual = w.story.chars[door.2.slot()].rec.level;
        eprintln!(
            "Reserve gate {}->{} {:?} {actual}/{}",
            door.0, door.1, door.2, door.3
        );
        assert!(
            actual >= door.3,
            "{door:?}: reserve only reached level {actual}"
        );
        cross(w, door, false);
        let mut copy = w.clone();
        for level in [door.3 - 1, door.3, door.3 + 1] {
            set_level(&mut copy, door, level);
            cross(&copy, door, level < door.3);
        }
        copy.story.ledger_mut().unwrap().roster.remove(&door.2);
        assert!(marker(&copy, door.0, door.1).locked);
    }
}

pub(super) fn walk_first(world: &World, lab: &lab::Lab) {
    r2_first::walk_all(world, lab);
}

// A postgame fighter can kill a 24 HP enemy in one blow. Return to both
// early paths before training to observe surviving hits at earned levels.
pub(super) fn starter_patrols(world: &World) {
    for room in [2, 4] {
        let mut s = session(world);
        fly(&mut s, 3, legacy::NAMES[room]);
        let h = legacy::hud(&s.world).unwrap();
        assert_eq!(h.room, room);
        let points = [(room, h.hero)].into_iter().collect();
        let (count, _) = r2_first::probe_sites(&s.world, &points, 1);
        assert!(count > 0, "no early encounters in {room}");
    }
}

pub(super) fn check(world: &World, lab: &lab::Lab) {
    if std::env::var_os("WF_R5_FIELD_AUDIT").is_some() {
        let sites = legacy::field_opponents(&world.data);
        eprintln!("R5 patrols {}", serde_json::to_string(&sites).unwrap());
    }
    walk_first(world, lab);
    let extras = legacy::travel::extra_maps(&lab.pack).unwrap();
    let expanded = lab.pack.source.last().unwrap().get("travel").is_some();
    assert_eq!(extras.len(), if expanded { 250 } else { 0 });
    if expanded {
        reserves(world);
        r2_second::explore(world);
    }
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
        if room == legacy::combat::island::ROOM {
            // Scripted transfer. The three-round encounter tests its controls.
            assert_eq!(fd.area(id, area).unwrap().maps, ["l2_297"]);
            continue;
        }
        if legacy::optional::is_field(room) {
            continue; // Journal fields are checked in optional::probe.
        }
        let mut view = legacy::hud(world).unwrap();
        view.room = room;
        let links = legacy::travel::markers(world, &view).collect::<Vec<_>>();
        if legacy::travel::passage(room) {
            assert!(!links.is_empty(), "missing active exit {room}");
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
            // The return has to work from the temporary room, including
            // branches whose story selector has changed behind the player.
            let mut escape = session(&restored);
            let entry = legacy::flight(&escape.world.story, room, 1, 0, true)[1];
            // No outstanding objective in this branch. Rest goes to
            // the first guided pad on Kame Island.
            let dest = 0;
            assert!(legacy::hud(&escape.world).unwrap().goal.is_none());
            for _ in 0..4 {
                escape.step(&[0]);
            }
            fly(&mut escape, 1, entry.value);
            let home = legacy::hud(&escape.world).unwrap();
            assert_eq!(
                (home.room, home.hero),
                (dest, pads[dest]),
                "escape from {room}"
            );
            let mut returned = Saves::default();
            returned.set(0, Some(save_data(&escape.world, true)));
            let bytes = returned.slot_bytes(0);
            assert_eq!(
                lab.decode(&lab.encode(&bytes).unwrap()).unwrap(),
                bytes,
                "save after {room}"
            );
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
            let mut sim = session(&restored);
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
                sim.world
                    .col
                    .as_ref()
                    .unwrap()
                    .test(Layer::Walk, x, y, x + 16, y + 8),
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
                assert_eq!(
                    legacy::hud(&sim.world).unwrap().panel,
                    Panel::Closed,
                    "locked {what}"
                );
                assert_eq!(
                    sim.world.story.ledger().unwrap().quests,
                    before,
                    "locked {what}"
                );
                continue;
            }
            if link.local_action {
                let h = legacy::hud(&sim.world).unwrap();
                assert_eq!(h.panel, Panel::Closed, "{what}");
                assert!(
                    !legacy::travel::markers(&sim.world, &h).any(|m| m.local_action),
                    "{what}"
                );
                assert_eq!(sim.world.story.ledger().unwrap().quests, before, "{what}");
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
                sim.world
                    .col
                    .as_ref()
                    .unwrap()
                    .test(Layer::Walk, x, y, x + 16, y + 8),
                "blocked landing {what}"
            );
            assert_eq!(
                sim.world.story.ledger().unwrap().quests,
                before,
                "reward from {what}"
            );
            if room >= legacy::NAMES.len() {
                assert!(
                    legacy::travel::markers(&sim.world, &end).any(|m| m.destination == room)
                        || (legacy::travel::markers(&sim.world, &end)
                            .any(|m| !m.locked && m.destination != target)
                            || !legacy::flight(&sim.world.story, target, 1, 0, true)[1]
                                .value
                                .is_empty()),
                    "missing return {what}"
                );
            }
        }
    }
    assert_eq!(transit, extras.len());
    assert_eq!(checked[0], 143);
    let extra_actions = if lab.pack.source.last().unwrap().get("field_actors").is_some() { 4 } else { 0 };
    assert_eq!(checked[1], if expanded { 677 + extra_actions } else { 0 }, "{checked:?}");
    eprintln!("Checked field links {checked:?}, {blocked} denied to this leader, {transit} connecting rooms");
}
