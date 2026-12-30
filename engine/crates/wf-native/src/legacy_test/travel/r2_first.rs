//! Reach every Legacy I exit by walking from a save pad or a landing
//! already reached by this probe. Never position a walker at a door.
use super::*;
use legacy::travel::{markers, scenery};
use std::collections::{BTreeSet, VecDeque};

mod patrol_art;

type Point = (i32, i32);

fn entrance(s: &mut Session, room: usize, (x, y): Point) {
    field::load_area(
        &mut s.world,
        AreaId {
            world: 99,
            area: room as i32 + 1,
            variant: 1,
        },
        x,
        y,
        None,
    );
    for _ in 0..4 {
        s.step(&[0]);
    }
}

fn verify(w: &World, room: usize, (x, y): Point) {
    let h = legacy::hud(w).unwrap();
    assert_eq!((h.room, h.hero), (room, (x, y)));
    let col = w.col.as_ref().unwrap();
    assert!(
        col.test(Layer::Walk, x, y, x + 16, y + 8),
        "blocked {room} at {x},{y}"
    );
    assert!(
        [(8, 0), (-8, 0), (0, 8), (0, -8)]
            .into_iter()
            .any(|(u, v)| col.test(Layer::Walk, x + u, y + v, x + u + 16, y + v + 8)),
        "isolated {room} at {x},{y}"
    );
    let cam = w.camera(0);
    assert!(
        (cam.x0..cam.x1).contains(&(x + 8)) && (cam.y0..cam.y1).contains(&(y + 4)),
        "off camera {room} at {x},{y}, {cam:?}"
    );
    assert_eq!(legacy::flight(&w.story, room, 1, 0, true)[1].count, 1);
}

pub(super) fn observe(w: &World, goal: &str) {
    // A paired before/after probe for every source collision change. Load
    // a disposable copy of the map, never advance the caller's quests.
    for (before, after, room, rect) in [
        ("i.bridge.cross", "i.rescue.girl", 4, [192, 432, 224, 448]),
        ("i.bridge.cross", "i.rescue.girl", 4, [192, 416, 224, 432]),
        ("i.bridge.cross", "i.rescue.girl", 4, [192, 400, 224, 416]),
        ("i.rescue.home", "i.crater", 6, [176, 16, 224, 64]),
        ("i.rescue.home", "i.crater", 6, [136, 40, 176, 64]),
        ("i.spirit.guide", "i.fruit", 12, [528, 736, 552, 752]),
        ("i.city.home", "i.city.north", 22, [200, 152, 216, 312]),
    ] {
        if goal != before && goal != after {
            continue;
        }
        let mut s = session(w);
        let at = w.data.field.as_ref().unwrap().lab.as_ref().unwrap().pads[room];
        entrance(&mut s, room, at);
        let col = s.world.col.as_ref().unwrap();
        let [x, y, r, b] = rect;
        assert_eq!(
            col.test(Layer::Walk, x, y, r, b),
            goal == after,
            "Legacy I opening {goal} {room} {rect:?}"
        );
    }
    let mut h = legacy::hud(w).unwrap();
    if matches!(goal, "i.swap" | "i.restore") {
        assert!(markers(w, &h).all(|m| m.locked), "body swap escape");
        assert!(choices(w, 3).is_empty());
    }
    if matches!(goal, "i.yemma" | "i.princess" | "i.revive") {
        assert!(choices(w, 3).iter().all(|v| [3, 10, 11, 12, 13, 14, 15]
            .iter()
            .any(|&i| legacy::NAMES[i] == *v)));
    }
    if matches!(goal, "i.princess" | "i.summit") {
        let mut route = session(w);
        let hero = route.world.player_idx(0).unwrap();
        let max = route.world.pl_ref(hero).rec.max_hp;
        wf_core::player::script_set_hp(&mut route.world, hero, max);
        let room = if goal == "i.princess" { 11 } else { 3 };
        fly(&mut route, 0, legacy::NAMES[room]);
        assert_eq!(hp(&route.world), max, "damage on arrival at {goal}");
        let target = legacy::hud(&route.world).unwrap().at.unwrap();
        // The hand-in is from talking distance. Never walk through an NPC.
        assert!(ground::walk(&mut route, target, 20), "approach to {goal}");
        assert!(legacy::hud(&route.world).unwrap().near);
        assert_eq!(hp(&route.world), max, "damage on approach to {goal}");
    }
    if matches!(goal, "i.rescue.home" | "i.crater") {
        h.room = 6;
        let crater = markers(w, &h).find(|m| m.destination == 9).unwrap();
        assert_eq!(!crater.locked, goal == "i.crater");
        assert_eq!(
            choices(w, 3).contains(&legacy::NAMES[9]),
            goal == "i.crater"
        );
    }
}

fn hp(w: &World) -> i32 {
    w.pl_ref(w.player_idx(0).unwrap()).rec.hp
}

fn effects(w: &World, lab: &lab::Lab) {
    // Snapshot tails can accompany any contact. An older payload with
    // neither extension must continue to decode with the panel closed.
    let mut branch = w.clone();
    let f = branch.field.as_mut().unwrap();
    f.journey = legacy::Panel::Closed;
    f.drop_held = false;
    f.coins_moved = false;
    let old = wf_core::snapshot::to_bytes(&branch);
    assert_eq!(wf_core::snapshot::from_bytes(&branch.data, &old).unwrap()
        .field.as_ref().unwrap().journey, legacy::Panel::Closed);
    for panel in [
        legacy::Panel::Dialogue { step: 1, page: 2, complete: false },
        legacy::Panel::Fade(legacy::Change::Fight),
        legacy::Panel::Journal { page: 0, index: 3 },
    ] {
        let f = branch.field.as_mut().unwrap();
        f.journey = panel;
        f.coins_moved = true;
        f.drop_held = true;
        let mut bytes = wf_core::snapshot::to_bytes(&branch);
        assert!(bytes.starts_with(&old));
        let copy = wf_core::snapshot::from_bytes(&branch.data, &bytes).unwrap();
        assert_eq!(copy.field, branch.field);
        bytes.push(1);
        assert!(wf_core::snapshot::from_bytes(&branch.data, &bytes).is_none());
        bytes.truncate(bytes.len() - 2);
        assert!(wf_core::snapshot::from_bytes(&branch.data, &bytes).is_none());
    }
    // Health checks use a controlled injury only in this cloned branch.
    for (room, at, amount) in [
        (3, (200, 1400), -10),
        (11, (200, 1400), -100),
        (19, (184, 112), 2),
        (10, (24, 120), 200000),
        (22, (552, 232), 200000),
        (37, (112, 136), 100000),
    ] {
        let mut s = session(w);
        for _ in 0..2 {
            let i = s.world.player_idx(0).unwrap();
            let max = s.world.pl_ref(i).rec.max_hp;
            wf_core::player::script_set_hp(&mut s.world, i, max - 7);
            entrance(&mut s, room, at);
            let expected = (max - 7 + amount).clamp(1, max);
            assert_eq!(hp(&s.world), expected, "field {room}, {at:?}");
            let bytes = wf_core::snapshot::to_bytes(&s.world);
            let resumed = wf_core::snapshot::from_bytes(&s.world.data, &bytes).unwrap();
            assert_eq!(
                resumed.field.as_ref().unwrap().legacy_contact,
                s.world.field.as_ref().unwrap().legacy_contact
            );
            s.world = resumed;
            for _ in 0..12 {
                s.step(&[0]);
            }
            assert_eq!(hp(&s.world), expected, "repeated effect in {room}");
        }
    }

    // Strike one physical obstacle from the adjacent ground. Round-trip a
    // manual save at the pad and check re-entry against the original mask.
    let mut s = session(w);
    fly(&mut s, 3, legacy::NAMES[2]);
    let pad = legacy::hud(&s.world).unwrap().pad;
    let count = scenery(&s.world, 2).count();
    assert_eq!(count, 13);
    let obstacles = scenery(&s.world, 2).collect::<Vec<_>>();
    let mut hit = false;
    'outer: for ((x, y), _) in obstacles {
        if s.world
            .col
            .as_ref()
            .unwrap()
            .test(Layer::Walk, x, y, x + 16, y + 16)
        {
            continue;
        }
        for at in [(x, y - 8), (x, y + 16), (x + 16, y + 4), (x - 16, y + 4)] {
            let mut attempt = session(&s.world);
            if !ground::walk(&mut attempt, at, 1) {
                continue;
            }
            press(&mut attempt, input::A | input::R);
            if scenery(&attempt.world, 2).any(|(p, _)| p == (x, y)) {
                continue;
            }
            assert_eq!(scenery(&attempt.world, 2).count() + 1, count);
            assert!(attempt
                .world
                .col
                .as_ref()
                .unwrap()
                .test(Layer::Walk, x, y, x + 16, y + 16));
            entrance(&mut attempt, 2, pad);
            let mut slots = Saves::default();
            slots.set(0, Some(save_data(&attempt.world, true)));
            let bytes = lab
                .decode(&lab.encode(&slots.slot_bytes(0)).unwrap())
                .unwrap();
            slots.set_slot_bytes(0, &bytes);
            attempt.world.story = slots.slot(0).unwrap().story.clone();
            entrance(&mut attempt, 2, pad);
            assert!(!scenery(&attempt.world, 2).any(|(p, _)| p == (x, y)));
            assert!(attempt
                .world
                .col
                .as_ref()
                .unwrap()
                .test(Layer::Walk, x, y, x + 16, y + 16));
            hit = true;
            break 'outer;
        }
    }
    assert!(hit, "No reachable destructible in the landing site");
}

type Anchors = BTreeSet<(usize, Point)>;

// The exit probe already walked to these thresholds and landed at these
// anchors. Flood from them, using the live 16x8 mask and cardinal neighbors.
// The source tile and every non-aligned last step must fit the whole foot.
struct Ground {
    origin: Vec<Option<(Point, usize)>>,
}

impl Ground {
    fn index((u, v): Point) -> usize {
        (v as usize / 8) * wf_core::content::GRID + u as usize / 8
    }

    fn flood(w: &World, room: usize, anchors: &Anchors) -> Self {
        let col = w.col.as_ref().unwrap();
        let fits = |(x, y): Point| {
            x >= 0
                && y >= 0
                && x + 16 <= col.map.world_w
                && y + 8 <= col.map.world_h
                && col.test(Layer::Walk, x, y, x + 16, y + 8)
        };
        let mut origin = vec![None; wf_core::content::GRID.pow(2)];
        let mut queue = VecDeque::new();
        for &(r, p) in anchors {
            if r != room {
                continue;
            }
            assert!(fits(p), "closed anchor {r} at {p:?}");
            let tile = (p.0 & !7, p.1 & !7);
            assert!(fits(tile));
            origin[Self::index(tile)] = Some((p, 0usize));
            queue.push_back(tile);
        }
        while let Some((x, y)) = queue.pop_front() {
            let (anchor, n) = origin[Self::index((x, y))].unwrap();
            for q in [(x - 8, y), (x + 8, y), (x, y - 8), (x, y + 8)] {
                if fits(q) && origin[Self::index(q)].is_none() {
                    origin[Self::index(q)] = Some((anchor, n + 1));
                    queue.push_back(q);
                }
            }
        }
        Ground { origin }
    }

    fn has(&self, p: Point) -> bool {
        self.origin[Self::index(p)].is_some()
    }

    fn trace(&self, kind: &str, room: usize, j: usize, p: Point) {
        let ((x, y), n) = self.origin[Self::index(p)].unwrap();
        eprintln!("R2 reachI {kind} {room} {j} {x} {y} {} {} {n}", p.0, p.1);
    }
}

// Independent of the pad walks. Sweep legal foot positions on mounted
// collision, then replay a real contact or strike at the selected position.
fn terrain_rows(w: &World, lab: &lab::Lab, anchors: &Anchors) {
    let mut counts = [0; 2];
    for room in 0..42 {
        let source = &lab.pack.source[room];
        let mut s = session(w);
        let pad = w.data.field.as_ref().unwrap().lab.as_ref().unwrap().pads[room];
        entrance(&mut s, room, pad);
        let mut h = legacy::hud(&s.world).unwrap();
        let ground = Ground::flood(&s.world, room, anchors);
        let mut earlier = Vec::<[i32; 4]>::new();
        for (j, z) in source["zones"].as_array().unwrap().iter().enumerate() {
            let Some(amount) = z["hp"].as_i64().map(|x| x as i32) else {
                continue;
            };
            counts[1] += 1;
            let [x, y, r, b]: [i32; 4] = serde_json::from_value(z["rect"].clone()).unwrap();
            let col = s.world.col.as_ref().unwrap();
            let mut active = None;
            let mut protected = None;
            'scan: for v in (y - 4).max(0)..(b - 4).min(col.map.world_h - 7) {
                for u in (x - 8).max(0)..(r - 8).min(col.map.world_w - 15) {
                    if !ground.has((u, v)) || !col.test(Layer::Walk, u, v, u + 16, v + 8) {
                        continue;
                    }
                    h.hero = (u, v);
                    if amount < 0 && legacy::travel::field_hint(&s.world, &h).is_none() {
                        protected = Some((u, v));
                    } else if !earlier.iter().any(|&[left, top, right, bottom]| {
                        left <= u + 8 && u + 8 < right && top <= v + 4 && v + 4 < bottom
                    }) {
                        // The first HP row containing the foot center wins.
                        // A neighboring patch with equal damage is not proof.
                        active = Some((u, v));
                    }
                    if active.is_some() && (amount > 0 || protected.is_some()) {
                        break 'scan;
                    }
                }
            }
            earlier.push([x, y, r, b]);
            for (feet, delta) in [(active, amount), (protected, 0)] {
                let Some(at) = feet else { continue };
                ground.trace(if delta == 0 { "safe" } else { "hp" }, room, j, at);
                let i = s.world.player_idx(0).unwrap();
                let max = s.world.pl_ref(i).rec.max_hp;
                wf_core::player::script_set_hp(&mut s.world, i, max - 7);
                entrance(&mut s, room, at);
                assert_eq!(legacy::hud(&s.world).unwrap().hero, at);
                let want = (max - 7 + delta).clamp(1, max);
                assert_eq!(hp(&s.world), want, "health row {room}.{j} {at:?}");
                for _ in 0..5 {
                    s.step(&[0]);
                }
                assert_eq!(hp(&s.world), want, "repeat health {room}.{j}");
            }
            let (u, v) = active.unwrap_or((-1, -1));
            let (a, c) = protected.unwrap_or((-1, -1));
            eprintln!("R2 hpI {room} {j} {amount} {x} {y} {r} {b} {u} {v} {a} {c}");
        }

        let obstacles = scenery(&s.world, room).collect::<Vec<_>>();
        let forage = std::env::var_os("WF_R7_FORAGE").is_some();
        if forage { super::super::forage::covered(&s.world, lab, room); }
        let mut initial = anchors.clone();
        initial.retain(|&(r, p)| r != 5 || !matches!(p, (120, 224) | (120, 312)));
        let mut pending: BTreeSet<_> = (0..obstacles.len()).collect();
        while !pending.is_empty() {
            let before = pending.len();
            for j in pending.clone() {
                let ((x, y), kind) = obstacles[j];
                let reached = if room == 5 && [3, 5, 7].iter().any(|k| pending.contains(k)) {
                    &initial
                } else {
                    anchors
                };
                let ground = Ground::flood(&s.world, room, reached);
                let col = s.world.col.as_ref().unwrap();
                let mut best = None;
                for v in (y - 18).max(0)..=(y + 26).min(col.map.world_h - 8) {
                    for u in (x - 22).max(0)..=(x + 22).min(col.map.world_w - 16) {
                        if !ground.has((u, v)) || !col.test(Layer::Walk, u, v, u + 16, v + 8) {
                            continue;
                        }
                        let dist = |k: usize| {
                            let (a, b) = obstacles[k].0;
                            a.abs_diff(u).max((b + 4).abs_diff(v))
                        };
                        if pending.iter().min_by_key(|&&k| dist(k)) != Some(&j) {
                            continue;
                        }
                        h.hero = (u, v);
                        if markers(&s.world, &h).any(|m| m.hint.is_some()) {
                            continue;
                        }
                        best =
                            Some(best.map_or((dist(j), u, v), |b: (u32, i32, i32)| {
                                b.min((dist(j), u, v))
                            }));
                    }
                }
                let Some((_, u, v)) = best else { continue };
                ground.trace("strike", room, j, (u, v));
                entrance(&mut s, room, (u, v));
                assert_eq!(legacy::hud(&s.world).unwrap().hero, (u, v));
                let player = s.world.player_idx(0).unwrap();
                let xp = s.world.pl_ref(player).rec.xp;
                press(&mut s, input::A | input::R);
                assert!(
                    !scenery(&s.world, room).any(|(p, _)| p == (x, y)),
                    "strike {room}.{j} at {u},{v}"
                );
                assert_eq!(s.world.pl_ref(player).rec.xp, xp);
                pending.remove(&j);
                assert_eq!(scenery(&s.world, room).count(), pending.len());
                let check = |w: &World| {
                    let col = w.col.as_ref().unwrap();
                    for a in [x, x + 8] {
                        for b in [y, y + 8] {
                            let tile = col.map.walk
                                [(b as usize / 8) * wf_core::content::GRID + a as usize / 8];
                            assert_eq!(
                                col.test(Layer::Walk, a, b, a + 8, b + 8),
                                tile == 1,
                                "restored {room}.{j} {a},{b}"
                            );
                        }
                    }
                };
                check(&s.world);
                entrance(&mut s, room, pad);
                assert!(!scenery(&s.world, room).any(|(p, _)| p == (x, y)));
                check(&s.world);
                counts[0] += 1;
                eprintln!("R2 smashI {room} {j} {kind} {x} {y} {u} {v}");
            }
            if pending.len() == before {
                for j in pending {
                    let ((x, y), kind) = obstacles[j];
                    counts[0] += 1;
                    eprintln!("R2 smashI {room} {j} {kind} {x} {y} -1 -1");
                }
                break;
            }
        }
        if forage {
            let paths = Ground::flood(&s.world, room, anchors);
            super::super::forage::room(&s.world, lab, room, |at| paths.origin[Ground::index(at)],
                session, entrance, ground::walk);
        }
    }
    assert_eq!(counts, [112, 208]);
}

// The riverbank has a single route through three breakables. Keep this
// traversal continuous from the pad to the launch and the far bank.
fn river_strike(s: &mut Session, target: Point, feet: [Point; 3]) {
    assert!(scenery(&s.world, 5).any(|(p, _)| p == target));
    for at in feet {
        let mut attempt = session(&s.world);
        if !ground::walk(&mut attempt, at, 1) {
            continue;
        }
        press(&mut attempt, input::A | input::R);
        if scenery(&attempt.world, 5).any(|(p, _)| p == target) {
            continue;
        }
        for _ in 0..40 {
            attempt.step(&[0]);
        }
        *s = attempt;
        return;
    }
    panic!("riverbank walk and strike {target:?}");
}

fn clear_bank(s: &mut Session) {
    river_strike(s, (368, 112), [(376, 104), (384, 104), (384, 112)]);
    river_strike(s, (312, 200), [(312, 192), (320, 192), (312, 184)]);
    river_strike(s, (240, 208), [(256, 216), (256, 208), (256, 224)]);
}

fn notes(world: &World, lab: &lab::Lab, anchors: &Anchors) {
    let mut total = 0;
    let mut pages = 0;
    let mut imported = 0;
    for room in 0..42 {
        let mut s = session(world);
        let pad = world
            .data
            .field
            .as_ref()
            .unwrap()
            .lab
            .as_ref()
            .unwrap()
            .pads[room];
        entrance(&mut s, room, pad);
        if room == 5 {
            clear_bank(&mut s);
        }
        let ground = Ground::flood(&s.world, room, anchors);
        for (zone, z) in lab.pack.source[room]["zones"]
            .as_array()
            .unwrap()
            .iter()
            .enumerate()
        {
            if z.get("talk").is_none() && z.get("message").is_none() {
                continue;
            }
            let [x, y, r, b]: [i32; 4] = serde_json::from_value(z["rect"].clone()).unwrap();
            // Use live walkable feet inside each rectangle. This verifies
            // dispatch, independently of the longer pad-to-exit walk.
            let col = s.world.col.as_ref().unwrap();
            let tiles = (0..col.map.world_w - 15)
                .step_by(8)
                .filter(|&u| x <= u && u + 16 <= r)
                .flat_map(|u| (0..col.map.world_h - 7).step_by(8).map(move |v| (u, v)))
                .filter(|&(u, v)| {
                    y <= v
                        && v + 8 <= b
                        && ground.has((u, v))
                        && col.test(Layer::Walk, u, v, u + 16, v + 8)
                })
                .collect::<Vec<_>>();
            let at = tiles
                .iter()
                .copied()
                .filter(|&p| z["mode"] != 2 || p == (680, 200))
                .min_by_key(|&(u, v)| (u + 8).abs_diff((x + r) / 2) + (v + 4).abs_diff((y + b) / 2))
                .unwrap_or_else(|| panic!("No walkable ground for {room}.{zone}"));
            entrance(&mut s, room, at);
            ground.trace("read", room, zone, at);
            let note =
                |s: &Session| legacy::travel::reading(&s.world, &legacy::hud(&s.world).unwrap());
            if z["mode"] == 2 {
                entrance(&mut s, room, *tiles.iter().find(|&&p| p != at).unwrap());
                assert!(note(&s).is_none());
                entrance(&mut s, room, at);
            }
            let label =
                note(&s).unwrap_or_else(|| panic!("Missing field call {room}.{zone} at {at:?}"));
            assert_eq!(label.zone, zone);
            let start = s.world.story.ledger().unwrap().clone();
            press(&mut s, input::A | input::L);
            assert_eq!(
                legacy::hud(&s.world).unwrap().panel,
                Panel::Inspect { zone, page: 0 }
            );
            press(&mut s, input::B);
            assert_eq!(legacy::hud(&s.world).unwrap().panel, Panel::Closed);
            assert_eq!(s.world.story.ledger().unwrap().events, start.events);
            press(&mut s, input::A | input::L);
            for page in 0..label.pages {
                assert_eq!(
                    legacy::hud(&s.world).unwrap().panel,
                    Panel::Inspect { zone, page }
                );
                let line = note(&s).unwrap().text;
                assert!(
                    line.lines().count() <= 2
                        && !line.is_empty()
                        && line.lines().all(|l| l.len() <= 35),
                    "{line}"
                );
                press(&mut s, input::A);
            }
            assert_eq!(legacy::hud(&s.world).unwrap().panel, Panel::Closed);
            assert_eq!(s.world.story.ledger().unwrap().quests, start.quests);
            assert_eq!(s.world.story.ledger().unwrap().events, start.events);
            assert!(note(&s).is_none());
            let snapshot = wf_core::snapshot::to_bytes(&s.world);
            s.world = wf_core::snapshot::from_bytes(&s.world.data, &snapshot).unwrap();
            assert!(note(&s).is_none());
            if label.rows > 1 {
                entrance(&mut s, room, pad);
                let mut slots = Saves::default();
                slots.set(0, Some(save_data(&s.world, true)));
                let bytes = lab
                    .decode(&lab.encode(&slots.slot_bytes(0)).unwrap())
                    .unwrap();
                slots.set_slot_bytes(0, &bytes);
                s.world.story = slots.slot(0).unwrap().story.clone();
            }
            entrance(&mut s, room, at);
            assert_eq!(note(&s).unwrap().zone, zone, "revisit {room}.{zone}");
            pages += label.pages;
            imported += usize::from(label.imported);
            eprintln!(
                "R2 noteI {room} {zone} {} {} {} {} {}",
                at.0,
                at.1,
                label.pages,
                label.rows,
                u8::from(label.imported)
            );
            total += 1;
        }
    }
    assert_eq!(total, 59);
    assert!(matches!((imported, pages), (59, 100) | (0, 83)));
}

// A patrol can occupy a pocket behind a group of rocks. Keep the actual
// destruction receipts and restart each walk at an earned entry point.
// Never open a blocked tile by hand to reach a spawn.
fn clear_patrol_paths(s: &mut Session, room: usize, anchors: &Anchors) {
    loop {
        let ground = Ground::flood(&s.world, room, anchors);
        let mut broken = None;
        'rocks: for ((x, y), _) in scenery(&s.world, room) {
            for u in (x - 16..=x + 16).step_by(8) {
                for v in (y - 16..=y + 24).step_by(8) {
                    if u < 0 || v < 0 || u >= 2048 || v >= 2048 {
                        continue;
                    }
                    let Some((start, _)) = ground.origin[Ground::index((u, v))] else {
                        continue;
                    };
                    let mut sim = session(&s.world);
                    entrance(&mut sim, room, start);
                    if ground::walk(&mut sim, (u, v), 1) {
                        press(&mut sim, input::A | input::R);
                        if !scenery(&sim.world, room).any(|(p, _)| p == (x, y)) {
                            for _ in 0..40 {
                                sim.step(&[0]);
                            }
                            broken = Some(sim);
                            break 'rocks;
                        }
                    }
                }
            }
        }
        let Some(next) = broken else { break };
        *s = next;
    }
}

// Try the actual encounter trigger on a fresh branch per placement. Every
// starting point is a visited pad or a landing reached by the travel probe.
// Approach quietly, release L, then walk into sight. Only a live actor of
// the expected placement-specific type counts.
pub(super) fn patrols(world: &World, anchors: &Anchors, game: i64) {
    let (count, missing) = probe_sites(world, anchors, game);
    if game == 1 {
        assert_eq!(count, 200, "{missing:?}");
    }
}

pub(super) fn probe_sites(world: &World, anchors: &Anchors, game: i64) -> (usize, Vec<(i64, i64)>) {
    let era = if game == 1 { "I" } else { "II" };
    let sites = legacy::field_opponents(&world.data);
    let mut missing = Vec::new();
    let mut count = 0;
    let rooms: BTreeSet<_> = anchors.iter().map(|a| a.0).collect();
    for room in rooms {
        let mut s = session(world);
        let pad = if game == 1 {
            world.data.field.as_ref().unwrap().lab.as_ref().unwrap().pads[room]
        } else {
            anchors.iter().find(|t| t.0 == room).unwrap().1
        };
        entrance(&mut s, room, pad);
        if matches!(room, 2 | 4 | 5 | 28) {
            clear_patrol_paths(&mut s, room, anchors);
        }
        let ground = Ground::flood(&s.world, room, anchors);
        'site: for row in sites.iter().filter(|a| a[0] == game && a[3] == room as i64) {
            let (slot, x, y, ty) = (row[2], row[4] as i32, row[5] as i32, row[6] as i32);
            let mut points = Vec::new();
            for u in (x / 8 - 7).max(0)..=(x / 8 + 7).min(254) {
                for v in (y / 8 - 7).max(0)..=(y / 8 + 7).min(255) {
                    let at = (8 * u, 8 * v);
                    let d = (at.0 - x).pow(2) + (at.1 - y).pow(2);
                    if !(24 * 24..=56 * 56).contains(&d) {
                        continue;
                    }
                    if let Some((start, n)) = ground.origin[Ground::index(at)] {
                        points.push(((d - 32 * 32).abs(), n, start, at));
                    }
                }
            }
            points.sort_unstable();
            // A disabled slot has no eligible approach in this story state.
            for (_, _, start, at) in points {
                let mut sim = session(&s.world);
                entrance(&mut sim, room, start);
                if !ground::walk(&mut sim, at, 1) {
                    continue;
                }
                for key in [input::RIGHT, input::DOWN, input::LEFT, input::UP] {
                    let mut branch = session(&sim.world);
                    branch.step(&[key]);
                    if branch.world.ents.iter().any(|e| {
                        !e.removed && matches!(&e.body, wf_core::world::Body::Enemy(p) if p.ty == ty)
                    }) {
                        eprintln!("R5 encounter{era} {} {slot} {ty} {start:?} {at:?} {key}", row[1]);
                        if std::env::var_os("WF_R5_PATROL_POSES").is_some() {
                            patrol_art::observe(&branch.world, ty);
                        }
                        count += 1;
                        continue 'site;
                    }
                }
            }
            missing.push((row[1], slot));
        }
    }
    eprintln!("R5 Legacy {era} live encounters {count}, missing {missing:?}");
    (count, missing)
}

pub(super) fn walk_all(world: &World, lab: &lab::Lab) {
    let mut seen = BTreeSet::new();
    let mut todo = VecDeque::new();
    let mut missing = BTreeSet::new();
    let mut obstacles = 0;
    let mut crossings = 0;
    for room in 0..42 {
        let mut s = session(world);
        fly(&mut s, 3, legacy::NAMES[room]);
        let h = legacy::hud(&s.world).unwrap();
        verify(&s.world, room, h.pad);
        // Also cover the final field, which has an arrival but no exit.
        // Pick a direction on live safe ground and walk back to the pad.
        let (x, y) = h.pad;
        let mut step = session(&s.world);
        let adjacent = [(x + 8, y), (x - 8, y), (x, y + 8), (x, y - 8)]
            .into_iter()
            .find(|&(u, v)| {
                step.world
                    .col
                    .as_ref()
                    .unwrap()
                    .test(Layer::Walk, u, v, u + 16, v + 8)
            })
            .unwrap();
        assert!(ground::walk(&mut step, adjacent, 1), "pad walk in {room}");
        assert!(ground::walk(&mut step, h.pad, 1), "pad return in {room}");
        eprintln!("R2 padI {room} {} {}", h.pad.0, h.pad.1);
        todo.push_back((room, h.pad));
        obstacles += scenery(&s.world, room).count();
        for (n, m) in markers(&s.world, &h).enumerate() {
            assert!(!m.locked, "locked after credits {room} {:?}", m.at);
            missing.insert((room, n, m.at));
        }
    }
    assert_eq!(obstacles, 112);
    assert_eq!(missing.len(), 143);
    while let Some((room, start)) = todo.pop_front() {
        if !seen.insert((room, start)) {
            continue;
        }
        let mut s = session(world);
        entrance(&mut s, room, start);
        let h = legacy::hud(&s.world).unwrap();
        for (n, m) in markers(&s.world, &h).enumerate() {
            let key = (room, n, m.at);
            if !missing.contains(&key) {
                continue;
            }
            let mut sim = session(&s.world);
            if room == 5 && m.at == (120, 224) {
                assert_eq!(start, h.pad);
                clear_bank(&mut sim);
            }
            if !ground::walk(&mut sim, m.at, 1) {
                continue;
            }
            let hero = sim.world.player_idx(0).unwrap();
            let facing = sim.world.pl_ref(hero).a.facing;
            let form = sim.world.pl_ref(hero).form;
            let at = legacy::hud(&sim.world).unwrap();
            if markers(&sim.world, &at).nth(n).unwrap().hint.is_none() {
                continue;
            }
            press(&mut sim, input::A | input::R);
            assert_eq!(
                legacy::hud(&sim.world).unwrap().panel,
                Panel::Fade(legacy::Change::Fly)
            );
            settle(&mut sim);
            verify(&sim.world, m.destination, m.arrival);
            if room == 5 && m.arrival == (120, 312) {
                let mut far = session(&sim.world);
                river_strike(&mut far, (104, 360), [(104, 352), (112, 352), (96, 352)]);
                eprintln!("R2 riverbankI 3 5 7 17");
            }
            let p = sim.world.pl_ref(sim.world.player_idx(0).unwrap());
            assert_eq!(p.a.facing, facing, "facing at {key:?}");
            assert_eq!(p.form, form, "form at {key:?}");
            assert_eq!(
                sim.world.story.current, world.story.current,
                "leader at {key:?}"
            );
            eprintln!(
                "R2 walkI {room} {n} {} {} {} {} {} {} {} {facing} {} {}",
                start.0,
                start.1,
                at.hero.0,
                at.hero.1,
                m.destination,
                m.arrival.0,
                m.arrival.1,
                sim.world.story.current,
                p.form
            );
            assert_eq!(
                sim.world.story.ledger().unwrap().quests,
                world.story.ledger().unwrap().quests
            );
            missing.remove(&key);
            crossings += 1;
            todo.push_back((m.destination, m.arrival));
        }
    }
    eprintln!("R2 Legacy I: 42 pads, {crossings}/143 walked, missing {missing:?}");
    assert!(missing.is_empty());
    if std::env::var_os("WF_R5_FIELD_AUDIT").is_some() && world.data.sprite(1277).is_some() {
        patrols(world, &seen, 1);
    }
    effects(world, lab);
    terrain_rows(world, lab, &seen);
    notes(world, lab, &seen);
    eprintln!("R2 Legacy I: {obstacles} obstacles, break and reload, six health contacts twice");
}
