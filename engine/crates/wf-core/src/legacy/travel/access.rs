//! Persistent Legacy II field interactions. Keep these receipts in the
//! campaign ledger, separate from native III flags and objective rewards.
use super::*;
use passages::{room, Gate};

pub(super) fn source(r: usize) -> Option<usize> {
    if passage(r) {
        return (r < optional::BASE).then_some(r - PASSAGES);
    }
    Some(second::AREAS.get(r.checked_sub(NAMES.len())?)?.0)
}

#[derive(Clone, Copy)]
struct Barrier {
    id: usize,
    slot: usize,
    level: i32,
    rect: [i32; 4],
    after: &'static str,
}

// An interior opening belongs to the wall itself. Do not spread the
// condition to unrelated exits, in particular either shore of 205.
const WALLS: &[Barrier] = &[
    wall(8, 0, 0, [344, 288, 376, 312], "ii.home"),
    wall(67, 5, 50, [416, 976, 464, 1008], "ii.report"),
    wall(97, 1, 0, [584, 208, 616, 240], "ii.city"),
    wall(205, 0, 0, [168, 296, 200, 328], "ii.south"),
    wall(211, 1, 0, [216, 8, 248, 40], "ii.track"),
    wall(217, 4, 0, [392, 232, 424, 248], "ii.track"),
    wall(230, 2, 50, [208, 40, 240, 72], "ii.track"),
    wall(268, 1, 0, [208, 192, 240, 216], "ii.union"),
    wall(310, 2, 0, [352, 240, 400, 312], "ii.absorb17"),
    wall(323, 4, 0, [248, 56, 280, 88], "ii.wishes"),
];
const fn wall(id: usize, slot: usize, level: i32, rect: [i32; 4], after: &'static str) -> Barrier {
    Barrier {
        id,
        slot,
        level,
        rect,
        after,
    }
}

// Use a region milestone where a geographically close objective belongs
// to a later visit. A connector never grants the guided map's own unlock.
pub(super) fn region(s: &Story, target: usize) -> Option<bool> {
    if !passage(target) {
        return None;
    }
    if eras::has(s, eras::SECOND) {
        return Some(s.flag(third::CLEAR));
    }
    if !eras::has(s, second::JOURNEY) || journey::future(s) {
        return Some(false);
    }
    let key = match source(target)? {
        7..=11 | 15..=18 => "ii.home",
        12..=13 | 22..=25 => "ii.road",
        26..=48 => "ii.return",
        52 | 57 => "ii.return",
        65..=97 => "ii.city",
        98..=121 => "ii.cargo",
        122..=133 => "ii.highway",
        142..=144 => "ii.evacuate",
        167 => "ii.gero",
        173..=174 => "ii.ship",
        180..=206 => "ii.south",
        207..=241 => "ii.track",
        // Open the approach when the mountain ambush is available.
        // Both victories open the final route to the lab.
        243..=247 => return Some(s.ledger().is_some_and(|l| l.quests.contains_key("ii.trail"))),
        248..=260 => return Some(chase::finished(s)),
        268..=271 => "ii.union",
        272..=292 => "ii.shell",
        299..=301 | 305..=312 => "ii.absorb17",
        313..=322 => "ii.broadcast",
        _ => return None,
    };
    Some(done(s, key))
}

pub(super) fn milestone(id: usize) -> Option<&'static str> {
    Some(match id {
        8 => "ii.home",
        13 => "ii.road",
        28 | 55 => "ii.return",
        98 => "ii.cargo",
        173 => "ii.ship",
        184 => "ii.south",
        250 => "ii.trail",
        272 => "ii.shell",
        288 => "ii.imperfect",
        317 => "ii.broadcast",
        _ => return None,
    })
}

fn key(id: usize) -> String {
    format!("ii.field.{}", if id == 288 { 272 } else { id })
}

pub(super) fn cleared(s: &Story, id: usize) -> bool {
    eras::has(s, &key(id))
        || match id {
            268 => done(s, "ii.imperfect"),
            310 => done(s, "ii.absorb18"),
            323 => done(s, "ii.victory"),
            _ => false,
        }
}

pub(super) fn open(w: &mut World, id: usize) {
    w.story.ledger_mut().unwrap().events.insert(key(id));
    if let Some(wall) = WALLS.iter().find(|b| b.id == id) {
        w.col.as_mut().unwrap().mark_both(wall.rect, 1);
    }
}

pub(super) fn restore(s: &Story, col: &mut crate::world::Collision, r: usize) {
    if let Some(wall) = WALLS.iter().find(|b| room(b.id) == r) {
        if cleared(s, wall.id) {
            col.mark_both(wall.rect, 1);
        }
    }
}

pub(super) fn controls(routes: &mut passages::Routes, patrols: bool) {
    let mut append = |id, (x, y): Point, gate, after| {
        if routes.anchors.contains_key(&room(id)) {
            routes.links.push((
                Exit {
                    from: room(id),
                    to: room(id),
                    rect: [x, y, x + 16, y + 8],
                    at: (x, y),
                    mode: 4,
                    after,
                },
                gate,
                Landing::default(),
            ));
        }
    };
    for &Barrier {
        id,
        slot,
        level,
        rect: [x, y, r, b],
        after,
    } in WALLS
    {
        let u = (x + r) / 2 - 8;
        let gate = Gate::interior(slot, level);
        append(id, (u, b), Some(gate), Some(after));
        // A return from the other side of a split field must also let
        // the player interact. The guest wall has a solid building behind it.
        if id != 67 {
            append(id, (u, y - 8), Some(gate), Some(after));
        }
    }
    if patrols {
        append(138, (192, 128), None, None);
        append(322, (144, 184), None, None);
    }
    // Two switches in the side rooms, then three ordered switches. The
    // ordered sequence avoids a combination without an active exit.
    for (id, at) in [
        (148, (200, 80)),
        (153, (68, 488)),
        (154, (464, 176)),
        (47, (124, 88)),
        (48, (84, 88)),
        (40, (144, 104)),
        (38, (144, 104)),
        (39, (144, 104)),
        (156, (104, 112)),
    ] {
        append(
            id,
            at,
            None,
            matches!(id, 148 | 153 | 154 | 156).then_some("ii.gero"),
        );
    }
    // Short flights bridge disconnected shores. Both takeoff and landing
    // require a full player footprint. No collision tiles are erased.
    for (id, a, b, key) in [
        // The scout patrol occupies the bank below the north entrance.
        (49, (144, 32), (144, 64), "ii.depart.future"),
        (55, (248, 176), (224, 176), "ii.return"),
        (55, (248, 320), (208, 320), "ii.return"),
        (66, (256, 360), (256, 344), "ii.city"),
        // The two apartment stairways each sit across a two-row gap.
        (78, (160, 176), (160, 152), "ii.city"),
        (86, (160, 176), (160, 152), "ii.city"),
        (117, (304, 320), (256, 96), "ii.camp"),
        (186, (192, 104), (192, 72), "ii.south"),
        // The Highlands objective and save pad are on the south bank.
        // Its north path to the Goku wall otherwise requires arriving
        // from the opposite side of that wall through Snow Pass.
        (315, (360, 424), (416, 352), "ii.broadcast"),
    ] {
        if id == 49 && !patrols {
            continue;
        }
        for ((x, y), at) in [(a, b), (b, a)] {
            routes.links.push((
                Exit {
                    from: room(id),
                    to: room(id),
                    rect: [x, y, x + 16, y + 8],
                    at,
                    mode: 2,
                    after: Some(key),
                },
                None,
                Landing::default(),
            ));
        }
    }
}

pub(super) fn control_locked(s: &Story, id: usize) -> Option<String> {
    if id == 322 && !eras::has(s, "ii.patrol.322.0") {
        return Some("Defeat the guard".to_string());
    }
    let missing = match id {
        40 => !cleared(s, 47) || !cleared(s, 48),
        38 => !cleared(s, 40),
        39 => !cleared(s, 38),
        _ => false,
    };
    missing.then(|| "Earlier switch needed".to_string())
}

// ALFE conditions have their own namespace. In particular 136 and 151
// must never read the corresponding Buu's Fury flag from the shared save.
pub(super) fn selected(s: &Story, condition: Option<u32>, dest: usize) -> bool {
    let Some(code) = condition else { return true };
    if matches!(code, 138344384 | 138344424 | 138344464 | 138344504) {
        let stage = if cleared(s, 39) {
            34
        } else if cleared(s, 38) {
            33
        } else if cleared(s, 40) {
            32
        } else {
            31
        };
        return source(dest) == Some(stage);
    }
    let flag = match code & 65535 {
        9 => done(s, "ii.dream"),
        11 => done(s, "ii.home"),
        12 => done(s, "ii.road"),
        60 => done(s, "ii.dino"),
        64 => done(s, "ii.camp"),
        77 => done(s, "ii.gero"),
        85 => done(s, "ii.nineteen"),
        113 => chase::finished(s),
        126 => done(s, "ii.pod"),
        129 => done(s, "ii.union"),
        136 => done(s, "ii.imperfect"),
        // The original 138 and 140 setters run in the basement and
        // adjoining room. The guided blueprint hand-in covers both.
        // Keep the early route while that objective is still active.
        138 | 140 => done(s, "ii.blueprints"),
        201 => cleared(s, 148),
        202 => cleared(s, 153),
        203 => cleared(s, 154),
        204 => cleared(s, 156),
        _ => return false,
    };
    (code >> 16 == 1) == flag
}

pub(super) fn supported(code: u32) -> bool {
    matches!(code, 138344384 | 138344424 | 138344464 | 138344504)
        || (matches!(code >> 16, 1 | 2)
            && matches!(
                code & 65535,
                9 | 11
                    | 12
                    | 60
                    | 64
                    | 77
                    | 85
                    | 113
                    | 126
                    | 129
                    | 136
                    | 138
                    | 140
                    | 201
                    | 202
                    | 203
                    | 204
            ))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn story() -> Story {
        let mut s = Story::default();
        s.progress.0 = Some(Default::default());
        s
    }

    fn complete(s: &mut Story, id: &str) {
        s.ledger_mut()
            .unwrap()
            .quests
            .insert(id.into(), Quest::Complete);
    }

    fn press(s: &mut Story, id: usize) {
        assert!(control_locked(s, id).is_none());
        s.ledger_mut().unwrap().events.insert(key(id));
    }

    #[test]
    fn journal_cannot_skip_first_visit_or_spaceship() {
        for (stop, goal) in [
            (222, "ii.cliff"),
            (242, "ii.jungle"),
            (305, "ii.egg"),
            (303, "ii.ship"),
        ] {
            let mut s = story();
            assert!(journal_lock(&s, stop).is_some());
            s.ledger_mut()
                .unwrap()
                .quests
                .insert(goal.into(), Quest::Active);
            assert_eq!(journal_lock(&s, stop).is_some(), stop == 303);
            complete(&mut s, goal);
            assert!(journal_lock(&s, stop).is_none());
        }
    }

    #[test]
    fn room_28_always_selects_one_variant_in_switch_order() {
        let variants = [
            (31, 138344504),
            (32, 138344464),
            (33, 138344424),
            (34, 138344384),
        ];
        for (first, second) in [(47, 48), (48, 47)] {
            let mut s = story();
            for (button, expected) in [
                (None, 31),
                (Some(first), 31),
                (Some(second), 31),
                (Some(40), 32),
                (Some(38), 33),
                (Some(39), 34),
            ] {
                if let Some(id) = button {
                    press(&mut s, id);
                }
                for (dest, code) in variants {
                    assert!(supported(code));
                    assert_eq!(selected(&s, Some(code), room(dest)), dest == expected);
                }
                assert_eq!(control_locked(&s, 40).is_some(), !cleared(&s, second));
                assert_eq!(control_locked(&s, 38).is_some(), expected < 32);
                assert_eq!(control_locked(&s, 39).is_some(), expected < 33);
            }
        }
    }

    #[test]
    fn laboratory_switches_are_independent_of_story_and_native_flags() {
        // The last exit is in 154 but its switch is in 156.
        let switches = [
            (148, 201, 150),
            (153, 202, 162),
            (154, 203, 156),
            (156, 204, 155),
        ];
        for (id, _, _) in switches {
            let mut s = story();
            complete(&mut s, "ii.gero");
            press(&mut s, id);
            for (button, flag, dest) in switches {
                s.set_flag(flag, button != id);
                for (tag, expected) in [(1, button == id), (2, button != id)] {
                    let code = (tag << 16) | flag as u32;
                    assert!(supported(code));
                    assert_eq!(selected(&s, Some(code), room(dest)), expected);
                }
            }
        }
    }

    #[test]
    fn opaque_or_malformed_codes_fail_the_import_filter() {
        for code in [0, 9, 0x30009, 0x10000, 0x200cd, 138344385, u32::MAX] {
            assert!(!supported(code));
        }
        let s = story();
        assert!(selected(&s, None, room(28)));
        assert!(!selected(&s, Some(0), room(28)));
    }

    #[test]
    fn both_gero_orders_require_two_wins_for_the_lab() {
        for (first, second) in [("ii.trail", "ii.cliff"), ("ii.cliff", "ii.trail")] {
            let mut s = story();
            s.event(second::JOURNEY);
            complete(&mut s, "ii.depart.future");
            complete(&mut s, "ii.track");
            for (n, goal) in [first, second, "ii.wake"].into_iter().enumerate() {
                s.ledger_mut().unwrap().begin(goal);
                assert_eq!(selected(&s, Some(0x10000 | 113), room(253)), n == 2);
                assert_eq!(selected(&s, Some(0x20000 | 113), room(245)), n < 2);
                assert_eq!(region(&s, room(250)), Some(n == 2));
                assert_eq!(region(&s, room(243)), Some(n > 0 || first == "ii.trail"));
                complete(&mut s, goal);
            }
        }
    }

    #[test]
    fn only_completed_objectives_change_story_selectors() {
        for (flag, quest) in [
            (9, "ii.dream"),
            (11, "ii.home"),
            (12, "ii.road"),
            (60, "ii.dino"),
            (64, "ii.camp"),
            (77, "ii.gero"),
            (85, "ii.nineteen"),
            (126, "ii.pod"),
            (129, "ii.union"),
            (136, "ii.imperfect"),
            (138, "ii.blueprints"),
            (140, "ii.blueprints"),
        ] {
            let mut s = story();
            s.ledger_mut()
                .unwrap()
                .quests
                .insert(quest.into(), Quest::Active);
            for finished in [false, true] {
                if finished {
                    complete(&mut s, quest);
                }
                for (tag, expected) in [(1, finished), (2, !finished)] {
                    let code = (tag << 16) | flag;
                    assert!(supported(code));
                    assert_eq!(selected(&s, Some(code), room(28)), expected, "{quest}");
                }
            }
        }
    }

    #[test]
    fn variant_cutoffs_do_not_unlock_neighboring_barriers() {
        let walls = [
            (268, 136, "ii.imperfect"),
            (310, 151, "ii.absorb18"),
            (323, 195, "ii.victory"),
        ];
        for (id, flag, quest) in walls {
            let mut s = story();
            s.set_flag(flag, true);
            s.ledger_mut()
                .unwrap()
                .quests
                .insert(quest.into(), Quest::Active);
            assert!(!cleared(&s, id));
            complete(&mut s, quest);
            for (other, _, _) in walls {
                assert_eq!(cleared(&s, other), id == other);
            }
        }
    }

    #[test]
    fn both_trophy_variants_keep_one_receipt_across_distinct_milestones() {
        assert_eq!(milestone(272), Some("ii.shell"));
        assert_eq!(milestone(288), Some("ii.imperfect"));
        for (id, other) in [(272, 288), (288, 272)] {
            let mut s = story();
            complete(&mut s, "ii.shell");
            complete(&mut s, "ii.imperfect");
            assert!(!cleared(&s, 272) && !cleared(&s, 288));
            press(&mut s, id);
            assert!(cleared(&s, 272) && cleared(&s, 288));
            assert!(!cleared(&s, 230));
            assert!(!s.ledger_mut().unwrap().events.insert(key(other)));
        }
    }

    #[test]
    fn road_access_closes_during_the_future_visit_and_until_credits() {
        let mut s = story();
        s.ledger_mut()
            .unwrap()
            .events
            .insert(second::JOURNEY.into());
        complete(&mut s, "ii.home");
        assert_eq!(region(&s, room(7)), Some(false));
        complete(&mut s, "ii.depart.future");
        assert_eq!(region(&s, room(7)), Some(true));
        assert_eq!(region(&s, room(13)), Some(false));
        complete(&mut s, "ii.road");
        assert_eq!(region(&s, room(13)), Some(true));
        assert_eq!(region(&s, room(28)), Some(false));
        complete(&mut s, "ii.return");
        assert_eq!(region(&s, room(28)), Some(true));
        complete(&mut s, "ii.farewell");
        assert_eq!(region(&s, room(13)), Some(false));
        complete(&mut s, "ii.report");
        assert_eq!(region(&s, room(13)), Some(true));
        s.ledger_mut().unwrap().events.insert(eras::SECOND.into());
        assert_eq!(region(&s, room(13)), Some(false));
        s.set_flag(third::CLEAR, true);
        assert_eq!(region(&s, room(13)), Some(true));
    }
}
