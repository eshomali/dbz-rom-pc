//! Optional private sheets for the guided route. Player forms, hit tests,
//! action clocks and save data stay on the original Buu's Fury controllers.
use super::{done, eras, Step, Story};
use crate::{content::Sprite, player::Player, world::World};

pub const FIRST_PLAYER: i32 = 900;

fn active(s: &Story, key: &str) -> bool {
    s.ledger().and_then(|l| l.quests.get(key)) == Some(&super::Quest::Active)
}

/// Resolve the body from durable events so loading, switching and reverting
/// forms choose the same outfit without storing another character index.
pub fn look(s: &Story, form: i32) -> Option<i32> {
    if eras::has(s, eras::SECOND) {
        return None;
    }
    Some(match form {
        2 if done(s, "i.bubbles") && !done(s, "i.gregory") => 1053,
        0 if done(s, "i.ginyu") && !done(s, "i.restore") => 1046,
        10 if active(s, "ii.dream") => 903,
        10 if done(s, "ii.dream") && !done(s, "ii.training.end") => 901,
        10 if active(s, "ii.second.chamber") || active(s, "ii.mastery") => 902,
        10 => 900,
        16 => 905,
        17 => 904,
        // An I-only installation still uses the old slot-9 form numbers.
        21 | 22 | 55 | 56 if eras::has(s, eras::FIRST) => {
            let ss = matches!(form, 22 | 56);
            if !done(s, "ii.loss") {
                918
            } else if active(s, "ii.perfect") {
                if ss {
                    914
                } else {
                    913
                }
            } else if (active(s, "ii.first.chamber") || done(s, "ii.first.chamber")) && !done(s, "ii.farewell") {
                if ss {
                    916
                } else {
                    915
                }
            } else if ss {
                917
            } else {
                912
            }
        }
        _ => return None,
    })
}

/// Map both the field marker and the spawned enemy to the same sheet. In
/// particular the melee AI must find an actual raw 5 before starting a swing.
pub fn icon(goal: &Step, mentor: bool, cameos: bool) -> i32 {
    match goal.id {
        "i.battle.road" if cameos => 1000,
        "i.detour.sail" if cameos => 1007,
        "i.detour.sue" if cameos => 1008,
        "i.detour.lab" if cameos => 1013,
        "i.rescue.home" if cameos => 1033,
        "i.ship" if cameos => 1051,
        "i.rage" if cameos => 1063,
        "i.city.home" if cameos => 1065,
        "i.detour.west" if cameos => 1069,
        "i.detour.east" | "i.detour.north" if cameos => 1072,
        "i.detour.nest" if cameos => 1082,
        "i.detour.pet" if cameos => 1106,
        "i.spirit.guide" if cameos => 1004,
        "i.bubbles" => 1010,
        "i.gregory" => 1054,
        "i.ship.road" => 1044,
        "i.detour.wing" => 1042,
        "i.detour.guard" => 1041,
        "ii.scout" => 1044,
        "ii.highway" => 1246,
        "ii.training" | "ii.spar" if mentor => 1254,
        "ii.training.end" => 1276,
        "ii.farewell" => 912,
        _ => match goal.icon {
            7 => 1211,
            400..=508 => goal.icon + 600,
            700..=899 => goal.icon + 500,
            _ => goal.icon,
        },
    }
}

/// Without campaign art use the installed Legacy II actors in place of
/// unrelated native forms. Neither the hero record nor physics changes.
pub fn resolve(w: &World, story: &Story, form: i32) -> Option<i32> {
    let sheet = look(story, form)?;
    if w.data.sprite(sheet).is_some() {
        return Some(sheet);
    }
    let actor = match sheet {
        912..=918 => 828,
        900..=905 => 753,
        1046 => 446,
        _ => return None,
    };
    w.data.sprite(actor).map(|_| actor)
}

/// The original cel supplies halo offsets. A missing pose must never put
/// an index from one atlas on another, or change the player's physics.
pub(crate) fn body<'a>(w: &'a World, p: &Player) -> Option<(&'a Sprite, u16, bool)> {
    body_track(w, p).map(|(sprite, _, frame, flip)| (sprite, frame, flip))
}

pub(crate) fn body_track<'a>(w: &'a World, p: &Player) -> Option<(&'a Sprite, i32, u16, bool)> {
    if p.candy_def || w.field.as_ref()?.area.world != super::WORLD || !super::enabled(&w.data) {
        return None;
    }
    let area = w.field.as_ref()?.area.area;
    let guest = super::optional::guest((area - 1) as usize);
    let index = if guest {
        w.data.form(super::optional::GUEST_FORM)?.gfx - 9
    } else {
        resolve(w, &w.story, p.form)?
    };
    body_sheet(w, p, index, guest)
}

pub(crate) fn body_sheet<'a>(w: &'a World, p: &Player, index: i32, guest: bool) -> Option<(&'a Sprite, i32, u16, bool)> {
    let sprite = w.data.sprite(index)?;
    let mut frame = p.ap.frame.max(0) as usize;
    // The player winds up for one cel before the hit. Actor tracks begin
    // at contact. Their last rest cel must not replace a visible swing.
    let combo = matches!(index, 446 | 753 | 828 | 1046 | 1053 | 1356 | 1276 | 1321) && matches!(p.ap.raw, 5..=7);
    let raw = if guest {
        if matches!(p.ap.raw, 2 | 3) { 2 } else { 1 }
    } else if combo && frame == 0 {
        1
    } else if combo {
        frame -= 1;
        5
    } else if !(900..=918).contains(&index) {
        // The mallet and swapped body are actor sets. Borrow a stride for
        // dashing, a full swing for each combo hit and a flinch on knockback.
        match p.ap.raw {
            2 | 3 => 2,
            4..=7 | 15 | 20 | 22 => 5,
            8 | 9 | 19 => 8,
            10 | 16..=18 => 10,
            _ => 1,
        }
    } else {
        p.ap.raw
    };
    // A special action without a matching clip must keep the same character.
    let (selected, frames) = [raw, 1].into_iter().find_map(|r| {
        let steps = sprite.anim_raw(r)?.steps(p.a.facing);
        (!steps.is_empty()).then_some((r, steps))
    })?;
    let step = frames.get(frame).or_else(|| frames.last())?;
    Some((sprite, selected, step.frame, step.flip))
}
