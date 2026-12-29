//! Optional cartridge field actors. Bind after save fingerprinting. A visit
//! consumes a slot once. Only the reviewed scripted deaths persist across visits.
use super::*;
use crate::fieldcontent::{Cond, ObjDef, ObjKind};
use crate::world::{Body, Layer};
use std::collections::BTreeMap;

#[derive(Clone, Copy, Debug)]
pub(super) struct Patrol {
    source: usize,
    slot: usize,
    at: Point,
    ty: i32,
    sheet: i32,
}

pub(super) type Patrols = BTreeMap<usize, Vec<Patrol>>;

fn scripted(id: usize, slot: usize) -> bool {
    matches!(
        (id, slot),
        (49, 0..=2) | (109, 0) | (186, 0..=6)
    )
}

fn round(second: bool, id: usize, slot: usize) -> bool {
    if second {
        matches!(
            (id, slot),
            (14 | 46 | 155 | 172 | 195 | 215 | 242 | 296 | 302 | 324, 1)
                | (105 | 251 | 287 | 297, 0)
                | (175, 3..=5)
                | (191, 2)
                | (229, 3)
                | (298, 0 | 4)
                | (304, 1 | 4)
                | (325, 0 | 5 | 8..=12)
        )
    } else {
        matches!(
            (id, slot),
            (2 | 32 | 33, 0) | (17, 10..=12) | (23, 4) | (34, 1)
        )
    }
}

pub(super) fn install(
    data: &mut GameData,
    pack: &crate::lab::Campaign,
    extended: bool,
) -> Result<Patrols, String> {
    let mut patrols = Patrols::new();
    let all = data.sprite(1277).is_some();
    let mut add = |room: usize, p: Patrol| -> Result<(), String> {
        if data.sprite(p.sheet).is_none() {
            if !all {
                return Ok(());
            }
            return Err(format!("Missing patrol sprite {}", p.sheet));
        }
        if data.enemy(p.ty).is_some() {
            return Err("Encounter type collision".into());
        } else {
            let mut foe = data.enemy(15).ok_or("Missing melee opponent")?.clone();
            foe.anim_as = Some(foe.ty);
            foe.ty = p.ty;
            foe.name = match p.ty {
                470 => "Temple guard",
                471 => "Road patrol",
                _ if matches!(p.sheet, 1090 | 1097) => "Wildlife",
                _ if p.sheet == 1107 => "Wolf",
                _ if p.sheet == 1277 => "Patrol drone",
                _ => "Patrol",
            }
            .into();
            foe.sprite = Some(p.sheet);
            foe.gfx = Some(p.sheet + crate::scene::SPRITE_BASE);
            let second = p.sheet >= 1200;
            let rank = if second {
                2 + (p.source / 80) as i32
            } else {
                (room / 12) as i32
            };
            foe.hp = 24 + i64::from(rank) * 10;
            foe.str_ = 2 + rank;
            foe.pow = 2;
            foe.end = 2;
            foe.exp = 10 + i64::from(rank) * 5;
            if matches!(p.ty, 470 | 471) {
                foe.hp = 38;
                foe.str_ = 4;
                foe.exp = 20;
            }
            if matches!(p.sheet, 1090 | 1097) {
                foe.hp = 1;
                foe.exp = 5;
                foe.drop_script = 0;
            }
            if second && matches!((p.source, p.slot), (109, 0) | (119, 2) | (322, 0)) {
                foe.drop_script = 0;
            }
            data.enemies.push(foe);
        }
        patrols.entry(room).or_default().push(p);
        Ok(())
    };
    if !all {
        let actor = &pack.source[28]["actors"][1];
        if actor["kind"] == 2
            && actor["condition"] == 0
            && actor["sprite"] == 41
            && actor["at"] == serde_json::json!([208, 512])
        {
            add(
                28,
                Patrol {
                    source: 28,
                    slot: 0,
                    at: (208, 512),
                    ty: 470,
                    sheet: 1041,
                },
            )?;
        }
        if extended
            && pack
                .source
                .last()
                .is_some_and(|s| s.get("travel").is_some())
        {
            add(
                travel::PASSAGES + 129,
                Patrol {
                    source: 129,
                    slot: 0,
                    at: (200, 200),
                    ty: 471,
                    sheet: 1346,
                },
            )?;
        }
        return Ok(patrols);
    }
    for second in [false, true] {
        let last = pack.source.last().unwrap();
        let count = if second {
            last["field_actors"].as_array().map_or(0, Vec::len)
        } else {
            42
        };
        for id in 0..count {
            let actors = if second {
                &last["field_actors"][id]
            } else {
                &pack.source[id]["actors"]
            };
            let Some(list) = actors.as_array() else {
                continue;
            };
            let room = if second { travel::field_room(id) } else { id };
            for (slot, a) in list.iter().enumerate() {
                let enemy = if second {
                    a["kind"] == "enemy"
                } else {
                    a["kind"] == 2
                };
                if !enemy || round(second, id, slot) {
                    continue;
                }
                let at: Point =
                    serde_json::from_value(a["at"].clone()).map_err(|_| "Invalid patrol anchor")?;
                let sprite = a["sprite"]
                    .as_i64()
                    .filter(|n| (0..200).contains(n))
                    .ok_or("Invalid patrol actor")?;
                if slot >= (if second { 16 } else { 64 })
                    || !(0..=2048).contains(&at.0)
                    || !(0..=2048).contains(&at.1)
                {
                    return Err("Invalid patrol coordinates or slot".into());
                }
                let sheet = (if second { 1200 } else { 1000 }) + sprite as i32;
                // Key the runtime type by placement, never by art. Sharing a
                // sheet must not import a previous region's stats or drops.
                let ty = match (second, id, slot) {
                    (false, 28, 1) => 470,
                    (true, 129, 5) => 471,
                    (true, _, _) => 4500 + (id * 16 + slot) as i32,
                    _ => 1500 + (id * 64 + slot) as i32,
                };
                add(
                    room,
                    Patrol {
                        source: id,
                        slot,
                        at,
                        ty,
                        sheet,
                    },
                )?;
            }
        }
    }
    Ok(patrols)
}

pub(super) fn place(patrols: &mut Patrols, field: &crate::fieldcontent::FieldData) {
    for (&room, sites) in patrols {
        let Some(map) = field
            .area(WORLD, room as i32 + 1)
            .and_then(|a| field.map_of(a, 1))
        else {
            continue;
        };
        let col = field.collision(map);
        for p in sites {
            // Three small wildlife actors in the crater occupy shelves
            // outside the 16x8 walking network. Keep them on the near
            // rim instead of inventing a flight over a blocked strip.
            p.at = match (room, p.slot) {
                // Two sources at exactly the same point would always
                // select slot 14 first. Separate the passive one by a tile pair.
                (2, 25) => (1104, 24),
                (9, 2) => (784, 232),
                (9, 6) => (432, 320),
                (9, 8) => (208, 232),
                _ => p.at,
            };
            // ALGE/ALFE footprints can be narrower than Buu's 16x8
            // rectangle. Preserve the exact anchor wherever it fits.
            if let Some(valid) = travel::stand(&col, p.at) {
                p.at = valid;
            }
            // Some cave actors stand on a tile that permits walking but
            // blocks shots. Their original centre can never pass the sight
            // check. Use the nearest clear tile, without opening the wall.
            let clear = |(u, v): Point| {
                let index = ((v + 4) / 8) as usize * crate::content::GRID + ((u + 8) / 8) as usize;
                col.shot.get(index) == Some(&1)
            };
            if !clear(p.at) {
                let (x, y) = p.at;
                if let Some(at) = (-2..=2)
                    .flat_map(|v| (-2..=2).map(move |u| (x + 8 * u, y + 8 * v)))
                    .filter(|&q| travel::stand(&col, q) == Some(q) && clear(q))
                    .min_by_key(|&(u, v)| (u - x).pow(2) + (v - y).pow(2))
                {
                    p.at = at;
                }
            }
        }
    }
}

fn receipt(id: usize, slot: usize) -> String {
    format!("ii.patrol.{id}.{slot}")
}

/// Read-only inventory for Windows route observers. Coordinates refer to
/// the fitted runtime footprint. Match to source using game, map and slot.
pub fn field_opponents(data: &GameData) -> Vec<[i64; 12]> {
    let Some(route) = data
        .field
        .as_ref()
        .and_then(|f| f.lab.as_ref())
        .and_then(|l| l.legacy.as_ref())
    else {
        return vec![];
    };
    route
        .patrols
        .iter()
        .flat_map(|(&room, sites)| {
            sites.iter().map(move |p| {
                let foe = data.enemy(p.ty).unwrap();
                [
                    if p.sheet >= 1200 { 2 } else { 1 },
                    p.source as i64,
                    p.slot as i64,
                    room as i64,
                    p.at.0 as i64,
                    p.at.1 as i64,
                    p.ty as i64,
                    p.sheet as i64,
                    foe.hp,
                    foe.str_ as i64,
                    foe.exp,
                    i64::from(foe.drop_script != 0),
                ]
            })
        })
        .collect()
}
pub(super) fn remaining(s: &Story, id: usize, total: usize) -> usize {
    (0..total)
        .filter(|&slot| !eras::has(s, &receipt(id, slot)))
        .count()
}
fn active(s: &Story, p: &Patrol) -> bool {
    if p.sheet < 1200 {
        return true;
    }
    let (id, slot) = (p.source, p.slot);
    if scripted(id, slot) && eras::has(s, &receipt(id, slot)) {
        return false;
    }
    match (id, slot) {
        (38..=40, 0..=3) => remaining(s, id, 4) != 0,
        (38..=40, 4) => remaining(s, id, 4) == 0,
        (51 | 117, _) => !optional::recorded(s, 196) && !done(s, "ii.farewell"),
        (103, 5..=11) | (104 | 106, _) => !done(s, "ii.dino"),
        (138, 1..=3) => !eras::has(s, "ii.field.138"),
        (204, _) => !optional::recorded(s, 226),
        (209, 0..=2) => !done(s, "ii.imperfect"),
        (209, 7..=9) | (249, 9..=10) | (250, 3..=7) => done(s, "ii.imperfect"),
        (215, 2..=11) => done(s, "ii.track"),
        (229, 0..=2) => done(s, "ii.cliff"),
        (242, 2..=7) => done(s, "ii.trail"),
        (322, 0) => !eras::has(s, "ii.patrol.322.0"),
        (322, 1) => eras::has(s, "ii.field.322"),
        _ => true,
    }
}

fn actors(w: &World, area: i32) -> Option<&[Patrol]> {
    let route = w.data.field.as_ref()?.lab.as_ref()?.legacy.as_ref()?;
    route.patrols.get(&((area - 1) as usize)).map(Vec::as_slice)
}

pub(super) fn engaged(w: &World, room: usize) -> bool {
    actors(w, room as i32 + 1).is_some_and(|sites| {
        w.ents.iter().any(|e| {
            !e.removed && matches!(&e.body, Body::Enemy(foe) if sites.iter().any(|p| p.ty == foe.ty))
        })
    })
}

/// Source conditions select the group at load time. A rescue does not
/// erase nearby opponents, and a replacement waits for the next visit.
/// Reserve inactive slots in the existing per-visit mask. Nothing new
/// needs to be written to a campaign save.
pub(super) fn inactive_on_entry(w: &World, area: i32) -> u64 {
    actors(w, area)
        .unwrap_or_default()
        .iter()
        .filter(|p| !active(&w.story, p))
        .fold(0, |mask, p| mask | (1 << p.slot))
}

pub(super) fn defeated(w: &mut World, area: i32, obj: ObjRef) {
    let ObjRef::List(0xff, ty) = obj else { return };
    let Some(p) = actors(w, area)
        .and_then(|ps| ps.iter().find(|p| p.ty == ty as i32))
        .copied()
    else {
        return;
    };
    if p.sheet >= 1200 {
        forage::catch(&mut w.story, p.source, p.slot);
    }
    if p.sheet >= 1200 && (38..=40).contains(&p.source) && p.slot < 4 {
        // The source exit script discards a partial clear. Slots 0–15
        // track contact in II. Keep a separate per-visit defeat mask so
        // merely spotting a guard can never count as killing one.
        let contact = &mut w.field.as_mut().unwrap().legacy_contact;
        contact.encountered |= 1 << (16 + p.slot);
        if contact.encountered & (0xf << 16) == 0xf << 16 {
            let events = &mut w.story.ledger_mut().unwrap().events;
            events.extend((0..4).map(|slot| receipt(p.source, slot)));
        }
    } else if p.sheet >= 1200 && (p.source, p.slot) == (322, 0) {
        // This opponent guards the single strength pickup. The map's second
        // actor replaces it on the next visit only after collection.
        w.story.ledger_mut().unwrap().events.insert(receipt(322, 0));
    } else if p.sheet >= 1200 && scripted(p.source, p.slot) {
        w.story
            .ledger_mut()
            .unwrap()
            .events
            .insert(receipt(p.source, p.slot));
        if p.source == 49 && remaining(&w.story, 49, 3) == 0 {
            w.story
                .ledger_mut()
                .unwrap()
                .events
                .insert("ii.patrol.49.clear".into());
        }
    }
}

pub(super) fn approach(w: &mut World) {
    let Some(f) = w.field.as_ref() else { return };
    if f.area.world != WORLD
        || f.journey != Panel::Closed
        || w.story.flag(COMBAT)
        || w.story.flag(WON)
    {
        return;
    }
    let walking = w.input[0].held & (input::UP | input::DOWN | input::RIGHT | input::LEFT) != 0;
    // L + movement before contact avoids drawing a new patrol. This also
    // keeps the ordinary L tap available to switch skills during combat.
    if walking
        && w.input[0].held & input::L != 0
        && w.input[0].held & (input::A | input::B) == 0
        && w.data.sprite(1277).is_some()
    {
        w.input[0].pressed &= !input::L;
        return;
    }
    let Some(ps) = actors(w, f.area.area) else {
        return;
    };
    if w.ents
        .iter()
        .any(|e| !e.removed && matches!(e.body, Body::Enemy(_)))
    {
        return;
    }
    let Some(h) = hud(w) else { return };
    let (hx, hy) = h.hero;
    if hx.abs_diff(h.pad.0) <= 28 && hy.abs_diff(h.pad.1) <= 28 {
        return;
    }
    let Some(c) = w.col.as_ref() else { return };
    let Some(patrol) = ps
        .iter()
        .filter(|p| {
            if f.legacy_contact.encountered & (1 << p.slot) != 0 {
                return false;
            }
            let standard = matches!(p.ty, 470 | 471);
            if !standard && (!walking || h.at.is_some()) {
                return false;
            }
            let (x, y) = p.at;
            let (dx, dy) = (hx - x, hy - y);
            let range = if standard { 88 } else { 56 };
            (24 * 24..=range * range).contains(&(dx * dx + dy * dy))
                && c.test(Layer::Enemy, x, y, x + 16, y + 8)
                && (0..=32).all(|n| {
                    let tx = (x + 8 + n * dx / 32) >> 3;
                    let ty = (y + 4 + n * dy / 32) >> 3;
                    c.tile(Layer::Walk, tx, ty) && c.tile(Layer::Shot, tx, ty)
                })
        })
        .min_by_key(|p| (hx - p.at.0).pow(2) + (hy - p.at.1).pow(2))
        .copied()
    else {
        return;
    };
    let (x, y) = patrol.at;

    let object = ObjDef {
        // Runtime field enemies use this reference to retain their loot.
        at: ObjRef::List(0xff, patrol.ty as u16),
        cond: Cond::Always,
        kind: ObjKind::Enemy {
            ty: patrol.ty,
            x,
            y,
            sprite: patrol.sheet + crate::scene::SPRITE_BASE,
            on_defeat: None,
            behaviour: vec![],
        },
        rom: 0,
    };
    if crate::field::spawn_object(w, &object).is_some() {
        let field = w.field.as_mut().unwrap();
        field.legacy_contact.encountered |= 1 << patrol.slot;
        // Passage maps normally suppress both player attacks. This grants
        // input only for this visit, without entering a guided boss fight.
        // The next area load restores its own combat permission.
        field.combat = true;
    }
}
