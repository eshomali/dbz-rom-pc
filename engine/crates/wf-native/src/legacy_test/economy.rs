//! Economy checks run alongside both real routes. Extra shopping, menu and
//! combat inputs run on disposable branches so the main run still has to
//! win with its recorded build, without spending points or eating.
use super::*;
use wf_core::{
    campaign::Quest,
    eras,
    lab::OUTFIT,
    menu::{self, equip, shop::Shop, Screen},
    story::{Story, SUPPLY_MAX},
};
use wf_view::buttons::{R, START};

// Item, Flight price, ordinary recovery, native 50% resale price.
const FOOD: [(i32, u32, i32, i32); 3] = [(1, 125, 40, 100), (3, 350, 120, 300), (7, 1550, 600, 1500)];

fn shop(s: &Story, room: usize, choice: usize) -> legacy::OptionRow {
    legacy::flight(s, room, 5, choice, true)[5]
}

fn prices(w: &World, room: usize) {
    let mut bag = w.story.clone();
    for (i, (item, price, _, _)) in FOOD.into_iter().enumerate() {
        bag.zenie = price - 1;
        let row = shop(&bag, room, 0);
        assert_eq!((row.count, row.value), (0, format!("Need {price} Z").as_str()));
        bag.zenie = price;
        let row = shop(&bag, room, 0);
        assert_eq!(row.count, 1);
        assert!(row.value.ends_with(&format!("{price} Z")));
        // The first non-full item must be selectable even when earlier
        // entries have been filtered out of the displayed list.
        bag.add_supply(item, i32::from(SUPPLY_MAX));
        assert_eq!(shop(&bag, room, 0).count, 0);
        if i == FOOD.len() - 1 {
            assert_eq!(shop(&bag, room, 0).value, "Bag full");
        }
    }
}

fn persisted(w: &World, lab: &lab::Lab) {
    let mut slots = Saves::default();
    slots.set(0, Some(save_data(w, true)));
    let bytes = lab.encode(&slots.slot_bytes(0)).unwrap();
    slots.set_slot_bytes(1, &lab.decode(&bytes).unwrap());
    assert_eq!(slots.slot(0), slots.slot(1));
}

fn branch(sim: &mut Run, play: impl FnOnce(&mut Run)) {
    let start = sim.app.sim.snapshot().unwrap();
    let hash = sim.app.sim.state_hash();
    let offset = sim.buttons.len();
    play(sim);
    assert!(sim.app.sim.restore(&start));
    assert_eq!(sim.app.sim.state_hash(), hash);
    sim.buttons.truncate(offset);
}

// The pause pages have redraw frames during which a short tap is lost.
fn tap(sim: &mut Run, key: u16) {
    sim.hold(key, 6);
    sim.hold(0, 48);
}

fn training(sim: &mut Run, lab: &lab::Lab, stat: usize) {
    let leader = sim.world().story.current as usize;
    let stats = |s: &Story| {
        let r = &s.chars[leader].rec;
        [r.str_, r.pow, r.end, r.points]
    };
    let mut expected = stats(&sim.world().story);
    assert!(expected[3] >= 3);
    tap(sim, START);
    tap(sim, A);
    for _ in 0..stat {
        tap(sim, DOWN);
    }
    for _ in 0..3 {
        tap(sim, RIGHT);
    }
    tap(sim, A);
    tap(sim, B);
    sim.ready();
    assert!(!menu::active(sim.world()));
    expected[stat] += 3;
    expected[3] -= 3;
    assert_eq!(stats(&sim.world().story), expected, "stat {stat}");
    // Switch away and back before checking the persisted allocation.
    let choice = usize::from(leader != 1);
    sim.fly(4, 1 - choice);
    assert_ne!(sim.world().story.current as usize, leader);
    sim.fly(4, choice);
    assert_eq!(sim.world().story.current as usize, leader);
    assert_eq!(stats(&sim.world().story), expected);
    persisted(sim.world(), lab);
    sim.fly(1, 0);
    enter_fight(sim);
    assert_eq!(stats(&sim.world().story), expected);
    let start = sim.app.sim.snapshot().unwrap();
    let offset = sim.buttons.len();
    for (ranged, delay) in [(75, 0), (150, 0), (26, 5), (0, 12)] {
        if sim.attempt(ranged, delay) {
            eprintln!(
                "Economy build {leader} stat {stat} +3 won in {} ticks",
                sim.buttons.len() - offset
            );
            return;
        }
        assert!(sim.app.sim.restore(&start));
        sim.buttons.truncate(offset);
    }
    panic!("No winning inputs for leader {leader} with stat {stat} +3");
}

fn enter_fight(sim: &mut Run) {
    sim.fly(0, 0);
    for _ in 0..200 {
        if sim.hud().near {
            break;
        }
        sim.hold(RIGHT, 1);
    }
    assert!(sim.hud().near);
    sim.hold(0, 6);
    sim.press(A);
    sim.press(A);
    sim.ready();
    assert!(sim.hud().combat);
}

fn purchase(sim: &mut Run, lab: &lab::Lab, choice: usize) {
    let (item, price, healing, resale) = FOOD[choice];
    let s = &sim.world().story;
    let wallet = s.zenie;
    let stock = s.supply(item);
    assert!(wallet >= price);
    sim.fly(5, choice);
    let w = sim.world();
    assert_eq!((w.story.zenie, w.story.supply(item)), (wallet - price, stock + 1));
    persisted(w, lab);
    sim.fly(1, 0);
    let w = sim.world();
    let r = &w.story.chars[w.story.current as usize].rec;
    assert_eq!((r.hp, r.ep), (r.max_hp, r.max_ep));
    assert_eq!((w.story.zenie, w.story.supply(item)), (wallet - price, stock + 1));

    // Wait for damage from a real opponent and consume the purchased
    // item through the stock inventory dialog and script host.
    enter_fight(sim);
    let health = |w: &World| {
        let r = &w.pl_ref(w.player_idx(0).unwrap()).rec;
        (r.hp, r.max_hp)
    };
    // Vegeta can take enough damage to distinguish a rice ball from a
    // burger. The steak should clamp at Gohan's substantially lower cap.
    let deficit = if item == 7 { 60 } else { healing + 5 };
    for _ in 0..24000 {
        let (hp, max) = health(sim.world());
        if max - hp >= deficit {
            break;
        }
        sim.hold(0, 1);
    }
    tap(sim, START);
    tap(sim, R);
    let (hp, max) = health(sim.world());
    assert!(
        hp > 0 && max - hp >= deficit,
        "item {item} needs {deficit} missing HP, got {hp}/{max}"
    );
    let Some(Screen::Inventory(inv)) = sim.world().menu.stack.last() else {
        panic!("missing inventory")
    };
    let index = inv.lists[0].iter().position(|&id| id == item).unwrap();
    for _ in 0..index {
        tap(sim, DOWN);
    }
    tap(sim, A);
    tap(sim, A);
    let w = sim.world();
    assert_eq!(w.story.supply(item), stock);
    assert_eq!(w.story.zenie, wallet - price);
    let healed = health(w).0;
    assert_eq!(healed, max.min(hp + healing));
    eprintln!("Economy item {item} price {price} resale {resale} HP {hp} -> {healed}/{max}");
}

fn outfit(w: &World) {
    let s = &w.story;
    let mut expected = vec![OUTFIT];
    let rewards = &s.ledger().unwrap().rewards;
    let gloves = rewards.contains("gear.training.gloves");
    let tabi = rewards.contains("gear.training.tabi");
    if gloves { expected.push(48); }
    if tabi { expected.push(82); }
    let mut bag = s.equipment.clone();
    bag.sort_unstable();
    assert_eq!(bag, expected);
    assert_eq!(equip::marks(w), vec![s.current as u8 + 1; bag.len()]);
    let equipped = s.chars[s.current as usize].equip;
    assert_eq!(equipped[0], OUTFIT);
    let mut naked = equip::eff_with(w, s.current, equip::NONE_ITEM);
    naked[0] += i32::from(gloves);
    naked[2] += 1 + i32::from(gloves) + i32::from(tabi);
    naked[3] += i32::from(tabi);
    assert_eq!(equip::eff_with(w, s.current, equipped), naked);
}

fn change_outfit(w: &World, lab: &lab::Lab) {
    let mut copy = w.clone();
    let leader = copy.story.current;
    let i = copy.player_idx(0).unwrap();
    let defense = |w: &World| (w.pl_ref(i).eff.end, w.pl_ref(i).eff.end2);
    let (melee, energy) = defense(&copy);
    equip::unequip(&mut copy, leader, 0);
    assert_eq!(equip::marks(&copy)[0], 0);
    assert_eq!(defense(&copy), (melee - 1, energy - 1));
    persisted(&copy, lab);
    equip::equip(&mut copy, leader, 0, OUTFIT, 0);
    assert_eq!(defense(&copy), (melee, energy));
    outfit(&copy);
    persisted(&copy, lab);
}

fn native_prices(w: &World) {
    let mut copied = w.clone();
    for (item, _, _, _) in FOOD {
        copied.story.add_supply(item, 1);
    }
    let shop = Shop::new(&copied, true, 50);
    for (item, price, _, resale) in FOOD {
        let listed = shop.list.iter().find(|e| e.category == 0 && e.item == item).unwrap();
        assert_eq!(listed.price, resale);
        assert!(listed.price < price as i32);
    }
}

pub(super) struct Payment {
    wallet: u32,
    supplies: Vec<u8>,
    points: Option<(usize, i32)>,
}

pub(super) fn before(sim: &mut Run, goal: &legacy::Step, lab: &lab::Lab) -> Payment {
    if goal.id != legacy::second::EXIT {
        optional::early(sim, lab, goal.id);
    }
    let s = &sim.world().story;
    let post = eras::has(s, eras::SECOND);
    if !post {
        outfit(sim.world());
    }
    if eras::has(s, legacy::second::JOURNEY) && !post {
        let done = |id: &str| s.ledger().unwrap().quests.get(id) == Some(&Quest::Complete);
        let open = done("ii.city") && (!done("ii.farewell") || done("ii.report"));
        let room = sim.hud().room;
        let row = shop(s, room, 0);
        assert_eq!(row.value != "Closed", open, "shop at {}", goal.id);
        let affordable = FOOD.iter().filter(|(_, price, _, _)| *price <= s.zenie).count();
        assert_eq!(row.count, if open { affordable } else { 0 });
        if goal.id == "ii.highway" {
            prices(sim.world(), room);
            change_outfit(sim.world(), lab);
            for stat in 0..3 {
                branch(sim, |r| training(r, lab, stat));
            }
        } else if goal.id == "ii.nineteen" {
            for choice in 0..2 {
                branch(sim, |r| purchase(r, lab, choice));
            }
        } else if goal.id == "ii.second.chamber" {
            assert_eq!(affordable == 3, done("ii.cooler"));
            if affordable == 3 {
                branch(sim, |r| purchase(r, lab, 2));
            }
        }
    }
    let s = &sim.world().story;
    let bonus = match goal.id {
        "i.detour.nest" | "i.detour.sail" | "i.detour.sue" | "i.detour.pet" | "i.detour.lab"
        | "i.detour.north" | "i.detour.safety" | "ii.music" | "ii.meal" | "ii.tien" | "ii.repair"
        | "ii.cooler" | "ii.rescue" => 125,
        "i.frieza.final" => 40,
        "ii.city" => 400,
        legacy::second::EXIT => 100,
        _ => 0,
    };
    let mut supplies = s.supplies.clone();
    match goal.id {
        "ii.music" => supplies[3] += 1,
        "ii.meal" => supplies[7] += 2,
        _ => {}
    }
    Payment {
        wallet: s.zenie + bonus,
        // Hand-in grants, distinct from points earned on level changes.
        // The two combat grants are checked separately at victory.
        points: match goal.id {
            "ii.repair" => Some((9, s.chars[9].rec.points + 1)),
            "ii.rescue" => Some((1, s.chars[1].rec.points + 2)),
            _ => None,
        },
        supplies,
    }
}

pub(super) fn after(sim: &Run, goal: &legacy::Step, payment: Payment) {
    let w = sim.world();
    let s = &w.story;
    assert_eq!(s.zenie, payment.wallet, "reward at {}", goal.id);
    assert_eq!(s.supplies, payment.supplies, "food at {}", goal.id);
    if let Some((slot, expected)) = payment.points {
        assert_eq!(s.chars[slot].rec.points, expected, "training at {}", goal.id);
    }
    if goal.id == legacy::second::EXIT {
        optional::crossed(sim);
        outfit(w);
        native_prices(w);
    }
    if matches!(goal.id, "i.frieza.final" | "ii.city" | legacy::second::EXIT) {
        eprintln!(
            "Economy {} wallet {} food {:?}",
            goal.id,
            s.zenie,
            FOOD.map(|(item, ..)| s.supply(item))
        );
    }
}
