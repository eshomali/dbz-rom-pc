//! Original field exercises on three converted maps. All art and base
//! character data come from local packs. No Legacy bytecode runs here.
use crate::campaign::{Fighter, Move, Quest};
use crate::content::GameData;
use crate::fieldcontent::{Activation, AreaDef, Cond, Dest, ObjDef, ObjKind, ObjRef, Song, TriggerKind};
use crate::geom::Rect;
use crate::lab::{Campaign, Installed, Room, WORLD};
use crate::story::Story;
use crate::world::World;
use serde_json::Value;
use std::sync::Arc;

pub const ID: &str = "legacy-samples";
pub const MAPS: [&str; 3] = ["legacy_island", "legacy_house", "legacy_training"];
pub const KEYS: [&str; 3] = ["l1.earth.island", "l1.earth.house", "l2.future.training"];
const NAMES: [&str; 3] = ["Kame Island", "Kame House", "Training"];
pub const PADS: [(i32, i32); 3] = [(138, 213), (52, 124), (144, 624)];
pub const GOALS: [&str; 7] = [
    "island.meet",
    "island.beach",
    "island.note",
    "future.meet",
    "future.switch",
    "future.spar",
    "future.report",
];
const LABELS: [&str; 7] = [
    "Talk to Roshi by the shore.",
    "Clear the east beach.",
    "Read the note inside the house.",
    "Speak to Gohan on the left.",
    "Use the gold switch pad.",
    "Win the spar to the north.",
    "Report back as Trunks.",
];
const BEACH: i32 = 9100;
const SPAR: i32 = 9101;
const MENTOR_AWAY: i32 = 9102;
const FOE: i32 = 15;
const ENCOUNTER: ObjRef = ObjRef::List(0, 20);
pub const BRIDGE: &str = "samples.cross";

pub fn campaign() -> Campaign {
    Campaign {
        id: ID.into(),
        source: vec![],
        requires: "base".into(),
        version: 1,
        registry: 1,
        rooms: (0..3)
            .map(|i| Room {
                id: KEYS[i].into(),
                name: NAMES[i].into(),
                map: MAPS[i].into(),
                spawn: PADS[i],
            })
            .collect(),
    }
}

pub fn active(data: &GameData) -> bool {
    data.field
        .as_ref()
        .and_then(|f| f.lab.as_ref())
        .is_some_and(|l| l.samples)
}

// A numbered event uses the same host, character cadence and dismiss button
// as the game's NPCs. All lines here are new instructions for this exercise.
pub const LINES: [(i32, &str); 9] = [
    (800, "Roshi: Clear the east beach!\nThen read the note inside."),
    (801, "Roshi: The path is clear.\nCheck the house up north."),
    (802, "Krillin: Face your opponent.\nPunch up close or fire a blast."),
    (803, "Bulma: The blue corner marks\nshow where you can save."),
    (804, "Gohan: Switch to me on the\ngold mark. I'll spar up north."),
    (805, "Gohan: We did it! The gold\nmark leads back to the island."),
    (806, "First, help Roshi clear\nthe east beach."),
    (807, "Talk to Gohan first.\nHe is waiting on the left."),
    (808, "Finish training first.\nCheck your Journal."),
];

pub(crate) fn object(index: u16, cond: Cond, kind: ObjKind) -> ObjDef {
    ObjDef {
        at: ObjRef::List(0, index),
        cond,
        kind,
        rom: 0,
    }
}
fn npc(index: u16, at: [i32; 2], sprite: i32, event: i32, cond: Cond) -> ObjDef {
    object(
        index,
        cond,
        ObjKind::Npc {
            x: at[0],
            y: at[1],
            sprite: sprite + crate::scene::SPRITE_BASE,
            talk: Some(format!("s{event}")),
            behaviour: vec![],
        },
    )
}
fn fight(x: i32, y: i32, flag: i32) -> ObjDef {
    object(
        20,
        Cond::FlagSet(flag),
        ObjKind::Enemy {
            ty: FOE,
            x,
            y,
            sprite: 70,
            on_defeat: None,
            behaviour: vec![],
        },
    )
}
pub(crate) fn pad(i: u16, x: i32, y: i32, kind: TriggerKind) -> ObjDef {
    object(
        i,
        Cond::Always,
        ObjKind::Trigger {
            rect: Rect::new(x - 15, y - 15, x + 16, y + 16),
            act: Activation::Button(None),
            kind,
        },
    )
}
fn point(v: &Value) -> Result<[i32; 2], String> {
    serde_json::from_value(v.clone()).map_err(|_| "invalid sample position".into())
}

pub(crate) fn install_heroes(data: &mut GameData) -> Result<(), String> {
    // Classic starts in Other World. The island uses the living base form.
    data.chars.iter_mut().find(|c| c.index == 0).ok_or("missing Goku")?.form = 0;
    // The source's training scene uses young Future Trunks. Use the existing
    // Trunks motion set, leaving the Kid Trunks save slot untouched.
    let mut actor = data
        .chars
        .iter()
        .find(|c| c.index == 3)
        .ok_or("missing Trunks template")?
        .clone();
    actor.index = Fighter::FutureTrunks.slot() as i32;
    actor.name = "Future Trunks".into();
    actor.in_party = false;
    for f in data.forms.iter_mut().filter(|f| actor.forms.contains(&f.id)) {
        f.char_ = actor.index;
    }
    data.chars.push(actor);
    Ok(())
}

pub fn install(data: &mut GameData, source: &[Value], era_test: bool) -> Result<(), String> {
    if source.len() != 3 || data.field.is_none() || data.menu.is_none() {
        return Err("missing sample inputs".into());
    }
    for (i, key) in MAPS.iter().enumerate() {
        let m = data
            .field
            .as_ref()
            .unwrap()
            .maps
            .get(*key)
            .ok_or_else(|| format!("missing {key}"))?;
        if m.three_d || (m.world_w, m.world_h) != [(480, 320), (240, 160), (384, 768)][i] {
            return Err(format!("wrong sample size for {key}"));
        }
    }
    for id in [177, 157, 32, 98, 260, 106] {
        if data.sprite(id).is_none() {
            return Err(format!("missing required sprite {id}"));
        }
    }
    install_heroes(data)?;
    let enemy = data
        .enemies
        .iter_mut()
        .find(|e| e.ty == FOE)
        .ok_or("missing sparring opponent")?;
    enemy.hp = 16;
    enemy.str_ = 2;
    enemy.pow = 1;
    enemy.end = 1;
    enemy.exp = 30;
    enemy.drop_script = 0;
    let xp = crate::progression::curve::trilogy_table(&data.xp_table)?;
    let field = Arc::make_mut(data.field.as_mut().unwrap());
    let menu = Arc::make_mut(data.menu.as_mut().unwrap());
    let strings = &mut menu.text.strings;
    let chapter = strings.len() as i32;
    if era_test {
        for name in crate::era_test::CHAPTERS {
            strings.push(name.encode_utf16().collect());
        }
    } else {
        strings.push("Legacy Trials".encode_utf16().collect());
    }
    let mut goals = vec![];
    for text in LABELS
        .into_iter()
        .chain(crate::era_test::LABELS.into_iter().filter(|_| era_test))
    {
        goals.push(u16::try_from(strings.len()).map_err(|_| "too many menu strings")?);
        strings.push(text.encode_utf16().collect());
    }
    let start = (216, 236);
    field.lab = Some(Installed {
        legacy: None,
        samples: true,
        era_test,
        chapter,
        goals,
        xp,
        pads: PADS.to_vec(),
        start,
    });
    for i in 0..3 {
        let (px, py) = PADS[i];
        let mut objects = vec![pad(0, px, py, TriggerKind::SavePoint("s011".into()))];
        if i < 2 {
            let door = source[i]["zones"]
                .as_array()
                .and_then(|zs| zs.iter().find(|z| z["to"].is_array()))
                .ok_or("missing island door")?;
            let [x0, y0, x1, y1]: [i32; 4] =
                serde_json::from_value(door["rect"].clone()).map_err(|_| "door bounds")?;
            let [area, x, y]: [i32; 3] = serde_json::from_value(door["to"].clone()).map_err(|_| "door target")?;
            if area != 1 - i as i32 || x0 >= x1 || y0 >= y1 {
                return Err("invalid door pair".into());
            }
            let push = if i == 0 { 1 } else { 0 };
            // Use the porch approach for the body. Buu checks the feet, then
            // walks 16 px in the exit direction. Include the left edge of
            // the porch and land beside the rock or below the table.
            let (rect, x, y) = if i == 0 {
                (Rect::new(x0 - 16, y0, x1, y1 + 8), x, y + 16)
            } else {
                (Rect::new(x0, y0, x1, y1), x - 28, y)
            };
            let to = Dest {
                world: WORLD,
                area: area + 1,
                variant: 1,
                x,
                y,
                facing: Some(push),
                relative: false,
            };
            objects.push(object(
                1,
                Cond::Always,
                ObjKind::Trigger {
                    rect,
                    act: Activation::Touch,
                    kind: TriggerKind::Exit { to, push },
                },
            ));
        }
        let action = TriggerKind::Script(BRIDGE.into());
        match i {
            0 => {
                let actors = &source[i]["actors"];
                for (idx, slot, sprite, event) in [(2, 0, 177, 800), (3, 1, 32, 803), (4, 2, 157, 802)] {
                    let [x, y] = point(&actors[slot]["at"])?;
                    objects.push(npc(idx, [x, y - 4], sprite, event, Cond::Always));
                }
                objects.push(fight(352, 220, BEACH));
            }
            1 => objects.push(pad(2, 108, 117, action)),
            _ => {
                let at = point(&source[i]["actors"][0]["at"])?;
                objects.push(npc(2, at, 98, 804, Cond::FlagClear(MENTOR_AWAY)));
                objects.push(pad(3, 236, 664, action));
                // Keep the opponent out of melee range during the fade.
                objects.push(fight(200, 552, SPAR));
            }
        }
        let area = i as i32 + 1;
        let name_id = strings.len() as i64;
        strings.push(NAMES[i].encode_utf16().collect());
        field.areas.insert(
            (WORLD, area),
            AreaDef {
                world: WORLD,
                area,
                key: KEYS[i].into(),
                name: Some(NAMES[i].into()),
                maps: vec![MAPS[i].into()],
                variant_selector: 0,
                name_id,
                banner: NAMES[i].into(),
                on_enter: None,
                on_leave: None,
                song: Song::None,
                combat: i != 1,
                objects,
                rom: 0,
            },
        );
    }
    Ok(())
}

pub(crate) fn complete(s: &mut Story, i: usize) -> bool {
    let Some(book) = s.ledger_mut() else { return false };
    if !book.finish(GOALS[i], Quest::Complete) {
        return false;
    }
    if i + 1 < GOALS.len() {
        book.begin(GOALS[i + 1]);
    }
    true
}
pub fn done(s: &Story, i: usize) -> bool {
    s.ledger().and_then(|b| b.quests.get(GOALS[i])) == Some(&Quest::Complete)
}
pub fn history(s: &Story) -> Vec<&'static str> {
    GOALS
        .into_iter()
        .enumerate()
        .filter_map(|(i, k)| done(s, i).then_some(k))
        .collect()
}

pub fn talk(w: &mut World, event: i32) -> i32 {
    if !active(&w.data) || w.field.as_ref().is_none_or(|f| f.area.world != WORLD) {
        return event;
    }
    match event {
        800 if done(&w.story, 1) => 801,
        800 => {
            if complete(&mut w.story, 0) {
                w.story.set_flag(BEACH, true);
                crate::field::spawn_map_object(w, ENCOUNTER, true);
            }
            800
        }
        803 if crate::era_test::enabled(&w.data) => {
            w.story
                .ledger_mut()
                .unwrap()
                .finish(crate::era_test::OPTIONAL, Quest::Complete);
            803
        }
        804 if done(&w.story, 5) => {
            if complete(&mut w.story, 6) {
                w.story.add_zenie(20);
            }
            805
        }
        804 => {
            complete(&mut w.story, 3);
            804
        }
        _ => event,
    }
}

pub fn defeated(w: &mut World, area: i32, placement: ObjRef) {
    if placement != ENCOUNTER || !active(&w.data) || w.field.as_ref().is_none_or(|f| f.area.world != WORLD) {
        return;
    }
    match area {
        1 if complete(&mut w.story, 1) => {
            w.story.set_flag(BEACH, false);
            w.story.add_zenie(10);
        }
        3 if w.story.current == 1 && complete(&mut w.story, 5) => w.story.set_flag(SPAR, false),
        _ => {}
    }
}

/// Resolve the action at the note and the training marker. A refused
/// transition is an ordinary dialogue event, never a silent locked door.
pub fn action(w: &mut World) -> Option<String> {
    let room = w.field.as_ref()?.area.area;
    let (area, x, y) = match room {
        2 if !done(&w.story, 1) => return Some("s806".into()),
        2 if crate::era_test::enabled(&w.data) && crate::eras::has(&w.story, crate::eras::RETURNED) => {
            let (x, y) = crate::eras::SNAKE_WAY;
            crate::field::warp_fade_slow(w, 1, 1, 1, x, y);
            return None;
        }
        2 => (3, 200, 664),
        3 if !done(&w.story, 3) => return Some("s807".into()),
        3 if done(&w.story, 6) => (1, 216, 236),
        3 if w.story.current == 9 && !done(&w.story, 4) => (3, 200, 664),
        3 if w.story.current == 1 && done(&w.story, 5) => (3, 200, 664),
        _ => return Some("s808".into()),
    };
    crate::field::warp_fade_slow(w, WORLD, area, 1, x, y);
    None
}

/// The samples' shortcut is a reversible scene change, not a chapter boundary.
pub fn enter(w: &mut World, from: i32, to: i32) {
    let next = match (from, to) {
        (2, 3) => {
            complete(&mut w.story, 2);
            Fighter::FutureTrunks
        }
        (3, 3) if w.story.current == 9 => {
            complete(&mut w.story, 4);
            Fighter::Gohan
        }
        (3, 3) => Fighter::FutureTrunks,
        (3, 1) => Fighter::Goku,
        _ => return,
    };
    let slot = next.slot();
    let template = w
        .data
        .chars
        .iter()
        .find(|c| c.index == slot as i32)
        .expect("installed fighter");
    let s = &mut w.story;
    let key = |slot: usize| format!("trial.return.{slot}");
    let old = key(s.current as usize);
    s.event(&key(slot));
    let fresh = s.register(next, template);
    if fresh {
        s.catch_up(next, "training", 30, w.data.curve(), template, &mut w.rng);
        let skill = if next == Fighter::Gohan { 6 } else { 4 };
        s.learn(next, skill, Move::default());
        s.set_loadout(next, &[7, skill]);
    }
    s.handoff(next, &old, true);
    s.set_flag(MENTOR_AWAY, next == Fighter::Gohan);
    s.set_flag(SPAR, next == Fighter::Gohan && !done(s, 5));
}

pub fn leader(s: &Story) -> Option<&'static str> {
    match s.current {
        0 => Some("shared.actor.goku"),
        1 => Some("shared.actor.gohan"),
        4 => Some("shared.actor.vegeta"),
        9 => Some("l2.future.trunks"),
        10 => Some("l2.piccolo"),
        _ => None,
    }
}
pub(crate) fn ordered(s: &Story, n: usize) -> bool {
    let Some(l) = s.ledger() else { return false };
    for (i, key) in GOALS.iter().enumerate() {
        let expected = if i < n {
            Some(&Quest::Complete)
        } else if i == n {
            Some(&Quest::Active)
        } else {
            None
        };
        if l.quests.get(*key) != expected {
            return false;
        }
    }
    true
}
pub(crate) fn consistent(s: &Story, n: usize) -> bool {
    let Some(l) = s.ledger() else { return false };
    if !l.roster.contains_key(&Fighter::Goku) {
        return false;
    }
    let roster = if n < 3 {
        1
    } else if n < 5 {
        2
    } else {
        3
    };
    if l.roster.len() != roster
        || l.roster.contains_key(&Fighter::FutureTrunks) != (n >= 3)
        || l.roster.contains_key(&Fighter::Gohan) != (n >= 5)
        || s.flag(BEACH) != (n == 1)
        || s.flag(SPAR) != (n == 5)
        || s.flag(MENTOR_AWAY) != (s.current == 1)
        || s.equipment_count(1) > 1
    {
        return false;
    }
    true
}
pub fn valid(s: &Story, index: usize) -> bool {
    let Some(l) = s.ledger() else { return false };
    let n = history(s).len();
    if !s.valid_party() || s.chars.len() != 10 || !ordered(s, n) || !consistent(s, n) {
        return false;
    }
    for (id, form, skills) in [
        (Fighter::Goku, 0, &[7][..]),
        (Fighter::Gohan, 10, &[7, 6]),
        (Fighter::FutureTrunks, 21, &[7, 4]),
    ] {
        if let Some(m) = l.roster.get(&id) {
            let c = &s.chars[id.slot()];
            if c.form != form
                || m.loadout != skills
                || c.in_party() != (id.slot() == s.current as usize)
                || m.restriction.is_some()
                || c.rec.level > 31
                || c.rec.xp >= 4960
                || !(5 * i64::from(c.rec.level) * i64::from(c.rec.level - 1)
                    ..5 * i64::from(c.rec.level) * i64::from(c.rec.level + 1))
                    .contains(&c.rec.xp)
            {
                return false;
            }
        }
    }
    match (index, s.current) {
        (0 | 1, 0) => n <= 2 || n == 7,
        (2, 9) => matches!(n, 3 | 4 | 6 | 7),
        (2, 1) => matches!(n, 5 | 6),
        _ => false,
    }
}
