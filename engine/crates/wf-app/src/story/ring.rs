//! Local Journal bouts. Use the native PvP controllers and collision rules.
//! Only the result crosses back to the field. No network peer or battle save.
use super::*;
use wf_core::{input::{A, B, DOWN, LEFT, R, RIGHT, SELECT, UP}, legacy::Panel};
use wf_net::dojo::{self, DojoMode, DojoRules};

pub(crate) const LIMIT: u32 = 60 * 60;

struct Match {
    name: &'static str,
    sheet: Option<i32>,
    opponent: &'static str,
    hp: i32,
    cycle: u32,
}

fn matchup(id: u16) -> Option<Match> {
    let (name, sheet, opponent, hp, cycle) = match id {
        212 => ("Yamcha", Some(1356), "goku", 1800, 144),
        213 => ("Krillin", Some(1276), "goku", 2100, 120),
        214 => ("Tien", Some(1321), "goku", 2450, 96),
        // Sparring partners for the adapted guest circuit.
        400 => ("Yamcha", Some(1356), "goku", 1650, 150),
        401 => ("Krillin", Some(1276), "goku", 2000, 132),
        402 => ("Tien", Some(1321), "goku", 2250, 114),
        403 => ("Videl", None, "f52", 2550, 96),
        404 => ("Gohan", Some(900), "gohan", 2900, 84),
        _ => return None,
    };
    Some(Match { name, sheet, opponent, hp, cycle })
}

pub(crate) fn name(id: u16) -> &'static str {
    matchup(id).map_or("", |m| m.name)
}

fn active(w: &World) -> Option<(u16, Match)> {
    let Panel::Ring { id } = w.field.as_ref()?.journey else { return None };
    Some((id, matchup(id)?))
}

pub(super) fn start(w: &World) -> Option<Box<Session>> {
    let (id, m) = active(w)?;
    let roster = dojo::balanced_roster();
    let pick = |fighter: &str, balanced_hp| {
        let c = roster.iter().find(|c| c.fighter == fighter).expect("Dojo fighter");
        let rules = DojoRules { balanced_hp, ..Default::default() };
        dojo::fighter_setup(c, DojoMode::Balanced, &rules, &w.data)
    };
    let hero = pick(if id >= 400 { "f47" } else { "gohan" }, 2400);
    let rival = pick(m.opponent, m.hp);
    let mut s = Box::new(dojo::match_config(hero, rival, 0).session(Arc::clone(&w.data)));
    dojo::place_fighters(&mut s);
    Some(s)
}

pub(super) fn view(field: &World, w: &World, out: &mut RenderView) {
    let (id, m) = active(field).unwrap();
    // Earlier installations have II's actor sets without the optional
    // extra era sheets. Never draw the underlying opponent controller.
    let sheet = |i| match i {
        _ if w.data.sprite(i).is_some() => i,
        900 => 753,
        1276 => 157, // Legacy II's older pack lacks actor 76. Use the native Krillin.
        _ => i - 500,
    };
    let sheets = [(id < 400).then(|| sheet(900)), m.sheet.map(sheet)];
    wf_core::view::render_ring(w, sheets, out);
    for hud in &mut out.hud {
        hud.hidden = true;
    }
}

pub(crate) fn tell(id: u16, frame: u32) -> bool {
    matchup(id).is_some_and(|m| (20..42).contains(&(frame % m.cycle)))
}

fn rival(w: &World, id: u16, m: &Match) -> u16 {
    let player = |k| w.pl_ref(w.player_idx(k).unwrap());
    let (p, cpu) = (player(0), player(1));
    let dx = (p.a.x - cpu.a.x) >> 8;
    let dy = (p.a.y - cpu.a.y) >> 8;
    let forward = if dx < 0 { LEFT } else { RIGHT };
    let beat = w.frame % m.cycle;
    if dy.abs() > 5 {
        return if dy < 0 { UP } else { DOWN };
    }
    if beat == 42 && dx.abs() > 32 && matches!(id, 213 | 401 | 404) {
        return forward | B;
    }
    if dx.abs() > 15 {
        return forward;
    }
    match beat {
        0..=19 if matches!(id, 214 | 402 | 404) => R,
        42 | 54 | 66 => forward | A,
        _ => 0,
    }
}

pub(super) fn step(field: &World, s: &mut Session, input: InputFrame, events: &mut Vec<SimEvent>) -> Option<Panel> {
    if input.pressed & SELECT != 0 {
        return Some(Panel::Closed);
    }
    let (id, m) = active(field)?;
    let cpu = rival(&s.world, id, &m);
    s.step(&[input.held, cpu]);
    let w = &s.world;
    wf_core::view::sim_events(w, events);
    let down = |k| w.pl_ref(w.player_idx(k).unwrap()).dead;
    if down(0) {
        Some(Panel::Retry)
    } else if down(1) {
        Some(Panel::Found)
    } else if w.frame >= LIMIT {
        Some(Panel::Retry)
    } else {
        None
    }
}
