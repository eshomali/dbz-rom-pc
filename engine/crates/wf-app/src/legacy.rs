//! Objective markers and the field travel menu use the same coordinates
//! and key state as the campaign, at the renderer's native pixel size.
use wf_core::{
    legacy::{self, Panel},
    world::World,
};
use wf_render::font::{draw_text, fill_rect, text_width};
const INK: u32 = 0xff091631;
const BLUE: u32 = 0xff173557;
const FOCUS: u32 = 0xff215178;
const GOLD: u32 = 0xffffd158;
const ICE: u32 = 0xff83eaff;
const PAPER: u32 = 0xfffffcf0;

pub(crate) fn draw(world: &World, fb: &mut [u32], w: usize, h: usize, vx: i32, vy: i32) {

    let (width, height) = (w as i32, h as i32);
    let block = |fb: &mut [u32], x, y, r, b, color| fill_rect(fb, w, h, x, y, r, b, color);
    let text = |fb: &mut [u32], x, y, s: &str, color| draw_text(fb, w, h, x, y, s, color);
    let frame = |fb: &mut [u32], x, y, r, b, accent| {
        block(fb, x + 2, y + 2, r, b, INK);
        block(fb, x, y, r, b, INK);
        block(fb, x + 1, y + 1, r - 2, 1, accent);
        block(fb, x + 1, y + 2, r - 2, b - 3, BLUE);
    };
    if legacy::third::at_gate(world) {
        let x = width / 2 - 108;
        frame(fb, x, height - 19, 216, 15, ICE);
        text(fb, x + 7, height - 15, "Backspace  Revisit Legacy I + II", PAPER);
        return;
    }
    let Some(info) = legacy::hud(world) else { return };
    let post = legacy::third::active(world);
    let accent = if info.side { ICE } else { GOLD };
    let (hx, hy) = (info.hero.0 + 7 - vx, info.hero.1 + 3 - vy);
    let top = if hy > height - 31 { 28 } else { height - 18 };
    if let Panel::Flight { row, choice } = info.panel {
        let options = legacy::flight(&world.story, info.room, row, choice, info.extended);
        let size = 43 + 17 * options.len() as i32;
        let (x, y) = (width / 2 - 110, (height - size) / 2);
        frame(fb, x, y, 220, size, ICE);
        text(fb, x + 9, y + 8, "FLIGHT", GOLD);
        let chapter = if post { "III  Revisit" } else { legacy::CHAPTERS[legacy::chapter(&world.story)] };
        text(fb, x + 211 - text_width(chapter), y + 8, chapter, ICE);
        for (i, entry) in options.iter().enumerate() {
            let line = y + 22 + i as i32 * 17;
            let active = i == row;
            block(fb, x + 5, line, 210, 16, if active { FOCUS } else { INK });
            if active {
                block(fb, x + 5, line, 3, 16, GOLD);
            }
            text(fb, x + 12, line + 4, entry.name, if active { GOLD } else { ICE });
            let value = if entry.count > 1 {
                format!("< {} >", entry.value)
            } else {
                entry.value.into()
            };
            text(
                fb,
                x + 209 - text_width(&value),
                line + 4,
                &value,
                if entry.count > 0 { PAPER } else { 0xff8a98ab },
            );
        }
        let footer = if row == 5 {
            format!("{} Z    X BUY    Z BACK", world.story.zenie)
        } else {
            "ARROWS  PICK    X  GO    Z  BACK".into()
        };
        text(fb, x + 10, y + size - 15, &footer, PAPER);
        return;
    }
    if info.panel == Panel::Talk {
        if let Some(goal) = info.goal {
            let x = width / 2 - 113;
            let y = if hy > height - 53 { 26 } else { height - 48 };
            let mut note = if y == 26 { y + 45 } else { y - 16 };
            if legacy::travel::can_walk_next(world, &info) {
                frame(fb, x, note, 226, 14, ICE);
                text(fb, x + 7, note + 4, "S+X  Finish here and walk", ICE);
                note += if y == 26 { 16 } else { -16 };
            }
            if let Some(award) = legacy::balance::training(goal.id) {
                use legacy::balance::Training;
                let bonus = match award {
                    Training::Team(xp) => format!("Team +{xp} XP each"),
                    Training::Personal(who, xp) => format!("{who:?} +{xp} XP"),
                };
                frame(fb, x, note, 226, 14, GOLD);
                text(fb, x + 7, note + 4, &bonus, GOLD);
                text(fb, x + 216 - text_width("ON FINISH"), note + 4, "ON FINISH", PAPER);
            }
            frame(fb, x, y, 226, 43, accent);
            text(fb, x + 7, y + 6, goal.label, accent);
            text(
                fb,
                x + 177,
                y + 6,
                if goal.level > 0 { "X FIGHT" } else { "X  NEXT" },
                ICE,
            );
            for (n, line) in goal.line.lines().enumerate() {
                text(fb, x + 7, y + 19 + n as i32 * 10, line, PAPER);
            }
        }
        return;
    }
    if info.won {
        if legacy::travel::can_walk_next(world, &info) {
            let note = if top == 28 { top + 16 } else { top - 16 };
            frame(fb, width / 2 - 80, note, 160, 14, ICE);
            text(fb, width / 2 - 72, note + 4, "S+X  Finish here and walk", ICE);
        }
        frame(fb, width / 2 - 80, top, 160, 14, GOLD);
        text(fb, width / 2 - 71, top + 4, "VICTORY    X  CONTINUE", GOLD);
        return;
    }
    if info.combat {
        if let Some(goal) = info.goal {
            let count = legacy::combat::stages(goal.id);
            if count > 1 {
                let round = legacy::combat::phase(&world.story) + 1;
                let label = format!("ROUND {round}/{count}");
                let x = width - text_width(&label) - 18;
                frame(fb, x, top, width - x - 5, 14, GOLD);
                text(fb, x + 6, top + 4, &label, PAPER);
            }
        }
        return;
    }
    let mut door = None;
    for marker in legacy::travel::markers(world, &info) {
        let (x, y) = (marker.at.0 + 8 - vx, marker.at.1 + 4 - vy);
        let color = if marker.locked { GOLD } else { ICE };
        if let Some(hint) = marker.hint {
            door = Some((hint, color));
            continue;
        }
        if x < 0 || x >= width || y < 0 || y >= height { continue; }
        let y = (y - 14).max(3);
        block(fb, x - 5, y - 2, 11, 12, INK);
        block(fb, x - 4, y - 1, 9, 10, color);
        block(fb, x - 2, y + 1, 5, 8, INK);
        if marker.locked {
            block(fb, x - 3, y + 4, 7, 4, GOLD);
            block(fb, x, y + 5, 1, 2, INK);
        } else {
            block(fb, x + 1, y + 4, 1, 2, PAPER);
        }
    }
    let (px, py) = (info.pad.0 + 7 - vx, info.pad.1 + 3 - vy);
    for dx in [-1, 1] {
        for dy in [-1, 1] {
            let (x, y) = (px + dx * 14, py + dy * 12);
            for (sz, c) in [(4, INK), (2, ICE)] {
                block(fb, x - 6 * dx.max(0), y - sz / 2, 7, sz, c);
                block(fb, x - sz / 2, y - 6 * dy.max(0), sz, 7, c);
            }
        }
    }
    let on_pad = hx.abs_diff(px) <= 15 && hy.abs_diff(py) <= 15;
    if !on_pad && !legacy::travel::passage(info.room) {
        block(fb, px - 14, py + 15, 28, 11, INK);
        text(fb, px - 11, py + 17, "SAVE", ICE);
    }
    let mut hint = if on_pad { "X SAVE" } else { "FLIGHT" };
    let mut bearing = String::new();
    if let Some((tx, ty)) = info.at {
        let (x, y) = (tx + 7 - vx, ty + 4 - vy);
        let npc = info.goal.is_some_and(|g| g.icon != 0);
        let up = if npc { 36 } else { 12 };
        if x >= 5 && x < width - 5 && y >= up && y < height {
            let tip = y - up + ((world.frame / 16) % 2) as i32;
            for n in 0..6 {
                block(fb, x - 6 + n, tip + n, 13 - 2 * n, 1, INK);
                if n > 0 {
                    block(fb, x - 5 + n, tip + n, 11 - 2 * n, 1, accent)
                }
            }
            if !npc {
                for n in -5i32..=5 {
                    let r = 5 - n.abs();
                    block(fb, x - r - 1, y + n, 2 * r + 3, 1, INK);
                    block(fb, x - r, y + n, 2 * r + 1, 1, if n < 0 { PAPER } else { GOLD });
                }
            }
        }
        if info.near {
            hint = "X ACT"
        } else if !on_pad {
            if y < hy - 18 {
                bearing.push('N')
            } else if y > hy + 18 {
                bearing.push('S')
            }
            if x < hx - 18 {
                bearing.push('W')
            } else if x > hx + 18 {
                bearing.push('E')
            }
            let distance = (x - hx).abs().max((y - hy).abs());
            bearing = format!("{bearing} {distance}");
            hint = &bearing;
        }
    }
    let x = width / 2 - 114;
    if let Some((hint, color)) = door {
        let y = if top == 28 { top + 16 } else { top - 16 };
        let size = (text_width(&hint) + 14).min(228);
        let left = (width - size) / 2;
        frame(fb, left, y, size, 14, color);
        text(fb, left + 7, y + 4, &hint, color);
    }
    frame(fb, x, top, 228, 14, accent);
    let end = if post { "Backspace  Side trips" } else if info.extended {
        "Backspace  Continue II"
    } else {
        "II  Training reached"
    };
    let label = info.goal.map_or(end, |q| q.label);
    text(fb, x + 6, top + 4, label, PAPER);
    text(
        fb,
        x + 222 - text_width(hint),
        top + 4,
        hint,
        if info.near { GOLD } else { ICE },
    );
}
