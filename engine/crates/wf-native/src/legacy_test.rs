//! Private-content playthrough. Feeds buttons to the unmodified StorySim and
//! round-trips snapshots with the same codec as real slots. No quest setters.
use super::{default_args, lab, load_packs, make_app};
use wf_app::App;
use wf_core::{
    field::Mode,
    legacy::{self, Panel},
    menu::save::{save_data, Saves},
    world::World,
};
use wf_view::buttons::{A, B, DOWN, LEFT, RIGHT, SELECT, UP};

mod art;
mod balance;
mod combat;
mod collect;
mod economy;
mod first;
mod forage;
mod gero;
mod side_paths;
mod optional;
mod lesson;
mod story;
mod travel;
mod trials;

struct Run {
    app: App,
    buttons: Vec<u16>,
}
impl Drop for Run {
    fn drop(&mut self) {
        if std::thread::panicking() {
            let w = self.world();
            eprintln!(
                "Failure after {} inputs, area {:?}, busy {:?}, menu {}, story flags {:?}",
                self.buttons.len(),
                w.field.as_ref().map(|f| f.area),
                w.field.as_ref().map(|f| f.busy),
                wf_core::menu::active(w),
                legacy::hud(w).map(|h| (h.hero, h.at, h.combat, h.won, h.panel))
            );
            let file = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
                .join("../../../checks")
                .join(format!("legacy-run-{}", std::process::id()))
                .join("failed-input.txt");
            let _ = std::fs::create_dir_all(file.parent().unwrap());
            let _ = std::fs::write(&file, self.script());
            eprintln!("Inputs {:?}", file);
        }
    }
}
impl Run {
    fn world(&self) -> &World {
        wf_app::story::lab_world(&self.app).unwrap()
    }
    fn hud(&self) -> legacy::Hud {
        legacy::hud(self.world()).unwrap()
    }
    fn hold(&mut self, key: u16, n: usize) {
        for _ in 0..n {
            self.buttons.push(key);
            self.app.sim.step(&[key], &mut Vec::new());
        }
    }
    fn press(&mut self, key: u16) {
        self.hold(key, 2);
        self.hold(0, 5)
    }
    fn ready(&mut self) {
        self.hold(0, 4);
        for _ in 0..220 {
            if self.world().field.as_ref().is_some_and(|f| {
                f.area.world == 99 && matches!(f.mode, Mode::Normal) && f.arrival.is_none() && !f.busy
            }) {
                return;
            }
            self.hold(0, 1);
        }
        panic!("No arrival after {} inputs", self.buttons.len())
    }
    fn fly(&mut self, row: usize, choice: usize) {
        self.press(SELECT);
        for _ in 0..row {
            self.press(DOWN)
        }
        for _ in 0..choice {
            self.press(RIGHT)
        }
        assert_eq!(self.hud().panel, Panel::Flight { row, choice });
        self.press(A);
        self.ready();
        assert_eq!(self.hud().panel, Panel::Closed);
    }
    fn complete(&mut self, goal: &legacy::Step, lab: &lab::Lab, route: &str) {
        lesson::probe(self, goal, lab, route);
        travel::observe(self.world(), lab, goal.id);
        if goal.id == legacy::second::EXIT && self.world().story.ledger().unwrap().quests.contains_key("ii.cooler") {
            optional::probe(self, lab);
        }
        side_paths::before(self, goal, lab);
        if route == "direct" {
            balance::supplies(self, goal, lab);
        }
        let payment = economy::before(self, goal, lab);
        let hud = self.hud();
        let row = |i| legacy::flight(&self.world().story, hud.room, 4, i, hud.extended).get(4).copied();
        let leaders = match row(0) {
            Some(option) if option.name == "Party" => (0..option.count)
                .map(|i| row(i).unwrap().value).collect::<Vec<_>>().join(","),
            _ => self.world().story.current.to_string(),
        };
        if route != "escape" {
            eprintln!("Party {} {leaders}", goal.id);
        }
        let levels = |w: &World, when: &str| {
            if route == "escape" { return }
            let s = &w.story;
            let team: Vec<_> = [0usize, 1, 4, 9, 10].iter()
                .map(|&slot| {
                    if s.ledger().unwrap().roster.keys().any(|id| id.slot() == slot) {
                        s.chars[slot].rec.xp
                    } else {
                        -1
                    }
                })
                .collect();
            eprintln!("Progress {} {when} {} {} {:?}", goal.id, s.current, s.zenie, team);
        };
        levels(self.world(), "in");
        if goal.level > 0 {
            if route != "direct" || std::env::var_os("WF_R6_NO_REST").is_none() {
                self.fly(1, 0);
            }
            if route == "full" && std::env::var_os("WF_R5_RETRY").is_some() {
                trials::retry(self, goal, lab);
            }
        }
        self.fly(0, 0);
        assert_eq!(self.hud().room, goal.room);
        let tracked = self.hud();
        let (x, y) = tracked.at.unwrap();
        assert!(
            tracked.pad.0.abs_diff(x) > 43 || tracked.pad.1.abs_diff(y) > 43,
            "Save point overlaps {}",
            goal.id
        );
        for _ in 0..200 {
            if self.hud().near {
                break;
            }
            self.hold(RIGHT, 1);
        }
        assert!(self.hud().near, "Unreachable {}", goal.id);
        self.hold(0, 6);
        art::approach(self.world(), goal);
        collect::check_ball(self, goal);
        let actor = art::actors(self.world(), true);
        let before = story::before(self, lab, goal, route);
        let satchel = legacy::forage::stock(&self.world().story);
        self.press(A);
        assert_eq!(self.hud().panel, Panel::Talk);
        assert_eq!(art::actors(self.world(), true), actor);
        if goal.level > 0 {
            self.fight(goal, lab);
        } else {
            self.press(A);
            if goal.id == legacy::second::EXIT {
                self.hold(0, 150);
            } else {
                self.ready();
            }
        }
        story::after(self, lab, goal, route, before);
        forage::grant(self, goal, route, satchel);
        let next = art::actors(self.world(), false);
        eprintln!("R3 actors {route} {} {actor} {next}", goal.id);
        levels(self.world(), "out");
        economy::after(self, goal, payment);
        side_paths::after(self, goal, lab);
        let s = &self.world().story;
        if matches!(goal.id, "i.frieza.final" | legacy::second::EXIT) {
            let book = s.ledger().unwrap();
            for key in &book.rewards {
                if key.starts_with("catchup.") {
                    assert!(
                        matches!(key.as_str(), "catchup.era.i-to-ii.9" | "catchup.ii.home.1"
                            | "catchup.ii.home.4" | "catchup.ii.home.10"),
                        "unexpected level floor outside recruitment at {key}"
                    );
                }
            }
        }
    }
    fn attempt(&mut self, ranged: usize, delay: usize) -> bool {
        self.pilot(ranged, delay, None)
    }
    fn pilot(&mut self, ranged: usize, delay: usize, mut sample: Option<&mut balance::Sample>) -> bool {
        let kills = self.world().stats.kills;
        for tick in 0..7200 + delay {
            if self.world().story.chars[self.world().story.current as usize].rec.hp <= 0 {
                return false;
            }
            if self.world().stats.kills > kills {
                return true;
            }
            if let Some(m) = &mut sample {
                if m.guard(self, tick) {
                    self.hold(wf_view::buttons::R, 1);
                    continue;
                }
            }
            if tick < delay {
                self.hold(0, 1);
                continue;
            }
            let frame = tick - delay;
            let w = self.world();
            let Some(&i) = w.live_enemies().first() else {
                self.hold(0, 1);
                continue;
            };
            let enemy = &w.en_ref(i).a;
            let (x, y) = self.hud().hero;
            let (dx, dy) = ((enemy.x >> 8) - x, (enemy.y >> 8) - y);
            // Back out of a corner and change the angle of attack.
            if frame % 300 >= 256 && frame % 300 < 286 {
                self.hold(if dx >= 0 { LEFT } else { RIGHT }, 1);
                continue;
            }
            let dir = if dy.abs() > 3 && dx.abs() < 60 {
                if dy < 0 {
                    UP
                } else {
                    DOWN
                }
            } else if dx < 0 {
                LEFT
            } else {
                RIGHT
            };
            self.hold(
                dir | if frame % 300 < ranged && dy.abs() <= 3 && frame % 26 < 4 {
                    B
                } else if frame % 8 < 3 && dx.abs() < 34 && dy.abs() <= 4 {
                    A
                } else {
                    0
                },
                1,
            );
        }
        let w = self.world();
        let enemies: Vec<_> = w
            .live_enemies()
            .iter()
            .map(|&i| {
                let a = &w.en_ref(i).a;
                (a.x >> 8, a.y >> 8)
            })
            .collect();
        eprintln!("Timed out at {:?}, enemies {:?}", self.hud().goal.map(|g| g.id), enemies);
        false
    }
    fn script(&self) -> String {
        let mut parts = Vec::new();
        for group in self.buttons.chunk_by(|a, b| a == b) {
            let mut word = String::new();
            for (bit, key) in [
                (UP, 'U'),
                (DOWN, 'D'),
                (LEFT, 'L'),
                (RIGHT, 'R'),
                (A, 'A'),
                (B, 'B'),
                (SELECT, 'E'),
                (wf_view::buttons::L, 'l'),
                (wf_view::buttons::R, 'r'),
            ] {
                if group[0] & bit != 0 {
                    word.push(key)
                }
            }
            if word.is_empty() {
                word.push('N')
            }
            parts.push(format!("{word}{}", group.len()));
        }
        parts.join(",")
    }
}

#[test]
#[ignore = "uses locally installed Classic and Legacy I packs"]
fn play_legacy_one() {
    play(false)
}

#[test]
#[ignore = "uses locally installed Classic and both Legacy packs"]
fn play_legacy_two() {
    play(true)
}

fn play(extend: bool) {
    let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../..")
        .canonicalize()
        .unwrap();
    let sandbox = root.join("checks").join(format!("legacy-run-{}", std::process::id()));
    std::fs::create_dir_all(&sandbox).unwrap();
    let mut args = default_args(sandbox.clone());
    args.content = std::env::var_os("WF_LEGACY_TEST_CONTENT")
        .map(std::path::PathBuf::from)
        .unwrap_or_else(|| root.join("userdata/content"));
    args.campaign = legacy::ID.into();
    args.story_launch = Some(None);
    lab::configure(&mut args).unwrap();
    let lab = args.profile.lab.as_ref().unwrap();
    let app = make_app(&args, load_packs(&args).unwrap()).unwrap();
    let mut sim = Run { app, buttons: vec![] };
    sim.hold(0, 155);
    let mut visits = std::collections::BTreeSet::new();
    let mut wins = 0;
    let mut goals = 0;
    let snapshot = |sim: &Run| {
        let mut saves = Saves::default();
        saves.set(0, Some(save_data(sim.world(), true)));
        let bytes = saves.slot_bytes(0);
        let encoded = lab.encode(&bytes).unwrap();
        let decoded = lab.decode(&encoded).unwrap();
        assert_eq!(decoded, bytes, "slot changed on round trip");
    };
    for _ in 0..120 {
        sim.ready();
        snapshot(&sim);
        let h = sim.hud();
        let options = legacy::flight(&sim.world().story, h.room, 2, 0, h.extended);
        if !h.side && options[2].count > 0 {
            sim.fly(2, 0);
            continue;
        }
        let Some(goal) = h.goal else { break };
        eprintln!("step {} {} room {} frame {}", goals, goal.id, h.room, sim.buttons.len());
        visits.insert(h.room);
        if extend && goal.id == "i.detour.boat"
            && std::env::var_os("WF_R5_PATROL_POSES").is_some()
            && std::env::var_os("WF_R5_FIELD_AUDIT").is_some()
        {
            travel::starter_patrols(sim.world());
        }
        if goal.id == "i.bridge.first" {
            sim.fly(3, 0);
            assert_eq!(sim.hud().room, 0);
        }
        if matches!(goal.id, "i.city.park" | "i.tank") {
            let count = legacy::flight(&sim.world().story, h.room, 3, 0, h.extended)[3].count;
            for n in 0..count {
                let row = legacy::flight(&sim.world().story, h.room, 3, n, h.extended)[3];
                let r = legacy::NAMES.iter().position(|name| *name == row.value).unwrap();
                if !visits.contains(&r) {
                    sim.fly(3, n);
                    visits.insert(sim.hud().room);
                    snapshot(&sim)
                }
            }
        }
        sim.complete(goal, lab, if extend { "full" } else { "main" });
        wins += usize::from(goal.level != 0);
        goals += 1;
        assert_ne!(sim.hud().goal.map(|g| g.id), Some(goal.id));
    }
    let s = &sim.world().story;
    assert!(wf_core::eras::has(s, wf_core::eras::FIRST));
    assert_eq!(s.current, 9);
    assert_eq!(sim.hud().room, 42);
    assert_eq!(goals, legacy::steps().count());
    assert_eq!(wins, legacy::steps().filter(|g| g.level > 0).count());
    assert_eq!(visits.len(), legacy::NAMES.len());
    sim.fly(1, 0);
    snapshot(&sim);
    std::fs::write(sandbox.join("buttons.txt"), sim.script()).unwrap();
    eprintln!(
        "{} goals, {} wins, {} areas, {} inputs. {:?}",
        goals,
        wins,
        visits.len(),
        sim.buttons.len(),
        sandbox
    );
    if !extend {
        return;
    }
    assert!(sim.hud().extended, "Convert the Legacy II campaign before testing");
    // Close and reopen the original I slot exactly where the old route ended.
    let mut saves = Saves::default();
    saves.set(0, Some(save_data(sim.world(), true)));
    let start = lab.encode(&saves.slot_bytes(0)).unwrap();
    let folder = sandbox.join("saves/legacy-one");
    std::fs::create_dir_all(&folder).unwrap();
    std::fs::write(folder.join("slot1.sav"), start).unwrap();
    drop(sim);
    args.story_launch = Some(Some(0));
    let app = make_app(&args, load_packs(&args).unwrap()).unwrap();
    let mut sim = Run { app, buttons: vec![] };
    sim.hold(0, 155);
    sim.ready();
    assert!(sim.hud().goal.is_none());
    sim.fly(0, 0);
    let mut wins = 0;
    let mut goals = 0;
    let mut visits = std::collections::BTreeSet::new();
    let mut switched = false;
    let mut resumed = false;
    let mut bought = false;
    for _ in 0..110 {
        sim.ready();
        let h = sim.hud();
        let goal = h.goal.unwrap();
        let w = sim.world();
        eprintln!(
            "step {} {} room {} leader {} form {} frame {}",
            goals,
            goal.id,
            h.room,
            w.story.current,
            w.story.chars[w.story.current as usize].form,
            sim.buttons.len()
        );
        snapshot(&sim);
        let row = |i, n| legacy::flight(&w.story, h.room, i, n, true)[i];
        let choices: Vec<_> = (0..row(4, 0).count).map(|i| row(4, i).value).collect();
        assert!(!choices.is_empty());
        story::review(&sim, lab, goal.id, &choices);
        if goal.id == "ii.nineteen" || goal.id == "ii.victory" {
            assert!(!choices.contains(&"Goku"))
        }
        if goal.id == "ii.future.18" {
            assert_eq!(choices, ["Trunks"])
        }
        if goal.id == "ii.mayor" && !switched {
            assert_eq!(choices, ["Gohan", "Piccolo"]);
            let wallet = w.story.zenie;
            let stock = w.story.supply(1);
            sim.fly(4, 1);
            assert_eq!(sim.world().story.current, 10);
            snapshot(&sim);
            sim.fly(5, 0);
            assert_eq!(sim.world().story.zenie, wallet - 125);
            assert_eq!(sim.world().story.supply(1), stock + 1);
            switched = true;
            bought = true;
            sim.fly(3, 0);
            assert_ne!(sim.hud().room, goal.room);
            continue;
        }
        if goal.id == "ii.sleeve" && !resumed {
            sim.fly(2, 0);
            assert!(!sim.hud().side);
            resumed = true;
            continue;
        }
        // Keep one unfinished excursion until the final confirmation.
        if !h.side && row(2, 0).count > 0 && (row(2, 0).value != "Snow rescue" || goal.id == legacy::second::EXIT)
        {
            sim.fly(2, 0);
            continue;
        }
        visits.insert(goal.room);
        if goal.id == "ii.track" && std::env::var_os("WF_R5_GERO").is_some() {
            gero::both(&mut sim, lab);
        }
        sim.complete(goal, lab, "full");
        wins += usize::from(goal.level != 0);
        goals += 1;
        if goal.id == legacy::second::EXIT {
            break;
        }
        assert_ne!(sim.hud().goal.map(|g| g.id), Some(goal.id));
    }
    let w = sim.world();
    let s = &w.story;
    assert!(switched && resumed && bought);
    assert_eq!(w.field.as_ref().unwrap().area.world, 1);
    assert_eq!(w.field.as_ref().unwrap().area.area, 1);
    assert_eq!(s.current, 0);
    assert_eq!(s.chars[0].form, 2);
    assert!(s.chars[0].rec.level >= 60 && s.chars[1].rec.level >= 55);
    assert_eq!(s.ledger().unwrap().roster.len(), 5);
    assert!(s
        .ledger()
        .unwrap()
        .quests
        .values()
        .all(|v| *v == wf_core::campaign::Quest::Complete));
    assert_eq!(s.ledger().unwrap().quests.len(), legacy::all_steps().count());
    assert_eq!(goals, legacy::all_steps().count() - legacy::steps().count());
    assert_eq!(
        wins,
        legacy::all_steps()
            .skip(legacy::steps().count())
            .filter(|g| g.level > 0)
            .count()
    );
    assert_eq!(visits.len(), legacy::second::AREAS.len() + 1);
    assert!(wf_core::eras::has(s, wf_core::eras::SECOND));
    snapshot(&sim);
    std::fs::write(sandbox.join("second.txt"), sim.script()).unwrap();
    eprintln!(
        "Legacy II: {goals} goals, {wins} fights, {} maps, {} inputs. {:?}",
        visits.len(),
        sim.buttons.len(),
        sandbox
    );
}

/// Follow only the main story with normal buttons, leaving both sets of
/// optional paths for the postgame test. No quest or reward setters.
pub(super) fn direct(app: App, lab: &lab::Lab) -> Vec<u8> {
    let mut sim = Run { app, buttons: vec![] };
    sim.hold(0, 155);
    for _ in 0..=legacy::all_steps().count() {
        sim.ready();
        let Some(goal) = sim.hud().goal else {
            assert_eq!(sim.hud().room, 42);
            sim.fly(0, 0);
            continue;
        };
        if sim.hud().side {
            assert_eq!(legacy::flight(&sim.world().story, goal.room, 2, 0, true)[2].name, "Town task");
        }
        story::town(&sim, goal.id);
        sim.complete(goal, lab, "direct");
        if goal.id == legacy::second::EXIT {
            let w = sim.world();
            assert!(wf_core::eras::has(&w.story, wf_core::eras::SECOND));
            eprintln!(
                "Direct route: {} completed tasks, {} buttons",
                w.story.ledger().unwrap().quests.len(),
                sim.buttons.len()
            );
            let mut saves = Saves::default();
            saves.set(0, Some(save_data(w, true)));
            return lab.encode(&saves.slot_bytes(0)).unwrap();
        }
    }
    panic!("No third era");
}

pub(super) fn deferred(app: App, lab: &lab::Lab) {
    let mut sim = revisit(app, lab);
    optional::probe(&mut sim, lab);
    travel::check(sim.world(), lab);
}

fn revisit(app: App, lab: &lab::Lab) -> Run {
    let mut sim = Run { app, buttons: vec![] };
    sim.hold(0, 155);
    assert!(wf_core::legacy::third::at_gate(sim.world()));
    sim.press(SELECT);
    sim.ready();
    let mut trips = 0;
    let mut wins = 0;
    let mut saves = Saves::default();
    for _ in 0..=legacy::all_steps().count() {
        let h = sim.hud();
        let w = sim.world();
        saves.set(0, Some(save_data(w, true)));
        let bytes = saves.slot_bytes(0);
        assert_eq!(lab.decode(&lab.encode(&bytes).unwrap()).unwrap(), bytes);
        if let Some(goal) = h.goal {
            assert!(h.side);
            sim.complete(goal, lab, "deferred");
            wins += usize::from(goal.level != 0);
        } else if legacy::flight(&w.story, h.room, 2, 0, true)[2].count > 0 {
            sim.fly(2, 0);
            trips += 1;
        } else {
            break;
        }
    }
    let book = sim.world().story.ledger().unwrap();
    assert_eq!(book.quests.len(), legacy::all_steps().count());
    assert!(book.quests.values().all(|q| *q == wf_core::campaign::Quest::Complete));
    assert_eq!(trips, 10);
    assert_eq!(wins, 6);
    side_paths::finished(sim.world());
    eprintln!(
        "Revisited {trips} paths, {wins} field fights, {} total tasks",
        book.quests.len()
    );
    sim
}
