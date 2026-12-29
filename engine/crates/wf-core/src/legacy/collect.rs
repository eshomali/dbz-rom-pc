//! Legacy II stat capsules. Field and Journal actions share each receipt.
//! Never put the ALFE item numbers into the native III supply bag.
use super::{
    optional::{self, Stop},
    *,
};
use crate::{
    campaign::Fighter::{self, *},
    progression::Record,
};
use wf_view::{FrameSel, RenderView, SpriteDraw, SpriteEffect};

// 263 and 265 are the centers of the two award zones. The drop records
// in 172 and 322 are initially hidden at (0,0). Use the defeated actor's
// location. Cooler has no individual source pickup flag, so use 1190.
pub(super) const STOPS: &[Stop] = &[
    Stop(244, 162, (124, 100), "Lab   END +3"),
    Stop(245, 162, (100, 132), "Lab   STR +3"),
    Stop(246, 57, (216, 480), "Landing site   STR +1"),
    Stop(247, 15, (104, 88), "East District   POW +1"),
    Stop(248, 79, (56, 208), "City   END +3"),
    Stop(249, 79, (192, 216), "City   STR +3"),
    Stop(250, 231, (384, 656), "Ice trail   END +3"),
    Stop(251, 16, (128, 88), "East District   END +5"),
    Stop(252, 16, (144, 88), "East District   STR +5"),
    Stop(253, 16, (80, 88), "East District   POW +5"),
    Stop(254, 196, (120, 112), "Ridge   STR +3"),
    Stop(255, 208, (128, 176), "North pass   STR +5"),
    Stop(256, 215, (160, 440), "North pass   POW +3"),
    Stop(257, 202, (408, 312), "Cliffs   POW +1"),
    Stop(258, 201, (64, 264), "Cliffs   END +1"),
    Stop(259, 82, (192, 104), "City   STR +1"),
    Stop(260, 163, (52, 72), "Lab   POW +1"),
    Stop(261, 102, (1240, 128), "Trail   END +1"),
    Stop(262, 120, (352, 192), "Camp   STR +1"),
    Stop(263, 119, (136, 280), "Hidden   END +3"),
    Stop(264, 235, (288, 56), "Ice trail   STR +3"),
    Stop(265, 103, (624, 756), "Hidden   STR +1"),
    Stop(266, 234, (136, 472), "Ice trail   POW +3"),
    Stop(267, 22, (527, 223), "Woods   END +1"),
    Stop(268, 300, (424, 136), "Island   POW +3"),
    Stop(269, 117, (136, 680), "Camp trail   STR +1"),
    Stop(270, 226, (200, 232), "Heights   STR +3"),
    Stop(271, 291, (200, 112), "Outskirts   END +5"),
    Stop(1190, 172, (200, 264), "Cooler   POW +5"),
    Stop(190, 322, (144, 184), "Guard   5 points"),
];

pub(super) fn item(id: u16) -> Option<u8> {
    Some(match id {
        246 | 259 | 262 | 265 | 269 => 2,
        245 | 249 | 254 | 264 | 270 => 3,
        252 | 255 | 190 => 4,
        247 | 257 | 260 => 5,
        256 | 266 | 268 => 6,
        253 | 1190 => 7,
        258 | 261 | 267 => 8,
        244 | 248 | 250 | 263 => 9,
        251 | 271 => 10,
        _ => return None,
    })
}

pub(super) fn needs(s: &Story, id: u16) -> Option<&'static str> {
    // This page is also a catch-up route. Only completed milestones,
    // permanent gates and levels can be used to validate old receipts.
    let level = |who: Fighter| s.chars.get(who.slot()).map_or(0, |c| c.rec.level);
    Some(match id {
        190 if !eras::has(s, "ii.patrol.322.0") => "Defeat guard in area 322",
        1190 if !done(s, "ii.cooler") => "Defeat Cooler first",
        244 | 245 | 260 if !done(s, "ii.gero") => "Reach the lab first",
        244 | 245 if !eras::has(s, "ii.field.153") && !done(s, "ii.blueprints") => "Use switch 153 or find plans",
        246 if !done(s, "ii.return") => "Give Goku the vial",
        247 if !done(s, "ii.home") => "Go home first",
        248 | 249 | 259 if !done(s, "ii.city") => "Reach West City first",
        250 | 264 | 266 | 270 if !done(s, "ii.cliff") => "Reach the ice shelf",
        251..=253 if !done(s, "ii.training.end") => "Finish training first",
        254 | 257 | 258 if !done(s, "ii.south") || level(Gohan) < 15 => "Go south with Gohan Lv 15",
        255 | 256 if !done(s, "ii.track") => "Reach the north pass",
        261..=263 | 265 | 269 if !done(s, "ii.cargo") => "Recover the cargo first",
        267 if !done(s, "ii.cargo") || level(Vegeta) < 30 => "Need cargo and Vegeta Lv 30",
        268 if !done(s, "ii.absorb17") => "Return to the islands",
        271 if !done(s, "ii.imperfect") || level(Gohan) < 50 => "Need Gohan Lv 50 after Cell",
        _ => return None,
    })
}

const TEAM: [(Fighter, &str); 7] = [
    (Goku, "Goku"),
    (Gohan, "Gohan"),
    (Piccolo, "Piccolo"),
    (Vegeta, "Vegeta"),
    (FutureTrunks, "Future Trunks"),
    (Goten, "Goten"),
    (KidTrunks, "Trunks"),
];

fn available(s: &Story, who: Fighter) -> bool {
    s.chars.get(who.slot()).is_some()
        && s.ledger()
            .and_then(|l| l.roster.get(&who))
            .is_some_and(|r| matches!(r.absent_until.as_deref(), None | Some("ii.reserve" | "iii.reserve")))
}

pub(super) fn cycle(s: &Story, slot: usize, left: bool) -> usize {
    let i = TEAM.iter().position(|(who, _)| who.slot() == slot).unwrap_or(0);
    let n = TEAM.len();
    (1..=n)
        .map(|d| TEAM[(i + if left { n - d } else { d }) % n].0)
        .find(|&who| available(s, who))
        .map_or(slot, Fighter::slot)
}

// Only the raw stat is capped at 100. III fighters can already be over
// that threshold. Preserve their investment and convert only the excess
// to the same unspent points used by the established area 322 pickup.
fn bonus(r: &mut Record, id: u16) -> Option<String> {
    let item = item(id)?;
    let amount = 1 + 2 * i32::from((item - 2) % 3);
    let (stat, label) = match item {
        2..=4 => (&mut r.str_, "STR"),
        5..=7 => (&mut r.pow, "POW"),
        _ => (&mut r.end, "END"),
    };
    let gain = if id == 190 {
        0
    } else {
        100_i32.saturating_sub(*stat).clamp(0, amount)
    };
    let extra = amount - gain;
    r.points = r.points.checked_add(extra)?;
    *stat += gain;
    Some(if gain == 0 {
        format!("Points +{extra}")
    } else if extra == 0 {
        format!("{label} {} > {}", *stat - gain, *stat)
    } else {
        format!("{label} +{gain}   Pts +{extra}")
    })
}

pub fn preview(s: &Story, id: u16, slot: usize) -> String {
    let Some((_, name)) = TEAM.iter().find(|(who, _)| who.slot() == slot && available(s, *who)) else {
        return "Choose another fighter\n< > Change     Z Cancel".into();
    };
    let mut copy = s.chars[slot].rec.clone();
    let result = bonus(&mut copy, id).unwrap_or_else(|| "Full".into());
    format!("{name}   {result}\n< > Change     Z Cancel")
}

pub(super) fn use_item(s: &mut Story, id: u16, slot: usize) -> bool {
    if !eras::has(s, second::JOURNEY)
        || optional::blocked(s, id).is_some()
        || !TEAM.iter().any(|&(who, _)| who.slot() == slot && available(s, who))
    {
        return false;
    }
    let mut rec = s.chars[slot].rec.clone();
    if bonus(&mut rec, id).is_none() {
        return false;
    }
    let ledger = s.ledger_mut().unwrap();
    let fresh = if id == 190 {
        // Exactly the same guard, replacement and receipt as travel::take.
        ledger.events.insert("ii.field.322".into())
    } else {
        ledger.rewards.insert(format!("optional.{id}"))
    };
    if fresh {
        s.chars[slot].rec = rec;
    }
    fresh
}

fn field<'a>(s: &'a Story, h: &'a Hud) -> impl Iterator<Item = &'static Stop> + 'a {
    let area = travel::source(h.room);
    STOPS
        .iter()
        .filter(move |p| Some(p.1) == area && optional::blocked(s, p.0).is_none())
}

fn near(w: &World, h: &Hud) -> Option<&'static Stop> {
    if h.room < NAMES.len()
        || optional::is_field(h.room)
        || h.combat
        || h.won
        || h.panel != Panel::Closed
        || !eras::has(&w.story, second::JOURNEY)
    {
        return None;
    }
    // Area 322 already has its own X action on the field.
    field(&w.story, h)
        .filter(|p| p.0 != 190)
        .filter_map(|p| {
            let (x, y) = p.2;
            let dx = h.hero.0.abs_diff(x);
            let dy = h.hero.1.abs_diff(y);
            (dx <= 20 && dy <= 20).then_some((dx + dy, p))
        })
        .min_by_key(|p| p.0)
        .map(|p| p.1)
}

pub fn hint(w: &World, h: &Hud) -> Option<String> {
    let p = near(w, h)?;
    let mut r = w.story.chars.get(w.story.current as usize)?.rec.clone();
    Some(format!("A+S  Use  {}", bonus(&mut r, p.0)?))
}

pub(super) fn take(w: &mut World) -> bool {
    let keys = input::L | input::R;
    let k = w.input[0];
    // B chords open a panel. Never spend a capsule while opening one,
    // including when the player is already holding L to avoid patrols.
    if k.held & input::B != 0 || k.held & keys != keys || k.pressed & keys == 0 {
        return false;
    }
    let Some(p) = hud(w).and_then(|h| near(w, &h)) else {
        return false;
    };
    let who = w.story.current;
    if !use_item(&mut w.story, p.0, who as usize) {
        return false;
    }
    crate::menu::status::apply_record(w, who);
    w.input[0] = Default::default();
    true
}

/// Native field item frames. Tao's fourth ball appears after the battle.
pub fn ball(quest: &str) -> Option<u16> {
    let n = quest.strip_prefix("ii.ball.")?.parse::<u16>().ok()?;
    (1..=7).contains(&n).then(|| 25 + n)
}

pub(crate) fn draw(w: &World, out: &mut RenderView) {
    if !eras::has(&w.story, second::JOURNEY) || optional::is_guest(w) {
        return;
    }
    let Some(h) = hud(w) else { return };
    if h.combat && !h.won {
        return;
    }
    let mut put = |index, (x, y): Point, id: u16| {
        out.sprites.push(SpriteDraw {
            entity: u32::MAX - 5000 - u32::from(id),
            sheet: "effects/field_items".into(),
            frame: FrameSel::Frame { index, flip: false },
            x,
            y: y - 8 - ((w.frame / 15) % 2) as i32,
            priority: 3,
            mirror: false,
            effect: SpriteEffect::None,
        });
    };
    if optional::is_field(h.room) {
        if h.panel == Panel::Closed {
            let id = optional::outing(&w.story, h.room).id;
            if item(id).is_some() {
                put(22, h.at.unwrap(), id);
            }
        }
        return;
    }
    if let (Some(g), Some(at)) = (h.goal, h.at) {
        if let Some(frame) = ball(g.id).filter(|&n| n != 29 || h.won) {
            put(frame, at, frame);
        }
    }
    if h.room >= NAMES.len() && !h.won {
        for p in field(&w.story, &h) {
            put(22, p.2, p.0);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn stat_rooms_follow_the_existing_84_stops() {
        let mut unique = std::collections::BTreeSet::new();
        for (i, p) in STOPS.iter().enumerate() {
            let room = optional::BASE + 84 + i;
            assert!(optional::is_field(room));
            assert!(!optional::guest(room));
            assert_eq!(optional::stop(room - optional::BASE).0, p.0);
            assert!(unique.insert(p.0) && item(p.0).is_some());
        }
        assert_eq!(unique, (244..=271).chain([190, 1190]).collect());
    }

    #[test]
    fn stat_caps_never_remove_invested_points() {
        for (start, end, extra) in [(95, 100, 0), (98, 100, 3), (100, 100, 5), (195, 195, 5)] {
            let mut r = Record {
                str_: start,
                points: 2,
                ..Default::default()
            };
            assert!(bonus(&mut r, 252).is_some());
            assert_eq!((r.str_, r.pow, r.end, r.points), (end, 0, 0, 2 + extra));
        }
        let mut full = Record {
            str_: 99,
            points: i32::MAX,
            ..Default::default()
        };
        let old = full.clone();
        assert_eq!(bonus(&mut full, 252), None);
        assert_eq!(full, old);
        assert_eq!(bonus(&mut full, 0), None);
    }

    #[test]
    fn hidden_capsules_require_their_own_victory() {
        let mut s = Story::default();
        s.progress.0 = Some(Default::default());
        assert!(needs(&s, 190).is_some() && needs(&s, 1190).is_some());
        s.ledger_mut()
            .unwrap()
            .quests
            .insert("ii.cooler".into(), Quest::Complete);
        assert!(needs(&s, 190).is_some() && needs(&s, 1190).is_none());
        s.ledger_mut().unwrap().events.insert("ii.patrol.322.0".into());
        assert!(needs(&s, 190).is_none());
        s.ledger_mut().unwrap().events.insert("ii.field.322".into());
        assert_eq!(optional::blocked(&s, 190), Some("Complete"));
    }
}
