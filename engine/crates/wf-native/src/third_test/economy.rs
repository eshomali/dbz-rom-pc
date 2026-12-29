//! Disposable item, trader and wallet fixtures. Stage the stock and
//! deficits, then exercise the actual menus, scripts and simulation.
use super::*;
use wf_core::{menu::{equip, shop, Screen}, scene::ShopItem, story::ZENIE_MAX};
use wf_view::buttons::{R, START};

#[test]
#[ignore = "requires private US image and installed base"]
fn native_icons() {
    use wf_app::wf_content::{MemSource, Pack, PackInfo};
    use wf_extract::{field_gfx, misc};
    use wf_rom::{content::Content, gfx::decode_png, Rom};
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..").canonicalize().unwrap();
    let input = std::env::var_os("WF_R6_GBA").expect("set WF_R6_GBA to your US image");
    let data = std::fs::read(input).unwrap();
    assert!(wf_rom::is_supported_sha1(&wf_rom::sha1_hex(&data)));
    let rom = Rom::new(data).unwrap();
    let mut out = Content::new();
    misc::item_icons(&rom, &mut out);
    field_gfx::icon_boxes(&rom, &mut out);
    field_gfx::effects(&rom, &mut out);
    let mut a = default_args(root.join("checks/r6"));
    a.content = root.join("userdata/content");
    let mut packs = load_packs(&a).unwrap();
    let index = "icons/index.json";
    let metadata = "effects/field_items/effect.json";
    let page = "effects/field_items/sheet.png";
    let atlas = out.json(metadata).unwrap();
    let sheet = decode_png(out.get(page).unwrap()).unwrap();
    let old: serde_json::Value = serde_json::from_slice(&packs.read(metadata).unwrap()).unwrap();
    let prior = decode_png(&packs.read(page).unwrap()).unwrap();
    let frame = |entry: &serde_json::Value, image: &wf_rom::gfx::Image| {
        let n = |key: &str| entry[key].as_u64().unwrap() as u32;
        image.crop(n("x"), n("y"), n("x") + n("w"), n("y") + n("h"))
    };
    let mut checked = 0;
    let mut patch = MemSource::default();
    for path in [index, metadata, page] {
        patch.0.insert(path.to_owned(), out.get(path).unwrap().to_owned());
    }
    for entry in out.json(index).unwrap().as_array().unwrap() {
        let item = entry["index"].as_u64().unwrap() as usize;
        let k = match entry["kind"].as_str() {
            Some("supply") => item,
            Some("equipment") => item + field_gfx::EQUIPMENT_FRAME0 as usize,
            _ => continue,
        };
        let path = entry["png"].as_str().unwrap();
        let image = decode_png(out.get(path).unwrap()).unwrap();
        let field = frame(&atlas["frames"][k], &sheet);
        let previous = frame(&old["frames"][k], &prior);
        if matches!(k, 9 | 35 | 36) {
            let size = if k == 9 { (32, 16) } else { (16, 8) };
            assert_eq!((image.w, image.h), size);
            assert!(image.bbox().is_some() && entry["sub_box"].is_array());
            assert!(field == image);
            assert!(previous.bbox().is_none() || previous == field);
            patch.0.insert(path.to_owned(), out.get(path).unwrap().to_owned());
        } else {
            assert!(field == previous, "changed existing item frame {k}");
            assert!(image == decode_png(&packs.read(path).unwrap()).unwrap(), "changed existing icon {k}");
        }
        checked += 1;
    }
    assert_eq!((checked, patch.0.len()), (245, 6));
    packs.packs.push(Pack {
        info: PackInfo { id: "test-icons".into(), ..Default::default() },
        src: Box::new(patch),
    });
    let sim = launcher::story_sim(&packs, &[], None, a.seed).unwrap();
    let inv = &sim.world().data.menu.as_ref().unwrap().inv;
    assert_eq!((inv.icon_size[9], inv.icon_size[35], inv.icon_size[36]), ((32, 16), (16, 8), (16, 8)));
    eprintln!("R6 private icon overlay checked {checked} definitions, restored 3 non-square icons");
}

fn tap(sim: &mut StorySim, key: u16) {
    advance(sim, key, 6);
    advance(sim, 0, 48);
}

fn consume(sim: &mut StorySim, item: i32, effect: &serde_json::Value, worn: bool, trilogy: bool) {
    let w = &mut sim.session.world;
    let leader = w.story.current;
    let drink = effect["restore_ep"].is_number();
    let gear = if drink { 118 } else { 119 };
    w.story.supplies.fill(0);
    w.story.add_supply(item, 2);
    w.story.add_equipment(gear);
    if worn {
        let i = w.story.equipment.len() as i32 - 1;
        equip::equip(w, leader, i, gear, 3);
    }
    let i = w.player_idx(0).unwrap();
    let r = &mut w.pl(i).rec;
    r.max_ep = 2000;
    r.max_hp = 2000;
    r.hp = 125;
    r.ep = 10;
    tap(sim, START);
    tap(sim, R);
    let w = sim.world();
    let Some(Screen::Inventory(inv)) = w.menu.stack.last() else { panic!("missing inventory") };
    assert_eq!(inv.lists[0], [item]);
    let r = &w.pl_ref(i).rec;
    let (hp, ep) = (r.hp, r.ep);
    let mut expected = (hp, ep);
    let value = |key: &str| effect[key].as_i64().unwrap() as i32;
    if drink {
        let amount = value(if worn { "restore_ep_with_straw" } else { "restore_ep" });
        if worn && !trilogy {
            expected.0 = (ep + amount).min(r.max_hp);
        } else {
            expected.1 = (ep + amount).min(r.max_ep);
        }
    } else if effect["restore_hp"].is_number() {
        let amount = value(if worn { "restore_hp_with_chopsticks" } else { "restore_hp" });
        expected.0 = (hp + amount).min(r.max_hp);
    } else if effect["full_restore_hp_ep"] == true {
        expected = (r.max_hp, r.max_ep);
    } else {
        assert_eq!(effect["holy_water"], true);
    }
    tap(sim, A);
    tap(sim, A);
    let w = sim.world();
    let p = w.pl_ref(i);
    assert_eq!(w.story.supply(item), 1, "did not consume item {item}");
    assert_eq!((p.rec.hp, p.rec.ep), expected, "item {item} worn {worn} trilogy {trilogy}");
    if effect["holy_water"] == true {
        assert_eq!((p.holy_left, p.boost), (1800, [25; 4]));
    }
}

fn sales(sim: &mut StorySim) {
    let start = sim.save_mem();
    for (cash, owned, after, count) in [
        (5499, 1, 5499, 1), (5500, 1, 0, 2),
        (ZENIE_MAX, 255, ZENIE_MAX, 255), (ZENIE_MAX, 254, ZENIE_MAX - 5500, 255),
    ] {
        sim.load_mem(&start);
        let s = &mut sim.session.world.story;
        s.zenie = cash;
        s.supplies[23] = owned;
        event(sim, 179);
        assert_eq!((sim.world().story.zenie, sim.world().story.supply(23)), (after, count));
    }
    for (sell, initial, owned, after, count) in [
        (false, 199, 1, 199, 1), (false, 400, 254, 200, 255),
        (false, 400, 255, 400, 255), (true, ZENIE_MAX, 2, ZENIE_MAX, 2),
        (true, ZENIE_MAX - 100, 2, ZENIE_MAX, 1),
    ] {
        sim.load_mem(&start);
        let w = &mut sim.session.world;
        w.story.zenie = initial;
        w.story.supplies.fill(0);
        w.story.supplies[1] = owned;
        if sell {
            shop::open_shop_sell(w, 50);
        } else {
            w.scene.shop = vec![ShopItem { category: 0, item: 1, price: 200, flag: 0 }];
            shop::open_shop_buy(w);
        }
        advance(sim, 0, 100);
        tap(sim, RIGHT);
        let Some(Screen::Shop(page)) = sim.world().menu.stack.last() else { panic!("shop did not open") };
        assert_eq!(page.count, 1);
        tap(sim, A);
        assert_eq!((sim.world().story.zenie, sim.world().story.supply(1)), (after, count));
    }
    sim.load_mem(&start);
}

#[test]
#[ignore = "requires Classic and Trilogy packs"]
fn stock_inventory() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..").canonicalize().unwrap();
    for trilogy in [false, true] {
        let mut a = default_args(root.join(format!("checks/r6/items-{}", std::process::id())));
        a.content = root.join("userdata/content");
        if trilogy {
            a.campaign = legacy::ID.into();
            lab::configure(&mut a).unwrap();
        }
        let packs = load_packs(&a).unwrap();
        let mut sim = launcher::story_sim(&packs, &[], None, a.seed).unwrap();
        advance(&mut sim, 0, 48);
        let start = sim.save_mem();
        let mut count = 0;
        for path in packs.list().into_iter().filter(|p| p.starts_with("items/") && p.ends_with(".json")) {
            let row: serde_json::Value = serde_json::from_slice(&packs.read(&path).unwrap()).unwrap();
            let Some(item) = row["item"].as_i64() else { continue };
            if row["effect"].is_null() { continue }
            for worn in [false, true] {
                sim.load_mem(&start);
                consume(&mut sim, item as i32, &row["effect"], worn, trilogy);
                count += 1;
            }
        }
        assert_eq!(count, 46);
        eprintln!("R6 inventory trilogy={trilogy} cases={count}");
        if trilogy {
            sim.load_mem(&start);
            sales(&mut sim);
            eprintln!("R6 sale boundaries trader=4 shop=5");
        }
    }
}
