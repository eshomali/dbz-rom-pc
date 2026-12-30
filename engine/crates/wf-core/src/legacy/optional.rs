//! Journal outings. The persistent ID is the II event flag (or a local
//! drill ID), never a map index. Alternate versions of a map cannot pay twice.
use super::*;
use crate::{
    campaign::Fighter::{self, *},
    fieldcontent::{AreaDef, FieldData},
    input::{A, B, DOWN, LEFT, RIGHT, UP},
};

pub(super) const BASE: usize = 600;
pub const PAGES: &[&str] = &[
    "37   Golden Capsules",
    "38   Missing Namekians",
    "Sparring",
    "Trophies + Hercule",
    "Memories of West City",
    "Memories of friends",
    "Memories of the barrier",
    "Stat capsules",
];
const START: [usize; 9] = [0, 30, 39, 42, 52, 65, 74, 84, 84 + collect::STOPS.len()];

pub(super) struct Stop(pub(super) u16, pub(super) usize, pub(super) Point, pub(super) &'static str);
const STOPS: &[Stop] = &[
    Stop(206, 149, (208, 112), "Meet the researcher"),
    Stop(33, 65, (296, 1200), "Collect an autograph"),
    Stop(134, 279, (144, 176), "Meet the angler"),
    Stop(56, 80, (104, 128), "Pick up the bait"),
    Stop(218, 65, (376, 296), "Trade the autograph"),
    Stop(219, 279, (144, 176), "Trade the bait"),
    Stop(220, 130, (64, 224), "The southern trail"),
    Stop(221, 120, (80, 320), "A local tip"),
    Stop(222, 229, (96, 480), "Ice shelf"),
    Stop(223, 112, (272, 648), "Warlord camp"),
    Stop(224, 102, (1256, 280), "Far eastern path"),
    Stop(225, 275, (472, 536), "Beyond the outskirts"),
    Stop(226, 204, (280, 56), "North ledge"),
    Stop(227, 190, (128, 304), "South island"),
    Stop(228, 205, (288, 304), "Lower pass"),
    Stop(229, 293, (936, 208), "East of town"),
    Stop(230, 65, (56, 232), "West City"),
    Stop(231, 96, (440, 144), "Jungle approach"),
    Stop(232, 202, (244, 256), "Rocky pass"),
    Stop(233, 79, (128, 248), "City lane"),
    Stop(234, 310, (88, 504), "Island trail"),
    Stop(235, 286, (136, 104), "Gingertown approach"),
    Stop(236, 25, (200, 336), "Near home"),
    Stop(237, 178, (164, 112), "Island approach"),
    Stop(238, 246, (128, 256), "Mountain foot"),
    Stop(239, 237, (112, 272), "High trail"),
    Stop(240, 244, (328, 280), "Mountain path"),
    Stop(241, 23, (256, 392), "Southern woods"),
    Stop(242, 99, (224, 328), "Jungle"),
    Stop(1, 149, (208, 112), "Return all 25"),
    Stop(211, 145, (216, 216), "Visit Capsule lobby"),
    Stop(291, 261, (408, 216), "Lookout approach"),
    Stop(292, 89, (120, 184), "City center"),
    Stop(293, 96, (304, 176), "Jungle approach"),
    Stop(294, 55, (208, 216), "Landing site trail"),
    Stop(295, 311, (152, 176), "Island path"),
    Stop(296, 213, (168, 136), "Northern path"),
    Stop(297, 30, (240, 136), "Forest path"),
    Stop(298, 166, (336, 264), "Send everyone home"),
    Stop(212, 175, (128, 136), "Ring 1   Footwork"),
    Stop(213, 175, (128, 136), "Ring 2   Counter"),
    Stop(214, 175, (128, 136), "Ring 3   Combination"),
    Stop(302, 292, (280, 256), "Gohan trophy"),
    Stop(303, 174, (156, 96), "Piccolo trophy"),
    Stop(305, 110, (144, 80), "Trunks trophy"),
    Stop(306, 232, (248, 80), "Vegeta trophy"),
    Stop(400, 175, (128, 136), "Hercule   Warm up"),
    Stop(401, 175, (128, 136), "Hercule   Sidestep"),
    Stop(402, 175, (128, 136), "Hercule   Feint"),
    Stop(403, 175, (128, 136), "Hercule   Rush"),
    Stop(404, 175, (128, 136), "Hercule   Final round"),
    Stop(196, 67, (432, 984), "Hercule   The finale"),
];

// Keep all historical room numbers and the four original pages stable.
// These are optional visits. They remember local hand-ins, never award a
// second copy of a story item or mutate a native III quest flag.
const VISITS: &[Stop] = &[
    Stop(4, 20, (168, 240), "School book"),
    Stop(48, 65, (296, 1200), "Parade food"),
    Stop(34, 65, (296, 1200), "Parade music"),
    Stop(57, 65, (280, 960), "Parade rendezvous"),
    Stop(58, 90, (256, 368), "Mayor's request"),
    Stop(62, 90, (256, 456), "Village report"),
    Stop(65, 121, (112, 128), "Recover the city key"),
    Stop(66, 90, (280, 376), "Return the city key"),
    Stop(23, 160, (104, 136), "Bulma's order"),
    Stop(24, 91, (216, 112), "Electronics exchange"),
    Stop(22, 160, (104, 136), "Return the parts"),
    Stop(208, 146, (144, 144), "Check the scouter"),
    Stop(210, 155, (272, 240), "Industrial spy"),
    Stop(144, 263, (104, 196), "Meet at the Lookout"),
    Stop(154, 147, (488, 576), "Find Roshi"),
    Stop(156, 149, (384, 136), "Bulma's workshop"),
    Stop(157, 160, (200, 220), "Watch the broadcast"),
    Stop(45, 149, (384, 136), "Check the radar"),
    Stop(215, 294, (136, 88), "Roshi and Gohan"),
    Stop(216, 294, (136, 88), "Roshi and Piccolo"),
    Stop(217, 294, (136, 88), "Roshi and Vegeta"),
    Stop(195, 261, (760, 416), "Dende after the Games"),
    Stop(91, 218, (288, 512), "Survey the barrier"),
    Stop(97, 219, (33, 173), "North generator"),
    Stop(112, 241, (94, 135), "Ice generator"),
    Stop(114, 252, (248, 304), "Collect left part"),
    Stop(117, 247, (304, 312), "Install left part"),
    Stop(115, 252, (288, 304), "Collect center part"),
    Stop(118, 247, (304, 312), "Install center part"),
    // 116 already belongs to saves with the original grouped pickup.
    Stop(1116, 252, (328, 304), "Collect right part"),
    Stop(119, 247, (304, 312), "Install right part"),
    Stop(123, 252, (230, 381), "Lab generator"),
];

fn stops() -> impl Iterator<Item = &'static Stop> {
    STOPS.iter().chain(VISITS).chain(collect::STOPS)
}
pub(super) fn stop(index: usize) -> &'static Stop {
    if index < STOPS.len() {
        &STOPS[index]
    } else if index < STOPS.len() + VISITS.len() {
        &VISITS[index - STOPS.len()]
    } else {
        &collect::STOPS[index - STOPS.len() - VISITS.len()]
    }
}

pub fn maps() -> impl Iterator<Item = String> {
    stops().map(|p| format!("l2_{:03}", p.1))
}

pub(super) fn install(field: &mut FieldData, strings: &mut Vec<Vec<u16>>) -> Result<Vec<Target>, String> {
    let mut targets = vec![];
    for (i, (stop, map)) in stops().zip(maps()).enumerate() {
        let area = (BASE + i + 1) as i32;
        let name_id = strings.len() as i64;
        strings.push(stop.3.encode_utf16().collect());
        field.areas.insert(
            (WORLD, area),
            AreaDef {
                world: WORLD,
                area,
                key: format!("ii.journal.{}", stop.0),
                name: Some(stop.3.into()),
                maps: vec![map],
                variant_selector: 0,
                name_id,
                banner: stop.3.into(),
                on_enter: None,
                on_leave: None,
                song: music::legacy_ii(stop.1),
                combat: false,
                objects: vec![],
                rom: 0,
            },
        );
        let map = field
            .area(WORLD, area)
            .and_then(|a| field.map_of(a, 1))
            .ok_or_else(|| format!("Missing journal map {}", stop.1))?;
        let col = field.collision(map);
        let (at, stride) = [9, 7, 5, 4]
            .into_iter()
            .find_map(|r| install::nearest(&col, stop.2, r, &[]).ok().map(|at| (at, r * 8)))
            .ok_or_else(|| format!("No walkable journal approach for {}", stop.0))?;
        targets.push(Target {
            at,
            landing: (at.0 - stride, at.1),
        });
    }
    Ok(targets)
}
pub fn is_field(room: usize) -> bool {
    (BASE..BASE + STOPS.len() + VISITS.len() + collect::STOPS.len()).contains(&room)
}
pub fn guest(room: usize) -> bool {
    (BASE + START[3] + 4..BASE + START[4]).contains(&room)
}
/// The circuit borrows the named III form's art, never its no-XP record
/// or the sprite-less Balanced Dojo form (45). Keep the real party intact.
pub const GUEST_FORM: i32 = 47;

pub fn is_guest(w: &World) -> bool {
    w.field.as_ref().is_some_and(|f| {
        f.area.world == WORLD && f.area.area > 0 && enabled(&w.data)
            && (guest((f.area.area - 1) as usize)
                || matches!(f.journey, Panel::Guest | Panel::GuestMap { .. } | Panel::Fade(Change::Excursion)))
    })
}

pub fn guest_portrait(w: &World) -> Option<u16> {
    // The form's first portrait byte uses the same +8 bias as Status.
    Some(w.data.form(GUEST_FORM)?.portraits[0].checked_sub(8)? as u16)
}

fn receipt(id: u16) -> String {
    format!("optional.{id}")
}
const PARTS: [(u16, u16); 3] = [(114, 117), (115, 118), (1116, 119)];
pub(super) fn recorded(s: &Story, id: u16) -> bool {
    s.ledger().is_some_and(|l| l.rewards.contains(&receipt(id)))
}
pub(super) fn has(s: &Story, id: u16) -> bool {
    recorded(s, id) || match id {
        190 => eras::has(s, "ii.field.322"),
        114 | 115 | 1116 => recorded(s, 116),
        117..=119 => recorded(s, 93),
        _ => false,
    }
}
fn carrying(s: &Story) -> usize {
    PARTS.iter().filter(|&&(part, fitted)| has(s, part) && !has(s, fitted)).count()
}
fn total(s: &Story, marks: std::ops::RangeInclusive<u16>) -> usize {
    marks.filter(|&id| has(s, id)).count()
}
pub(super) fn trophies(s: &Story) -> usize {
    [302, 303, 305, 306].into_iter().filter(|&id| has(s, id)).count()
}
pub(super) fn guest_ready(s: &Story) -> bool {
    trophies(s) == 4 && guest_level(s) == 50
}
pub fn guest_level(s: &Story) -> usize {
    40 + total(s, 400..=404) * 2
}
fn fighter(id: u16) -> Option<Fighter> {
    Some(match id {
        302 => Gohan,
        303 => Piccolo,
        305 => FutureTrunks,
        306 => Vegeta,
        _ => return None,
    })
}

// Required durable facts, independent of the leader at save time.
fn needs(s: &Story, id: u16) -> Option<&'static str> {
    let yes = |flag| has(s, flag);
    Some(match id {
        190 | 244..=271 | 1190 => return collect::needs(s, id),
        4 if !done(s, "ii.home") => "Go home first",
        48 if !done(s, "ii.meal") => "Finish the jungle rescue",
        34 if !yes(48) => "Bring the parade food",
        34 if !done(s, "ii.music") => "Find the missing record",
        57 if !yes(34) => "Bring the parade music",
        58 if !yes(57) => "Meet at the parade",
        62 if !yes(58) => "Speak to the mayor",
        62 if !done(s, "ii.dino") => "Defend the nest",
        65 if !yes(62) => "Hear the village report",
        66 if !yes(65) => "Visit the village",
        23 if !done(s, "ii.cargo") => "Return the crates",
        24 if !yes(23) => "Collect Bulma's order",
        22 if !yes(24) => "Visit the electronics shop",
        208 if !yes(22) => "Return with the parts",
        210 if !yes(208) => "Check the scouter",
        210 if !done(s, "ii.gravity") => "Defeat the intruder",
        144 if !done(s, "ii.cure") => "Wait for Goku's recovery",
        154 if !done(s, "ii.perfect") => "Face Perfect Cell",
        156 | 157 if !yes(154) => "Find Roshi first",
        157 if !done(s, "ii.broadcast") => "Hear Cell's challenge",
        45 if !yes(156) => "Visit the workshop",
        45 if !eras::has(s, "ii.radar") => "Meet Dende first",
        215..=217 if !done(s, "ii.training.end") => "Finish training first",
        195 if !done(s, "ii.victory") => "Win the Cell Games",
        91 if !done(s, "ii.track") => "Reach the north pass",
        97 | 112 | 114 | 115 | 116 | 1116 if !yes(91) => "Survey the barrier",
        114 | 115 | 116 | 1116 if !chase::finished(s) => "Finish chasing Gero",
        117 if !yes(114) => "Collect the left part",
        118 if !yes(115) => "Collect the center part",
        119 if !yes(1116) => "Collect the right part",
        93 if !yes(116) => "Collect all three parts",
        123 if !PARTS.iter().all(|&(_, fitted)| yes(fitted)) => "Fit all three parts",
        206 if !done(s, "ii.city") => "Reach West City",
        33 | 134 | 56 | 218..=242 | 1 if !yes(206) => "Meet the researcher first",
        56 if !yes(134) => "Speak to the angler first",
        134 | 56 | 219 | 225 | 229 | 235 if !done(s, "ii.imperfect") => "Reach Gingertown first",
        220..=224 | 242 if !done(s, "ii.cargo") => "Recover the cargo first",
        226..=228 | 232 | 234 | 237 if !done(s, "ii.south") => "Travel south first",
        238..=240 if !chase::finished(s) => "Finish chasing Gero",
        218 if !yes(33) => "Bring the autograph",
        219 if !yes(56) => "Bring the bait",
        1 if total(s, 218..=242) != 25 => "Find all 25 capsules",
        211 if !done(s, "ii.perfect") => "Resolve the Cell encounter",
        291..=298 if !yes(211) => "Visit Capsule lobby first",
        298 if total(s, 291..=297) != 7 => "Find all seven Namekians",
        212 if !done(s, "ii.gravity") => "Complete gravity training",
        213 | 214 if !yes(id - 1) => "Win the previous round",
        302 | 303 | 305 | 306 if !done(s, "ii.report") => "Finish the future story",
        400 if trophies(s) != 4 => "Earn all four trophies",
        401..=404 if !yes(id - 1) => "Win the previous round",
        196 if guest_level(s) < 50 => "Hercule needs level 50",
        _ => {
            if let Some(who) = fighter(id) {
                if !s.ledger().is_some_and(|l| l.roster.contains_key(&who))
                    || s.chars.get(who.slot()).is_none_or(|c| c.rec.level < 50)
                {
                    return Some("Need Lv 50 - try sparring");
                }
            }
            return None;
        }
    })
}
pub(super) fn valid(s: &Story) -> bool {
    let Some(l) = s.ledger() else { return false };
    // Historical saves can own all three parts in transit. They may finish
    // installing them one at a time, but cannot claim duplicate pickups.
    if recorded(s, 116) {
        if PARTS.iter().any(|&(part, fitted)| recorded(s, part) || recorded(s, 93) && recorded(s, fitted)) {
            return false;
        }
    } else if carrying(s) > 1 {
        return false;
    }
    l.rewards
        .iter()
        .filter_map(|key| key.strip_prefix("optional."))
        .all(|key| {
            eras::has(s, second::JOURNEY)
                && key.parse::<u16>().is_ok_and(|id| {
                    key == id.to_string() && id != 190 && (matches!(id, 93 | 116) || stops().any(|p| p.0 == id))
                        && needs(s, id).is_none()
                })
        })
}
// Old saves can have no battles left and a reserve below the trophy
// threshold. Practice pays only the remaining shortfall, never a second
// round prize. The normal route closes the ring after three wins.
const CONTENDERS: [Fighter; 4] = [Gohan, Piccolo, FutureTrunks, Vegeta];
fn practice(s: &Story, id: u16) -> bool {
    id == 214
        && has(s, 214)
        && done(s, "ii.report")
        && CONTENDERS
            .into_iter()
            .any(|who| s.chars.get(who.slot()).is_some_and(|c| c.rec.level < 50))
}
pub(super) fn blocked(s: &Story, id: u16) -> Option<&'static str> {
    if has(s, id) && !practice(s, id) {
        return Some("Complete");
    }
    if confined(s) || journey::future(s) {
        return Some("Return to the present first");
    }
    if let Some(reason) = needs(s, id) {
        return Some(reason);
    }
    if PARTS.iter().any(|&(part, _)| part == id) && carrying(s) != 0 {
        return Some("Install the part you have");
    }
    if let Some(reason) = travel::journal_lock(s, id) {
        return Some(reason);
    }
    // The cleared campaign uses the preserved roster, as with the trophies.
    if !eras::has(s, eras::SECOND) {
        match id {
            215 if s.current != Gohan.slot() as i32 => return Some("Bring Gohan"),
            216 if s.current != Piccolo.slot() as i32 => return Some("Bring Piccolo"),
            217 if s.current != Vegeta.slot() as i32 => return Some("Bring Vegeta"),
            _ => {}
        }
    }
    if fighter(id).is_some_and(|who| !eras::has(s, eras::SECOND) && s.current != who.slot() as i32) {
        return Some("Select this fighter in Party");
    }
    None
}
pub struct Entry {
    pub id: u16,
    pub bout: bool,
    pub map: usize,
    pub title: &'static str,
    pub locked: Option<&'static str>,
    pub progress: String,
    pub count: usize,
    pub result: &'static str,
}
fn entry(s: &Story, n: usize, page: usize) -> Entry {
    let &Stop(id, map, _, title) = stop(n);
    let title = if practice(s, id) { "Extra practice" } else { title };
    let result = match id {
        190 | 244..=271 | 1190 => "Choose a fighter.",
        214 if practice(s, id) => "Up to 500 XP per contender\nbelow Lv 50. No repeat prize.",
        // These markers revisit a past scene. A late visit cannot put an
        // earlier speaker back into the present or reissue a story item.
        4 => "Gohan found his school book.\nThere was still time to study.",
        48 => "The food arrived for the parade.\nAll they needed was music.",
        34 => "The music started.\nThe parade could begin.",
        57 => "The way to Piccolo opened.\nThe mayor needed help.",
        58 => "The mayor asked for help.\nThe village was in trouble.",
        62 => "The village was safe.\nThe city key was still missing.",
        65 => "You found the city key.\nIt belonged to the mayor.",
        66 => "The mayor got the key back.\nThe search was over.",
        23 => "Bulma needed a scouter part.\nShe wrote a note for the shop.",
        24 => "The clerk took the note and\nhanded over the part.",
        22 => "Bulma fitted the new part.\nThe scouter worked again.",
        208 => "The scouter picked up a signal\nnear the gravity room.",
        210 => "The intruder dropped a red\naccess card.",
        144 => "Goku was back at the Lookout.\nThe chamber was ready.",
        154 => "Roshi had news about Cell.\nBulma was in her workshop.",
        156 => "Bulma checked the equipment\nin her workshop.",
        157 => "The Briefs family watched Cell\nannounce the Games.",
        45 => "Bulma checked the radar.\nIt tracked all seven signals.",
        215 => "Gohan learned a charged kick.\nHold X and release in II.",
        216 => "Piccolo learned a spin punch.\nHold X and release in II.",
        217 => "Vegeta learned a two-fist slam.\nHold X and release in II.",
        195 => "Dende was at the Lookout\nafter the Cell Games.",
        91 => "Three generators fed the wall.\nEach had its own controls.",
        97 | 112 | 123 if [97, 112, 123].into_iter().all(|g| g == id || has(s, g)) =>
            "All three generators went off.\nThe barrier came down.",
        97 | 112 | 123 => "Three switches clicked off.\nThe generator went quiet.",
        114 => "You picked up the left part.\nTake it to the relay.",
        115 => "You picked up the center part.\nTake it to the relay.",
        1116 => "You picked up the right part.\nTake it to the relay.",
        117 => "The left switch had power.",
        118 => "The center switch had power.",
        119 => "The right switch had power.",
        206 => "Find 25 Golden Capsules.\nThree come from local people.",
        33 => "Take the autograph to the fan.",
        134 => "The angler needs fresh bait.",
        56 => "Return to the angler with bait.",
        218 | 219 => "Trade complete. Capsule found!",
        1 => "Golden Capsule earned!   +250 Z\nLand near journal targets.",
        211 => "Seven friends are stranded.\nMark their trails in the journal.",
        291..=297 => "Another friend is safe.",
        298 => "All seven are aboard!   +250 Z\nTheir ship heads to New Namek.",
        212..=214 => "Round won!   +500 XP per fighter\nGohan earns 3 stat points.",
        302 | 303 | 305 | 306 if trophies(s) == 3 => "Four trophies! Hercule joins\nat Lv 40 for his own circuit.",
        302 | 303 | 305 | 306 => "Trophy earned. Four unlock\nHercule's training circuit.",
        400..=404 => "Hercule gains two levels!",
        196 => "The crowd cheers. This time he\nshares the victory.    +500 Z",
        _ => "Golden Capsule found!",
    };
    let progress = match page {
        7 => format!("{}/30 found", collect::STOPS.iter().filter(|p| has(s, p.0)).count()),
        0 => format!("{}/25 capsules", total(s, 218..=242)),
        1 => format!("{}/7 rescued", total(s, 291..=297)),
        2 => format!("{}/3 rounds", total(s, 212..=214)),
        6 => format!("{}/3 off", [97, 112, 123].into_iter().filter(|&g| has(s, g)).count()),
        4 | 5 => {
            let group = &VISITS[START[page] - STOPS.len()..START[page + 1] - STOPS.len()];
            format!("{}/{} memories", group.iter().filter(|p| has(s, p.0)).count(), group.len())
        }
        _ if trophies(s) < 4 => format!("{}/4 trophies", trophies(s)),
        _ => format!("Hercule Lv {}", guest_level(s)),
    };
    Entry {
        id,
        bout: bout(s, id),
        map,
        title,
        locked: blocked(s, id),
        progress,
        count: START[page + 1] - START[page],
        result,
    }
}
pub fn journal(s: &Story, page: usize, index: usize) -> Entry {
    entry(s, START[page] + index, page)
}
pub fn outing(s: &Story, room: usize) -> Entry {
    let n = room - BASE;
    entry(s, n, START.partition_point(|&k| k <= n) - 1)
}

fn bout(s: &Story, id: u16) -> bool {
    matches!(id, 212..=214 | 400..=404) && !practice(s, id)
}

pub const FINALE: [(&str, &str); 3] = [
    ("Announcer", "Five rounds. Five wins.\nWho wants to hear from the champ?"),
    ("Hercule", "I brought four trophies today.\nLook at the names on them."),
    ("Hercule", "Gohan, Piccolo, Trunks, Vegeta!\nCome up here. Take a bow!"),
];

/// Bring the four trophy winners on stage for the last line. These are
/// presentation objects. Neither the guest nor the party changes slots.
pub(crate) fn stage(w: &World, out: &mut wf_view::RenderView) {
    use wf_view::{SpriteDraw, FrameSel, SpriteEffect};
    if !is_guest(w) { return; }
    let Some(h) = hud(w) else { return };
    if !matches!(h.panel, Panel::Finale { page: 2 } | Panel::Found) || stop(h.room - BASE).0 != 196 {
        return;
    }
    let Some(vegeta) = w.data.form(26) else { return };
    for (i, (sheet, fallback, offset)) in [(900, 753, -33), (213, 213, -65), (912, 828, 33), (vegeta.gfx - 9, vegeta.gfx - 9, 65)]
        .into_iter().enumerate()
    {
        let Some(sp) = w.data.sprite(sheet).or_else(|| w.data.sprite(fallback)) else { continue };
        let Some(pose) = sp.anim_raw(1).and_then(|a| a.steps(0).first()) else { continue };
        out.sprites.push(SpriteDraw {
            entity: u32::MAX - 80 - i as u32,
            sheet: format!("sprites/{}", sp.id),
            frame: FrameSel::Frame { index: pose.frame, flip: pose.flip },
            x: h.hero.0 + offset, y: h.hero.1, priority: 3, mirror: false, effect: SpriteEffect::None,
        });
    }
}

pub fn sequence(id: u16) -> &'static [u16] {
    match id {
        212 => &[LEFT, RIGHT, A],
        213 => &[UP, LEFT, DOWN, A],
        214 => &[DOWN, RIGHT, A, UP, A],
        97 => &[LEFT, UP, RIGHT],
        112 => &[UP, RIGHT, DOWN],
        117 => &[LEFT, A],
        118 => &[UP, A],
        119 => &[RIGHT, A],
        123 => &[RIGHT, DOWN, LEFT],
        215 => &[UP, LEFT, A],
        216 => &[DOWN, RIGHT, LEFT, A],
        217 => &[RIGHT, UP, A, LEFT, A],
        400 => &[RIGHT, LEFT, A],
        401 => &[UP, DOWN, LEFT, A],
        402 => &[LEFT, UP, RIGHT, DOWN, A],
        403 => &[RIGHT, A, LEFT, A, UP, A],
        404 => &[DOWN, LEFT, UP, RIGHT, A, UP, A],
        _ => &[],
    }
}

/// Roshi's lesson adds a held melee follow-up without occupying a ki slot.
/// The receipt is scoped to the actual fighter, including between rounds.
pub(crate) fn lesson(w: &World) -> Option<u16> {
    let s = &w.story;
    if !w.field.as_ref().is_some_and(|f| f.area.world == WORLD && f.combat && !f.busy)
        || !s.flag(COMBAT) || !eras::has(s, second::JOURNEY) || eras::has(s, eras::SECOND)
    {
        return None;
    }
    let id = match s.current as usize {
        slot if slot == Gohan.slot() => 215,
        slot if slot == Piccolo.slot() => 216,
        slot if slot == Vegeta.slot() => 217,
        _ => return None,
    };
    recorded(s, id).then_some(id)
}
pub(super) fn home(s: &Story) -> usize {
    current(s).and_then(|i| all_steps().nth(i)).map_or(0, |q| q.room)
}
pub(super) fn claim(w: &mut World, index: usize, from: AreaId, to: AreaId) {
    let Some(stop) = stops().nth(index) else { return };
    if collect::item(stop.0).is_some() { return; }
    let s = &mut w.story;
    let id = stop.0;
    if from.area != (BASE + index + 1) as i32 || to.area != (home(s) + 1) as i32 || blocked(s, id).is_some() {
        return;
    }
    award(w, id);
}
pub(super) fn award(w: &mut World, id: u16) {
    let s = &mut w.story;
    if practice(s, id) {
        let curve = w.data.curve();
        let Some(limit) = curve.at(50) else { return };
        for who in CONTENDERS {
            let slot = who.slot();
            let r = &mut s.chars[slot].rec;
            if r.xp < limit {
                let template = w.data.chars.iter().find(|c| c.index == slot as i32);
                curve.award(r, 500.min(limit - r.xp), template, &mut w.rng);
            }
        }
        return;
    }
    if !s.ledger_mut().unwrap().rewards.insert(receipt(id)) {
        return;
    }
    match id {
        1 | 298 => s.add_zenie(250),
        196 => s.add_zenie(500),
        212..=214 => {
            balance::grant(s, "optional.spar", &w.data, &mut w.rng);
            s.chars[Gohan.slot()].rec.points += 3;
        }
        _ => {}
    }
}

// Recheck both the source field and destination at commit time. A cancel,
// stale fade or forged allocation must not leave a receipt without a bonus.
pub(super) fn apply(w: &mut World, index: usize, slot: usize, from: AreaId, to: AreaId) {
    let Some(stop) = stops().nth(index) else { return };
    if from.area == (BASE + index + 1) as i32 && to.area == (home(&w.story) + 1) as i32 {
        collect::use_item(&mut w.story, stop.0, slot);
    }
}

pub const BEAT: u32 = 120;
pub(super) fn tick(w: &mut World) -> bool {
    if collect::take(w) { return true; }
    let Some(f) = w.field.as_ref() else { return false };
    if f.area.world != WORLD
        || (!is_field((f.area.area - 1) as usize) && !matches!(f.journey, Panel::Journal { .. }))
    {
        return false;
    }
    let Some(h) = hud(w) else { return false };
    let k = w.input[0].pressed;
    let prev = w.input[0];
    w.input[0] = Default::default();
    let mut panel = h.panel;
    let lab = w.data.field.as_ref().unwrap().lab.as_ref().unwrap();
    if let Panel::Journal { page, index } = h.panel {
        let n = START[page] + index;
        let count = START[page + 1] - START[page];
        if k & (B | input::SELECT) != 0 {
            panel = Panel::Closed
        } else if k & (LEFT | RIGHT) != 0 {
            let len = PAGES.len();
            panel = Panel::Journal {
                page: (page + if k & LEFT != 0 { len - 1 } else { 1 }) % len,
                index: 0,
            };
        } else if k & (UP | DOWN) != 0 {
            panel = Panel::Journal {
                page,
                index: (index + if k & UP != 0 { count - 1 } else { 1 }) % count,
            };
        } else if k & A != 0 && blocked(&w.story, stop(n).0).is_none() {
            let spot = lab.legacy.as_ref().unwrap().outings[n];
            let landing = if has(&w.story, 1) {
                (spot.at.0 - 24, spot.at.1)
            } else {
                spot.landing
            };
            fade(w, Change::Fly, BASE + n, landing);
            return true;
        }
    } else {
        let n = h.room - BASE;
        let id = stop(n).0;
        let moves = sequence(id);
        match h.panel {
            Panel::Allocate { slot } => {
                if k & (B | input::SELECT | A) != 0 {
                    let change = if k & (B | input::SELECT) == 0 {
                        Change::Apply { index: n, slot }
                    } else {
                        Change::Fly
                    };
                    let room = home(&w.story);
                    fade(w, change, room, lab.pads[room]);
                    return true;
                }
                if k & (LEFT | RIGHT) != 0 {
                    panel = Panel::Allocate { slot: collect::cycle(&w.story, slot, k & LEFT != 0) };
                }
            }
            Panel::Retry if k & A != 0 => panel = Panel::Ring { id },
            Panel::Retry | Panel::Finale { .. } if k & (B | input::SELECT) != 0 => panel = Panel::Closed,
            Panel::Finale { page } if k & A != 0 => {
                panel = if page + 1 < FINALE.len() { Panel::Finale { page: page + 1 } } else { Panel::Found };
            }
            Panel::Drill { step, since } => {
                let pressed = k & (input::DPAD | A);
                if k & B != 0 || w.frame.wrapping_sub(since) >= BEAT || pressed != 0 && moves[step] != pressed {
                    panel = Panel::Closed;
                } else if pressed != 0 {
                    panel = if step + 1 == moves.len() {
                        // A warm-up can be repeated but never pays the fight.
                        if bout(&w.story, id) { Panel::Closed } else { Panel::Found }
                    } else {
                        Panel::Drill {
                            step: step + 1,
                            since: w.frame,
                        }
                    };
                }
            }
            Panel::Closed | Panel::Found
                if k & (B | input::SELECT) != 0 || h.panel == Panel::Found && k & A != 0 =>
            {
                let change = if k & (B | input::SELECT) == 0 {
                    Change::Claim(n)
                } else {
                    Change::Fly
                };
                let room = home(&w.story);
                fade(w, change, room, lab.pads[room]);
                return true;
            }
            Panel::Closed if h.near && k & A != 0 => {
                panel = if collect::item(id).is_some() {
                    Panel::Allocate { slot: w.story.current as usize }
                } else if bout(&w.story, id) && prev.held & input::L == 0 {
                    Panel::Ring { id }
                } else if id == 196 {
                    Panel::Finale { page: 0 }
                } else if moves.is_empty() {
                    Panel::Found
                } else {
                    Panel::Drill {
                        step: 0,
                        since: w.frame,
                    }
                };
            }
            Panel::Closed => {
                w.input[0] = input::InputFrame {
                    pressed: k & input::DPAD,
                    held: prev.held & input::DPAD,
                    released: prev.released & input::DPAD,
                };
            }
            _ => {}
        }
    }
    w.field.as_mut().unwrap().journey = panel;
    true
}
