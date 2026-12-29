//! Legacy I. Bind the installed zones and quest actions to the guided ledger.
//! The cartridge's one-shot scene changes are opt-in crossings at their
//! source task positions. A crossing never completes a quest.
use super::*;
use crate::{
    eras,
    legacy::{done, third, unlocked},
};
use serde_json::Value;
pub(super) mod terrain;

const ROOMS: usize = 42;

// A room becomes available on foot as soon as the party reaches its
// neighborhood. This is independent of having picked up an optional quest,
// and of the narrower visit-history list used by Flight.
fn gate(room: usize) -> Option<&'static str> {
    Some(match room {
        0 | 1 => return None,
        2 => "i.island.return",
        3 => "i.fruit",
        4 => "i.landing",
        5..=8 => "i.bridge.cross",
        9 => "i.rescue.home",
        10 => "i.raditz",
        11 => "i.yemma",
        12 => "i.princess",
        13 => "i.summit",
        14 => "i.gregory",
        15 => "i.beam",
        16 => "i.revive",
        17..=21 => "i.snow.child",
        22 => "i.city.last",
        23 => "i.battle.road",
        24 => "i.vegeta",
        25..=28 => "i.plant.three",
        29 => "i.relic.east",
        30 => "i.seal.east",
        31 => "i.restore",
        32..=35 => "i.refuge",
        36 | 38 | 39 => "i.ship.road",
        37 => "i.ship",
        40 => "i.tank",
        41 => "i.rage",
        _ => return None,
    })
}

pub(super) fn accessible(s: &Story, room: usize) -> bool {
    if room >= ROOMS || !eras::has(s, eras::START) {
        return false;
    }
    if eras::has(s, eras::SECOND) {
        return s.flag(third::CLEAR);
    }
    if room == 9 && !crater_open(s) {
        return false;
    }
    !eras::has(s, eras::FIRST) && (gate(room).is_none_or(|key| done(s, key)) || unlocked(s, room))
}

fn rect(v: &Value) -> Result<[i32; 4], String> {
    let r: [i32; 4] = serde_json::from_value(v.clone()).map_err(|_| "Invalid Legacy I exit rectangle")?;
    // Source thresholds straddle the map boundary, including -15 on the left.
    if r[0] >= r[2] || r[1] >= r[3] || r.iter().any(|v| !(-32..=2080).contains(v)) {
        return Err("Legacy I rectangle outside map limits".into());
    }
    Ok(r)
}

fn mode(v: &Value) -> Result<u8, String> {
    v.as_u64()
        .filter(|m| (1..=3).contains(m))
        .map(|m| m as u8)
        .ok_or_else(|| "Invalid Legacy I travel mode".into())
}

fn exit(from: usize, dest: &Value, rect: [i32; 4], mode: u8, after: Option<&'static str>) -> Result<Exit, String> {
    let (to, x, y): (usize, i32, i32) =
        serde_json::from_value(dest.clone()).map_err(|_| "Invalid Legacy I destination")?;
    if from >= ROOMS || to >= ROOMS || !(0..2048).contains(&x) || !(0..2048).contains(&y) {
        return Err(format!("Legacy I destination outside the campaign at {from}"));
    }
    Ok(Exit {
        from,
        to,
        rect,
        at: (x, y),
        mode,
        after,
    })
}

fn near(at: &Value) -> Result<[i32; 4], String> {
    let (x, y): (u16, u16) = serde_json::from_value(at.clone()).map_err(|_| "Invalid scene anchor")?;
    let (x, y) = (i32::from(x), i32::from(y));
    if x >= 2048 || y >= 2048 {
        return Err("Scene anchor outside map limits".into());
    }
    Ok([x - 16, y - 16, x + 32, y + 24])
}

// The guided route teaches the beam after Gregory, restores Goku after
// Ginyu and resolves the Krillin scene before the final field. Keep the
// original destinations but wait for the corresponding guided outcomes.
const SCENES: &[(usize, usize, usize, usize, &str)] = &[
    // Quest, action, source, destination, required outcome.
    (23, 2, 9, 10, "i.raditz"),
    (33, 3, 12, 3, "i.fruit"),
    (34, 1, 3, 13, "i.summit"),
    (37, 8, 13, 15, "i.beam"),
    (52, 3, 23, 24, "i.vegeta"),
    (63, 4, 30, 31, "i.restore"),
    (67, 1, 40, 41, "i.rage"),
    (69, 1, 37, 40, "i.tank"),
    (73, 2, 11, 12, "i.princess"),
];

const ADDED: &[(usize, usize, usize, usize, &str)] = &[
    (3, 4, 0, 2, "i.island.return"),
    (21, 3, 6, 9, "i.rescue.home"),
    (55, 0, 29, 29, "i.seal.east"),
];

const OPEN: &[(usize, usize, usize, &str)] = &[
    (8, 0, 4, "i.bridge.cross"),
    (9, 0, 4, "i.bridge.cross"),
    (10, 0, 4, "i.bridge.cross"),
    (21, 1, 6, "i.rescue.home"),
    (21, 2, 6, "i.rescue.home"),
    (32, 0, 12, "i.spirit.guide"),
    (41, 4, 22, "i.city.home"),
];

pub(super) fn read(pack: &Campaign, exits: &mut Vec<Exit>, edits: &mut Vec<Open>) -> Result<(), String> {
    let areas = pack.source.get(..ROOMS).ok_or("Legacy I maps missing")?;
    for (from, area) in areas.iter().enumerate() {
        if area["game"] != 1 || area["index"] != from {
            return Err(format!("Unexpected Legacy I source for room {from}"));
        }
        for zone in area["zones"].as_array().ok_or("Missing Legacy I zones")? {
            if let Some(to) = zone.get("to") {
                exits.push(exit(from, to, rect(&zone["rect"])?, mode(&zone["mode"])?, None)?);
            }
        }
    }
    let quests = &pack.source.get(pack.rooms.len()).ok_or("Missing Legacy I objectives")?["quests"];
    let action = |q: usize, a: usize, kind: &str| {
        let entry = &quests[q]["actions"][a];
        if entry["kind"] != kind {
            return Err(format!("Expected Legacy I {kind} in quest {q} action {a}"));
        }
        Ok(&entry["args"])
    };
    for &(q, a, room, after) in OPEN {
        let arg = action(q, a, "open")?;
        if arg["area"] != room {
            return Err(format!("Invalid collision edit in quest {q}"));
        }
        edits.push(Open {
            stone: (8..=10).contains(&q).then(|| q - 8),
            room,
            rect: rect(&arg["rect"])?,
            after,
        });
    }
    for &(q, a, from, to, after) in ADDED {
        let arg = action(q, a, "exit")?;
        let edge = exit(from, &arg["to"], rect(&arg["rect"])?, mode(&arg["mode"])?, Some(after))?;
        if arg["area"] != from || edge.to != to {
            return Err(format!("Invalid added exit in quest {q}"));
        }
        exits.push(edge);
    }
    // The fourth added rectangle runs backwards. A new extraction that
    // corrects it or changes its destination needs explicit review.
    let duplicate = action(33, 1, "exit")?;
    let bad: [i32; 4] = serde_json::from_value(duplicate["rect"].clone()).map_err(|_| "Invalid fruit exit")?;
    if duplicate["area"] != 12 || bad[2] >= bad[0] || duplicate["to"] != *action(33, 3, "warp")? {
        return Err("Fruit exit no longer duplicates the summit crossing".into());
    }
    for &(q, a, from, to, after) in SCENES {
        let task = &quests[q]["tasks"][0];
        if task["area"] != from {
            return Err(format!("Invalid scene origin in quest {q}"));
        }
        let args = &task["args"];
        let (r, travel_mode) = match task["kind"].as_str() {
            Some("zone") => (rect(&args["rect"])?, mode(&args["mode"])?),
            // Q33's extra exit rectangle is inverted in the verified input.
            // Its direct warp goes to the same summit. Only use that action,
            // anchored at the fruit pickup, never a guessed rectangle.
            Some("item") if q == 33 => (near(&args["at"])?, 1),
            Some("activate" | "defeat") => {
                // Q67's third form replaces the first at this encounter.
                let actor = if q == 67 {
                    34
                } else {
                    args["actor"].as_u64().ok_or("Missing scene actor")?
                };
                let source = areas[from]["actors"]
                    .as_array()
                    .and_then(|rows| rows.iter().find(|row| row["sprite"] == actor))
                    .ok_or_else(|| format!("Missing actor for Legacy I quest {q}"))?;
                (near(&source["at"])?, 1)
            }
            _ => return Err(format!("Unrecognized scene task in quest {q}")),
        };
        let edge = exit(from, action(q, a, "warp")?, r, travel_mode, Some(after))?;
        if edge.to != to {
            return Err(format!("Invalid scene destination in quest {q}"));
        }
        exits.push(edge);
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::campaign::Quest;
    use serde_json::json;

    #[test]
    fn every_requirement_names_a_guided_objective() {
        let main = super::super::super::route::STORY;
        let keys = (0..ROOMS)
            .filter_map(gate)
            .chain(OPEN.iter().map(|row| row.3))
            .chain(ADDED.iter().chain(SCENES).map(|row| row.4));
        for key in keys {
            assert!(
                main.iter().any(|step| step.id == key),
                "Unknown exit prerequisite {key}"
            );
        }
        let mut story = story();
        for step in main.iter().take_while(|step| step.room < ROOMS) {
            if step.id == "i.crater" {
                assert!(!accessible(&story, 9));
                while let Some(i) = super::super::town_task(&story, None) {
                    let id = super::super::steps().nth(i).unwrap().id;
                    story.ledger_mut().unwrap().quests.insert(id.into(), Quest::Complete);
                }
            }
            assert!(accessible(&story, step.room), "{} is blocked by its own gate", step.id);
            story
                .ledger_mut()
                .unwrap()
                .quests
                .insert(step.id.into(), Quest::Complete);
        }
        assert!((0..ROOMS).all(|room| accessible(&story, room)));
    }

    fn story() -> Story {
        let mut s = Story::default();
        s.progress.0 = Some(Default::default());
        s.ledger_mut().unwrap().events.insert(eras::START.into());
        s
    }

    #[test]
    fn doors_do_not_bypass_a_chapter_or_a_handoff() {
        let mut s = story();
        assert!(accessible(&s, 0) && accessible(&s, 1));
        assert!(!accessible(&s, 2) && !accessible(&s, 42));
        s.ledger_mut()
            .unwrap()
            .quests
            .insert("i.island.return".into(), Quest::Complete);
        assert!(accessible(&s, 2) && !accessible(&s, 4));
        s.ledger_mut().unwrap().events.insert(eras::FIRST.into());
        assert!(!accessible(&s, 0));
        s.ledger_mut().unwrap().events.insert(eras::SECOND.into());
        assert!(!accessible(&s, 0));
        s.set_flag(third::CLEAR, true);
        assert!(accessible(&s, 0));
    }

    #[test]
    fn signed_edges_are_valid_but_bad_rectangles_and_destinations_are_not() {
        let r = rect(&json!([-15, 32, 16, 64])).unwrap();
        assert!(rect(&json!([40, 16, 32, 40])).is_err());
        assert!(mode(&json!(0)).is_err());
        assert!(exit(41, &json!([42, 20, 20]), r, 1, None).is_err());
        assert!(exit(41, &json!([1, -1, 20]), r, 1, None).is_err());
    }
}
