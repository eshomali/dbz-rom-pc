//! The defeated No. 17 flees across the water. The source placement in 297
//! has no fight or save point. Keep NEXT set until the island crossing ends.
use super::*;
use crate::{field, input, legacy::Panel, player};

pub const ROOM: usize = super::super::travel::PASSAGES + 297;
pub const READY: u16 = 216;
const TAKEOFF: u16 = READY + 1;
const ARRIVAL: u16 = TAKEOFF + 180;

pub(super) fn crossing(w: &mut World) -> bool {
    let Some(f) = w.field.as_ref() else { return false };
    if f.area.area == second::room(296) as i32 + 1 {
        // Older installations which have only the guided rooms can still proceed.
        if w.data.field.as_ref().unwrap().area(super::super::WORLD, ROOM as i32 + 1).is_none() {
            return false;
        }
        w.input[0] = Default::default();
        fade(w, Change::Round, ROOM, (328, 88));
        return true;
    }
    if f.area.area != ROOM as i32 + 1 { return false }
    let Panel::Island { mut tick } = f.journey else { return true };
    let keys = w.input[0];
    w.input[0] = Default::default();
    let i = w.player_idx(0).unwrap();
    if tick == READY {
        // Only the island is walkable. Keep the far edge reachable from any
        // part of it and never let an acknowledgement held through the pan launch.
        let p = w.pl(i);
        let (dx, dy) = (
            i32::from(keys.held & input::RIGHT != 0) - i32::from(keys.held & input::LEFT != 0),
            i32::from(keys.held & input::DOWN != 0) - i32::from(keys.held & input::UP != 0),
        );
        p.a.x = (p.a.x + (dx << 8)).clamp(312 << 8, 344 << 8);
        p.a.y = (p.a.y + (dy << 8)).clamp(76 << 8, 100 << 8);
        if dx != 0 || dy != 0 {
            p.a.facing = if dx < 0 { 2 } else if dx > 0 { 3 } else { u8::from(dy < 0) };
        }
        if keys.pressed & input::A == 0 {
            return true;
        }
        w.pl(i).a.facing = 3;
        player::hold_pose(w, i, 3, 0);
    } else if tick < READY {
        if tick == 0 {
            player::hold_pose(w, i, 1, 0);
            w.pl(i).a.facing = 2;
        }
        if tick < 150 {
            field::snap_camera(w, 0, 264, 132);
        }
    } else if tick < ARRIVAL {
        // Advance the actor, letting the normal follow camera ease behind it.
        let p = w.pl(i);
        p.a.x += 2 << 8;
        p.a.y += 2 << 8;
        p.ap.frame = i32::from((tick / 7) % 2);
    } else {
        return false;
    }
    tick += 1;
    w.field.as_mut().unwrap().journey = Panel::Island { tick };
    true
}

pub(crate) fn draw(w: &World, out: &mut wf_view::RenderView) {
    use wf_view::{FrameSel, SpriteDraw, SpriteEffect};
    let Some(Panel::Island { tick }) = w.field.as_ref().map(|f| f.journey) else { return };
    // No enemy entity here. These actors deliberately have no hurt box,
    // defeat callback or XP. A missing optional witness never borrows a body.
    for (key, sheet, alt, x, y, start, end, slope) in [
        (0, 1209, 709, 292, 176, 48, 102, 118),
        (1, 1211, 7, 200, 152, 104, 207, 75),
        (2, 1208, 708, 224, 176, 104, 180, 118),
    ] {
        if tick >= end { continue }
        let Some(sp) = w.data.sprite(sheet).or_else(|| w.data.sprite(alt)) else { continue };
        let t = i32::from(tick.saturating_sub(start));
        let dir = if t > 0 { 3 } else { 1 };
        let Some(poses) = sp.anim_raw(if t > 0 { 2 } else { 1 }).or_else(|| sp.anim_raw(1)) else { continue };
        let frames = poses.steps(dir);
        if frames.is_empty() { continue }
        let pose = &frames[(t as usize / 7) % frames.len()];
        out.sprites.push(SpriteDraw {
            entity: u32::MAX - 60 - key, sheet: format!("sprites/{}", sp.id),
            frame: FrameSel::Frame { index: pose.frame, flip: pose.flip },
            x: x - 8 + t * 2, y: y + t * slope / 100 - (t * 2).min(9),
            priority: 3, mirror: false, effect: SpriteEffect::None,
        });
    }
}
