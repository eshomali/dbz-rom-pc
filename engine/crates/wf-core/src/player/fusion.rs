//! The field dance and split use the mounted event scripts. Both receive the
//! initiating character as p(0), even when the other partner is first in the pair.

use super::{p, pr, Event, World};
use crate::field::{Cause, FieldEvent};
use crate::fieldcontent::Callback;
use crate::story::Story;

fn partners(story: &Story, skill: i32) -> bool {
    let partner = match story.current {
        0 => 4,
        4 => 0,
        2 => 3,
        3 => 2,
        _ => return false,
    };
    story.chars.get(story.current as usize)
        .is_some_and(|c| c.in_party() && c.skills.contains(&skill))
        && story.chars.get(partner).is_some_and(|c| c.in_party())
}

/// 0x0801A168: combat enabled, no link, form flag bit 1 clear. No EP test.
pub(super) fn can_dance(w: &World, i: usize, skill: i32) -> bool {
    let pl = pr(w, i);
    let form = pl.form_ref(w);
    !w.opts.link && pl.slot == 0 && !form.ss3 && form.char_ == w.story.current
        && w.field.as_ref().is_some_and(|f| f.host && f.combat)
        && partners(&w.story, skill)
}

pub(super) fn run(w: &mut World, event: &str, leader: i32) {
    w.events.push(Event::Field(FieldEvent::Run {
        run: Callback::Event(event.into()),
        cause: Cause::Fusion { leader },
        slot: 0,
    }));
}

/// 0x0800E15C uses record +8, independent of the current form's gauge.
fn expired(timer: &mut i32, hp: i32) -> bool {
    if *timer > 0 {
        *timer -= 1;
    }
    *timer == 0 && hp != 0
}

/// Called on the active form's passive tick after regen and gauge updates.
/// The untimed story forms can use the same sprites with different controllers.
pub(super) fn field_tick(w: &mut World, i: usize) -> bool {
    let pl = pr(w, i);
    let controller = pl.ctl_slot(w);
    if !matches!(controller, 0x3001b60 | 0x3001b64 | 0x3001b68 | 0x3001b6c)
        || pl.slot != 0 || w.opts.link || !w.field.as_ref().is_some_and(|f| f.host)
        || pl.form_ref(w).char_ != w.story.current
    {
        return false;
    }
    let hp = pl.rec.hp;
    let Some(record) = w.story.chars.get_mut(w.story.current as usize) else {
        return false;
    };
    if record.fusion == 0 {
        return false;
    }
    let leader = i32::from(record.fusion >> 8);
    let split = if controller == 0x3001b64 {
        // Failed dance (0x0800E638): the form object's own +0x10 starts at
        // 300 and must become negative. Record +8 does not drive this split.
        let timer = &mut p(w, i).fus_cnt;
        *timer -= 1;
        *timer < 0
    } else {
        expired(&mut record.fusion_time, hp)
    };
    if split {
        run(w, "s014", leader);
    }
    true
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_learned_dances_with_the_correct_partner() {
        for (leader, partner) in [(2, 3), (3, 2), (4, 0), (0, 4)] {
            let mut story = Story::default();
            story.current = leader;
            story.chars[leader as usize].flags = 3;
            story.chars[partner].flags = 3;
            assert!(!partners(&story, 12));
            story.chars[leader as usize].skills.push(12);
            assert!(partners(&story, 12));
            story.chars[partner].flags = 2;
            assert!(!partners(&story, 12));
        }
    }

    #[test]
    fn timed_split_waits_for_zero_and_a_live_fighter() {
        let mut timer = 300 * 60;
        for _ in 1..300 * 60 {
            assert!(!expired(&mut timer, 1));
        }
        assert_eq!(timer, 1);
        assert!(!expired(&mut timer, 0));
        assert_eq!(timer, 0);
        assert!(expired(&mut timer, 1));
        let mut unlimited = -1;
        assert!(!expired(&mut unlimited, 1));
        assert_eq!(unlimited, -1);
    }
}
