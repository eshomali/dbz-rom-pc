//! Validate the actual save trigger even during recovery, before a field exists.
use super::{storage, Path, SaveData, Value};

pub(super) fn name(world: i32, area: i32, variant: i32) -> String {
    match (world, area, variant) {
        (1, 1, 1) => "iii.snake_way".into(),
        (1, 10, 1) => "iii.grand_kai".into(),
        _ => format!("iii.field.{world}.{area}.{variant}"),
    }
}
pub(super) fn location(key: &str) -> Option<(i32, i32, i32)> {
    match key {
        "iii.snake_way" => Some((1, 1, 1)),
        "iii.grand_kai" => Some((1, 10, 1)),
        _ => {
            let mut args = key.strip_prefix("iii.field.")?.split('.');
            let mut number = || args.next()?.parse().ok();
            let loc = (number()?, number()?, number()?);
            (args.next().is_none() && name(loc.0, loc.1, loc.2) == key).then_some(loc)
        }
    }
}

#[derive(Debug)]
pub(crate) struct Pad {
    pub loc: (i32, i32, i32),
    pub rect: [i32; 4],
    pub party: bool,
}
fn read(file: &Path) -> Result<Value, String> {
    let bytes = storage::read(file)
        .map_err(|e| format!("field content: {e}"))?
        .ok_or("missing field content")?;
    serde_json::from_slice(&bytes).map_err(|_| "invalid field content".into())
}

pub(super) fn index(base: &Path) -> Result<Vec<Pad>, String> {
    let areas = read(&base.join("world/areas.json"))?;
    let mut pads = Vec::new();
    let number = |v: &Value| {
        v.as_i64()
            .and_then(|i| i32::try_from(i).ok())
            .ok_or("missing field coordinate")
    };
    for area in areas["areas"].as_array().ok_or("missing field index")? {
        let world = number(&area["world"])?;
        let id = number(&area["area"])?;
        for (v, name) in area["maps"].as_array().ok_or("missing variants")?.iter().enumerate() {
            let name = name
                .as_str()
                .filter(|s| s.starts_with("area_") && s.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_'))
                .ok_or("invalid map name")?;
            let doc = read(&base.join("maps").join(name).join("objects.json"))?;
            let variant = v as i32 + 1;
            // The ship uses several copies of a map, each with its own object list.
            for layer in doc["areas"]
                .as_array()
                .into_iter()
                .flatten()
                .filter(|l| l["key"] == area["key"] && l["variant"] == variant)
            {
                for o in layer["objects"].as_array().into_iter().flatten() {
                    let party = o["type"] == "save_point" && o["event"] == "s011";
                    if !party && !(o["type"] == "script_trigger" && o["script"] == "inline_0x08079A90") {
                        continue;
                    }
                    let r = &o["rect"];
                    let rect = [number(&r["x"])?, number(&r["y"])?, number(&r["w"])?, number(&r["h"])?];
                    if !rect.iter().all(|n| (0..=65536).contains(n)) {
                        return Err("invalid save pad".into());
                    }
                    pads.push(Pad {
                        loc: (world, id, variant),
                        rect,
                        party,
                    });
                }
            }
        }
    }
    if pads.len() != 46 || pads.iter().filter(|p| p.party).count() != 44 {
        return Err("incomplete save point data".into());
    }
    Ok(pads)
}

impl Pad {
    pub(super) fn active(&self, story: &wf_core::story::Story) -> bool {
        match self.loc {
            (6, 1, _) => !story.flag(131) || story.flag(132),
            (12, 1 | 27, _) => !story.flag(95),
            _ => true,
        }
    }

    pub(super) fn contains(&self, loc: (i32, i32, i32), px: i32, py: i32, margin: i32) -> bool {
        let [x, y, w, h] = self.rect;
        self.loc == loc
            && (x - margin..=x + w + margin).contains(&px)
            && (y - margin..=y + h + margin).contains(&py)
    }
}
pub(super) fn near(pads: &[Pad], d: &SaveData) -> bool {
    let loc = (d.world, d.area, d.variant);
    if loc == (1, 1, 1) {
        return d.flag && (d.x, d.y) == wf_core::eras::SNAKE_WAY;
    }
    if d.x < 0 || d.y < 0 {
        return false;
    }
    // Interaction tests the player footprint, not just the centre.
    pads.iter().any(|pad| pad.party == d.flag && pad.contains(loc, d.x, d.y, 16) && pad.active(&d.story))
}
