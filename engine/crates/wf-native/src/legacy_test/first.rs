//! Main path with one coarse controller. No rewinds, speculative attacks or
//! per-enemy strategies. Losses and Continue inputs stay in the recording.
use super::*;
use serde_json::json;
use wf_core::{campaign::Quest, eras, lab::OUTFIT, legacy::combat::stages, menu::title};
use wf_view::buttons::R;
use std::time::{SystemTime, UNIX_EPOCH};

const TEAM: [usize; 5] = [0, 1, 4, 9, 10];

fn log(row: serde_json::Value) {
    eprintln!("R6 first {row}");
}

fn position(sim: &Run) -> Option<(i32, i32)> {
    let w = sim.world();
    let enemy = &w.en_ref(*w.live_enemies().first()?).a;
    let (x, y) = sim.hud().hero;
    Some(((enemy.px() - x) / 4, (enemy.py() - y) / 4))
}

// Sample only the gap between the two fighters, in four-pixel units.
// Six ticks between decisions, two samples of latency. Release the attack
// button after three ticks. No access to attack states, HP, phase or RNG.
fn controls(gap: Option<(i32, i32)>, tick: usize, retry: usize) -> u16 {
    let Some((dx, dy)) = gap else { return 0 };
    let side = if dx < 0 { LEFT } else { RIGHT };
    let beat = tick % 300;
    if (240..264).contains(&beat) {
        return if dx < 0 { RIGHT } else { LEFT };
    }
    if (96..120).contains(&beat) && dx.abs() < 12 {
        return R;
    }
    if dy != 0 && dx.abs() < 16 {
        // Tap up/down once, then wait for the delayed view to catch up.
        return if tick % 18 != 0 { 0 } else if dy < 0 { UP } else { DOWN };
    }
    let ranged = dx.abs() >= 8 || (retry == 1 && beat < 120);
    if ranged && tick % 30 == 0 {
        side | B
    } else if !ranged && tick % 12 == 0 {
        side | A
    } else {
        side
    }
}

fn play_round(sim: &mut Run, retry: usize) -> bool {
    let kills = sim.world().stats.kills;
    let mut samples = [None; 2];
    let start = [0, 6, 18][retry];
    for tick in (0..7200).step_by(6) {
        let key = controls(samples[0], tick, retry);
        samples = [samples[1], if tick < start { None } else { position(sim) }];
        for held in 0..6 {
            sim.hold(if held < 3 { key } else { key & !(A | B) }, 1);
            let w = sim.world();
            if w.story.chars[w.story.current as usize].rec.hp <= 0 {
                return false;
            }
            if w.stats.kills > kills {
                return true;
            }
        }
    }
    panic!("first-pass policy timed out at {:?}", sim.hud().goal.map(|g| g.id));
}

fn confirm(sim: &mut Run, wait: usize) {
    sim.hold(A, 3);
    sim.hold(0, wait);
}

fn approach(sim: &mut Run, goal: &legacy::Step) {
    sim.fly(0, 0);
    assert_eq!(sim.hud().room, goal.room);
    for _ in 0..200 {
        if sim.hud().near {
            break;
        }
        sim.hold(RIGHT, 1);
    }
    assert!(sim.hud().near);
    sim.hold(0, 6);
    sim.press(A);
    assert_eq!(sim.hud().panel, Panel::Talk);
    sim.press(A);
    if goal.id == legacy::second::EXIT {
        sim.hold(0, 150);
    } else {
        sim.ready();
    }
}

fn fight(sim: &mut Run, goal: &legacy::Step, lab: &lab::Lab) {
    sim.fly(1, 0);
    assert_eq!(sim.hud().hero, sim.hud().pad);
    let generation = sim.world().saves.generation;
    confirm(sim, 172);
    confirm(sim, 60);
    let w = sim.world();
    assert_ne!(w.saves.generation, generation);
    let bytes = w.saves.slot_bytes(0);
    assert_eq!(lab.decode(&lab.encode(&bytes).unwrap()).unwrap(), bytes);
    let saved = w.saves.slot(0).unwrap().clone();
    let id = goal.id;
    let count = stages(id);
    assert_eq!(saved.story.ledger().unwrap().quests[id], Quest::Active);
    'encounter: for retry in 0..3 {
        let pad = sim.buttons.len();
        let initial = sim.world().story.current;
        let mut earned = sim.world().story.chars.iter().map(|c| c.rec.xp).collect::<Vec<_>>();
        approach(sim, goal);
        for n in 0..count {
            let w = sim.world();
            let enemy = combat::check_spawn(w, goal, n, initial);
            let who = w.story.current as usize;
            let p = w.pl_ref(w.player_idx(0).unwrap());
            let (hp, ep, level, xp) = (p.rec.hp, p.rec.ep, p.rec.level, p.rec.xp);
            assert_eq!(xp, earned[who], "XP floor at {id}/{n}");
            assert!(level >= goal.level, "below target at {id}/{n}");
            assert_eq!(w.story.equipment, [OUTFIT]);
            let foe = w.en_ref(enemy).ty;
            let start = sim.buttons.len();
            let damage = w.stats.damage_taken;
            let spent = w.stats.ep_spent;
            let won = play_round(sim, retry);
            let w = sim.world();
            let left = w.story.chars[who].rec.hp;
            let end = sim.buttons.len();
            let ledger = w.story.ledger().unwrap();
            let prior = saved.story.ledger().unwrap();
            assert_eq!(ledger.quests, prior.quests, "early completion at {id}/{n}");
            assert_eq!(ledger.rewards, prior.rewards, "early payment at {id}/{n}");
            assert_eq!(w.story.zenie, saved.story.zenie);
            log(json!({"kind":"round","id":id,"phase":n+1,"phases":count,"attempt":retry+1,
                "pad":pad,"start":start,"end":end,"leader":who,"foe":foe,
                "level":level,"xp":xp,"hp":hp,"ep":ep,"lost":w.stats.damage_taken-damage,
                "cost":w.stats.ep_spent-spent,"left":left,"won":won,"z":w.story.zenie}));
            if won {
                sim.settle(id, n);
                earned[who] = sim.world().story.chars[who].rec.xp;
                assert_eq!(sim.hud().won, n + 1 == count);
                continue;
            }
            assert_eq!(left, 0, "timeout at {id}/{n}");
            assert_eq!(w.saves.slot_bytes(0), bytes);
            sim.hold(0, 520);
            confirm(sim, 390);
            assert!(title::on_title(sim.world()));
            let title = sim.buttons.len();
            confirm(sim, 70);
            confirm(sim, 60);
            confirm(sim, 155);
            let s = &sim.world().story;
            assert!(legacy::safe(s) && !sim.hud().won && !sim.hud().combat);
            assert_eq!(sim.hud().goal.unwrap().id, id);
            assert_eq!(sim.hud().hero, (saved.x, saved.y));
            assert_eq!(s.current, initial);
            assert_eq!(s.ledger(), saved.story.ledger());
            assert_eq!(s.zenie, saved.story.zenie);
            assert_eq!(s.supplies, saved.story.supplies);
            assert_eq!(s.equipment, saved.story.equipment);
            assert_eq!(s.chars, saved.story.chars);
            log(json!({"kind":"continue","id":id,"phase":n+1,"attempt":retry+1,
                "death":end,"title":title,"ready":sim.buttons.len(),"leader":initial}));
            continue 'encounter;
        }
        sim.press(A);
        sim.ready();
        assert_eq!(sim.world().story.ledger().unwrap().quests[id], Quest::Complete);
        return;
    }
    panic!("Unresolved after three tries at {id}");
}

#[test]
#[ignore = "uses installed packs, writes only an isolated campaign under checks"]
fn first_attempt() {
    let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..").canonicalize().unwrap();
    let stamp = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_millis();
    let run = format!("first-run-{stamp}-{}", std::process::id());
    let dir = root.join("checks").join(&run);
    std::fs::create_dir(&dir).unwrap();
    let mut args = default_args(dir.clone());
    args.content = root.join("userdata/content");
    args.no_mods = true;
    args.campaign = legacy::ID.into();
    args.story_launch = Some(None);
    lab::configure(&mut args).unwrap();
    let lab = args.profile.lab.as_ref().unwrap();
    let app = make_app(&args, load_packs(&args).unwrap()).unwrap();
    let mut sim = Run { app, buttons: vec![] };
    sim.hold(0, 155);
    for _ in 0..=legacy::all_steps().count() {
        sim.ready();
        let Some(goal) = sim.hud().goal else {
            assert_eq!(sim.hud().room, 42);
            sim.fly(0, 0);
            continue;
        };
        if goal.level > 0 {
            fight(&mut sim, goal, lab);
        } else {
            approach(&mut sim, goal);
        }
        let w = sim.world();
        let s = &w.story;
        assert_eq!(s.ledger().unwrap().quests[goal.id], Quest::Complete);
        log(json!({"kind":"done","id":goal.id,"frame":sim.buttons.len(),"z":s.zenie}));
        if goal.id == legacy::second::EXIT {
            assert!(eras::has(s, eras::SECOND));
            assert_eq!(s.ledger().unwrap().quests.len(), 141);
            assert_eq!(s.equipment, [OUTFIT]);
            assert_eq!(s.zenie, 915);
            let xp = TEAM.map(|i| s.chars[i].rec.xp);
            assert_eq!(xp, [17704, 15345, 13586, 15178, 13607]);
            let mut saves = Saves::default();
            saves.set(0, Some(save_data(w, true)));
            std::fs::write(dir.join("arrival.sav"), lab.encode(&saves.slot_bytes(0)).unwrap()).unwrap();
            std::fs::write(dir.join("buttons.txt"), sim.script()).unwrap();
            log(json!({"kind":"crossing","frame":sim.buttons.len(),"xp":xp,"run":run}));
            return;
        }
    }
    panic!("Missing crossing");
}
