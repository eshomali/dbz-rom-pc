//! Branch-specific probes. Only the initial approach and prerequisite flags
//! are staged. A matching target load must follow the actual source object.
use super::*;
use field::travel_trace::{self, Step};
use paths::{button_dir, free, walkable};
use serde_json::{json, Value};

fn num(v: &Value) -> i32 {
    v.as_i64().unwrap().try_into().unwrap()
}

fn continue_scene(sim: &StorySim, tick: i32, choice: i32) -> u16 {
    // Aim for the upper part of the punching gauge. The second encounter
    // uses the watch-and-repeat controls instead of a dialogue prompt.
    if let Some(menu::Screen::Minigame(m)) = sim.world().menu.stack.last() {
        if let Some(watch) = m.watch.as_ref() {
            if watch.state == menu::minigame::WState::Input && tick % 4 == 1 {
                return [A, B, RIGHT, LEFT, UP, DOWN][watch.seq[watch.i as usize] as usize];
            }
            return 0;
        }
        if m.kind == menu::minigame::Kind::Punch {
            return if m.g.pos >> 8 >= 65 { A } else { 0 };
        }
    }
    if tick % 4 != 1 {
        return 0;
    }
    if let Some(box_) = sim.world().scene.dialog.as_ref() {
        if box_.options > choice && box_.cursor != choice {
            return if box_.cursor > choice { UP } else { DOWN };
        }
    }
    A
}

fn escape(sim: &mut StorySim) -> bool {
    let save = sim.save_mem();
    let loads = sim.world().field.as_ref().unwrap().loads;
    let (x, y) = feet(sim);
    let flying = sim.world().field.as_ref().unwrap().flight.is_some();
    let mut moved = false;
    for dir in [UP, DOWN, LEFT, RIGHT] {
        sim.load_mem(&save);
        for _ in 0..28 {
            advance(sim, dir, 1);
            if !free(sim) || sim.world().field.as_ref().unwrap().loads != loads {
                break;
            }
            let (a, b) = feet(sim);
            if (a - x).abs() + (b - y).abs() >= 4 && (flying || walkable(sim)) {
                moved = true;
                break;
            }
        }
        if moved {
            break;
        }
    }
    sim.load_mem(&save);
    moved
}

fn probe(sim: &mut StorySim, case: &Value) -> Value {
    let src = &case["source"];
    let dst = &case["target"];
    let id = |a: &Value| (num(&a[0]), num(&a[1]));
    let obj = match num(&case["object"][0]) {
        -1 => ObjRef::Header(num(&case["object"][1]) as u16),
        list => ObjRef::List(list as u8, num(&case["object"][1]) as u16),
    };
    let (world, area) = id(src);
    let (x, y) = id(&case["start"]);
    let key = match case["key"].as_str().unwrap() {
        "A" => A,
        "none" => 0,
        k => button_dir(k).0,
    };
    let story = &mut sim.session.world.story;
    for f in case["flags"].as_array().unwrap() {
        let flag = num(f);
        assert!((1..=511).contains(&flag.abs()));
        story.set_flag(flag.abs(), flag > 0);
    }
    if let Some(slot) = case["leader"].as_u64() {
        assert!(story.chars[slot as usize].in_party());
        story.current = slot as i32;
        if case["bandana"] == true {
            if !story.equipment.contains(&126) {
                story.equipment.push(126);
            }
            story.chars[slot as usize].equip[3] = 126;
        }
        let w = &mut sim.session.world;
        let who = slot as i32;
        let cs = &mut w.story.chars[slot as usize];
        cs.form = w.data.chars.iter().find(|c| c.index == who).unwrap().form;
        cs.rec.hp = cs.rec.max_hp;
        if case["level"].is_number() {
            let level = num(&case["level"]);
            cs.rec.level = level;
            cs.rec.xp = w.data.curve().at(level).unwrap();
        }
        let i = w.player_idx(0).unwrap();
        let mut p = field::make_player(w, 0, who);
        p.a.x = w.pl_ref(i).a.x;
        p.a.y = w.pl_ref(i).a.y;
        *w.pl(i) = p;
        assert_eq!(field::leader_char(w), who);
    }
    let mut info = json!({"case":case, "status":"loading"});
    if let Some(name) = case["entry"].as_str() {
        use wf_core::fieldcontent::Callback;
        field::queue_run(
            &mut sim.session.world,
            Callback::Script(name.into()),
            field::Cause::Menu,
        );
    } else {
        field::warp_fade_slow(&mut sim.session.world, world, area, num(&src[2]), x, y);
    }
    let mut loaded = false;
    let mut activated = false;
    let mut arrived = false;
    let mut inputs = 0;
    let mut quiet = 0;
    let mut last = None;
    let mut events = Vec::new();
    let mut other = false;
    let mut pos = None;
    let choice = case["choice"].as_i64().unwrap_or(0) as i32;
    let limit = case["ticks"].as_i64().unwrap_or(3800).clamp(256, 60000) as i32;
    let mut retry_after_scene = false;
    let mut swings = Vec::new();
    for t in 0..limit {
        let available = loaded && free(sim);
        let mut button = 0;
        if available && !activated && !other {
            if inputs == 0 && case["dormant"] == true {
                let w = &mut sim.session.world;
                let absent = |w: &World| {
                    !w.field
                        .as_ref()
                        .unwrap()
                        .triggers
                        .iter()
                        .any(|t| t.obj == obj)
                };
                assert!(absent(w));
                field::refresh_triggers(w);
                assert!(absent(w));
                info["absent_after_refresh"] = json!(true);
            }
            let w = sim.world();
            if w.player_idx(0).is_none() {
                break;
            }
            let p = feet(sim);
            pos = Some(p);
            let flying = w.field.as_ref().unwrap().flight.is_some();
            if inputs == 0 {
                info["initial"] = json!([p.0, p.1, w.story.current]);
                let player = w.pl_ref(w.player_idx(0).unwrap());
                info["actor"] = json!([
                    field::leader_char(w),
                    player.rec.level,
                    player.equip.contains(&126)
                ]);
                info["enabled"] = json!(w
                    .field
                    .as_ref()
                    .unwrap()
                    .triggers
                    .iter()
                    .any(|t| t.obj == obj));
                if !flying && !walkable(sim) {
                    info["status"] = json!("blocked start");
                    break;
                }
            }
            button = if case["entry"].is_string() && p.1 < y {
                DOWN
            } else if case["guard"].as_i64() == Some(inputs as i64) {
                A
            } else if inputs < case["turn"].as_i64().unwrap_or(0) as i32 {
                button_dir(case["face"].as_str().unwrap()).0
            } else if key == A && !flying && inputs % 4 != 1 {
                0
            } else {
                key
            };
            if inputs >= 150 {
                break;
            }
            inputs += 1;
        } else if loaded && (menu::active(sim.world()) || sim.host().running()) {
            button = continue_scene(sim, t, choice);
            // A single timed swing on each throw. Early presses consume
            // the attempt, so the dialogue button cadence cannot be used.
            if case["swing"].is_number() {
                if let Some((_, node)) = sim
                    .host()
                    .trace_nodes()
                    .into_iter()
                    // The script frame stores the next node while 19/33 run.
                    .find(|&(s, n)| s == 464 && matches!(n, 20 | 34))
                {
                    let index = if node == 20 { 0 } else { 1 };
                    let pos = sim
                        .world()
                        .scene
                        .props
                        .iter()
                        .find(|p| p.id == index)
                        .map(|p| p.x >> 8);
                    button = 0;
                    if let Some(u) = pos {
                        let at = num(&case["swing"]);
                        if (at..at + 3).contains(&u) && sim.host().prev_held & A == 0 {
                            button = A;
                            if swings.len() < 10 {
                                swings.push((node, u));
                            }
                        }
                    }
                }
            }
        }
        travel_trace::start();
        advance(sim, button, 1);
        for step in travel_trace::take() {
            match step {
                Step::Activate(a, o) => {
                    if !loaded || activated {
                        continue;
                    }
                    if events.len() < 8 {
                        events.push(format!("{o:?}"));
                    }
                    if (a.world, a.area, a.variant) == (world, area, num(&src[2])) && o == obj {
                        activated = true;
                        info["activation"] = json!([t, inputs, pos]);
                    } else if let Some(d) = field::trigger_def(sim.world(), o) {
                        if matches!(
                            d.kind,
                            ObjKind::Trigger {
                                kind: TriggerKind::Exit { .. } | TriggerKind::EdgeExit { .. },
                                ..
                            }
                        ) {
                            other = true;
                        }
                    }
                }
                Step::Load(a, u, v) => {
                    if !loaded && (a.world, a.area) == (world, area) {
                        loaded = true;
                        info["status"] = json!("untriggered");
                        continue;
                    }
                    if !activated {
                        other = true;
                    }
                    last = Some((a.world, a.area, a.variant, u, v));
                    if !arrived
                        && activated
                        && (a.world, a.area) == id(dst)
                        && (num(&dst[2]) == 0 || a.variant == num(&dst[2]))
                        && (case["relative"] == true
                            || ((!dst[3].is_number() || num(&dst[3]) == u)
                                && (!dst[4].is_number() || num(&dst[4]) == v)))
                    {
                        arrived = true;
                        info["load"] = json!(last);
                    }
                }
            }
        }
        if other {
            info["status"] = json!("competing exit");
            break;
        }
        if !loaded {
            continue;
        }
        if activated {
            info["status"] = json!(if arrived {
                "script active"
            } else {
                "trigger only"
            });
        }
        if !free(sim) {
            quiet = 0;
            continue;
        }
        if !activated {
            continue;
        }
        quiet += 1;
        if arrived {
            let w = sim.world();
            let f = w.field.as_ref().unwrap();
            let end = if case["end"].is_array() {
                &case["end"]
            } else {
                dst
            };
            if (f.area.world, f.area.area) != id(end) {
                info["status"] = json!("intermediate");
                break;
            }
            let Some(i) = w.player_idx(0) else { continue };
            let actor = w.pl_ref(i);
            let (a, b) = feet(sim);
            let cam = w.camera(0);
            let flying = f.flight.is_some();
            info["arrival"] = json!([
                f.area.world,
                f.area.area,
                f.area.variant,
                a,
                b,
                actor.a.facing as i32,
                w.story.current,
                actor.form
            ]);
            info["camera"] = json!([cam.x0, cam.y0, cam.x1, cam.y1]);
            let result = if !flying && !walkable(sim) {
                "blocked arrival"
            } else if !flying && (a + 16 <= cam.x0 || a >= cam.x1 || b + 8 <= cam.y0 || b >= cam.y1)
            {
                "camera"
            } else if !retry_after_scene
                && case["facing"]
                    .as_str()
                    .is_some_and(|dir| button_dir(dir).1 != actor.a.facing as i32)
            {
                "facing"
            } else if escape(sim) {
                "cleared"
            } else {
                "escape"
            };
            if result == "escape" && !retry_after_scene {
                // An on-entry scene can take control one tick after arrival.
                // Give it time to run, then require fresh directional escape.
                retry_after_scene = true;
                info["before_scene"] = info["arrival"].clone();
                info["before_camera"] = info["camera"].clone();
                info["delayed"] = json!(true);
                continue;
            }
            info["status"] = json!(result);
            break;
        }
        if quiet >= 45 {
            break;
        }
    }
    info["last"] = json!(last);
    if !swings.is_empty() {
        info["swings"] = json!(swings);
    }
    info["seen"] = json!(events);
    info["feet"] = json!(pos);
    if info["status"] != "cleared" {
        info["trace"] = json!(sim.host().trace_nodes());
    }
    info
}

pub(super) fn run(sim: &mut StorySim, phase: &str) {
    let Some(file) = std::env::var_os("WF_R2_RECHECK") else {
        return;
    };
    let path = Path::new(&file).canonicalize().unwrap();
    let root = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../../checks")
        .canonicalize()
        .unwrap();
    assert!(path.starts_with(root));
    let cases: Vec<Value> = serde_json::from_slice(&std::fs::read(path).unwrap()).unwrap();
    let start = sim.save_mem();
    for case in cases.iter().filter(|c| c["phase"] == phase) {
        sim.load_mem(&start);
        let result = probe(sim, case);
        eprintln!("R2 retry {result}");
        if case["bandana"] == true {
            sim.load_mem(&start);
            let mut check = case.clone();
            check["bandana"] = json!(false);
            let run = probe(sim, &check);
            eprintln!("R2 guard {run}");
            assert_eq!(run["actor"][2], false);
            assert_eq!(run["status"], "untriggered");
            assert!(run["last"].is_null());
        }
        if case["boundary"] == true {
            for (who, level) in [(0, 139), (1, 140), (0, 141)] {
                sim.load_mem(&start);
                let mut check = case.clone();
                check["leader"] = json!(who);
                check["level"] = json!(level);
                let run = probe(sim, &check);
                eprintln!("R2 threshold {run}");
                assert!(run["activation"].is_array());
                if who == 0 && level >= 140 {
                    assert_eq!(run["status"], "cleared");
                } else {
                    assert_eq!(run["status"], "trigger only");
                    assert!(run["last"].is_null());
                }
            }
        }
    }
    sim.load_mem(&start);
}
