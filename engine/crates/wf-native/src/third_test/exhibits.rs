//! Private-content checks for the two exhibit collections. Isolate the
//! acquisition commands from their surrounding quests, then run the actual
//! donation events and interact with all the installed display triggers.
use super::*;
use std::collections::{BTreeMap, BTreeSet};
use wf_app::wf_content::{MemSource, Pack, PackInfo, Packs};
use wf_core::{
    fieldcontent::{Activation, Cond, ObjKind, ObjRef, TriggerKind},
    fieldobj::{self, PickupKind},
    menu::save::SaveData,
    session::Session,
    story::Story,
    world::Body,
};

fn display(item: i32) -> i32 {
    item + if item < 68 { 173 } else { 174 }
}

// A separate prerequisite fixture, never a campaign progression witness.
// Supply only the uncollected exhibits. Leave the party, scripts, position,
// counters, flags and lessons alone. Both visits and all play use the pad.
#[test]
#[ignore = "requires private postgame replay data"]
fn bag() {
    use std::io::Write;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..").canonicalize().unwrap();
    let dir = std::path::PathBuf::from(std::env::var_os("WF_REPLAY_DIR").unwrap()).canonicalize().unwrap();
    assert!(dir.starts_with(root.join("checks/r4finish")));
    let mut a = default_args(dir.clone());
    a.content = root.join("userdata/content");
    a.campaign = legacy::ID.into();
    a.story_launch = Some(Some(0));
    lab::configure(&mut a).unwrap();
    let lab = a.profile.lab.as_ref().unwrap();
    let input = dir.join("earned.sav").canonicalize().unwrap();
    assert!(input.starts_with(&dir));
    let mut slots = Saves::default();
    slots.set_slot_bytes(0, &lab.decode(&std::fs::read(input).unwrap()).unwrap());
    let mut data = slots.slot(0).unwrap().clone();
    let mut original = data.clone();
    lessons(&data.story, 0);
    for id in 43..=82 {
        assert!(!data.story.flag(display(id)));
        if data.story.supply(id) == 0 {
            data.story.add_supply(id, 1);
        }
    }
    original.story.supplies = data.story.supplies.clone();
    slots.set(0, Some(data));
    let bytes = lab.encode(&slots.slot_bytes(0)).unwrap();
    let mut decoded = Saves::default();
    decoded.set_slot_bytes(0, &lab.decode(&bytes).unwrap());
    assert_eq!(decoded.slot(0), Some(&original));
    std::fs::File::create_new(dir.join("start.sav")).unwrap().write_all(&bytes).unwrap();
}

fn count(s: &Story, bit: i32, width: i32) -> i32 {
    (0..width).fold(0, |n, k| n | ((s.flag(bit + k) as i32) << k))
}

fn ready(sim: &mut StorySim) {
    for t in 0..3000 {
        let f = sim.world().field.as_ref().unwrap();
        if !sim.host().running() && !menu::active(sim.world()) && !f.busy && f.item_get.is_none() {
            advance(sim, 0, 2);
            return;
        }
        advance(sim, if t % 5 == 2 { A } else { 0 }, 1);
    }
    panic!("exhibit script stalled {}", sim.host().thread_summary());
}

fn enter(sim: &mut StorySim, world: i32, area: i32, x: i32, y: i32) {
    field::warp_fade_slow(&mut sim.session.world, world, area, 1, x, y);
    advance(sim, 0, 180);
    ready(sim);
    let f = sim.world().field.as_ref().unwrap();
    assert_eq!((f.area.world, f.area.area), (world, area));
}

fn run(sim: &mut StorySim, script: &str) {
    field::queue_run(&mut sim.session.world, Callback::Script(script.to_owned()), Cause::Menu);
    advance(sim, 0, 6);
    ready(sim);
}

// Only the single give_item or shop_add_item call under test is executed.
// Match literal operations from the mounted pack, omitting dialogue,
// random selection and surrounding story prerequisites. No files are made.
fn stage(west: &StorySim, packs: &mut Packs) -> StorySim {
    let mut commands = MemSource::default();
    let mut grants = BTreeSet::new();
    for path in packs
        .list()
        .into_iter()
        .filter(|p| p.starts_with("scripts/events/") && p.ends_with(".rhai"))
    {
        let code = packs.read_str(&path).unwrap();
        for line in code.lines().map(str::trim) {
            if let Some(id) = line
                .strip_prefix("give_item(")
                .and_then(|s| s.strip_suffix(");"))
                .and_then(|s| s.parse::<i32>().ok())
                .filter(|i| (43..=82).contains(i))
            {
                assert!(grants.insert(id), "ambiguous grant {id}");
                command(&mut commands, id, line);
            }
        }
    }
    assert_eq!(grants.len(), 32);
    for (item, source, price) in [(50, 36, 50000), (66, 259, 25000), (67, 259, 50000)] {
        let code = packs.read_str(&format!("scripts/events/s{source:03}.rhai")).unwrap();
        let line = format!("shop_add_item(0, {item}, {price}, 1);");
        assert!(
            code.lines().any(|s| s.trim() == line),
            "missing unique shop item {item}"
        );
        command(&mut commands, item, &line);
    }
    // The same exhibit also appears at another vendor with a variable price.
    assert!(packs
        .read_str("scripts/events/s030.rhai")
        .unwrap()
        .contains("shop_add_item(0, 50,"));
    let mut story = west.world().story.clone();
    story.supplies[43..=82].fill(0);
    for flag in (216..=257).chain(341..350).chain([7, 19, 22]) {
        story.set_flag(flag, false);
    }
    let mut session = Session::new_field(
        Arc::clone(&west.world().data),
        field::FieldConfig {
            world: 1,
            area: 12,
            pos: Some((112, 136)),
            story: Some(story),
            ..Default::default()
        },
    );
    session.world.opts.no_lag = true;
    packs.packs.push(Pack {
        info: PackInfo {
            id: "exhibit-check".into(),
            ..Default::default()
        },
        src: Box::new(commands),
    });
    let sim = StorySim::with_session(packs, session).unwrap();
    packs.packs.pop();
    sim
}

fn key(item: i32) -> String {
    format!("inline_0x0F00{item:04X}")
}

fn command(commands: &mut MemSource, item: i32, call: &str) {
    let name = format!("scripts/inline/{}.rhai", key(item));
    let src = format!("fn main() {{ {call} return; }}");
    assert!(commands.0.insert(name, src.into_bytes()).is_none());
}

fn buy(sim: &mut StorySim, item: i32) {
    sim.session.world.scene.shop.clear();
    run(sim, &key(item));
    let w = &mut sim.session.world;
    let offer = &w.scene.shop[0];
    assert_eq!((offer.category, offer.item, offer.flag), (0, item, 1));
    let price = offer.price as u32;
    w.story.zenie = price - 1;
    menu::shop::open_shop_buy(w);
    advance(sim, 0, 100);
    press(sim, A);
    assert_eq!(sim.world().story.supply(item), 0);
    assert_eq!(sim.world().story.zenie, price - 1);
    sim.session.world.story.zenie = price;
    press(sim, A);
    assert_eq!(sim.world().story.supply(item), 1);
    assert_eq!(sim.world().story.zenie, 0);
    press(sim, B);
    advance(sim, 0, 120);
    assert!(!menu::active(sim.world()));
}

fn collect(sim: &mut StorySim, item: i32) {
    let w = &mut sim.session.world;
    let i = w
        .ents
        .iter()
        .position(|e| {
            !e.removed
                && matches!(&e.body, Body::Pickup(p)
        if matches!(p.kind, PickupKind::Supply(x) | PickupKind::MapItem{item:x, ..} if x == item))
        })
        .unwrap_or_else(|| panic!("missing pickup {item}"));
    fieldobj::collect(w, i, 0);
    advance(sim, 0, 95);
    ready(sim);
    assert_eq!(sim.world().story.supply(item), 1);
}

fn acquire(sim: &mut StorySim, packs: &Packs) {
    for item in 43..=82 {
        assert_eq!(sim.world().story.supply(item), 0);
        match item {
            50 | 66 | 67 => buy(sim, item),
            69 | 78 => {
                let (area, at) = if item == 69 {
                    (9, ObjRef::List(2, 0))
                } else {
                    (24, ObjRef::List(1, 14))
                };
                let room = sim.world().data.field.as_ref().unwrap().area(11, area).unwrap();
                let o = room.objects.iter().find(|o| o.at == at).unwrap();
                let script = match &o.kind {
                    ObjKind::Breakable {
                        on_break: Some(Callback::Script(s)),
                        ..
                    }
                    | ObjKind::Enemy {
                        on_defeat: Some(Callback::Script(s)),
                        ..
                    } => s.clone(),
                    _ => panic!("missing drop {item}"),
                };
                let code = packs.read_str(&format!("scripts/inline/{script}.rhai")).unwrap();
                assert!(code.contains(&format!("drop_item({item});")));
                fieldobj::set_loot(&mut sim.session.world, 160, 160, 0, 0);
                run(sim, &script);
                collect(sim, item);
            }
            77 | 79 | 82 => {
                let (world, area, flag) = match item {
                    77 => (15, 32, 111),
                    79 => (8, 12, 361),
                    _ => (10, 31, 264),
                };
                sim.session.world.story.set_flag(flag, true);
                sim.session.world.story.set_flag(94, true);
                sim.session.world.story.set_flag(163, true);
                enter(sim, world, area, 40, 64);
                if item == 82 {
                    fieldobj::set_loot(&mut sim.session.world, 160, 160, 0, 0);
                    run(sim, "inline_0x080819E4");
                }
                collect(sim, item);
                enter(sim, 1, 12, 112, 136);
            }
            _ => run(sim, &key(item)),
        }
        assert_eq!(sim.world().story.supply(item), 1, "acquisition {item}");
        assert!(!sim.world().story.flag(display(item)));
    }
    eprintln!("Exhibits: 32 staged grants, 3 shop purchases, 3 pickups, 2 drop callbacks");
}

fn reload(sim: &mut StorySim, lab: &lab::Lab, west: &SaveData) {
    let mut slots = Saves::default();
    let mut d = west.clone();
    d.story = save_data(sim.world(), west.flag).story;
    slots.set(0, Some(d.clone()));
    let encoded = lab.encode(&slots.slot_bytes(0)).unwrap();
    let mut fresh = Saves::default();
    fresh.set_slot_bytes(0, &lab.decode(&encoded).unwrap());
    assert_eq!(fresh.slot(0), Some(&d));
    sim.session.world.story = fresh.slot(0).unwrap().story.clone();
}

fn gallery(sim: &mut StorySim, packs: &Packs, visible: bool) {
    let mut seen = BTreeMap::new();
    let mut placements = 0;
    let data = Arc::clone(&sim.world().data);
    for (world, area) in [(3, 20), (3, 21), (3, 22), (4, 26)] {
        enter(sim, world, area, 152, 192);
        let room = data.field.as_ref().unwrap().area(world, area).unwrap();
        for obj in &room.objects {
            let Cond::FlagSet(flag) = obj.cond else { continue };
            let (item, handler) = match flag {
                216..=240 => (flag - 173, 519),
                242..=256 => (flag - 174, 520),
                _ => continue,
            };
            let ObjKind::Trigger {
                rect,
                act: Activation::Button(Some(1)),
                kind: TriggerKind::Script(script),
            } = &obj.kind
            else {
                continue;
            };
            let code = packs.read_str(&format!("scripts/inline/{script}.rhai")).unwrap();
            assert!(
                code.contains(&format!("run_event({handler}, {item});")),
                "wrong display {flag}"
            );
            // The second museum lists precisely the same item-70 trigger
            // twice. Both placements appear together and show one exhibit.
            placements += 1;
            let key = (world, area, *rect, script);
            if let Some(previous) = seen.insert(item, key) {
                assert_eq!(item, 70, "unexpected duplicate display");
                assert_eq!(previous, key);
            }
            assert_eq!(
                sim.world()
                    .field
                    .as_ref()
                    .unwrap()
                    .triggers
                    .iter()
                    .any(|t| t.obj == obj.at),
                visible
            );
            if visible {
                let w = &mut sim.session.world;
                let i = w.player_idx(0).unwrap();
                let actor = &mut w.pl(i).a;
                let (x, y) = rect.center();
                actor.x = x << 8;
                actor.y = y << 8;
                actor.facing = 1;
                let start = sim.host().started.len();
                press(sim, A);
                ready(sim);
                assert!(
                    sim.host().started[start..].iter().any(|(_, id)| id == script),
                    "inactive display {item}"
                );
                assert!(sim.world().story.flag(display(item)));
            }
        }
    }
    assert_eq!(placements, 41);
    assert_eq!(seen.keys().copied().collect::<Vec<_>>(), (43..=82).collect::<Vec<_>>());
}

fn lessons(s: &Story, expected: usize) {
    for who in [0, 4] {
        assert_eq!(
            s.chars[who].skills.iter().filter(|&&m| m == 12).count(),
            expected,
            "lesson for {who}"
        );
    }
}

fn donate(sim: &mut StorySim, lab: &lab::Lab, west: &SaveData, first: bool, last: bool) {
    let (curator, greeting, completion, start, total, bit, width) = if first {
        enter(sim, 3, 20, 152, 232);
        (170, 19, 241, 43, 25, 341, 5)
    } else {
        enter(sim, 4, 23, 112, 96);
        (189, 22, 257, 68, 15, 346, 4)
    };
    event(sim, curator);
    assert!(sim.world().story.flag(greeting));
    assert_eq!(count(&sim.world().story, bit, width), 0);
    // A spare of the first item must neither block the next donation
    // nor stand in for a missing exhibit, even on resuming the collection.
    sim.session.world.story.add_supply(start, 1);
    for n in 1..=total {
        let item = start + n - 1;
        assert!(!sim.world().story.flag(display(item)));
        event(sim, curator);
        let s = &sim.world().story;
        assert!(s.flag(display(item)), "curator {curator} missed item {item}");
        assert_eq!(s.supply(item), i32::from(item == start));
        assert_eq!(s.supply(start), 1);
        assert_eq!(count(s, bit, width), n, "wrong total after item {item}");
        assert_eq!(s.flag(completion), n == total, "completion {completion} at {n}");
        lessons(s, usize::from(last && n == total));
        if n == total / 2 || n == total {
            reload(sim, lab, west);
        }
    }
    event(sim, curator);
    let s = &sim.world().story;
    assert_eq!(count(s, bit, width), total);
    assert_eq!(s.supply(start), 1);
    lessons(s, usize::from(last));
    eprintln!("Exhibits curator {curator} unique {total} partial and full reload, last {last}");
}

pub(super) fn check(west: &StorySim, packs: &mut Packs, lab: &lab::Lab) {
    let pad = save_data(west.world(), true);
    let mut sim = stage(west, packs);
    advance(&mut sim, 0, 30);
    acquire(&mut sim, packs);
    gallery(&mut sim, packs, false);
    reload(&mut sim, lab, &pad);
    let start = sim.save_mem();
    for first in [true, false] {
        sim.load_mem(&start);
        donate(&mut sim, lab, &pad, first, false);
        donate(&mut sim, lab, &pad, !first, true);
        gallery(&mut sim, packs, true);
        lessons(&sim.world().story, 1);
        eprintln!(
            "Exhibits: 40 active displays, first curator {}, both lessons once",
            if first { 170 } else { 189 }
        );
    }
}

pub(super) fn classic(sim: &mut StorySim) {
    // Preserve Classic's duplicate-count and last-donation behavior.
    let start = sim.save_mem();
    enter(sim, 3, 20, 152, 232);
    let s = &mut sim.session.world.story;
    s.set_flag(19, true);
    s.add_supply(43, 2);
    event(sim, 170);
    event(sim, 170);
    assert_eq!(count(&sim.world().story, 341, 5), 2);
    assert_eq!(sim.world().story.supply(43), 0);
    enter(sim, 4, 23, 112, 96);
    let s = &mut sim.session.world.story;
    s.set_flag(22, true);
    for flag in 216..=255 {
        s.set_flag(flag, true)
    }
    for (bit, value, width) in [(341, 25, 5), (346, 14, 4)] {
        for k in 0..width {
            s.set_flag(bit + k, value & (1 << k) != 0)
        }
    }
    s.add_supply(82, 1);
    event(sim, 189);
    assert!(sim.world().story.flag(256));
    assert!(!sim.world().story.flag(257));
    sim.load_mem(&start);
}
