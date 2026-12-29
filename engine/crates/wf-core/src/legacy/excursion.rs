//! Temporary guest exploration. Never select a new party member or save a
//! borrowed character. The journal's numbered rooms still own every prize.
use super::*;
use input::{A, B, DOWN, LEFT, R, RIGHT, SELECT, UP};

pub fn available(s: &Story) -> bool {
    optional::trophies(s) == 4 && done(s, "ii.report")
}

pub fn destinations(s: &Story) -> Vec<(usize, &'static str)> {
    let mut routes = vec![];
    // Only the present day. The future and III belong to the regular party.
    for (i, &(area, title)) in second::AREAS.iter().enumerate() {
        let room = NAMES.len() + i;
        if area > 7 && (eras::has(s, eras::SECOND) || visit(s, room) && unlocked(s, room)) {
            routes.push((room, title));
        }
    }
    routes
}

pub(super) fn next(w: &mut World) {
    let n = 46 + (optional::guest_level(&w.story) - 40) / 2;
    if optional::blocked(&w.story, optional::stop(n).0).is_none() {
        let lab = w.data.field.as_ref().unwrap().lab.as_ref().unwrap();
        let at = lab.legacy.as_ref().unwrap().outings[n].landing;
        fade(w, Change::Fly, optional::BASE + n, at);
    }
}

pub(super) fn tick(w: &mut World) -> bool {
    let Some(f) = w.field.as_ref() else {
        return false;
    };
    let k = w.input[0];
    let panel = f.journey;
    if f.area.world != WORLD {
        return false;
    }
    if matches!(panel, Panel::Journal { page: 3, .. })
        && k.pressed & A != 0
        && k.held & R != 0
        && available(&w.story)
    {
        w.field.as_mut().unwrap().journey = Panel::GuestMap { index: 0 };
        w.input[0] = Default::default();
        return true;
    }
    if !matches!(panel, Panel::Guest | Panel::GuestMap { .. }) {
        return false;
    }
    w.input[0] = Default::default();
    let back = k.pressed & B != 0 || !available(&w.story);
    let lab = w.data.field.as_ref().unwrap().lab.as_ref().unwrap();
    if back {
        let room = optional::home(&w.story);
        fade(w, Change::Fly, room, lab.pads[room]);
        return true;
    }
    if let Panel::GuestMap { index } = panel {
        let list = destinations(&w.story);
        let count = list.len();
        if count == 0 || index >= count {
            w.field.as_mut().unwrap().journey = Panel::Closed;
        } else if k.pressed & A != 0 {
            let room = list[index].0;
            fade(w, Change::Excursion, room, lab.pads[room]);
        } else {
            let step = if k.pressed & (LEFT | RIGHT) != 0 {
                5
            } else {
                1
            };
            let n = if k.pressed & (LEFT | UP) != 0 {
                index + count - step % count
            } else if k.pressed & (RIGHT | DOWN) != 0 {
                index + step
            } else {
                index
            };
            w.field.as_mut().unwrap().journey = Panel::GuestMap { index: n % count };
        }
    } else if let Some(h) = hud(w) {
        if k.pressed & SELECT != 0 {
            let index = destinations(&w.story)
                .iter()
                .position(|p| p.0 == h.room)
                .unwrap_or(0);
            w.field.as_mut().unwrap().journey = Panel::GuestMap { index };
        } else if k.pressed & A != 0 && k.held & R != 0 && !optional::recorded(&w.story, 196) {
            // Connect the guest directly to the next real bout or city scene.
            next(w);
        } else if k.pressed & A != 0 {
            travel::take(w, &h);
        } else {
            w.input[0] = input::InputFrame {
                held: k.held & input::DPAD,
                pressed: k.pressed & input::DPAD,
                released: k.released & input::DPAD,
            };
        }
    }
    true
}
