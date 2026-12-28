//! Native opt-in campaign, content binding and versioned disk format.
//! The simulation and both menus still exchange the normal SaveData.
use crate::{storage, Args, EXTRACTOR};
use serde_json::{json, Value};
use std::path::Path;
use std::sync::Arc;
use wf_app::{launcher, wf_content::Packs, App};
use wf_core::lab::{self, Campaign, ROOMS, WORLD};
use wf_core::menu::{save::{SaveData, Saves}, title::Boot};

const SCHEMA: u64 = 3;

pub struct Lab {
    pub pack: Campaign,
    fingerprint: String,
}

fn digest(value: &Value) -> String {
    // A check for accidental edits and partial files, not authentication.
    let mut ordered = value.clone();
    ordered.sort_all_objects();
    wf_rom::sha1_hex(ordered.to_string().as_bytes())
}

pub fn configure(a: &mut Args) -> Result<(), String> {
    a.profile.root = a.data.join("saves");
    match a.campaign.as_str() {
        "classic" if a.campaign_pack.is_none() => return Ok(()),
        "classic" => return Err("--campaign-pack requires --campaign trilogy-lab".into()),
        "trilogy-lab" => {}
        _ => return Err("choose --campaign classic or --campaign trilogy-lab".into()),
    }
    if a.cli_mode || a.launcher == Some(false) || a.dev || a.record.is_some() || a.replay.is_some()
        || a.link.is_some() || !a.mods.is_empty() || a.rom.is_some() || a.reextract
    {
        return Err("Trilogy Lab requires the local launcher without mods, replays, links or imports".into());
    }
    let path = match &a.campaign_pack {
        Some(p) => p.clone(),
        None => std::env::current_exe().ok().and_then(|p| p.parent()?.parent().map(Path::to_owned))
            .ok_or("cannot locate the campaign pack, specify --campaign-pack")?
            .join("examples/trilogy-lab/campaign.json"),
    };
    let bytes = storage::read(&path).map_err(|e| format!("campaign pack: {e}"))?
        .ok_or_else(|| format!("missing campaign pack {}", path.display()))?;
    let pack = Campaign::parse(&bytes)?;
    let base = a.content.join("base");
    let manifest: Value = serde_json::from_slice(&storage::read(&base.join("pack.json"))
        .map_err(|e| format!("base pack: {e}"))?.ok_or("missing base pack, import Classic first")?)
        .map_err(|e| format!("invalid base pack: {e}"))?;
    let source = manifest["source_rom"]["sha1"].as_str().unwrap_or_default();
    if manifest["id"] != pack.requires || manifest["generated_by"] != EXTRACTOR
        || !wf_rom::is_supported_sha1(source)
    {
        return Err("incompatible base pack, reimport Classic first".into());
    }
    for room in &pack.rooms {
        if !room.map.starts_with("area_") || !room.map.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_')
            || !base.join("maps").join(&room.map).join("map.json").is_file()
        {
            return Err(format!("missing required map for {}", room.id));
        }
    }
    let fingerprint = digest(&json!([pack, source, EXTRACTOR, "no-mods"]));
    a.launcher = Some(true);
    a.no_mods = true;
    a.profile.root.push("trilogy");
    a.profile.lab = Some(Lab { pack, fingerprint });
    Ok(())
}

impl Lab {
    pub fn app(&self, a: &Args, packs: Packs) -> Result<App, String> {
        let slots = storage::load(&a.profile)?;
        let mut sim = launcher::title_sim(&packs, &slots, a.seed)?;
        // Both entry points use the same boot logic, including slot selection.
        self.pack.install(Arc::make_mut(&mut sim.session.data))?;
        let w = &mut sim.session.world;
        w.data = Arc::clone(&sim.session.data);
        if let Some(slot) = a.story_launch {
            w.saves.pending = Some(match slot {
                Some(i) => {
                    let d = w.saves.slot(i).ok_or("empty Trilogy slot")?;
                    Boot::Continue { slot: i as i32, chosen: d.story.current }
                }
                None => {
                    let free = (0..launcher::SLOTS).find(|&i| w.saves.slot(i).is_none())
                        .ok_or("all Trilogy slots are full, use the title to manage saves")?;
                    Boot::NewGame { slot: free as i32 }
                }
            });
        } else if !a.title_launch {
            return Err("Trilogy Lab only supports local Story mode".into());
        }
        // Classic replay headers cannot represent this ruleset.
        sim.start = None;
        Ok(App::new(packs, Box::new(sim)))
    }

    fn record(&self, d: &SaveData, schema: u64) -> Result<Value, String> {
        let index = match (d.world, d.area, d.variant) {
            (WORLD, n @ 1..=2, 1) => (n - 1) as usize,
            _ => return Err("unknown Trilogy room".into()),
        };
        let room = &self.pack.rooms[index];
        let s = &d.story;
        if d.x.abs_diff(room.spawn.0) > 32 || d.y.abs_diff(room.spawn.1) > 32
            || s.chars.len() < 9 || s.chars.len() > 64
            || schema < 3 && (s.current != 0 || s.chars[0].rec.level != 1
                || s.equipment.as_slice() != [lab::OUTFIT] || s.ledger().is_some()
                || s.flag(8193) && !s.flag(8192))
        {
            return Err("invalid Trilogy spawn, party or inventory".into());
        }
        let mut body = json!({
            "schema": schema, "campaign": self.pack.id, "content": self.pack.version,
            "registry": self.pack.registry, "fingerprint": self.fingerprint,
            "chapter": "lab.crossing", "leader": "lab.hero",
            "spawn": [d.x, d.y], "flag": d.flag, "story": s,
        });
        if schema == 1 {
            body["area"] = json!(d.area);
        } else {
            body["room"] = json!(room.id);
            body["history"] = json!(lab::history(s));
        }
        if schema >= 3 {
            if !lab::valid_progress(s, index) { return Err("invalid Trilogy progress".into()) }
            body["leader"] = json!(lab::LEADERS[index]);
            body["progress"] = json!(s.ledger());
        }
        let check = digest(&body);
        body["checksum"] = json!(check);
        Ok(body)
    }

    pub fn encode(&self, raw: &[u8]) -> Result<Vec<u8>, String> {
        let mut saves = Saves::default();
        saves.set_slot_bytes(0, raw);
        let data = saves.slot(0).ok_or("invalid story")?;
        Ok(self.record(data, SCHEMA)?.to_string().into_bytes())
    }

    pub fn decode(&self, bytes: &[u8]) -> Result<Vec<u8>, String> {
        let mut v: Value = serde_json::from_slice(bytes).map_err(|_| "damaged Trilogy slot")?;
        let schema = v["schema"].as_u64().ok_or("missing Trilogy schema")?;
        if !(1..=SCHEMA).contains(&schema) {
            return Err(format!("unsupported Trilogy schema {schema}"));
        }
        if v["campaign"] != self.pack.id || v["content"] != self.pack.version
            || v["registry"] != self.pack.registry || v["fingerprint"] != self.fingerprint
        {
            return Err("incompatible campaign or content pack".into());
        }
        let check = v.as_object_mut().and_then(|obj| obj.remove("checksum")).ok_or("missing checksum")?;
        if check != digest(&v) { return Err("Trilogy checksum mismatch".into()) }
        v["checksum"] = check;
        // v1 saved numeric area ids. Convert in memory, leave disk alone
        // until the player saves again and the normal backup has succeeded.
        let area = if schema == 1 {
            match v["area"].as_i64() {
                Some(n @ 1..=2) => n as i32,
                _ => return Err("unknown legacy room".into()),
            }
        } else {
            ROOMS.iter().position(|id| v["room"] == *id).ok_or("unknown Trilogy room")? as i32 + 1
        };
        let (x, y) = serde_json::from_value(v["spawn"].clone()).map_err(|_| "invalid spawn")?;
        let mut d = SaveData {
            world: WORLD, area, variant: 1, x, y,
            flag: v["flag"].as_bool().ok_or("invalid flag")?,
            story: serde_json::from_value(v["story"].clone()).map_err(|_| "invalid story")?,
        };
        if schema >= 3 {
            let ledger = serde_json::from_value(v["progress"].clone()).map_err(|_| "invalid Trilogy ledger")?;
            d.story.progress.0 = Some(Box::new(ledger));
        }
        if self.record(&d, schema)? != v { return Err("inconsistent Trilogy record".into()) }
        let mut saves = Saves::default();
        saves.set(0, Some(d));
        let bytes = saves.slot_bytes(0);
        storage::validate(0, &bytes)?;
        Ok(bytes)
    }
}
