//! Native opt-in campaign, content binding and versioned disk format.
//! The simulation and both menus still exchange the normal SaveData.
use crate::{storage, Args, EXTRACTOR};
use serde_json::{json, Value};
use std::path::Path;
use std::sync::Arc;
use wf_app::{launcher, wf_content::Packs, App};
use wf_core::lab::{self, Campaign, WORLD};
use wf_core::{era_test, eras, samples};
use wf_core::menu::{save::{SaveData, Saves}, title::Boot};

const SCHEMA: u64 = 3;

pub struct Lab {
    pub pack: Campaign,
    fingerprint: String,
    xp: Vec<i64>,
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
        samples::ID | era_test::ID if a.campaign_pack.is_none() => {}
        _ => return Err("choose --campaign classic, trilogy-lab, legacy-samples or era-test".into()),
    }
    if a.cli_mode
        || a.launcher == Some(false)
        || a.dev
        || a.record.is_some()
        || a.replay.is_some()
        || a.link.is_some()
        || !a.mods.is_empty()
        || a.rom.is_some()
        || a.reextract
    {
        return Err("This campaign requires the local launcher without mods, replays, links or imports".into());
    }
    let test = a.campaign == era_test::ID;
    let is_trial = test || a.campaign == samples::ID;
    let mut pack = if test {
        era_test::campaign()
    } else if is_trial {
        samples::campaign()
    } else {
        let path = match &a.campaign_pack {
            Some(p) => p.clone(),
            None => std::env::current_exe()
                .ok()
                .and_then(|p| p.parent()?.parent().map(Path::to_owned))
                .ok_or("cannot locate the campaign pack, specify --campaign-pack")?
                .join("examples/trilogy-lab/campaign.json"),
        };
        let bytes = storage::read(&path)
            .map_err(|e| format!("campaign pack: {e}"))?
            .ok_or_else(|| format!("missing campaign pack {}", path.display()))?;
        Campaign::parse(&bytes)?
    };
    let base = a.content.join("base");
    let manifest: Value = serde_json::from_slice(
        &storage::read(&base.join("pack.json"))
            .map_err(|e| format!("base pack: {e}"))?
            .ok_or("missing base pack, import Classic first")?,
    )
    .map_err(|e| format!("invalid base pack: {e}"))?;
    let source = manifest["source_rom"]["sha1"].as_str().unwrap_or_default();
    if manifest["id"] != pack.requires
        || manifest["generated_by"] != EXTRACTOR
        || !wf_rom::is_supported_sha1(source)
    {
        return Err("incompatible base pack, reimport Classic first".into());
    }
    let mut inputs = Vec::new();
    if is_trial {
        let dir = a.content.join(samples::ID);
        let overrides = a.content.join("legacy-overrides");
        let read = |path: &Path| {
            storage::read(path).map_err(|e| e.to_string())?.ok_or_else(|| {
                format!(
                    "Missing {}, run wf-legacy to convert your standalone cartridges first.",
                    path.display()
                )
            })
        };
        let header: Value =
            serde_json::from_slice(&read(&dir.join("pack.json"))?).map_err(|_| "invalid sample pack")?;
        if header["id"] != samples::ID || header["revision"] != 1 {
            return Err("unsupported sample pack".into());
        }
        inputs.push(digest(&header));
        for map in samples::MAPS {
            for filename in [
                "map.json",
                "objects.json",
                "collision.json",
                "source.json",
                "tiles.tsj",
                "tiles.png",
            ] {
                let path = format!("maps/{map}/{filename}");
                let custom = overrides.join(&path);
                let file = if custom.exists() { custom } else { dir.join(path) };
                let bytes = read(&file)?;
                inputs.push(wf_rom::sha1_hex(&bytes));
                if filename == "source.json" {
                    pack.source
                        .push(serde_json::from_slice(&bytes).map_err(|_| "invalid Legacy sample metadata")?);
                }
            }
        }
    }
    for room in &pack.rooms {
        if !is_trial
            && (!room.map.starts_with("area_")
                || !room.map.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_')
                || !base.join("maps").join(&room.map).join("map.json").is_file())
        {
            return Err(format!("missing required map for {}", room.id));
        }
    }
    let fingerprint = if is_trial {
        digest(&json!([pack, source, EXTRACTOR, inputs]))
    } else {
        digest(&json!([pack, source, EXTRACTOR, "no-mods"]))
    };
    a.launcher = Some(true);
    a.no_mods = true;
    a.profile.root.push(if test { "era-test" } else if is_trial { "legacy-trials" } else { "trilogy" });
    // Recovery can run before a world exists. Validate saves against the
    // same thresholds used by the simulation, including levels above 60.
    let xp = if test {
        let levels = storage::read(&base.join("levels.json"))
            .map_err(|e| format!("base levels: {e}"))?
            .ok_or("missing XP thresholds")?;
        let values = serde_json::from_slice(&levels).map_err(|_| "invalid base levels")?;
        wf_core::progression::curve::trilogy_table(&wf_core::content::xp_thresholds(&values))?
    } else {
        Vec::new()
    };
    a.profile.lab = Some(Lab { pack, fingerprint, xp });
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
            return Err("This campaign only supports local Story mode".into());
        }
        // Classic replay headers cannot represent this ruleset.
        sim.start = None;
        Ok(App::new(packs, Box::new(sim)))
    }

    fn record(&self, d: &SaveData, schema: u64) -> Result<Value, String> {
        let test = self.pack.id == era_test::ID;
        let index = match (d.world, d.area, d.variant) {
            (1, 1, 1) if test => 3,
            (1, 10, 1) if test => 4,
            (WORLD, n, 1) if test && (1..=3).contains(&n) => (n-1) as usize,
            (WORLD, n, 1) if !test && (1..=self.pack.rooms.len() as i32).contains(&n) => (n - 1) as usize,
            _ => return Err("unknown Trilogy room".into()),
        };
        let room = &self.pack.rooms[index];
        let s = &d.story;
        let trial = self.pack.id == samples::ID;
        let near = if test && index >= 3 {
            let tolerance = if index == 3 { 0 } else { 32 };
            schema == SCHEMA && d.x.abs_diff(room.spawn.0) <= tolerance && d.y.abs_diff(room.spawn.1) <= tolerance
        } else if trial || test {
            let (width, height) = [(480,320),(240,160),(384,768)][index];
            schema == SCHEMA && (0..width).contains(&d.x) && (0..height).contains(&d.y)
        } else { d.x.abs_diff(room.spawn.0) <= 32 && d.y.abs_diff(room.spawn.1) <= 32 };
        if !near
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
        if test {
            if !era_test::valid(s, index, &self.xp) { return Err("inconsistent era or party".into()) }
            body["chapter"] = json!(era_test::chapter(s));
            body["history"] = json!(eras::history(s));
            body["leader"] = json!(samples::leader(s).ok_or("unknown era test fighter")?);
            body["progress"] = json!(s.ledger());
        } else if trial {
            if !samples::valid(s, index) { return Err("invalid Legacy trial progress".into()) }
            body["chapter"] = json!(if index == 2 { "l2.training" } else { "l1.island" });
            body["history"] = json!(samples::history(s));
            body["leader"] = json!(samples::leader(s).ok_or("unknown trial fighter")?);
            body["progress"] = json!(s.ledger());
        } else if schema >= 3 {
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
            self.pack.rooms.iter().position(|r| v["room"] == r.id).ok_or("unknown Trilogy room")? as i32 + 1
        };
        let (x, y) = serde_json::from_value(v["spawn"].clone()).map_err(|_| "invalid spawn")?;
        let (world, area) = if self.pack.id == era_test::ID {
            era_test::location((area-1) as usize).ok_or("unknown era location")?
        } else { (WORLD, area) };
        let mut d = SaveData {
            world, area, variant: 1, x, y,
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
