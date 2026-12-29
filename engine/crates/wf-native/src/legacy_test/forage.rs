//! Probe the installed Legacy I field through the standard Session inputs.
use super::*;
use legacy::forage::{nearby, stock, visible, Note};
use wf_core::{input, session::Session, world::Layer};

#[test]
#[ignore = "uses a private earned West City save and installed Legacy packs"]
fn earned_return() {
    use std::path::Path;
    let root = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../..")
        .canonicalize()
        .unwrap();
    let dir = Path::new(&std::env::var_os("WF_R6_EPILOGUE").unwrap())
        .canonicalize()
        .unwrap();
    assert!(dir.starts_with(root.join("checks")) && std::env::var_os("WF_R7_FORAGE").is_some());
    let mut args = default_args(dir);
    args.no_mods = true;
    args.content = root.join("userdata/content");
    args.campaign = legacy::ID.into();
    args.story_launch = Some(Some(0));
    lab::configure(&mut args).unwrap();
    let lab = args.profile.lab.as_ref().unwrap();
    let app = make_app(&args, load_packs(&args).unwrap()).unwrap();
    let sim = revisit(app, lab);
    travel::walk_first(sim.world(), lab);
}

#[test]
#[ignore = "uses private installed content in a fresh isolated profile"]
fn compatibility() {
    use std::path::Path;
    let root = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../..")
        .canonicalize()
        .unwrap();
    let dir = Path::new(&std::env::var_os("WF_R6_EPILOGUE").unwrap())
        .canonicalize()
        .unwrap();
    assert!(dir.starts_with(root.join("checks")));
    for id in ["classic", legacy::ID] {
        let mut args = default_args(dir.join("compat").join(id));
        args.no_mods = true;
        args.content = root.join("userdata/content");
        args.campaign = id.into();
        args.story_launch = Some(None);
        lab::configure(&mut args).unwrap();
        if let Some(lab) = &mut args.profile.lab {
            // Reproduce an old template without changing private files.
            for room in &mut lab.pack.source[..42] {
                room.as_object_mut().unwrap().remove("pickups");
            }
        }
        let mut app = make_app(&args, load_packs(&args).unwrap()).unwrap();
        for _ in 0..155 {
            app.sim.step(&[0], &mut Vec::new());
        }
        if id == "classic" {
            assert!(wf_app::story::lab_world(&app).is_none());
        } else {
            let w = wf_app::story::lab_world(&app).unwrap();
            assert!(legacy::hud(w).is_some());
            assert!(legacy::forage::site(w, 2, 0).is_none());
            assert_eq!(stock(&w.story), (0, 0));
        }
        eprintln!("R7 compatibleI {id}");
    }
}

pub(super) fn grant(run: &Run, goal: &legacy::Step, route: &str, before: (usize, usize)) {
    let (h, b) = match goal.id {
        "i.island.return" => (1, 2),
        "i.bridge.cross" => (1, 0),
        "i.revive" => (1, 1),
        "i.detour.lab" => (0, 1),
        _ => return,
    };
    let actual = stock(&run.world().story);
    assert_eq!(
        actual,
        ((before.0 + h).min(6), (before.1 + b).min(3)),
        "{}",
        goal.id
    );
    eprintln!(
        "R7 giftI {route} {} {} {} {} {}",
        goal.id, before.0, before.1, actual.0, actual.1
    );
}

type Point = (i32, i32);
fn panel(s: &Session) -> Panel {
    legacy::hud(&s.world).unwrap().panel
}

fn press(s: &mut Session, key: u16) {
    s.step(&[key]);
    s.step(&[0]);
}

fn select(s: &mut Session, choice: usize) {
    for _ in 0..64 {
        let Panel::Satchel { choice: at, .. } = panel(s) else {
            panic!("Satchel closed {:?}", panel(s))
        };
        if choice == at {
            return;
        }
        press(s, DOWN);
    }
    panic!("Missing choice {choice}");
}

fn action(s: &mut Session, choice: usize, expected: Note) {
    select(s, choice);
    press(s, A);
    assert!(
        matches!(panel(s), Panel::Satchel { note, .. } if note == expected),
        "Expected {expected:?}, got {:?}",
        panel(s)
    );
}

fn open(s: &mut Session) {
    press(s, input::R | input::B);
    assert!(
        matches!(panel(s), Panel::Satchel { .. }),
        "Cannot open satchel {:?}",
        panel(s)
    );
}

fn stock_use(s: &mut Session, bean: bool) {
    let before = stock(&s.world.story);
    let hero = s.world.player_idx(0).unwrap();
    let max = s.world.pl_ref(hero).rec.max_hp;
    let choice = usize::from(bean);
    // An isolated controlled injury tests use without editing the bag.
    wf_core::player::script_set_hp(&mut s.world, hero, max);
    action(s, choice, Note::Healthy);
    assert_eq!(stock(&s.world.story), before);
    wf_core::player::script_set_hp(&mut s.world, hero, max / 2);
    action(s, choice, Note::Healed);
    let expected = if bean { max } else { max / 2 + max / 4 };
    assert_eq!(s.world.pl_ref(hero).rec.hp, expected);
    let after = if bean {
        (before.0, before.1 - 1)
    } else {
        (before.0 - 1, before.1)
    };
    assert_eq!(stock(&s.world.story), after);
}

fn take(s: &mut Session, room: usize, index: usize, id: u8) {
    let hero = s.world.player_idx(0).unwrap();
    let amount = match id {
        31 => 5,
        32 => 10,
        33 => 20,
        _ => 0,
    };
    let before = stock(&s.world.story);
    let mut expected = before;
    if amount == 0 {
        if id == 19 {
            expected.1 += 1
        } else {
            expected.0 += 1
        }
    }
    let xp = s.world.pl_ref(hero).rec.xp;
    let old = s.world.pl_ref(hero).rec.ep;
    let max = s.world.pl_ref(hero).rec.max_ep;
    action(
        s,
        index + 2,
        if amount > 0 {
            Note::Recharged
        } else {
            Note::Taken
        },
    );
    assert_eq!(stock(&s.world.story), expected);
    assert_eq!(s.world.pl_ref(hero).rec.xp, xp);
    assert!(s.world.pl_ref(hero).rec.ep >= max.min(old + amount));
    assert!(!visible(&s.world, room).iter().any(|p| p.index == index));
}

fn save_check(s: &mut Session, lab: &lab::Lab, room: usize, index: usize) {
    let bytes = wf_core::snapshot::to_bytes(&s.world);
    let resumed = wf_core::snapshot::from_bytes(&s.world.data, &bytes).unwrap();
    assert_eq!(legacy::hud(&resumed).unwrap().panel, panel(s));
    assert!(!visible(&resumed, room).iter().any(|p| p.index == index));
    press(s, B);
    assert_eq!(panel(s), Panel::Closed);
    let mut slots = Saves::default();
    slots.set(0, Some(save_data(&s.world, true)));
    let bytes = lab
        .decode(&lab.encode(&slots.slot_bytes(0)).unwrap())
        .unwrap();
    slots.set_slot_bytes(0, &bytes);
    let restored = slots.slot(0).unwrap().story.clone();
    assert_eq!(stock(&restored), stock(&s.world.story));
    s.world.story = restored;
    assert!(!visible(&s.world, room).iter().any(|p| p.index == index));
}

pub(super) fn covered(w: &World, lab: &lab::Lab, room: usize) {
    let seen = visible(w, room);
    for o in lab.pack.source[room]["obstacles"].as_array().unwrap() {
        for p in lab.pack.source[room]["pickups"].as_array().unwrap() {
            if p["at"] == o["at"] {
                let at: Point = serde_json::from_value(p["at"].clone()).unwrap();
                assert!(!seen.iter().any(|row| row.at == at));
            }
        }
    }
}

// The R2 probe has already broken every obstacle through field input. Start
// a separate branch at a reached pad or landing, then walk to each pickup.
pub(super) fn room(
    world: &World,
    lab: &lab::Lab,
    room: usize,
    origin: impl Fn(Point) -> Option<(Point, usize)>,
    start: fn(&World) -> Session,
    enter: fn(&mut Session, usize, Point),
    walk: fn(&mut Session, Point, i32) -> bool,
) {
    let rows = lab.pack.source[room]["pickups"].as_array().unwrap();
    let col = world.col.as_ref().unwrap();
    for (index, row) in rows.iter().enumerate() {
        let id = row["item"].as_u64().unwrap() as u8;
        let (x, y) = legacy::forage::site(world, room, index).unwrap();
        let mut points = Vec::new();
        for v in ((y - 20).max(0)..=(y + 28).min(col.map.world_h - 8)).filter(|v| v % 8 == 0) {
            for u in ((x - 24).max(0)..=(x + 24).min(col.map.world_w - 16)).step_by(8) {
                if !col.test(Layer::Walk, u, v, u + 16, v + 8) {
                    continue;
                }
                if let Some((anchor, n)) = origin((u, v)) {
                    points.push(((u.abs_diff(x) + v.abs_diff(y), n), anchor, (u, v)));
                }
            }
        }
        points.sort_unstable();
        let mut reached = false;
        for (_, anchor, feet) in points {
            let mut s = start(world);
            enter(&mut s, room, anchor);
            if !walk(&mut s, feet, 1) {
                continue;
            }
            let h = legacy::hud(&s.world).unwrap();
            if !nearby(&s.world, &h).iter().any(|p| p.at == (x, y)) {
                continue;
            }
            open(&mut s);
            if (room, index) == (30, 3) || (room, index) == (31, 1) {
                let top = if room == 30 { 13 } else { 7 };
                assert!(!visible(&s.world, room).iter().any(|p| p.index == index));
                take(&mut s, room, top, if room == 30 { 32 } else { 33 });
            }
            let (herbs, beans) = stock(&s.world.story);
            if id == 19 && beans == 3 || id <= 13 && herbs == 6 {
                action(&mut s, index + 2, Note::Full);
                assert_eq!(stock(&s.world.story), (herbs, beans));
                stock_use(&mut s, id == 19);
            }
            if matches!((room, index), (2, 6) | (4, 3) | (3, 0)) {
                // A separate copy starts with no EP to test the exact
                // amount without a full gauge masking a wrong variant.
                let mut drained = start(&s.world);
                let hero = drained.world.player_idx(0).unwrap();
                drained.world.pl(hero).rec.ep = 0;
                drained.world.pl(hero).regen_timer = 0;
                take(&mut drained, room, index, id);
                let restored = drained.world.pl_ref(hero).rec.ep;
                assert_eq!(restored, [5, 10, 20][usize::from(id - 31)]);
                eprintln!("R7 orbI {id} {restored}");
            }
            take(&mut s, room, index, id);
            if matches!((room, index), (2, 0 | 3 | 6) | (14, 0) | (30, 3) | (31, 1)) {
                if room == 2 && index == 0 {
                    stock_use(&mut s, false);
                }
                save_check(&mut s, lab, room, index);
                enter(&mut s, room, anchor);
                assert!(!visible(&s.world, room).iter().any(|p| p.index == index));
                if room == 2 && index == 6 {
                    for _ in 0..901 {
                        s.step(&[0]);
                    }
                    assert!(visible(&s.world, room).iter().any(|p| p.index == index));
                }
                let pad = world
                    .data
                    .field
                    .as_ref()
                    .unwrap()
                    .lab
                    .as_ref()
                    .unwrap()
                    .pads[0];
                enter(&mut s, 0, pad);
                enter(&mut s, room, anchor);
                assert!(visible(&s.world, room).iter().any(|p| p.at == (x, y)));
                if room == 2 && matches!(index, 0 | 3) {
                    // Fill from the very same actor on repeat visits.
                    let capacity = if id == 19 { 3 } else { 6 };
                    for _ in 0..=capacity {
                        assert!(walk(&mut s, feet, 1));
                        open(&mut s);
                        let before = stock(&s.world.story);
                        let count = if id == 19 { before.1 } else { before.0 };
                        if count == capacity {
                            action(&mut s, index + 2, Note::Full);
                            assert_eq!(stock(&s.world.story), before);
                            assert!(visible(&s.world, room).iter().any(|p| p.index == index));
                            stock_use(&mut s, id == 19);
                            take(&mut s, room, index, id);
                            assert_eq!(stock(&s.world.story), before);
                            eprintln!("R7 capI {id} {capacity}");
                            break;
                        }
                        take(&mut s, room, index, id);
                        press(&mut s, B);
                        enter(&mut s, 0, pad);
                        enter(&mut s, room, anchor);
                    }
                }
            }
            assert_eq!(
                s.world.story.ledger().unwrap().quests,
                world.story.ledger().unwrap().quests
            );
            eprintln!(
                "R7 forageI {room} {index} {id} {x} {y} {} {} {} {}",
                anchor.0, anchor.1, h.hero.0, h.hero.1
            );
            reached = true;
            break;
        }
        assert!(reached, "No pickup approach for {room}/{index} at {x},{y}");
    }
}
