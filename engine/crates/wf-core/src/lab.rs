//! Development-only two-room campaign. Installed in a private GameData clone
//! at the native launcher, never activated by regular mods or Classic saves.
use crate::campaign::{Fighter, Move, Quest};
use crate::content::GameData;
use crate::rng::Rng;
use crate::fieldcontent::{
    Activation, AreaDef, Cond, Dest, ObjDef, ObjKind, ObjRef, Song, TriggerKind,
};
use crate::geom::Rect;
use crate::story::Story;
use serde::{Deserialize, Serialize};
use std::sync::Arc;

pub const WORLD: i32 = 99;
pub const ROOMS: [&str; 2] = ["lab.home", "lab.away"];
pub const OUTFIT: i32 = 1;
const OUTBOUND: i32 = 8192;
const RETURN: i32 = 8193;

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Room {
    pub id: String,
    pub name: String,
    pub map: String,
    pub spawn: (i32, i32),
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Campaign {
    pub id: String,
    pub version: u32,
    pub registry: u32,
    pub requires: String,
    pub rooms: Vec<Room>,
    #[serde(skip)]
    pub source: Vec<serde_json::Value>,
}

#[derive(Clone, Debug)]
pub struct Installed {
    pub legacy: Option<crate::legacy::Route>,
    pub samples: bool,
    pub era_test: bool,
    pub start: (i32, i32),
    pub pads: Vec<(i32, i32)>,
    pub chapter: i32,
    pub goals: Vec<u16>,
    pub xp: Vec<i64>,
}

impl Campaign {
    pub fn parse(bytes: &[u8]) -> Result<Self, String> {
        let c: Self = serde_json::from_slice(bytes).map_err(|e| format!("invalid campaign pack: {e}"))?;
        if c.id != "trilogy-lab" || c.rooms.len() != 2 || c.version != 1 || c.registry != 1 || c.requires != "base" {
            return Err("unsupported campaign, content version, registry or required pack".into());
        }
        for (room, id) in c.rooms.iter().zip(ROOMS) {
            if room.id != id || room.name.is_empty() || room.name.len() > 12
                || !room.name.bytes().all(|b| b.is_ascii_alphanumeric() || b == b' ')
                || !(92..=128).contains(&room.spawn.0) || !(56..=104).contains(&room.spawn.1)
            {
                return Err(format!("invalid room definition for {id}"));
            }
        }
        Ok(c)
    }

    pub fn install(&self, data: &mut GameData) -> Result<(), String> {
        let field = Arc::make_mut(data.field.as_mut().ok_or("missing base world")?);
        let menu = Arc::make_mut(data.menu.as_mut().ok_or("missing base menu")?);
        if !data.equipment.iter().any(|e| e.id == OUTFIT && e.slot == "body")
            || !(0..=1).all(|i| data.chars.iter().any(|c| c.index == i))
        {
            return Err("missing lab equipment or leader".into());
        }
        // The one starter item can be removed and put back on at level 1.
        data.equipment.iter_mut().find(|e| e.id == OUTFIT).unwrap().level = 1;
        menu.items.equipment.get_mut(OUTFIT as usize).ok_or("missing lab outfit")?.level = 1;
        if self.id == crate::legacy::ID {
            return crate::legacy::install(data, self);
        }
        if matches!(self.id.as_str(), crate::samples::ID | crate::era_test::ID) {
            return crate::samples::install(data, &self.source, self.id == crate::era_test::ID);
        }
        let strings = &mut menu.text.strings;
        let chapter = strings.len() as i32;
        strings.push("Trilogy Lab".encode_utf16().collect());
        let first = u16::try_from(strings.len()).map_err(|_| "too many menu strings")?;
        strings.push("Go right to meet your partner.".encode_utf16().collect());
        strings.push("Return through the left gate.".encode_utf16().collect());
        field.lab = Some(Installed {
            legacy: None,
            samples: false, era_test: false, start: self.rooms[0].spawn,
            goals: vec![first, first.checked_add(1).ok_or("too many menu strings")?],
            pads: vec![self.rooms[0].spawn, self.rooms[1].spawn], chapter,
            xp: crate::progression::curve::trilogy_table(&data.xp_table)?,
        });
        for (i, room) in self.rooms.iter().enumerate() {
            let map = field.maps.get_mut(&room.map)
                .ok_or_else(|| format!("missing required map for {}", room.id))?;
            if (map.world_w, map.world_h) != (240, 160) || map.three_d {
                return Err(format!("wrong map dimensions for {}", room.id));
            }
            map.exits.clear();
            map.props.clear();
            let (x, y) = room.spawn;
            let (tx, ty) = self.rooms[1 - i].spawn;
            let area = i as i32 + 1;
            let name_id = strings.len() as i64;
            strings.push(room.name.encode_utf16().collect());
            let trigger = |index, rect, act, kind| ObjDef {
                at: ObjRef::List(0, index), cond: Cond::Always, rom: 0,
                kind: ObjKind::Trigger { rect, act, kind },
            };
            let pad = trigger(0, Rect::new(x - 16, y - 16, x + 24, y + 24),
                Activation::Button(None), TriggerKind::SavePoint("s011".into()));
            let to = Dest { world: WORLD, area: 3 - area, variant: 1, x: tx, y: ty,
                facing: Some(0), relative: false };
            let (left, push) = if i == 0 { (x + 42, 3) } else { (x - 42, 2) };
            let gate = trigger(1, Rect::new(left, 0, left + 12, 160),
                Activation::Touch, TriggerKind::Exit { to, push });
            field.areas.insert((WORLD, area), AreaDef {
                world: WORLD, area, key: room.id.clone(), name: Some(room.name.clone()),
                maps: vec![room.map.clone()], variant_selector: 0, name_id,
                banner: room.name.clone(), on_enter: None, on_leave: None, song: Song::None,
                combat: true, objects: vec![pad, gate], rom: 0,
            });
        }
        Ok(())
    }
}

pub const GOALS: [&str; 2] = ["lab.outbound", "lab.return"];
pub const LEADERS: [&str; 2] = ["shared.actor.goku", "shared.actor.gohan"];

fn template(data: &GameData, who: Fighter) -> &crate::content::Character {
    data.chars.iter().find(|c| c.index == who.slot() as i32).expect("checked lab template")
}

pub fn new_story(data: &GameData) -> Story {
    let mut story = Story::new_game(data);
    for c in &mut story.chars { c.flags = 0; }
    story.progress.0 = Some(Box::default());
    story.register(Fighter::Goku, template(data, Fighter::Goku));
    story.unique_gear("lab.outfit", OUTFIT);
    let hero = &mut story.chars[0];
    hero.rec.points -= 1;
    hero.rec.str_ += 1;
    hero.equip[0] = OUTFIT;
    if crate::legacy::enabled(data) {
        crate::legacy::begin(&mut story);
        return story;
    }
    let first = if crate::samples::active(data) { crate::samples::GOALS[0] } else { GOALS[0] };
    story.ledger_mut().unwrap().begin(first);
    if crate::era_test::enabled(data) { crate::era_test::begin(&mut story); }
    story
}

/// Crossing is the only live trigger for these grants. The room chooses the
/// active fighter on every visit. Each objective pays out once per campaign.
pub fn cross(story: &mut Story, from: i32, to: i32, data: &GameData, rng: &mut Rng) {
    let (i, who, skill, payment) = match (from, to) {
        (1, 2) => (0, Fighter::Gohan, 6, 10),
        (2, 1) => (1, Fighter::Goku, 15, 20),
        _ => return,
    };
    if story.ledger().is_none() { return }
    let c = template(data, who);
    story.register(who, c);
    story.event(ROOMS[1 - i]);
    if !story.handoff(who, ROOMS[i], true) { return }
    story.reclaim_gear();
    if !story.ledger_mut().unwrap().finish(GOALS[i], Quest::Complete) { return }
    story.add_zenie(payment);
    if i == 0 {
        story.ledger_mut().unwrap().begin(GOALS[1]);
        data.curve().award(&mut story.chars[who.slot()].rec, 30, Some(c), rng);
    } else {
        story.catch_up(who, GOALS[i], 3, data.curve(), c, rng);
    }
    story.learn(who, skill, Move { event: Some(ROOMS[1 - i].into()), ..Move::default() });
    story.set_loadout(who, &[7, skill]);
}

/// Schemas 1 and 2 had a single placeholder at level 1 with Classic stats.
/// Rebuild earned progress, keeping the original wallet, bag and play time.
/// The slot itself remains untouched until a manual save succeeds.
pub fn upgrade(data: &GameData, old: Story, area: i32) -> Story {
    let mut s = new_story(data);
    let mut rng = Rng::from_seed(1);
    if old.flag(OUTBOUND) || area == 2 {
        cross(&mut s, 1, 2, data, &mut rng);
    }
    if old.flag(RETURN) {
        cross(&mut s, 2, 1, data, &mut rng);
        if area == 2 { cross(&mut s, 1, 2, data, &mut rng); }
    }
    s.chars[s.current as usize].equip = old.chars[0].equip;
    Story { chars: s.chars, current: s.current, progress: s.progress, ..old }
}


/// This pack currently awards only the starter and two small level grants.
/// Future packs can bind other fighters and define their own scene checks.
pub fn valid_progress(s: &Story, room: usize) -> bool {
    let Some(b) = s.ledger() else { return false };
    if !s.valid_party() || s.current != room as i32 || s.chars.len() < 9
        || s.equipment.iter().any(|&id| id != OUTFIT) || s.equipment.len() > 1
        || !b.storage.is_empty() || !b.rewards.contains("gear.lab.outfit")
    {
        return false;
    }
    let away = b.quests.get(GOALS[0]) == Some(&Quest::Complete);
    let home = b.quests.get(GOALS[1]) == Some(&Quest::Complete);
    if (room == 1 || home) && !away || room == 0 && away && !home
        || b.roster.len() != 1 + away as usize || b.quests.len() != b.roster.len()
        || b.events.contains(ROOMS[1]) != away || b.events.contains(ROOMS[0]) != home
        || !away && b.quests.get(GOALS[0]) != Some(&Quest::Active)
        || away && !home && b.quests.get(GOALS[1]) != Some(&Quest::Active)
        || b.rewards.contains("catchup.lab.return.0") != home
    {
        return false;
    }
    for (id, earned, unlocked, form) in [(Fighter::Goku, home, 15, 2), (Fighter::Gohan, away, 6, 10)] {
        let i = id.slot();
        if i == 1 && !away { continue }
        let Some(m) = b.roster.get(&id) else { return false };
        let cs = &s.chars[i];
        if m.absent_until.as_deref() != (i != room).then_some(ROOMS[i])
            || m.restriction.is_some() || m.learned.len() != 1 + earned as usize
            || m.learned.contains_key(&unlocked) != earned || cs.form != form
            || cs.equip[1..] != crate::campaign::EMPTY[1..]
            || (cs.rec.level, cs.rec.xp) != if earned { (3, 30) } else { (1, 0) }
        {
            return false;
        }
    }
    true
}

pub fn history(story: &Story) -> Vec<&'static str> {
    if let Some(progress) = story.ledger() {
        return GOALS.into_iter().filter(|id| progress.quests.get(*id) == Some(&Quest::Complete)).collect();
    }
    [OUTBOUND, RETURN].into_iter().zip(GOALS)
        .filter_map(|(flag, id)| story.flag(flag).then_some(id)).collect()
}
