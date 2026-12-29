//! Branch from each live round. Every allocation, movement, guard and hit goes
//! through StorySim. Nothing from these trials can carry into the main route.
use super::*;
use wf_core::world::Body;
use wf_view::buttons::START;

#[derive(Default)]
pub(super) struct Sample {
    guard: bool,
    blocked: usize,
    contact: usize,
    cue: Option<usize>,
    shots: usize,
    last: usize,
    longest: usize,
    stunned: usize,
    max_stun: usize,
    previous: i64,
}

impl Sample {
    pub(super) fn guard(&mut self, sim: &Run, tick: usize) -> bool {
        let w = sim.world();
        let Some(&i) = w.live_enemies().first() else { return false };
        let pl = w.pl_ref(w.player_idx(0).unwrap());
        let foe = w.en_ref(i);
        self.stunned = if foe.stunned || foe.ea.pos.raw == 10 { self.stunned + 1 } else { 0 };
        self.max_stun = self.max_stun.max(self.stunned);
        let enemy = w.ents[i].id;
        let swing = (5..=7).contains(&foe.ea.pos.raw);
        let shot = w.ents.iter().any(|a| matches!(&a.body, Body::Shot(p) if p.owner == enemy));
        self.shots += usize::from(shot);
        self.blocked += usize::from(pl.a.blocking);
        let dx = pl.a.px().abs_diff(foe.a.px());
        let dy = pl.a.py().abs_diff(foe.a.py());
        self.contact += usize::from(dx <= 32 && dy <= 8);
        if swing || shot {
            self.cue.get_or_insert(tick);
        }
        let damage = w.stats.damage_dealt + w.stats.damage_taken;
        self.longest = self.longest.max(tick - self.last);
        if damage != self.previous {
            self.last = tick;
            self.previous = damage;
        }
        // Release regularly even if a missed projectile stays on screen.
        self.guard && tick % 48 < 24 && (shot || swing && dx <= 38 && dy <= 12)
    }
}

fn stats(sim: &Run) -> [i32; 4] {
    let w = sim.world();
    let r = &w.pl_ref(w.player_idx(0).unwrap()).rec;
    [r.str_, r.pow, r.end, r.points]
}

fn allocate(sim: &mut Run, spent: [i32; 3]) {
    let mut expected = stats(sim);
    let tap = |sim: &mut Run, key| {
        sim.hold(key, 6);
        sim.hold(0, 48);
    };
    tap(sim, START);
    tap(sim, A);
    for (stat, &amount) in spent.iter().enumerate() {
        if stat != 0 {
            tap(sim, DOWN);
        }
        for _ in 0..amount {
            tap(sim, RIGHT);
        }
        expected[stat] += amount;
        expected[3] -= amount;
    }
    tap(sim, A);
    sim.hold(B, 6);
    // Stop on the first playable frame. Extra release frames here would
    // let the opponent advance between builds and confound the comparison.
    for _ in 0..90 {
        if !wf_core::menu::active(sim.world()) {
            break;
        }
        sim.hold(0, 1);
    }
    assert!(!wf_core::menu::active(sim.world()));
    assert_eq!(stats(sim), expected, "status menu allocation");
}

pub(super) fn measure(sim: &mut Run, id: &str, n: usize) {
    let start = sim.app.sim.snapshot().unwrap();
    let hash = sim.app.sim.state_hash();
    let offset = sim.buttons.len();
    let available = stats(sim)[3];
    let points = (available / 3).min(4) * 3;
    for (build, spent) in [
        ("bank", [0; 3]),
        ("str", [points, 0, 0]),
        ("pow", [0, points, 0]),
        ("end", [0, 0, points]),
        ("mix", [points / 3; 3]),
    ] {
        if points != 0 {
            // Open and close Status even for the unspent control so every
            // build shares the same entry and exit ticks in the field.
            assert!(sim.app.sim.restore(&start));
            sim.buttons.truncate(offset);
            allocate(sim, spent);
        } else if build != "bank" {
            continue;
        }
        let base = sim.app.sim.snapshot().unwrap();
        let at = sim.buttons.len();
        let w = sim.world();
        let p = w.pl_ref(w.player_idx(0).unwrap());
        let e = w.en_ref(w.live_enemies()[0]);
        let gap = [p.a.px() - e.a.px(), p.a.py() - e.a.py()];
        let gear = w.story.chars[w.story.current as usize].equip;
        let hp = p.rec.hp;
        let ep = p.rec.ep;
        let level = p.rec.level;
        let begin = stats(sim);
        let damage = w.stats.damage_taken;
        let cost = w.stats.ep_spent;
        for (ranged, delay) in [(75, 0), (26, 5), (0, 12), (180, 21), (230, 35)] {
            for guard in [false, true] {
                assert!(sim.app.sim.restore(&base));
                sim.buttons.truncate(at);
                let mut m = Sample { guard, ..Sample::default() };
                let won = sim.pilot(ranged, delay, Some(&mut m));
                let w = sim.world();
                let left = w.story.chars[w.story.current as usize].rec.hp;
                let row = serde_json::json!({
                    "goal": id, "phase": n+1, "build": build, "stats": begin,
                    "level": level, "gear": gear, "gap": gap, "hp": hp, "ep": ep,
                    "delay": delay, "range": ranged, "guard": guard, "blocking": m.blocked,
                    "win": won, "ticks": sim.buttons.len()-at, "left": left,
                    "damage": w.stats.damage_taken-damage, "cost": w.stats.ep_spent-cost,
                    "near": m.contact, "attack": m.cue, "shot": m.shots, "idle": m.longest,
                    "stun": m.max_stun
                });
                eprintln!("R6 fight {row}");
            }
        }
    }
    assert!(sim.app.sim.restore(&start));
    assert_eq!(sim.app.sim.state_hash(), hash, "R6 changed {id}/{n}");
    sim.buttons.truncate(offset);
}

// Gear runs carry the choice through every handoff. Food runs spend and
// consume on the route, independently of the disposable shop checks.
pub(super) fn supplies(sim: &mut Run, goal: &legacy::Step, lab: &lab::Lab) {
    use wf_core::menu::{self, Screen};
    use wf_view::buttons::R;
    let gear = std::env::var("WF_R6_KIT").ok();
    if let Some(first) = gear.filter(|_| matches!(goal.id, "i.nappa" | "ii.highway")) {
        let id = goal.id;
        let free = id == "i.nappa";
        let get = |s: &wf_core::story::Story| {
            let rows = legacy::flight(s, goal.room, 0, 0, true);
            rows.iter().position(|r| r.name == "Gear").map(|i| (i, rows[i]))
        };
        let mut copy = sim.world().story.clone();
        let wallet = copy.zenie;
        let (row, field) = get(&copy).unwrap();
        assert_eq!(field.count, if free { 2 } else { 1 });
        if !free {
            copy.zenie = 99;
            assert_eq!(get(&copy).unwrap().1.value, "Need 100 Z");
            copy.zenie = 100;
            assert_eq!(get(&copy).unwrap().1.count, 1);
        }
        copy.equipment.resize(wf_core::story::EQUIPMENT_MAX, 1);
        assert_eq!(get(&copy).unwrap().1.value, "Gear bag full");
        let tabi = first == "tabi";
        sim.fly(row, usize::from(free && tabi));
        let s = &sim.world().story;
        let (slot, item) = if free == tabi { (2, 82) } else { (1, 48) };
        assert_eq!(s.chars[s.current as usize].equip[slot], item);
        assert_eq!(s.equipment_count(item), 1);
        assert_eq!(s.zenie, if free { wallet } else { wallet - 100 });
        assert!(get(s).is_none(), "duplicate gear");
        eprintln!("R6 gear {id} {item} wallet {wallet} -> {}", s.zenie);
        side_paths::reload(sim, lab);
    }
    if goal.id != "ii.trail" || std::env::var_os("WF_R6_FOOD").is_none() {
        return;
    }
    let w = sim.world();
    let r = &w.pl_ref(w.player_idx(0).unwrap()).rec;
    let (hp, max, wallet, stock) = (r.hp, r.max_hp, w.story.zenie, w.story.supply(1));
    assert!(hp < max && wallet >= 125);
    sim.fly(5, 0);
    assert_eq!(sim.world().story.supply(1), stock + 1);
    let tap = |sim: &mut Run, key| {
        sim.hold(key, 6);
        sim.hold(0, 48);
    };
    tap(sim, START);
    tap(sim, R);
    let Some(Screen::Inventory(inv)) = sim.world().menu.stack.last() else { panic!("inventory") };
    for _ in 0..inv.lists[0].iter().position(|&id| id == 1).unwrap() {
        tap(sim, DOWN);
    }
    tap(sim, A);
    tap(sim, A);
    for _ in 0..4 {
        if !menu::active(sim.world()) { break; }
        tap(sim, B);
    }
    sim.ready();
    assert!(!menu::active(sim.world()));
    let w = sim.world();
    let healed = w.pl_ref(w.player_idx(0).unwrap()).rec.hp;
    assert_eq!(healed, max.min(hp + 40));
    assert_eq!((w.story.supply(1), w.story.zenie), (stock, wallet - 125));
    eprintln!("R6 meal ii.trail HP {hp} -> {healed}/{max} wallet {wallet} -> {}", w.story.zenie);
}
