//! Objective markers and the field travel menu use the same coordinates
//! and key state as the campaign, at the renderer's native pixel size.
use wf_core::{
    legacy::{self, optional, Panel},
    world::World,
};
use wf_render::font::{draw_text, fill_rect, text_width};
const INK: u32 = 0xff091631;
const BLUE: u32 = 0xff173557;
const FOCUS: u32 = 0xff215178;
const GOLD: u32 = 0xffffd158;
const ICE: u32 = 0xff83eaff;
const PAPER: u32 = 0xfffffcf0;

// Keep the hint beside its objective. Slide it off the actor's head
// where the same row has enough room, without covering the player.
fn hint_left(width: i32, size: i32, y: i32, hero: (i32, i32), target: Option<(i32, i32)>) -> i32 {
    let center = (width - size) / 2;
    let clear = |x: i32, (u, v): (i32, i32)| {
        y > v + 7 || y + 16 <= v - 32 || x > u + 11 || x + size + 2 <= u - 11
    };
    [center, 4, width - size - 6].into_iter()
        .find(|&x| clear(x, hero) && target.is_none_or(|at| clear(x, at)))
        .unwrap_or(center)
}

fn overlaps_actor(x: i32, y: i32, (u, v): (i32, i32)) -> bool {
    x + 5 >= u - 11 && x - 5 <= u + 11 && y + 9 >= v - 30 && y - 2 <= v + 7
}

#[test]
fn guided_passage_icon_yields_to_the_north_hut_child() {
    assert!(overlaps_actor(120, 142, (119, 148)));
    assert!(!overlaps_actor(136, 142, (119, 148)));
    assert!(!overlaps_actor(120, 108, (119, 148)));
}

#[test]
fn guided_passage_hint_clears_wolf() {
    let size = text_width("S+X  Go  Passage 313") + 14;
    let hero = (119, 131);
    assert_eq!(hint_left(240, size, 44, hero, Some((151, 76))), 4);
    assert_eq!(hint_left(240, size, 44, hero, None), (240 - size) / 2);
    assert_eq!(hint_left(320, size, 44, hero, Some((112, 76))), 320 - size - 6);
}

pub(crate) fn draw(world: &World, ring: Option<&World>, renderer: &mut wf_render::Renderer, packs: &wf_content::Packs, vx: i32, vy: i32) {
    let (fb, w, h) = (&mut renderer.fb[..], renderer.w, renderer.h);
    let (width, height) = (w as i32, h as i32);
    let block = |fb: &mut [u32], x, y, r, b, color| fill_rect(fb, w, h, x, y, r, b, color);
    let text = |fb: &mut [u32], x, y, s: &str, color| draw_text(fb, w, h, x, y, s, color);
    let frame = |fb: &mut [u32], x, y, r, b, accent| {
        block(fb, x + 2, y + 2, r, b, INK);
        block(fb, x, y, r, b, INK);
        block(fb, x + 1, y + 1, r - 2, 1, accent);
        block(fb, x + 1, y + 2, r - 2, b - 3, BLUE);
    };
    if crate::story::chamber_exit(world) {
        let x = width / 2 - 112;
        frame(fb, x, 33, 224, 25, GOLD);
        text(fb, x + 6, 38, "Leaving closes this route.", GOLD);
        text(fb, x + 6, 48, "Super Gloves in the west chest.", PAPER);
        return;
    }
    if legacy::third::at_gate(world) {
        let x = width / 2 - 108;
        frame(fb, x, height - 19, 216, 15, ICE);
        text(fb, x + 7, height - 15, "Backspace  Revisit Legacy I + II", PAPER);
        return;
    }
    let Some(info) = legacy::hud(world) else { return };
    if let (Some(fight), Panel::Ring { id }) = (ring, info.panel) {
        use crate::story::ring::{name, tell, LIMIT};
        let (x, y) = (width / 2 - 112, height - 22);
        let hint = "X HIT   Z BLAST   S GUARD   BACKSPACE EXIT";
        let wide = text_width(hint);
        let hint = if wide <= width - 16 { hint } else { "X HIT  Z KI  S GUARD  BACKSPACE EXIT" };
        let left = (width - text_width(hint)) / 2;
        frame(fb, left - 5, 3, text_width(hint) + 10, 16, ICE);
        text(fb, left, 8, hint, PAPER);
        let player = |i| fight.pl_ref(fight.player_idx(i).unwrap());
        let warn = tell(id, fight.frame);
        frame(fb, x, y, 224, 22, if warn { GOLD } else { ICE });
        let who = if id >= 400 { "Hercule" } else { "Gohan" };
        text(fb, x + 5, y + 4, who, ICE);
        let right = name(id);
        text(fb, x + 219 - text_width(right), y + 4, right, GOLD);
        let clock = format!("{:02}", LIMIT.saturating_sub(fight.frame).div_ceil(60));
        text(fb, x + 106, y + 5, &clock, PAPER);
        for i in 0..2 {
            let rec = &player(i).rec;
            let bar = 90 * rec.hp.max(0) / rec.max_hp.max(1);
            let at = if i == 0 { x + 5 } else { x + 129 };
            block(fb, at, y + 14, 90, 3, INK);
            block(fb, at + if i == 0 { 0 } else { 90 - bar }, y + 14, bar, 3, if i == 0 { ICE } else { GOLD });
            let ki = 90 * rec.ep.clamp(0, rec.max_ep.max(1)) / rec.max_ep.max(1);
            block(fb, at + if i == 0 { 0 } else { 90 - ki }, y + 18, ki, 2, PAPER);
        }
        if warn {
            text(fb, x + 132, y + 4, "!", GOLD);
        }
        return;
    }
    let post = legacy::third::active(world);
    let accent = if info.side { ICE } else { GOLD };
    let (hx, hy) = (info.hero.0 + 7 - vx, info.hero.1 + 3 - vy);
    let top = if hy > height - 31 { 28 } else { height - 18 };
    if let Panel::GuestMap { index } = info.panel {
        let routes = legacy::excursion::destinations(&world.story);
        let (x, y) = (width / 2 - 109, height / 2 - 70);
        frame(fb, x, y, 218, 140, ICE);
        let title = format!("Hercule Lv {}    {}/{}", optional::guest_level(&world.story), index+1, routes.len());
        text(fb, x+10, y+9, &title, GOLD);
        for (i, &(_, label)) in routes.iter().enumerate().skip(index/5*5).take(5) {
            let line = y + 27 + (i%5) as i32 * 15;
            if i == index { block(fb, x+7, line-3, 204, 14, FOCUS); }
            text(fb, x+14, line, label, if i == index { GOLD } else { PAPER });
        }
        text(fb, x+10, y+106, "UP/DN Pick    LT/RT Skip 5", ICE);
        text(fb, x+10, y+122, "X  Fly      Z  Return to party", PAPER);
        return;
    }
    if info.panel == Panel::Guest {
        let mut hint = None;
        for m in legacy::travel::markers(world, &info) {
            let color = if m.locked { GOLD } else { ICE };
            let (x,y) = (m.at.0+8-vx, m.at.1-vy-8);
            if m.hint.is_some() { hint = m.hint; }
            else if x>=3 && x<width-3 && y>=3 && y<height-3 {
                block(fb, x-3,y-3,7,7,INK);
                block(fb, x-2,y-2,5,5,color);
            }
        }
        let level = optional::guest_level(&world.story);
        let y = if hy < height-46 {height-40} else {5};
        let x = width/2-113;
        frame(fb,x,y,226,36,GOLD);
        text(fb,x+7,y+6,&format!("Hercule Lv {level}    Map BKSP    Z Exit"),PAPER);
        let prompt = if world.story.ledger().is_some_and(|l| l.rewards.contains("optional.196")) {
            "X  Use a nearby exit"
        } else if level==50 { "S+X  City finale" } else { "S+X  Next bout" };
        text(fb,x+7,y+21,hint.as_deref().unwrap_or(prompt),ICE);
        return;
    }
    for c in legacy::contacts::visible(world, &info) {
        if c.id == 4 {
            let (x, y) = (c.at.0 + 7 - vx, c.at.1 - vy - 14);
            if x < 6 || x >= width - 6 || y < 7 || y >= height - 7 { continue; }
            block(fb, x - 6, y - 7, 12, 14, INK);
            block(fb, x - 5, y - 6, 10, 12, 0xff2778ae);
            block(fb, x - 4, y - 6, 1, 12, ICE);
            block(fb, x - 2, y - 4, 6, 2, GOLD);
            block(fb, x - 3, y + 4, 8, 2, PAPER);
        } else if matches!(c.id, 302 | 303 | 305 | 306) {
            let (x,y) = (c.at.0+7-vx,c.at.1-vy-14);
            if x<8 || x>=width-8 || y<8 || y>=height-8 {continue}
            block(fb,x-8,y-6,16,6,INK);
            block(fb,x-7,y-5,14,4,GOLD);
            block(fb,x-6,y-4,12,2,INK);
            block(fb,x-5,y-7,10,7,GOLD);
            block(fb,x-3,y-6,2,4,PAPER);
            block(fb,x-3,y,6,2,GOLD);
            block(fb,x-1,y+2,2,3,GOLD);
            block(fb,x-4,y+5,8,2,GOLD);
        }
    }
    if let Panel::Contact { index } = info.panel {
        let item = optional::outing(&world.story, 600 + index);
        let (x,y) = (width/2-111, if hy<=height-58 {height-53} else {28});
        frame(fb,x,y,222,48,GOLD);
        text(fb,x+8,y+6,item.title,GOLD);
        text(fb,x+146,y+6,"X OK   Z BACK",ICE);
        for (i,line) in item.result.lines().enumerate() {
            text(fb,x+8,y+21+10*i as i32,line,PAPER);
        }
        return;
    }
    if let Panel::Satchel { choice, note } = info.panel {
        use legacy::forage::{nearby, stock, Note};
        let (x, y) = (width / 2 - 110, (height - 132) / 2);
        let (herbs, beans) = stock(&world.story);
        let mut rows: Vec<_> = nearby(world, &info).iter()
            .map(|p| (p.index + 2, format!("Take  {}", p.name()))).collect();
        if legacy::forage::at_tower(&info) {
            rows.push((legacy::forage::TRADE, "Trade 3 fish for a Senzu".into()));
        }
        rows.push((0, format!("Use herb     {herbs}/6   +25% HP")));
        rows.push((1, format!("Use Senzu    {beans}/3   Full HP")));
        let active = rows.iter().position(|r| r.0 == choice).unwrap_or(0);
        let first = active.saturating_sub(1).min(rows.len().saturating_sub(4));
        frame(fb, x, y, 220, 132, GOLD);
        let label = if info.room >= 42 { format!("SATCHEL   Fish {}/3", legacy::forage::fish(&world.story)) }
            else { "FIELD SATCHEL".into() };
        text(fb, x + 10, y + 9, &label, GOLD);
        let page = format!("{}/{}", active + 1, rows.len());
        text(fb, x + 209 - text_width(&page), y + 9, &page, ICE);
        if let Some(i) = world.player_idx(0) {
            let rec = &world.pl_ref(i).rec;
            let vitals = format!("HP {}/{}    EP {}/{}", rec.hp, rec.max_hp, rec.ep, rec.max_ep);
            text(fb, x + 10, y + 22, &vitals, PAPER);
        }
        for (n, (_, label)) in rows.iter().enumerate().skip(first).take(4) {
            let top = y + 35 + (n - first) as i32 * 15;
            if active == n { block(fb, x + 6, top, 208, 14, FOCUS); }
            text(fb, x + 12, top + 4, label, if n == active { GOLD } else { PAPER });
        }
        let msg = match note {
            Note::Traded => "Korin gave you a Senzu Bean",
            Note::NeedFish => "Bring Korin three fish",
            Note::Ready if legacy::forage::at_tower(&info) => "Korin is ready to trade",
            Note::Ready if info.room >= 42 => "Take three fish to Korin Tower",
            Note::Ready if rows.len() > 2 => "Supplies within reach",
            Note::Ready => "No pickups in reach",
            Note::Taken => "Added to your satchel",
            Note::Recharged => "Flight orb collected",
            Note::Full => "Stack full. Item left here.",
            Note::Healed => "HP restored",
            Note::Healthy => "Already at full health",
            Note::Empty => "No supplies of this type",
            Note::Moved => "Choose another item",
        };
        text(fb, x + 10, y + 99, msg, ICE);
        text(fb, x + 10, y + 116, "UP/DN   X CONFIRM   Z CLOSE", PAPER);
        return;
    }
    if let Panel::Flight { row, choice } = info.panel {
        let options = legacy::flight(&world.story, info.room, row, choice, info.extended);
        let spacing = (117 / options.len() as i32).min(17);
        let line_height = spacing.min(16);
        let size = 43 + spacing * options.len() as i32;
        let (x, y) = (width / 2 - 110, (height - size) / 2);
        frame(fb, x, y, 220, size, ICE);
        text(fb, x + 9, y + 8, "FLIGHT", GOLD);
        let chapter = if post { "III  Revisit" } else { legacy::CHAPTERS[legacy::chapter(&world.story)] };
        text(fb, x + 211 - text_width(chapter), y + 8, chapter, ICE);
        for (i, entry) in options.iter().enumerate() {
            let line = y + 22 + i as i32 * spacing;
            let active = i == row;
            block(fb, x + 5, line, 210, line_height, if active { FOCUS } else { INK });
            if active {
                block(fb, x + 5, line, 3, line_height, GOLD);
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
        let footer = if options[row].name == "Gear" {
            format!("{} Z    X EQUIP    Z BACK", world.story.zenie)
        } else if legacy::encounters::recap(world).is_some() {
            // Keep all four controls inside the 200-pixel footer at 1x.
            "ARROWS  X GO  A SCENES  Z BACK".into()
        } else if options[row].name == "Shop" {
            format!("{} Z    X BUY    Z BACK", world.story.zenie)
        } else {
            "ARROWS  PICK    X  GO    Z  BACK".into()
        };
        text(fb, x + 10, y + size - 15, &footer, PAPER);
        return;
    }
    if let Panel::Journal { page, index } = info.panel {
        let (x, y) = (width / 2 - 111, height / 2 - 73);
        let item = optional::journal(&world.story, page, index);
        frame(fb, x, y, 222, 145, GOLD);
        text(fb, x + 10, y + 9, "JOURNAL", GOLD);
        text(fb, x + 211 - text_width(&item.progress), y + 9, &item.progress, ICE);
        block(fb, x + 5, y + 22, 212, 16, FOCUS);
        let tab = format!("<  {}  >", optional::PAGES[page]);
        text(fb, width / 2 - text_width(&tab) / 2, y + 26, &tab, PAPER);
        for i in 0..3 {
            let idx = (index + item.count + i - 1) % item.count;
            let stop = optional::journal(&world.story, page, idx);
            let active = i == 1;
            let line = y + 41 + i as i32 * 17;
            block(fb, x + 5, line, 212, 16, if active { FOCUS } else { INK });
            let color = match stop.locked {
                Some("Complete") => ICE,
                Some(_) => 0xff9bacbf,
                None if active => GOLD,
                _ => PAPER,
            };
            if active { block(fb, x + 5, line, 3, 16, GOLD); }
            let mark = if stop.locked == Some("Complete") { "OK".into() } else { format!("{:02}", idx + 1) };
            text(fb, x + 12, line + 4, &mark, color);
            text(fb, x + 34, line + 4, stop.title, color);
        }
        let hint = item.locked.map_or_else(|| format!("X  Travel to area {:03}", item.map), str::to_owned);
        text(fb, x + 10, y + 99, &hint, GOLD);
        let counter = format!("{}/{}", index + 1, item.count);
        text(fb, x + 211 - text_width(&counter), y + 99, &counter, ICE);
        block(fb, x + 8, y + 117, 206, 1, FOCUS);
        let help = if page == 3 && legacy::excursion::available(&world.story) {
            "S+X  Explore as Hercule    Z BACK"
        } else { "LT/RT PAGE   UP/DN PICK   Z BACK" };
        text(fb, x + 10, y + 127, help, PAPER);
        return;
    }
    if optional::is_field(info.room) {
        use wf_core::input::{UP, DOWN, LEFT, RIGHT};
        let item = optional::outing(&world.story, info.room);
        let x = width / 2 - 111;
        let guest = optional::guest(info.room);
        let y = if hy <= height - 58 { height - 53 } else if guest { 40 } else { 28 };
        if guest {
            // The portrait and level belong to the circuit, even when the
            // leader behind it is a high-level fighter on a III revisit.
            frame(fb, 28, 10, text_width(&item.progress) + 23, 20, GOLD);
            text(fb, 43, 16, &item.progress, PAPER);
        }
        if let Panel::Finale { page } = info.panel {
            let (speaker, line) = optional::FINALE[page];
            frame(fb, x, y, 222, 48, GOLD);
            text(fb, x + 8, y + 6, speaker, GOLD);
            text(fb, x + 166, y + 6, "X  NEXT", ICE);
            for (n, row) in line.lines().enumerate() {
                text(fb, x + 8, y + 21 + n as i32 * 10, row, PAPER);
            }
        } else if info.panel == Panel::Retry {
            frame(fb, x, y, 222, 48, ICE);
            text(fb, x + 8, y + 7, "Round lost", GOLD);
            text(fb, x + 8, y + 24, "X  Retry         Z  Leave ring", PAPER);
        } else if let Panel::Allocate { slot } = info.panel {
            frame(fb, x, y, 222, 48, GOLD);
            text(fb, x + 8, y + 6, item.title, GOLD);
            text(fb, x + 170, y + 6, "X  USE", ICE);
            let details = legacy::collect::preview(&world.story, item.id, slot);
            for (n, line) in details.lines().enumerate() {
                text(fb, x + 8, y + 21 + n as i32 * 10, line, PAPER);
            }
        } else if info.panel == Panel::Found {
            frame(fb, x, y, 222, 48, GOLD);
            text(fb, x + 8, y + 6, item.title, GOLD);
            text(fb, x + 161, y + 6, "X  FINISH", ICE);
            for (n, line) in item.result.lines().enumerate() {
                text(fb, x + 8, y + 21 + n as i32 * 10, line, PAPER);
            }
        } else if let Panel::Drill { step, since } = info.panel {
            frame(fb, x, y, 222, 48, ICE);
            text(fb, x + 8, y + 6, item.title, GOLD);
            text(fb, x + 165, y + 6, "Z  STOP", ICE);
            for (i, &key) in optional::sequence(item.id).iter().enumerate() {
                let label = match key { UP => "UP", DOWN => "DN", LEFT => "LT", RIGHT => "RT", _ => "X" };
                let pos = x + 8 + i as i32 * 30;
                block(fb, pos, y + 19, 26, 15, if i == step { GOLD } else { INK });
                text(fb, pos + 7, y + 23, label, if i < step { ICE } else if i == step { INK } else { PAPER });
            }
            let left = optional::BEAT.saturating_sub(world.frame.wrapping_sub(since));
            block(fb, x + 8, y + 39, (206 * left / optional::BEAT) as i32, 3, ICE);
        } else {
            let (ax, ay) = info.at.unwrap();
            let (mx, my) = (ax + 7 - vx, (ay - vy - 14).max(9));
            if !legacy::contacts::physical(item.id) && !matches!(item.id, 244..=271 | 190 | 1190) {
                for (i, r) in [3, 5, 6, 6, 6, 6, 5, 3].iter().enumerate() {
                    block(fb, mx - r, my - 8 + i as i32 * 2, r * 2, 2, INK);
                    block(fb, mx - r + 1, my - 8 + i as i32 * 2, r * 2 - 2, 2, if i < 4 { GOLD } else { PAPER });
                }
                block(fb, mx - 5, my - 1, 10, 2, INK);
            }
            let note = if !info.near { "Move closer" }
                else if legacy::contacts::talk(item.id) { "X  Talk" }
                else if legacy::contacts::physical(item.id) { "X  Take" }
                else if item.bout { "X Fight   A+X Practice" }
                else if optional::sequence(item.id).is_empty() { "X  Inspect" } else { "X  Start drill" };
            frame(fb, x, y + 13, 222, 35, ICE);
            let label = if item.bout { crate::story::ring::name(item.id) } else { item.title };
            text(fb, x + 8, y + 19, label, GOLD);
            if !guest && text_width(item.title) + text_width(&item.progress) < 202 {
                text(fb, x + 213 - text_width(&item.progress), y + 19, &item.progress, ICE);
            }
            text(fb, x + 8, y + 33, note, PAPER);
            text(fb, x + 154, y + 33, "Z  CANCEL", PAPER);
        }
        if guest {
            if let Some(face) = optional::guest_portrait(world) {
                renderer.draw_half_portrait(packs, face, 5, 4);
            }
        }
        return;
    }
    let reader = match info.panel {
        Panel::Dialogue { step, complete, page } => Some((complete, page, legacy::encounters::dialogue(world, step, complete, page))),
        Panel::Piece { choice, page } => Some((false, page, legacy::encounters::piece(world, choice, page))),
        _ => None,
    };
    if let Some((complete, page, line)) = reader {
        if let Some((label, line, pages)) = line {
            let x = width / 2 - 113;
            let y = if hy > height - 67 { 25 } else { height - 64 };
            frame(fb, x, y, 226, 61, accent);
            text(fb, x + 7, y + 6, label, GOLD);
            text(fb, x + 175, y + 6, &format!("{}/{}", page + 1, pages), ICE);
            for (i, row) in line.lines().enumerate() {
                text(fb, x + 7, y + 18 + 10 * i as i32, row, PAPER);
            }
            let help = if complete { "< > SCENE    X NEXT    Z BACK" } else { "X NEXT    Z BACK" };
            text(fb, x + 7, y + 49, help, ICE);
        }
        return;
    }
    if let Panel::Meeting { n, page } = info.panel {
        if let Some((name, line, pages)) = legacy::encounters::page(world, n, page) {
            let x = width / 2 - 113;
            let y = if hy > height - 60 { 25 } else { height - 57 };
            frame(fb, x, y, 226, 53, accent);
            text(fb, x + 7, y + 6, &format!("{name}  {}/{}", page + 1, pages), GOLD);
            text(fb, x + 126, y + 6, if page + 1 == pages { "X CLAIM  Z BACK" } else { "X NEXT   Z BACK" }, ICE);
            for (i, row) in line.lines().enumerate() {
                text(fb, x + 7, y + 19 + 10 * i as i32, row, PAPER);
            }
        }
        return;
    }
    if let Panel::Flare { since } = info.panel {
        let x = width / 2 - 49;
        frame(fb, x, 26, 98, 19, GOLD);
        text(fb, x + 15, 31, "SOLAR FLARE", GOLD);
        block(fb, x + 4, 41, 2 * 45_u32.saturating_sub(world.frame.wrapping_sub(since)) as i32, 2, PAPER);
        return;
    }
    if let Panel::Inspect { page, .. } = info.panel {
        if let Some(note) = legacy::travel::reading(world, &info) {
            let x = width / 2 - 113;
            let y = if hy > height - 56 { 26 } else { height - 51 };
            frame(fb, x, y, 226, 46, accent);
            let title = format!("{}  {}/{}", note.heading, page + 1, note.pages);
            text(fb, x + 7, y + 6, &title, GOLD);
            text(fb, x + 126, y + 6, if page + 1 == note.pages { "X CLOSE  Z BACK" } else { "X NEXT   Z BACK" }, ICE);
            for (i, line) in note.text.lines().enumerate() {
                text(fb, x + 7, y + 20 + 10 * i as i32, line, PAPER);
            }
        }
        return;
    }
    if let Panel::Deliver { choice } = info.panel {
        if let Some(goal) = info.goal {
            let list = legacy::delivery::list(&world.story, goal.id);
            let (x, y) = (width / 2 - 110, (height - 98) / 2);
            frame(fb, x, y, 220, 98, accent);
            text(fb, x + 9, y + 8, goal.label, GOLD);
            for (i, (piece, paid)) in list.iter().enumerate() {
                let row = y + 24 + i as i32 * 17;
                if i == choice { block(fb, x + 5, row, 210, 15, FOCUS); }
                text(fb, x + 10, row + 4, piece, if *paid { ICE } else { PAPER });
                if *paid { text(fb, x + 182, row + 4, "DONE", ICE); }
            }
            let help = if legacy::encounters::piece(world, choice, 0).is_some() {
                "< > PICK  A READ  X GIVE  Z LATER"
            } else { "< > PICK    X GIVE    Z LATER" };
            text(fb, x + 9, y + 83, help, ICE);
        }
        return;
    }
    if info.panel == Panel::Talk {
        if let Some(goal) = info.goal {
            let x = width / 2 - 113;
            let y = if hy > height - 53 { 26 } else { height - 48 };
            let mut note = if y == 26 { y + 45 } else { y - 16 };
            let pieces = legacy::delivery::list(&world.story, goal.id);
            let partial = pieces.iter().any(|p| p.1);
            if !pieces.is_empty() {
                frame(fb, x, note, 226, 14, ICE);
                let n = pieces.iter().filter(|p| p.1).count();
                text(fb, x + 7, note + 4, &format!("< >  Give one at a time    {n}/{}", pieces.len()), ICE);
                note += if y == 26 { 16 } else { -16 };
            }
            if legacy::encounters::approach(world).is_some() {
                frame(fb, x, note, 226, 14, ICE);
                text(fb, x + 7, note + 4, "A  Read conversation", ICE);
                note += if y == 26 { 16 } else { -16 };
            }
            if !partial && legacy::travel::can_walk_next(world, &info) {
                frame(fb, x, note, 226, 14, ICE);
                text(fb, x + 7, note + 4, "S+X  Finish here and walk", ICE);
                note += if y == 26 { 16 } else { -16 };
            }
            if let Some(gift) = legacy::forage::preview(&world.story, goal.id) {
                frame(fb, x, note, 226, 14, ICE);
                text(fb, x + 7, note + 4, &gift, ICE);
                note += if y == 26 { 16 } else { -16 };
            }
            if let Some(award) = legacy::balance::upcoming(&world.story, goal.id) {
                let award = if goal.id == "i.fruit" && wf_core::eras::has(&world.story, "i.palace.escape") {
                    legacy::balance::Training::Personal(wf_core::campaign::Fighter::Goku, 80)
                } else { award };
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
                if goal.level > 0 { "X FIGHT" } else if partial { "X  PICK" }
                else if !pieces.is_empty() { "X  ALL" } else { "X  NEXT" },
                ICE,
            );
            let line = match goal.id {
                _ if partial => "Finish the remaining items\nto continue.",
                "i.island.return" => "Give the three magazines\nto Master Roshi?",
                "i.bridge.cross" => "Place the three stones\nto repair the crossing?",
                "i.spirit.guide" => "Bring the three spirits\nback to their guide?",
                "ii.trail" if legacy::balance::upcoming(&world.story, goal.id).is_none() =>
                    "Gero took the mountain trail.\nCut him off before the ice!",
                "i.detour.lab" => "Hand in both capsules\nat the lab?",
                _ => goal.line,
            };
            for (n, line) in line.lines().enumerate() {
                text(fb, x + 7, y + 19 + n as i32 * 10, line, PAPER);
            }
        }
        return;
    }
    if info.won {
        if info.goal.is_some_and(|g| g.id == "ii.track") {
            frame(fb, width / 2 - 111, top, 222, 14, GOLD);
            text(fb, width / 2 - 103, top + 4, "X  Ice shelf     A+X  Mountain trail", GOLD);
            return;
        }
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
        if let Panel::Island { tick } = info.panel {
            if tick == legacy::combat::island::READY {
                frame(fb, width / 2 - 76, height - 19, 152, 14, GOLD);
                text(fb, width / 2 - 68, height - 15, "X  Fly after No. 17", PAPER);
            }
            return;
        }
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
    let mut door = legacy::travel::field_hint(world, &info).map(|s| (s.to_owned(), PAPER));
    if info.room < 42 {
        for p in legacy::forage::visible(world, info.room) {
            let (x, y) = (p.at.0 + 8 - vx, p.at.1 + 7 - vy);
            if x < -8 || x >= width + 8 || y < -8 || y >= height + 8 { continue }
            // Draw small original field markers without covering the player.
            if x.abs_diff(hx) <= 10 && y.abs_diff(hy) <= 12 { continue }
            if p.id >= 31 {
                let radius = (p.id - 28) as i32;
                for v in -radius..=radius {
                    let dx = (radius - v.abs() / 2).min(2 * (radius - v.abs()) + 1);
                    block(fb, x - dx, y + v, dx * 2 + 1, 1, INK);
                    if dx > 1 {
                        block(fb, x - dx + 1, y + v, dx * 2 - 1, 1, if v > 0 { 0xff3488bb } else { ICE });
                    }
                }
                block(fb, x - 1, y - 1, 2, 2, PAPER);
            } else if p.id == 19 {
                block(fb, x - 4, y - 2, 9, 6, INK);
                block(fb, x - 2, y - 4, 6, 6, INK);
                block(fb, x - 3, y, 5, 3, 0xff7ab531);
                block(fb, x, y - 3, 3, 5, 0xffb7e042);
                block(fb, x, y - 2, 2, 1, PAPER);
            } else {
                let color = [0xff83db61, GOLD, 0xffff8560][(p.id - 11) as usize];
                block(fb, x - 1, y - 2, 3, 8, INK);
                for (dx, dy) in [(-5, -2), (1, -5)] {
                    block(fb, x + dx - 1, y + dy - 1, 6, 6, INK);
                    block(fb, x + dx, y + dy, 4, 4, color);
                    block(fb, x + dx, y + dy, 2, 1, PAPER);
                }
                block(fb, x, y + 1, 1, 4, 0xff70bb3a);
            }
        }
        if let Some(p) = legacy::forage::nearby(world, &info).first() {
            door = Some((format!("S+Z  {}", p.name()), GOLD));
        }
    }
    for ((u, v), kind) in legacy::travel::scenery(world, info.room) {
        let (x, y) = (u - vx, v - vy);
        if x < -16 || x >= width || y < -16 || y >= height { continue; }
        let shade = [0xff8f6449, 0xff50677e, 0xff805331, 0xff55724d][kind as usize];
        let top = [0xffd59e69, 0xff909eb2, 0xffc08749, 0xff92b053][kind as usize];
        block(fb, x + 1, y + 4, 14, 11, INK);
        block(fb, x + 4, y + 1, 8, 5, INK);
        block(fb, x + 2, y + 5, 12, 8, shade);
        block(fb, x + 5, y + 2, 6, 4, top);
        block(fb, x + 3, y + 5, 4, 3, top);
        block(fb, x + 9, y + 8, 2, 4, INK);
        block(fb, x + 8, y + 7, 2, 2, INK);
    }
    for marker in legacy::travel::markers(world, &info) {
        let (x, y) = (marker.at.0 + 8 - vx, marker.at.1 + 4 - vy);
        let color = if marker.locked { GOLD } else { ICE };
        if let Some(hint) = marker.hint {
            door = Some((hint, color));
            continue;
        }
        if x < 0 || x >= width || y < 0 || y >= height { continue; }
        let y = (y - 14).max(3);
        // Nearby travel prompts above take precedence. A distant icon can
        // share a tile with a resident, who must stay in the foreground.
        if info.at.is_some_and(|(tx, ty)| overlaps_actor(x, y, (tx + 7 - vx, ty + 4 - vy))) {
            continue;
        }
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
    if info.room < 42 && on_pad && door.is_none() && legacy::forage::stock(&world.story) != (0, 0) {
        door = Some(("S+Z  Field satchel".into(), GOLD));
    }
    if !on_pad && !legacy::travel::passage(info.room) {
        block(fb, px - 14, py + 15, 28, 11, INK);
        text(fb, px - 11, py + 17, "SAVE", ICE);
    }
    let mut hint = if on_pad { "X SAVE" } else { "FLIGHT" };
    let mut bearing = String::new();
    if let Some((tx, ty)) = info.at {
        let (x, y) = (tx + 7 - vx, ty + 4 - vy);
        // Some restored NPCs replace an empty base marker. Match install.rs
        // so their bodies get an overhead pointer instead of a diamond.
        let npc = info.goal.is_some_and(|g| {
            if legacy::collect::ball(g.id).is_some() { return true; }
            if world.data.sprite(legacy::art::FIRST_PLAYER).is_some() {
                legacy::art::icon(g, world.data.sprite(1254).is_some(), world.data.sprite(1000).is_some()) != 0
            } else {
                g.icon != 0
            }
        });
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
    if let Some(note) = legacy::travel::reading(world, &info) {
        // Present the first page on entry without taking input away from a
        // player crossing an overlapping exit, objective or health patch.
        let gap = if door.is_some() { 16 } else { 0 };
        let y = if top == 28 { top + 16 + gap } else { top - 44 - gap };
        frame(fb, x, y, 228, 42, ICE);
        text(fb, x + 7, y + 5, note.heading, GOLD);
        text(fb, x + 143, y + 5, "A+X  Inspect", ICE);
        for (i, line) in note.text.lines().enumerate() {
            text(fb, x + 7, y + 17 + 10 * i as i32, line, PAPER);
        }
    }
    if let Some(name) = legacy::encounters::hint(world, &info) {
        door = Some((format!("A+X  {name}"), ICE));
    }
    let stat = legacy::collect::hint(world, &info);
    if legacy::forage::at_tower(&info) {
        door = Some((format!("S+Z  Korin   {}/3 fish", legacy::forage::fish(&world.story)), GOLD));
    }
    match (legacy::contacts::near(world, &info), stat) {
        (Some(_), Some(hint)) => door = Some((format!("A+Z Inspect   {hint}"), GOLD)),
        (Some(c), None) => door = Some((format!("A+Z  {}", c.title()), GOLD)),
        (None, Some(hint)) => door = Some((hint, GOLD)),
        (None, None) => {}
    }
    if let Some((hint, color)) = door {
        let y = if top == 28 { top + 16 } else { top - 16 };
        let size = (text_width(&hint) + 14).min(228);
        let target = info.at.map(|(tx, ty)| (tx + 7 - vx, ty + 4 - vy));
        let left = hint_left(width, size, y, (hx, hy), target);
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
