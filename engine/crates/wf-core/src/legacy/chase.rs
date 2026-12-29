//! The two Gero ambushes share a completion gate. Use quest status to
//! recover their order without changing saved indices, flags or quest IDs.
use super::{done, second, Step, Story};

pub(super) const TRAIL: usize = second::room(242);

pub(super) fn finished(s: &Story) -> bool {
    done(s, "ii.cliff") && done(s, "ii.trail")
}

pub(super) fn order<'a>(s: &Story, path: &'a [Step]) -> impl Iterator<Item = (usize, &'a Step)> {
    // Once both are complete their order no longer matters. A skipped
    // predecessor, two live objectives or a skipped second fight still
    // fails the normal prefix check.
    let reverse = s.ledger().is_some_and(|l| l.quests.contains_key("ii.trail")) && !done(s, "ii.cliff");
    path.iter().enumerate().map(move |(i, q)| {
        let j = match q.id {
            "ii.cliff" if reverse => i + 1,
            "ii.trail" if reverse => i - 1,
            _ => i,
        };
        (j, &path[j])
    })
}

// The training schedule originally used the last encounter's key.
pub(super) fn training_key<'a>(s: &Story, key: &'a str) -> &'a str {
    match key {
        "ii.cliff" if done(s, "ii.trail") => "ii.trail",
        "ii.trail" if !done(s, "ii.cliff") => "ii.cliff",
        _ => key,
    }
}
