//! Two reviewed, unconditional field encounters. Keep these separate from
//! the quest actors and don't consume RNG on an ordinary flight through.
use super::*;
use crate::fieldcontent::{Cond, ObjDef, ObjKind};
use crate::world::Layer;

struct Patrol {
    room: usize,
    at: (i32, i32),
    ty: i32,
    sheet: i32,
}

// ALGE 28.1, actor 41. ALFE 129.5, class 17, actor 146. The latter is
// a connector whose source table is outside the guided save fingerprint.
const TEMPLE: Patrol = Patrol { room: 28, at: (208, 512), ty: 470, sheet: 1041 };
const ROAD: Patrol = Patrol { room: travel::PASSAGES + 129, at: (200, 200), ty: 471, sheet: 1346 };

pub(super) fn install(data: &mut GameData, pack: &crate::lab::Campaign, extended: bool) -> Result<(), String> {
    for patrol in [TEMPLE, ROAD] {
        if data.sprite(patrol.sheet).is_none() {
            continue;
        }
        if patrol.ty == TEMPLE.ty {
            let actor = &pack.source[patrol.room]["actors"][1];
            if actor["kind"] != 2 || actor["condition"] != 0 || actor["sprite"] != 41
                || actor["at"] != serde_json::json!(patrol.at) {
                continue;
            }
        } else if !extended || pack.source.last().is_none_or(|s| s.get("travel").is_none()) {
            continue;
        }
        if data.enemy(patrol.ty).is_some() {
            return Err("Encounter type collision".into());
        }
        // Retain the stock melee controller, hit response and normal drop
        // script. Neither the boss reward schedule nor victory flags apply.
        let mut foe = data.enemy(15).ok_or("Missing melee opponent")?.clone();
        foe.anim_as = Some(foe.ty);
        foe.ty = patrol.ty;
        foe.name = if patrol.ty == TEMPLE.ty { "Temple guard" } else { "Road patrol" }.into();
        foe.sprite = Some(patrol.sheet);
        foe.gfx = Some(patrol.sheet + crate::scene::SPRITE_BASE);
        foe.hp = 38;
        foe.str_ = 4;
        foe.pow = 2;
        foe.end = 2;
        foe.exp = 20;
        data.enemies.push(foe);
    }
    Ok(())
}

pub(super) fn approach(w: &mut World) {
    let Some(f) = w.field.as_ref() else { return };
    if f.area.world != WORLD || f.legacy_contact.encountered || f.journey != Panel::Closed {
        return;
    }
    let patrol = match f.area.area - 1 {
        room if room == TEMPLE.room as i32 => TEMPLE,
        room if room == ROAD.room as i32 => ROAD,
        _ => return,
    };
    if w.story.flag(COMBAT) || w.story.flag(WON) || w.data.enemy(patrol.ty).is_none() {
        return;
    }
    let Some(i) = w.player_idx(0) else { return };
    let p = w.pl_ref(i);
    let (x, y) = patrol.at;
    let (dx, dy) = (p.a.px() - x, p.a.py() - y);
    // Never materialize over the hero or on the other side of a wall.
    // Both selected sites are over 160 px from any pad, exit or objective.
    if p.dead || !(24 * 24..=88 * 88).contains(&(dx * dx + dy * dy)) {
        return;
    }
    let Some(c) = w.col.as_ref() else { return };
    if !c.test(Layer::Enemy, x, y, x + 16, y + 8)
        || !(0..=32).all(|n| {
            let tx = (x + 8 + n * dx / 32) >> 3;
            let ty = (y + 4 + n * dy / 32) >> 3;
            c.tile(Layer::Walk, tx, ty) && c.tile(Layer::Shot, tx, ty)
        })
    {
        return;
    }
    let object = ObjDef {
        // Runtime field enemies use this reference to retain their loot.
        at: ObjRef::List(0xff, patrol.ty as u16),
        cond: Cond::Always,
        kind: ObjKind::Enemy {
            ty: patrol.ty, x, y, sprite: patrol.sheet + crate::scene::SPRITE_BASE,
            on_defeat: None, behaviour: vec![],
        },
        rom: 0,
    };
    if crate::field::spawn_object(w, &object).is_some() {
        let field = w.field.as_mut().unwrap();
        field.legacy_contact.encountered = true;
        // Passage maps normally suppress both player attacks. This grants
        // input only for this visit, without entering a guided boss fight.
        // The next area load restores its own combat permission.
        field.combat = true;
    }
}
