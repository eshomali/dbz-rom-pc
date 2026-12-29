//! Short, deliberate flights between otherwise separate parts of a field.
//! The endpoints are authored for this campaign, in top-left foot pixels.
//! Flood the 16x8 walk footprint with the seven quest openings applied,
//! keeping components containing an arrival, objective, patrol, obstacle or exit. Each pair
//! crosses one gap, fits the original flight grid over its entire segment
//! and lands on ground with a walkable step even before collision edits.
//! These crossings don't change the walking mask or complete objectives.
use super::{Exit, Point};

const CROSSINGS: &[(usize, Point, Point, &str)] = &[
    // The egg is on a separate ledge, accessible before the bridge.
    (4, (1104, 248), (1104, 168), "i.landing"),
    // The south bank stays out of reach until the bridge is repaired.
    (4, (200, 592), (200, 648), "i.bridge.cross"),
    // HFIL's three spirits occupy separate islands off the arrival path.
    (12, (488, 96), (488, 48), "i.princess"),
    (12, (896, 720), (896, 672), "i.princess"),
    (12, (56, 80), (56, 32), "i.princess"),
    // From the ruins to the refuge, then to the eastern houses.
    (31, (176, 416), (176, 240), "i.restore"),
    (31, (584, 200), (680, 200), "i.restore"),
    // Leave room to move up and right to the existing roof exit (124, 16).
    (38, (112, 88), (112, 24), "i.ship.road"),
    // The riverbank and three temple ledges have breakables but no
    // permanent ground route. Keep every passage inside the same field.
    (5, (120, 224), (120, 312), "i.bridge.cross"),
    (28, (456, 224), (456, 168), "i.plant.three"),
    (28, (856, 360), (856, 304), "i.plant.three"),
    (28, (824, 528), (824, 472), "i.plant.three"),
    // The refuge and the ship road have six more isolated patrol ledges.
    // Each launch stays on its side of the story gate.
    (31, (200, 136), (104, 136), "i.restore"),
    (31, (864, 416), (864, 456), "i.restore"),
    (31, (672, 240), (672, 408), "i.restore"),
    (31, (448, 288), (448, 344), "i.restore"),
    (31, (296, 296), (296, 328), "i.restore"),
    (34, (504, 104), (504, 24), "i.refuge"),
];

pub(super) fn append(exits: &mut Vec<Exit>) {
    for &(room, a, b, after) in CROSSINGS {
        for ((x, y), at) in [(a, b), (b, a)] {
            exits.push(Exit {
                from: room,
                to: room,
                rect: [x, y - 4, x + 16, y + 12],
                at,
                mode: 2,
                after: Some(after),
            });
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::legacy::route::STORY;

    #[test]
    fn crossings_are_reversible_and_open_before_their_objectives() {
        let mut exits = vec![];
        append(&mut exits);
        assert_eq!(exits.len(), 36);
        for edge in &exits {
            let [x, y, right, bottom] = edge.rect;
            let launch = ((x + right) / 2 - 8, (y + bottom) / 2 - 4);
            assert_ne!(edge.at, launch);
            assert_eq!(edge.from, edge.to);
            assert_eq!(edge.mode, 2);
            assert!(exits.iter().any(|back| {
                back.from == edge.from
                    && back.at == launch
                    && back.after == edge.after
                    && (back.rect[0], back.rect[1] + 4) == edge.at
            }));
            let needed = match edge.from {
                4 if launch.0 == 1104 => "i.landing",
                4 => "i.bridge.cross",
                5 => "i.rescue.girl",
                12 => "i.spirit.east",
                28 => "i.relic.west",
                31 => "i.refuge",
                34 => "i.ship.road",
                38 => "i.ship.road",
                _ => unreachable!(),
            };
            let index = |key: &str| STORY.iter().position(|step| step.id == key).unwrap();
            assert!(index(edge.after.unwrap()) <= index(needed));
        }
    }
}
