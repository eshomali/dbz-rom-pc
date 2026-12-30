//! The original field scripts own the party after Snake Way. Bridge those
//! records to the cross-era history without reapplying the Legacy party.
use super::{eras, GameData, Story, World};
use crate::campaign::Fighter::{self, *};
use crate::menu::save::{save_data, SaveData};

pub const YEARS: &str = "iii.seven_years";
pub const CLEAR: i32 = 149;
pub const CREDITS: &str = "iii.credits";
pub const WEST: (i32, i32) = (152, 584);
const KIDS: [(Fighter, &str); 2] = [(Goten, "iii.goten"), (KidTrunks, "iii.trunks")];
const TEAM: [Fighter; 5] = [Goku, Gohan, Goten, KidTrunks, Vegeta];

pub fn active(w: &World) -> bool {
    super::enabled(&w.data) && eras::has(&w.story, eras::SECOND)
}

// Enemies can launch a shot while Continue still obscures the field.
// Give an idle player at the saved position half a second to react once
// the controls are fully visible. Ordinary doors and warps have no slot fade.
pub(crate) fn resuming_at_pad(w: &World, x: i32, y: i32) -> bool {
    let Some(f) = &w.field else { return false };
    let arriving = f.slot_fade && matches!(f.mode, crate::field::Mode::FadeIn { .. });
    let just_loaded = f.pause_from != 0 && w.frame < f.pause_from.saturating_add(30);
    if !(arriving || just_loaded) || !active(w) || f.area.world == 99 {
        return false;
    }
    w.saves.slot(w.saves.current as usize).is_some_and(|d| {
        (d.world, d.area, d.variant, d.x, d.y) == (f.area.world, f.area.area, f.area.variant, x, y)
    })
}

pub fn field_ready(s: &Story, world: i32) -> bool {
    (world == 1 || eras::has(s, YEARS)) && super::current(s).is_none()
}

pub fn at_gate(w: &World) -> bool {
    if !active(w)
        || !w.story.flag(CLEAR)
        || !(0..=4).contains(&w.story.current)
        || !w.field.as_ref().is_some_and(|f| {
            (f.area.world, f.area.area) == (4, 1)
                && !f.busy
                && f.arrival.is_none()
                && matches!(f.mode, crate::field::Mode::Normal)
        })
        || crate::menu::active(w)
    {
        return false;
    }
    let Some(i) = w.player_idx(0) else { return false };
    let a = &w.pl_ref(i).a;
    (a.x >> 8).abs_diff(WEST.0) <= 24 && (a.y >> 8).abs_diff(WEST.1) <= 24
}

// The script VM selects 21..25 by number as well as by sprite. Leave all
// five with Kid Trunks. Only the time traveller needs a second pair.
pub(super) fn install(data: &mut GameData) -> Result<(), String> {
    for f in data.forms.iter_mut().filter(|f| (21..=25).contains(&f.id)) {
        f.char_ = 3;
    }
    for (old, new) in [(21, 55), (22, 56)] {
        if data.form(new).is_some() {
            return Err("Occupied Future Trunks form".into());
        }
        let mut f = data.form(old).ok_or("Missing Trunks form")?.clone();
        f.id = new;
        f.char_ = 9;
        if f.up == 22 {
            f.up = 56
        }
        if f.down == 21 {
            f.down = 55
        }
        data.forms.push(f);
    }
    let future = data
        .chars
        .iter_mut()
        .find(|c| c.index == 9)
        .ok_or("Missing Future Trunks")?;
    future.form = 55;
    future.forms = vec![55, 56];
    Ok(())
}

pub fn leader(s: &Story) -> Option<&'static str> {
    match s.current {
        2 => Some("shared.actor.goten"),
        3 => Some("shared.actor.kid_trunks"),
        5 => Some("iii.gotenks"),
        6 => Some("iii.vegito"),
        7 => Some("iii.gogeta"),
        8 => Some("iii.guest"),
        _ => crate::samples::leader(s),
    }
}

/// Keep the crossing checkpoint until the player actually reaches a pad
/// in a later chapter. These are the native chapter selector's flags.
pub fn recovery_stage(s: &Story) -> i32 {
    let milestones = [13, 43, 54, 73, 76, 119, 121, 125, 137, 147, CLEAR];
    -1 - milestones.iter().rposition(|&f| s.flag(f)).map_or(0, |i| i as i32 + 1)
}

pub fn chapter(s: &Story) -> &'static str {
    if eras::has(s, CREDITS) {
        "III  Epilogue"
    } else if s.flag(CLEAR) {
        "III  Free travel"
    } else if s.flag(138) {
        "III  Final battle"
    } else if s.flag(132) {
        "III  Fusion"
    } else if s.flag(54) {
        "III  Babidi"
    } else if eras::has(s, YEARS) {
        "III  Earth"
    } else {
        super::CHAPTERS[8]
    }
}

// Called before the first script that needs this record, including an
// offstage switch, a form setter or a lesson before a formal join.
pub fn prepare(w: &mut World, slot: i32) {
    if !active(w) {
        return;
    }
    let (id, event) = match slot {
        1 => (Gohan, YEARS),
        2 => KIDS[0],
        3 => KIDS[1],
        4 => (Vegeta, "iii.vegeta"),
        _ => return,
    };
    let s = &mut w.story;
    if eras::has(s, event) {
        return;
    }
    let template = w.data.chars.iter().find(|c| c.index == slot).unwrap();
    // A returning fighter's cursor indexes the II loadout while away. The
    // native template can reorder the same moves, or leave one unavailable.
    let previous = s.chars[id.slot()].sel as usize;
    let book = s.ledger_mut().unwrap();
    book.events.insert(event.into());
    let member = book.roster.entry(id).or_default();
    let selected = member.loadout.get(previous).copied();
    let abilities = template.skills.clone();
    let ranks: Vec<_> = abilities
        .iter()
        .map(|m| member.learned.get(m).map_or((0, 0), |r| (r.rank, r.selected_rank)))
        .collect();
    if matches!(id, Goten | KidTrunks) {
        let rec = &mut s.chars[id.slot()].rec;
        rec.xp = w.data.curve().at(rec.level).expect("native joining level");
    } else {
        s.catch_up(id, event, template.level, w.data.curve(), template, &mut w.rng);
    }
    let cs = &mut s.chars[id.slot()];
    cs.form = template.form;
    cs.ss_gauge = 0;
    cs.ss3_gauge = 0;
    cs.ss_cooldown = 0;
    cs.skills = abilities;
    (cs.skill_levels, cs.skill_cur) = ranks.into_iter().unzip();
    cs.sel = cs.skills.iter().position(|&m| Some(m) == selected).unwrap_or(0) as i32;
    capture(s);
}

// Keep earned moves through temporary removals, but do not refresh any
// active player's skills from the ledger during a transformation or fusion.
pub fn capture(s: &mut Story) {
    if !eras::has(s, eras::SECOND) {
        return;
    }
    let book = s.progress.0.as_deref_mut().unwrap();
    for &id in &TEAM {
        let Some(member) = book.roster.get_mut(&id) else {
            continue;
        };
        let cs = &s.chars[id.slot()];
        if cs.skills.is_empty() {
            continue;
        }
        if cs.in_party() {
            member.absent_until = None
        } else if member.absent_until.is_none() {
            member.absent_until = Some("iii.reserve".into())
        }
        member.loadout.clone_from(&cs.skills);
        for &key in &cs.skills {
            member.learned.entry(key).or_insert_with(|| {
                let mut rule = crate::campaign::Move::default();
                if matches!(key, 12 | 14 | 20..=22) {
                    let event = format!("iii.lesson.{}.{key}", id.slot());
                    book.events.insert(event.clone());
                    rule.event = Some(event);
                }
                if key == 12 {
                    rule.partner = match id {
                        Goku => Some(Vegeta),
                        Vegeta => Some(Goku),
                        Goten => Some(KidTrunks),
                        KidTrunks => Some(Goten),
                        _ => None,
                    }
                }
                rule
            });
        }
    }
    s.capture_moves();
}

// Native skill changes may temporarily remove a move. Keep its selection
// indexed with the same skill, even when a later slot shifts left.
pub fn edit(w: &mut World, slot: i32, op: u8, skill: i32) -> bool {
    if !active(w) {
        return true;
    }
    prepare(w, slot);
    let s = &mut w.story;
    capture(s);
    let Some(cs) = s.chars.get(slot as usize) else {
        return true;
    };
    let at = cs.skills.iter().position(|&v| v == skill);
    if op == 0xa4 && at.is_some() {
        return false;
    }
    let selected = TEAM
        .get(slot as usize)
        .and_then(|id| s.ledger()?.roster.get(id)?.learned.get(&skill))
        .map_or(0, |m| m.selected_rank);
    let c = &mut s.chars[slot as usize];
    while c.skill_cur.len() < c.skills.len() {
        c.skill_cur.push(c.skill_cur(c.skill_cur.len()))
    }
    if op == 0xa5 {
        if let Some(k) = at {
            c.skill_cur.remove(k);
            if c.sel > k as i32 {
                c.sel -= 1;
            }
        }
    }
    if op == 0xa4 {
        c.skill_cur.push(selected)
    }
    true
}

pub fn rank(w: &World, slot: i32, skill: i32) -> i32 {
    if !active(w) {
        return 0;
    }
    TEAM.get(slot as usize)
        .and_then(|id| w.story.ledger()?.roster.get(id)?.learned.get(&skill))
        .map_or(0, |m| m.rank)
}

// Event 455 raises Gohan's level, adds permanent stats, then sets native
// flag 132. A replay must skip BOTH grants. The flag already exists in
// completed saves, including slots created before the stat guard.
pub fn first_stat_grant(w: &World) -> bool {
    !active(w) || !w.story.flag(132)
}

pub fn first_level_grant(w: &mut World) -> bool {
    !active(w)
        || w.story
            .ledger_mut()
            .unwrap()
            .rewards
            .insert("iii.elder_training".into())
}

pub(super) fn valid(s: &Story) -> bool {
    let Some(l) = s.ledger() else { return false };
    if s.chars.len() != 11
        || !(0..=8).contains(&s.current)
        || !eras::has(s, "iii.other_world")
        || !eras::has(s, eras::RETURNED)
        || !eras::CELL.iter().all(|id| eras::has(s, id))
        || ![Goku, Gohan, Vegeta, FutureTrunks, Piccolo]
            .iter()
            .all(|id| l.roster.contains_key(id))
        || s.chars[0].rec.level < 60
        || s.chars[1].rec.level < 55
        || !l.roster[&Goku].learned.contains_key(&14)
        || !l.roster[&Gohan].learned.contains_key(&6)
        || !l.roster[&FutureTrunks].learned.contains_key(&20)
        || s.flag(13) != eras::has(s, YEARS)
        // During the Other World prologue the II roster is still recorded
        // but only Goku can be on the field. The native time jump unlocks
        // the Earth cast. Scripted guests and fusions remain valid later.
        || !s.flag(13)
            && (s.current != Goku.slot() as i32
                || !s.chars[Goku.slot()].in_party()
                || s.chars.iter().skip(1).any(|c| c.in_party())
                || eras::has(s, "iii.vegeta")
                || KIDS.iter().any(|(_, event)| eras::has(s, event)))
        || s.flag(132) && !l.rewards.contains("iii.elder_training")
        || eras::has(s, "iii.vegeta") && s.chars[4].rec.level < 75
        || !matches!(s.chars[9].form, 55 | 56)
        || eras::has(s, CREDITS) && !s.flag(CLEAR)
        || s.flag(CLEAR)
            && !(s.flag(13) && eras::has(s, "iii.vegeta") && KIDS.iter().all(|(_, e)| eras::has(s, e)))
        || s.equipment.len() > crate::story::EQUIPMENT_MAX
        || !crate::menu::equip::all_worn_owned(s)
    {
        return false;
    }
    for (id, key) in KIDS {
        if l.roster.contains_key(&id) != eras::has(s, key) {
            return false;
        }
    }
    if s.current < 5 && !l.roster.contains_key(&TEAM[s.current as usize]) {
        return false;
    }
    let ranges = [
        0..=8,
        9..=18,
        19..=20,
        21..=25,
        26..=30,
        31..=38,
        39..=40,
        41..=44,
        45..=53,
        55..=56,
        54..=54,
    ];
    for (i, cs) in s.chars.iter().enumerate() {
        if !ranges[i].contains(&cs.form)
            || cs.skills.len() != cs.skill_levels.len()
            || cs.skills.len() > 12
            || cs.skill_cur.len() > cs.skills.len()
            || cs.skills.iter().any(|v| !(1..=23).contains(v))
            || cs.rec.points < 0
            || !(1..=200).contains(&cs.rec.level)
            || cs.rec.xp < 0
        {
            return false;
        }
        if (i >= 9 && cs.in_party())
            || (i == 3 && l.roster.contains_key(&KidTrunks) && cs.rec.level < 60)
            || (i == 2 && l.roster.contains_key(&Goten) && cs.rec.level < 75)
        {
            return false;
        }
        if let Some(&id) = TEAM.get(i) {
            if let Some(m) = l.roster.get(&id) {
                if m.absent_until.is_none() != cs.in_party()
                    || !cs.skills.is_empty() && m.loadout != cs.skills
                    || cs.skills.iter().enumerate().any(|(k, skill)| {
                        m.learned.get(skill).is_none_or(|r| {
                            (r.rank, r.selected_rank) != (cs.skill_levels[k], cs.skill_cur(k))
                        })
                    })
                    || m.loadout.iter().any(|v| !m.learned.contains_key(v))
                    || !m.learned.contains_key(&7)
                {
                    return false;
                }
            } else if cs.in_party() {
                return false;
            }
        }
    }
    true
}

// The only run_credits call is on the story ending, inside a temporary
// scene. Continue from a normal pad instead of serializing that scene.
pub fn credits(w: &mut World) {
    if !active(w) || !w.story.flag(CLEAR) || eras::has(&w.story, CREDITS) || !(0..3).contains(&w.saves.current) {
        return;
    }
    let mut d = save_data(w, true);
    d.story.ledger_mut().unwrap().events.insert(CREDITS.into());
    if !super::valid(&d.story, 0, &w.data.field.as_ref().unwrap().lab.as_ref().unwrap().xp) {
        return;
    }
    let (x, y) = WEST;
    let slot = w.saves.current as usize;
    w.story.ledger_mut().unwrap().events.insert(CREDITS.into());
    w.saves.set(
        slot,
        Some(SaveData {
            world: 4,
            area: 1,
            variant: 1,
            x,
            y,
            ..d
        }),
    );
}
