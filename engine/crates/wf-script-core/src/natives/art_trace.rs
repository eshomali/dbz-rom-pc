//! R4 observes dynamic selectors after Rhai evaluates the arguments. `target` is the
//! spawned entity, the resolved queue owner (not a completed change), or the form ID.
//! A failed resolution stays -1. These entries are dispatches, never rendered frames.

use super::{area, current_form, leader_char, scene, Call, CoreHost, ScriptKey};

#[inline]
pub(super) fn record(h: &CoreHost, c: &Call, gfx: i32, target: impl FnOnce() -> i64) {
    if !scene::TRACE_SCRIPT_ART {
        return;
    }
    let ScriptKey::Node { event, node: 0 } = c.script else {
        return;
    };
    match (event, c.native) {
        (13 | 435 | 437 | 439 | 501..=504 | 512 | 514, 0x35) | (501, 0x9d) | (502, 0x4e) => (),
        (467, 0x35) if matches!(c.args.get(1).copied(), Some(58 | 72)) => (),
        _ => return,
    }
    let probe = match std::env::var("WF_R4_SCRIPTS").as_deref() {
        Ok("routes") => false,
        Ok("probes") => true,
        _ => return,
    };
    let (world, room, variant) = area(h);
    let leader = h.w.story.levelup_char.unwrap_or_else(|| leader_char(h.w));
    let forms = std::array::from_fn::<_, 8, _>(|i| current_form(h.w, i as i32).unwrap_or(-1));
    eprintln!(
        concat!(
            "R4 script {{\"probe\":{},\"frame\":{},\"area\":[{},{},{}],\"event\":{},",
            "\"op\":{},\"args\":{:?},\"gfx\":{},\"target\":{},\"leader\":{},",
            "\"forms\":{:?},\"params\":{:?},\"globals\":{:?}}}"
        ),
        probe,
        h.w.frame,
        world,
        room,
        variant,
        event,
        c.native,
        c.args,
        gfx,
        target(),
        leader,
        forms,
        c.params,
        c.globals.g
    );
}
