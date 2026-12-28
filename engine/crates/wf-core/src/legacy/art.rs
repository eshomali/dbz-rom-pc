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
pub(super) fn icon(goal: &Step) -> i32 {
    match goal.id {
        "i.bubbles" => 1010,
        "i.gregory" => 1054,
        "i.ship.road" => 1044,
        "i.detour.wing" => 1042,
        "i.detour.guard" => 1041,
        "ii.scout" => 1044,
        "ii.highway" => 1246,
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

/// The original cel supplies halo offsets. A missing pose must never put
/// an index from one atlas on another, or change the player's physics.
pub(crate) fn body<'a>(w: &'a World, p: &Player) -> Option<(&'a Sprite, u16, bool)> {
    if p.candy_def || w.field.as_ref()?.area.world != super::WORLD || !super::enabled(&w.data) {
        return None;
    }
    let area = w.field.as_ref()?.area.area;
    let guest = super::optional::guest((area - 1) as usize);
    let index = if guest { 129 } else { look(&w.story, p.form)? };
    let sprite = w.data.sprite(index)?;
    let raw = if guest {
        if matches!(p.ap.raw, 2 | 3) { 2 } else { 1 }
    } else if index >= 1000 {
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
    let frames = sprite.anim_raw(raw)?.steps(p.a.facing);
    let frame = p.ap.frame.max(0) as usize;
    let step = frames.get(frame).or_else(|| frames.last())?;
    Some((sprite, step.frame, step.flip))
}
