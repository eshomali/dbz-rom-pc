//! Development-only two-room campaign. Installed in a private GameData clone
//! at the native launcher, never activated by regular mods or Classic saves.
use crate::content::GameData;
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
    pub rooms: [Room; 2],
}

#[derive(Clone, Debug)]
pub struct Installed {
    pub pads: [(i32, i32); 2],
    pub chapter: i32,
    pub xp: Vec<i64>,
}

impl Campaign {
    pub fn parse(bytes: &[u8]) -> Result<Self, String> {
        let c: Self = serde_json::from_slice(bytes).map_err(|e| format!("invalid campaign pack: {e}"))?;
        if c.id != "trilogy-lab" || c.version != 1 || c.registry != 1 || c.requires != "base" {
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
            || !data.chars.iter().any(|c| c.index == 0)
        {
            return Err("missing lab equipment or leader".into());
        }
        let strings = &mut menu.text.strings;
        let chapter = strings.len() as i32;
        strings.push("Trilogy Lab".encode_utf16().collect());
        field.lab = Some(Installed {
            pads: [self.rooms[0].spawn, self.rooms[1].spawn], chapter,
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

pub fn new_story(data: &GameData) -> Story {
    let mut story = Story::new_game(data);
    for c in &mut story.chars { c.flags = 0; }
    story.add_equipment(OUTFIT);
    let hero = &mut story.chars[0];
    hero.flags = 1;
    hero.rec.level = 1;
    hero.rec.xp = 0;
    hero.rec.str_ += 1;
    hero.equip[0] = OUTFIT;
    hero.skills.truncate(1);
    hero.skill_levels.truncate(1);
    story
}

/// Record each direction once. Entering from a title or loading a save
/// has no previous room and cannot mint a reward.
pub fn cross(story: &mut Story, from: i32, to: i32) {
    let (flag, amount) = match (from, to) {
        (1, 2) => (OUTBOUND, 10),
        (2, 1) if story.flag(OUTBOUND) => (RETURN, 20),
        _ => return,
    };
    if !story.flag(flag) {
        story.set_flag(flag, true);
        story.add_zenie(amount);
    }
}

pub fn history(story: &Story) -> Vec<&'static str> {
    [(OUTBOUND, "lab.outbound"), (RETURN, "lab.return")].into_iter()
        .filter_map(|(flag, id)| story.flag(flag).then_some(id)).collect()
}
