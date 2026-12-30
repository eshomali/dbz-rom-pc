//! Bind authored objectives to the converted maps, with clearance for both
//! the Buu fighter's feet and an opponent's approach.
use super::*;
use crate::content::{MapCollision, GRID};
use crate::fieldcontent::{AreaDef, Cond, ObjKind, TriggerKind};
use crate::lab::{Campaign, Installed, Room};
use crate::samples::{object, pad};
use serde_json::Value;
use std::sync::Arc;

mod fallback;

pub fn campaign() -> Campaign {
    Campaign {
        id: ID.into(),
        version: 1,
        registry: 1,
        requires: "base".into(),
        source: vec![],
        rooms: NAMES
            .iter()
            .enumerate()
            .map(|(i, &name)| Room {
                id: if i == 42 {
                    "ii.future.training".into()
                } else {
                    format!("i.area.{i:02}")
                },
                name: name.into(),
                map: if i == 42 {
                    "legacy_training".into()
                } else {
                    format!("l1_{i:02}")
                },
                spawn: (0, 0),
            })
            .collect(),
    }
}

fn point(value: &Value) -> Result<Point, String> {
    serde_json::from_value(value.clone()).map_err(|_| "Invalid Legacy location".into())
}

fn anchor(pack: &Campaign, goal: &Step) -> Result<Point, String> {
    let src = &pack.source[goal.room];
    let p = match goal.anchor {
        Anchor::Enemy(id) => {
            let actor = src["actors"]
                .as_array()
                .and_then(|a| a.iter().find(|v| v["class"].as_u64() == Some(id as u64)))
                .ok_or_else(|| format!("Missing actor class {id} for {}", goal.id))?;
            point(&actor["at"])?
        }
        Anchor::Actor(i) => point(&src["actors"][i]["at"])?,
        Anchor::Approach => {
            if let Some(point) = second::pickup(goal.id) {
                return Ok(point);
            }
            let (x, y) = point(&src["spawn"])?;
            (x + 32, y - 56)
        }
        Anchor::Task(q, t) => {
            let task = &pack.source[pack.rooms.len()]["quests"][q]["tasks"][t];
            if task["area"].as_u64() != Some(goal.room as u64) {
                return Err(format!("Wrong room for {}", goal.id));
            }
            if let Some(rect) = task["args"]["rect"].as_array() {
                let [x, y, r, b]: [i32; 4] =
                    serde_json::from_value(Value::Array(rect.clone())).map_err(|_| "Invalid target rectangle")?;
                ((x + r) / 2, (y + b) / 2)
            } else {
                point(&task["args"]["at"])?
            }
        }
    };
    Ok(p)
}

// Choose a real strip of passable tiles. A scripted landing must never put
// the player behind a solid wall or on top of a moving enemy.
pub(super) fn nearest(col: &MapCollision, (ax, ay): Point, run: i32, avoid: &[Point]) -> Result<Point, String> {
    let w = col.world_w / 8;
    let h = col.world_h / 8;
    if !(4..=256).contains(&w)
        || !(4..=256).contains(&h)
        || !(-256..=4096).contains(&ax)
        || !(-256..=4096).contains(&ay)
    {
        return Err("Invalid Legacy map limits".into());
    }
    let mut best = None;
    let mut distance = i32::MAX;
    for y in 1..h - 1 {
        for x in 1 + run..w - 2 {
            let d = (x * 8 - ax).pow(2) + (y * 8 - ay).pow(2);
            // X operates both a save pad and a nearby objective. Leave
            // room for the full 15 px pad radius, even on the closest edge.
            if d >= distance
                || avoid
                    .iter()
                    .any(|&(tx, ty)| (x * 8).abs_diff(tx) <= REACH + 15 && (y * 8).abs_diff(ty) <= REACH + 15)
            {
                continue;
            }
            if (y - 1..=y + 1)
                .all(|v| (x - run - 1..=x + 2).all(|u| col.walk[v as usize * GRID + u as usize] != 0))
            {
                distance = d;
                best = Some((x * 8, y * 8))
            }
        }
    }
    best.ok_or_else(|| format!("No safe landing ({ax},{ay}, run {run})"))
}

pub fn install(data: &mut GameData, pack: &Campaign) -> Result<(), String> {
    let extended = pack.rooms.len() == NAMES.len() + second::AREAS.len();
    if (!extended && pack.rooms.len() != NAMES.len()) || pack.source.len() != pack.rooms.len() + 1 {
        return Err("Incomplete Legacy I campaign".into());
    }
    crate::samples::install_heroes(data)?;
    let base = data.enemy(15).ok_or("Missing melee opponent")?.clone();
    let xp = crate::progression::curve::trilogy_table(&data.xp_table)?;
    if extended {
        journey::install(data)?;
    }
    let steps: Vec<_> = if extended {
        all_steps().collect()
    } else {
        steps().collect()
    };
    if steps.len() > 200 {
        return Err("Legacy condition flag range exceeded".into());
    }
    let artwork = data.sprite(art::FIRST_PLAYER).is_some();
    let mentor = data.sprite(1254).is_some();
    let cameos = data.sprite(1000).is_some();
    let icon = |goal: &Step| if artwork { art::icon(goal, mentor, cameos) } else { goal.icon };
    combat::install(data)?;
    let mut patrols = roaming::install(data, pack, extended)?;
    let mut placements = vec![];
    for (i, base_goal) in steps.iter().enumerate() {
        for stage in 0..combat::stages(base_goal.id) {
            let goal = combat::step(base_goal, stage);
            if let Some(n) = combat::extra(goal.id, stage) {
                let r = combat::ROUNDS[n];
                if let Some(class) = r.class {
                    let a = &pack.source[r.room]["actors"][r.object];
                    if a["class"].as_u64() != Some(class) {
                        return Err(format!("Wrong stage {} opponent for {}", stage + 1, goal.id));
                    }
                }
            }
            placements.push((i, stage, goal));
        }
    }
    let mut aliases = std::collections::BTreeMap::new();
    for &(i, stage, ref goal) in &placements {
        let graphic = icon(goal);
        if graphic != 0 && data.sprite(graphic).is_none() {
            return Err(format!("Missing fighter {} for {}", graphic, goal.id));
        }
        if goal.level == 0 {
            continue;
        }
        // A placed enemy uses both the type record and the area object's
        // sprite key. Keep the marker and every stock actor on the original.
        let graphic = if artwork {
            graphic
        } else if let Some(&key) = aliases.get(&graphic) {
            key
        } else {
            let key = fallback::fighter(data, graphic)?;
            aliases.insert(graphic, key);
            key
        };
        let mut foe = base.clone();
        foe.ty = combat::enemy_type(i, stage);
        foe.ai = combat::ai(goal, stage);
        if data.enemy(foe.ty).is_some() {
            return Err("Enemy type collision".into());
        }
        foe.name = goal.label.into();
        foe.anim_as = Some(base.ty);
        foe.sprite = Some(graphic);
        foe.gfx = Some(graphic + crate::scene::SPRITE_BASE);
        let scale = match goal.id {
            "ii.second.chamber" | "ii.first.chamber" => 18,
            _ if goal.room >= 42 => (goal.level - 16).min(30),
            _ => goal.level,
        };
        // Divide the endurance budget across the rounds of a duel.
        // Each Junior fights a fresh opponent and gets its own budget.
        let hp = i64::from(12 + scale * 5);
        foe.hp = match goal.id {
            "i.vegeta" => if stage == 0 { hp * 3 / 5 } else { hp * 4 / 5 },
            "ii.seventeen" => hp / 2,
            "ii.perfect" | "ii.duel" => hp * 2 / 3,
            "ii.juniors" if stage != 0 => hp * 2 / 3,
            // After the breakthrough Gohan could end both bouts before
            // Cell finished his first attack and recovery cycle.
            "ii.fall" => hp * 3 / 2,
            "ii.victory" => hp * 5 / 2,
            _ => hp,
        };
        // Several II fights require an ally with a lower base HP pool.
        // Keep melee survivable before the player spends their stat points.
        foe.str_ = 1 + scale / if goal.room >= 42 { 3 } else { 2 };
        foe.pow = 1 + scale / 3;
        // A double blast should leave room to approach even on a
        // direct run without the optional training and equipment.
        if matches!(goal.id, "i.frieza.third" | "i.frieza.final") {
            foe.pow -= 3;
            foe.str_ -= 2;
        }
        foe.end = 1 + scale / 6;
        foe.exp = combat::experience(goal, stage);
        foe.drop_script = 0;
        data.enemies.push(foe);
    }
    let field = Arc::make_mut(data.field.as_mut().ok_or("Missing field")?);
    let menu = Arc::make_mut(data.menu.as_mut().ok_or("Missing menus")?);
    for (id, slot) in [(gear::GLOVES, "hands"), (gear::TABI, "feet")] {
        let item = data.equipment.iter_mut().find(|e| e.id == id && e.slot == slot)
            .ok_or("Missing training gear")?;
        let entry = menu.items.equipment.get_mut(id as usize).ok_or("Missing training gear menu")?;
        // As for the starter outfit, a guided handoff may change the wearer
        // to a new recruit. Keep the menu and the combat definition in sync.
        item.level = 1;
        entry.level = 1;
    }
    let strings = &mut menu.text.strings;
    let chapter = strings.len() as i32;
    for label in CHAPTERS {
        strings.push(label.encode_utf16().collect())
    }
    let mut goals = vec![];
    for goal in &steps {
        goals.push(u16::try_from(strings.len()).map_err(|_| "Menu string limit")?);
        strings.push(goal.label.encode_utf16().collect());
    }
    let mut targets = vec![Target::default(); steps.len()];
    let mut rounds = vec![Target::default(); combat::ROUNDS.len()];
    let mut pads = vec![];
    for (index, room) in pack.rooms.iter().enumerate() {
        let m = field
            .maps
            .get(&room.map)
            .ok_or_else(|| format!("Missing {}", room.map))?;
        if m.three_d {
            return Err("Expected a 2D map".into());
        }
        let col = field.collision(m);
        let mut objects = Vec::new();
        let mut occupied = Vec::new();
        for &(i, stage, ref goal) in placements.iter().filter(|(_, _, g)| g.room == index) {
            let p = anchor(pack, goal)?;
            let run = if goal.level > 0 { 10 } else { 6 };
            let ((x, y), stride) = [run, 6, 4, 0]
                .into_iter()
                .find_map(|r| {
                    if r < 6 && goal.level > 0 {
                        return None;
                    }
                    let pos = nearest(&col, p, r, &[]).ok()?;
                    if r > 4 && goal.level == 0 && (pos.0.abs_diff(p.0) > 88 || pos.1.abs_diff(p.1) > 88) {
                        return None;
                    }
                    Some((pos, r * 8))
                })
                .ok_or_else(|| format!("No approach for {}", goal.id))?;
            occupied.push((x, y));
            let target = Target {
                at: (x, y),
                landing: (x - stride, y),
            };
            if let Some(n) = combat::extra(goal.id, stage) {
                rounds[n] = target;
            } else {
                targets[i] = target;
            }
            let sprite = icon(goal) + crate::scene::SPRITE_BASE;
            if stage == 0 && icon(goal) != 0 {
                objects.push(object(
                    i as u16 + 1,
                    Cond::FlagSet(shown(i)),
                    ObjKind::Npc {
                        x,
                        y,
                        sprite,
                        talk: None,
                        behaviour: vec![],
                    },
                ));
            }
            if goal.level > 0 {
                let (flag, key) = combat::placement(i, goal.id, stage);
                let sprite = aliases.get(&goal.icon).copied().unwrap_or_else(|| icon(goal))
                    + crate::scene::SPRITE_BASE;
                objects.push(object(
                    key,
                    Cond::FlagSet(flag),
                    ObjKind::Enemy {
                        ty: combat::enemy_type(i, stage),
                        x,
                        y,
                        sprite,
                        on_defeat: None,
                        behaviour: vec![],
                    },
                ));
            }
        }
        let (x, y) = nearest(&col, room.spawn, 0, &occupied).map_err(|e| format!("{}: {e}", room.map))?;
        pads.push((x, y));
        let mut save = pad(0, x, y, TriggerKind::SavePoint("s011".into()));
        save.cond = Cond::FlagClear(COMBAT);
        objects.insert(0, save);
        let area = index as i32 + 1;
        let name_id = strings.len() as i64;
        strings.push(room.name.encode_utf16().collect());
        field.areas.insert(
            (WORLD, area),
            AreaDef {
                world: WORLD,
                area,
                key: room.id.clone(),
                name: Some(room.name.clone()),
                maps: vec![room.map.clone()],
                variant_selector: 0,
                name_id,
                banner: room.name.clone(),
                on_enter: None,
                on_leave: None,
                song: music::guided(index),
                combat: true,
                objects,
                rom: 0,
            },
        );
    }
    let meetings = encounters::install(pack, field)?;
    let conversations = encounters::conversations(pack)?;
    let mut network = travel::install(pack, field, strings)?;
    let forage = forage::install(pack, &pads, field, &network)?;
    roaming::place(&mut patrols, field);
    network.protect_landings(&pads, &targets);
    let outings = if extended { optional::install(field, strings)? } else { Vec::new() };
    let aliases = if extended { contacts::aliases(field)? } else { Vec::new() };
    field.lab = Some(Installed {
        samples: false,
        era_test: false,
        chapter,
        goals,
        xp,
        start: pads[0],
        pads,
        legacy: Some(Route { targets, rounds, extended, network, outings, aliases, meetings, conversations, patrols, forage }),
    });
    Ok(())
}
