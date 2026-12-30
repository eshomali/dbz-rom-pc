//! Native opt-in campaign, content binding and versioned disk format.
//! The simulation and both menus still exchange the normal SaveData.
use crate::{storage, Args, EXTRACTOR};
use serde_json::{json, Value};
use std::path::Path;
use std::sync::Arc;
use wf_app::{launcher, wf_content::Packs, App};
use wf_core::lab::{self, Campaign, WORLD};
use wf_core::{era_test, eras, legacy, samples};
use wf_core::menu::{save::{SaveData, Saves}, title::Boot};

pub(super) mod art;
mod fields;
const SCHEMA: u64 = 3;

pub struct Lab {
    pub pack: Campaign,
    fingerprint: String,
    assets: String,
    expansion: Option<String>,
    xp: Vec<i64>,
    pub(crate) pads: Vec<fields::Pad>,
}

fn digest(value: &Value) -> String {
    // A check for accidental edits and partial files, not authentication.
    let mut ordered = value.clone();
    ordered.sort_all_objects();
    wf_rom::sha1_hex(ordered.to_string().as_bytes())
}

pub fn configure(a: &mut Args) -> Result<(), String> {
    let _timer = crate::startup::Timer::new("campaign");
    a.profile.root = a.data.join("saves");
    match a.campaign.as_str() {
        "classic" if a.campaign_pack.is_none() => return Ok(()),
        "classic" => return Err("--campaign-pack requires --campaign trilogy-lab".into()),
        "trilogy-lab" => {}
        samples::ID | era_test::ID | legacy::ID if a.campaign_pack.is_none() => {}
        _ => return Err("choose --campaign classic, trilogy-lab, legacy-samples, era-test or legacy-one".into()),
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
    let one = a.campaign == legacy::ID;
    let is_trial = one || test || a.campaign == samples::ID;
    let mut pack = if one {
        legacy::campaign()
    } else if test {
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
    let inputs = if is_trial { bind(a, &mut pack, one, false)? } else { Vec::new() };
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
    // Keep the original digest byte-for-byte stable for existing I slots.
    // The additional binding is required only once the player enters II.
    let expansion = if one && has_second(&a.content) {
        let objectives = pack.source.pop().ok_or("Missing Legacy I objectives")?;
        pack.rooms.extend(legacy::second::rooms());
        let extra = bind(a, &mut pack, false, true)?;
        pack.source.push(objectives);
        // Local passages have no independent save points. Bind only to the
        // same II revision, leaving the established save fingerprints intact.
        let travel = a.content.join("legacy-travel");
        if travel.is_dir() {
            let read = |file: &str| -> Result<Value, String> {
                let bytes = storage::read(&travel.join(file)).map_err(|e| e.to_string())?
                    .ok_or_else(|| format!("Missing legacy-travel/{file}, run wf-legacy --campaign-travel"))?;
                serde_json::from_slice(&bytes).map_err(|_| format!("Invalid legacy-travel/{file}"))
            };
            let manifest = read("pack.json")?;
            if manifest["id"] != "legacy-travel" || manifest["revision"] != 1
                || manifest["inputs"] != json!(["18e0715dec419f3501c301511530d2edcd590f8b"])
            {
                return Err("Incompatible Legacy II travel data".into());
            }
            let custom = a.content.join("legacy-travel-overrides/travel.json");
            let links = if custom.is_file() {
                let bytes = storage::read(&custom).map_err(|e| e.to_string())?
                    .ok_or("Missing Legacy II travel override")?;
                serde_json::from_slice(&bytes).map_err(|_| "Invalid Legacy II travel override")?
            } else { read("travel.json")? };
            pack.source.last_mut().unwrap()["travel"] = links;
            // Revision-five field encounters are optional. Read the reviewed
            // map actors after binding saves, just as we do for travel links.
            if a.content.join("legacy-art/sprites/1277_era_actor_077/sprite.json").is_file() {
                let mut actors = Vec::with_capacity(327);
                for id in 0..=326 {
                    if id == 176 {
                        actors.push(Value::Null);
                        continue;
                    }
                    let path = a.content.join(format!("legacy-two/maps/l2_{id:03}/source.json"));
                    let bytes = storage::read(&path).map_err(|e| e.to_string())?
                        .ok_or_else(|| format!("Missing Legacy II map source {id}"))?;
                    let mut scene: Value = serde_json::from_slice(&bytes)
                        .map_err(|_| format!("Invalid Legacy II map source {id}"))?;
                    if scene["index"] != id || !scene["actors"].is_array() {
                        return Err(format!("Mismatched Legacy II map source {id}"));
                    }
                    actors.push(scene["actors"].take());
                }
                pack.source.last_mut().unwrap()["field_actors"] = Value::Array(actors);
            }
        }
        Some(digest(&json!([fingerprint, extra])))
    } else { None };
    a.launcher = Some(true);
    a.no_mods = true;
    a.profile.root.push(if one { legacy::ID } else if test { "era-test" } else if is_trial { "legacy-trials" } else { "trilogy" });
    // Recovery can run before a world exists. Validate saves against the
    // same thresholds used by the simulation, including levels above 60.
    let xp = if test || one {
        let levels = storage::read(&base.join("levels.json"))
            .map_err(|e| format!("base levels: {e}"))?
            .ok_or("missing XP thresholds")?;
        let values = serde_json::from_slice(&levels).map_err(|_| "invalid base levels")?;
        wf_core::progression::curve::trilogy_table(&wf_core::content::xp_thresholds(&values))?
    } else {
        Vec::new()
    };
    let pads = if expansion.is_some() { fields::index(&base)? } else { Vec::new() };
    let assets = wf_app::battle::archive_rules(&wf_app::wf_content::DirSource(base), false)?;
    a.profile.lab = Some(Lab { pack, fingerprint, assets, expansion, xp, pads });
    Ok(())
}

pub fn has_second(content: &Path) -> bool {
    content.join("legacy-two/pack.json").is_file()
}

fn bind(a: &Args, pack: &mut Campaign, one: bool, two: bool) -> Result<Vec<String>, String> {
    let mut inputs = Vec::new();
    let legacy = one || two;
    let start = if two { legacy::NAMES.len() } else { 0 };
    {
        let key = if two { "legacy-two" } else if one { legacy::ID } else { samples::ID };
        let dir = a.content.join(key);
        let overrides = a.content.join(if two { "legacy-two-overrides" } else if one { "legacy-one-overrides" } else { "legacy-overrides" });
        let read = |path: &Path| {
            storage::read(path).map_err(|e| e.to_string())?.ok_or_else(|| {
                format!(
                    "Missing {}, run wf-legacy to convert your standalone cartridges first.",
                    path.display()
                )
            })
        };
        let repair = if legacy { "Reimport with Trilogy Setup or wf-legacy" } else { "Reimport with wf-legacy" };
        let header: Value = serde_json::from_slice(&read(&dir.join("pack.json"))?)
            .map_err(|_| format!("invalid sample pack: {key}/pack.json. {repair}."))?;
        if header["id"] != key || header["revision"] != 1 {
            return Err(format!("unsupported sample pack: expected {key} revision 1. {repair}."));
        }
        inputs.push(digest(&header));
        let asset = |path: &str| {
            let custom = overrides.join(path);
            read(&if custom.exists() { custom } else { dir.join(path) })
        };
        for (index, room) in pack.rooms.iter_mut().skip(start).take(if legacy { usize::MAX } else { 3 }).enumerate() {
            let mut hashes = Vec::new();
            let map = &room.map;
            let mut bounds = (0i32, 0i32);
            for filename in [
                "map.json",
                "objects.json",
                "collision.json",
                "source.json",
                "tiles.tsj",
                "tiles.png",
            ] {
                let path = format!("maps/{map}/{filename}");
                let bytes = asset(&path)?;
                if legacy && filename == "map.json" {
                    let meta: Value = serde_json::from_slice(&bytes).map_err(|_| "Invalid Legacy map")?;
                    let tiles = |key: &str| meta[key].as_i64().filter(|n| (1..=256).contains(n))
                        .map(|n| n as i32 * 8).ok_or("Invalid Legacy map bounds");
                    bounds = (tiles("width")?, tiles("height")?);
                }
                hashes.push(wf_rom::sha1_hex(&bytes));
                if filename == "source.json" {
                    let mut src: Value = serde_json::from_slice(&bytes).map_err(|_| "invalid Legacy metadata")?;
                    if legacy {
                        room.spawn = serde_json::from_value(src["spawn"].clone()).map_err(|_| "invalid spawn")?;
                        src["bounds"] = json!(bounds);
                    }
                    pack.source.push(src);
                }
            }
            // Keep the expansion digest for existing slots. Rooms added by
            // the hunt bind their six inputs individually when saving there.
            if two && index >= legacy::second::ORIGINAL_AREAS {
                pack.source.last_mut().unwrap()["map_digest"] = json!(digest(&json!(hashes)));
            } else {
                inputs.extend(hashes);
            }
        }
        if legacy {
            let bytes = asset(if two { "journey.json" } else { "objectives.json" })?;
            inputs.push(wf_rom::sha1_hex(&bytes));
            let index: Value = serde_json::from_slice(&bytes).map_err(|_| "Invalid quest index")?;
            let actors = index["actors"].as_array().filter(|a| a.len() == if two { 19 } else { 32 })
                .ok_or("Run wf-legacy again to install the campaign actor sheets")?;
            for n in actors {
                let id = n.as_u64().filter(|&n| n < 256).ok_or("Invalid actor")?;
                for file in ["sprite.json", "sheet.png"] {
                    let path = format!("sprites/{}_legacy_{id:03}/{file}", if two { 700 + id } else { 400 + id });
                    inputs.push(wf_rom::sha1_hex(&asset(&path)?));
                }
            }
            if !two {
                pack.source.push(index);
                if let Some(bytes) = storage::read(&dir.join("dialogue.json")).map_err(|e| e.to_string())? {
                    if wf_rom::sha1_hex(&bytes) != "56b0bcf67c0e2c4a4b17a0f88fbd98ab526f975a" {
                        return Err("Legacy I dialogue differs from the US source".into());
                    }
                    pack.source.last_mut().unwrap()["dialogue"] =
                        serde_json::from_slice(&bytes).map_err(|_| "Invalid Legacy I dialogue")?;
                    if let Some(data) = storage::read(&dir.join("dialogue-index.json")).map_err(|e| e.to_string())? {
                        if wf_rom::sha1_hex(&data) != "bb1af46d0ad435424682fd31929af655ac38052c" {
                            return Err("Legacy I dialogue index differs from the US source".into());
                        }
                        pack.source.last_mut().unwrap()["dialogue_index"] =
                            serde_json::from_slice(&data).map_err(|_| "Invalid Legacy I dialogue index")?;
                        if let Some(ending) = storage::read(&dir.join("dialogue-ending.json")).map_err(|e| e.to_string())? {
                            if wf_rom::sha1_hex(&ending) != "ce589d8397d04833afc533c85aa86e9b7b82c016" {
                                return Err("Legacy I ending differs from the US source".into());
                            }
                            pack.source.last_mut().unwrap()["dialogue_ending"] =
                                serde_json::from_slice(&ending).map_err(|_| "Invalid Legacy I ending")?;
                        }
                    }
                }
                // Optional presentation data comes from the same checked US
                // cartridge. Keep the existing map/save fingerprints stable.
                if let Some(bytes) = storage::read(&dir.join("field-notes.json")).map_err(|e| e.to_string())? {
                    if wf_rom::sha1_hex(&bytes) != "3fc7eb8da3d1c97aebfa9d0c055b4eeede91d6c4" {
                        return Err("Legacy I field notes differ from the US source".into());
                    }
                    let rows: Vec<Value> = serde_json::from_slice(&bytes).map_err(|_| "Invalid field notes")?;
                    for row in rows {
                        let room = row["room"].as_u64().ok_or("Missing field map")? as usize;
                        let zone = row["zone"].as_u64().ok_or("Missing field call")? as usize;
                        let Some(src) = pack.source.get_mut(room).and_then(|s| s["zones"].get_mut(zone)) else {
                            return Err("Legacy I field notes refer to a missing zone".into())
                        };
                        if src != &row["source"] {
                            return Err("Legacy I field note does not match the installed zone".into())
                        }
                        src["pages"] = row["pages"].clone();
                        src["rows"] = row["rows"].clone();
                    }
                }
            }
        }
    }
    Ok(inputs)
}

impl Lab {
    pub fn app(&self, a: &Args, packs: Packs, base: Option<crate::BaseData>, title_playing: bool) -> Result<App, String> {
        let slots = storage::load(&a.profile)?;
        let mut sim = match base {
            Some(data) => launcher::title_sim_with_data(&packs, data, &slots, a.seed)?,
            None => launcher::title_sim(&packs, &slots, a.seed)?,
        };
        // Both entry points use the same boot logic, including slot selection.
        self.pack.install(Arc::make_mut(&mut sim.session.data))?;
        if a.story_launch.is_some() || title_playing {
            sim.skip_title_song();
        }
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
        let one = self.pack.id == legacy::ID;
        let past = one && d.world != WORLD && self.expansion.is_some();
        let index = match (d.world, d.area, d.variant) {
            _ if past => 0, // The native field is checked against its own trigger below.
            (1, 1, 1) if test => 3,
            (1, 10, 1) if test => 4,
            (WORLD, n, 1) if test && (1..=3).contains(&n) => (n-1) as usize,
            (WORLD, n, 1) if !test && (1..=self.pack.rooms.len() as i32).contains(&n) => (n - 1) as usize,
            _ => return Err("unknown Trilogy room".into()),
        };
        let room = &self.pack.rooms[index];
        let s = &d.story;
        let trial = self.pack.id == samples::ID;
        let near = if past {
            schema == SCHEMA && fields::near(&self.pads, d)
        } else if one {
            let bounds = &self.pack.source[index]["bounds"];
            schema == SCHEMA && [d.x,d.y].iter().enumerate()
                .all(|(i,&n)| (0..bounds[i].as_i64().unwrap_or(0)).contains(&(n as i64)))
        } else if test && index >= 3 {
            let tolerance = if index == 3 { 0 } else { 32 };
            schema == SCHEMA && d.x.abs_diff(room.spawn.0) <= tolerance && d.y.abs_diff(room.spawn.1) <= tolerance
        } else if trial || test {
            let (width, height) = [(480,320),(240,160),(384,768)][index];
            schema == SCHEMA && (0..width).contains(&d.x) && (0..height).contains(&d.y)
        } else { d.x.abs_diff(room.spawn.0) <= 32 && d.y.abs_diff(room.spawn.1) <= 32 };
        if !near
            || s.chars.len() < 9 || s.chars.len() > 64
            || s.ledger().is_some_and(|book| book.roster.keys().any(|id| id.slot() >= s.chars.len()))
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
            body["room"] = if past { json!(fields::name(d.world,d.area,d.variant)) } else {json!(room.id)};
            body["history"] = json!(lab::history(s));
        }
        if one {
            if eras::has(s, legacy::second::JOURNEY) {
                body["expansion"] = json!(self.expansion.as_ref().ok_or("Install the Legacy II pack")?);
                if !past && index >= legacy::NAMES.len() + legacy::second::ORIGINAL_AREAS {
                    body["region"] = self.pack.source[index]["map_digest"].clone();
                }
            }
            let third = eras::has(s, eras::SECOND);
            let trip = third && !past && s.flag(legacy::third::CLEAR) && (0..=4).contains(&s.current);
            if (past != third && !trip) || past && (!legacy::third::field_ready(s, d.world)) || !legacy::valid(s, index, &self.xp) {
                return Err(if eras::has(s,legacy::second::JOURNEY) { "invalid Legacy II progress" } else { "invalid Legacy I progress" }.into())
            }
            // Preserve the original disk IDs while the field uses distinct
            // form controllers for the two Trunks records.
            if self.expansion.is_some() && matches!(s.chars[9].form, 55 | 56) {
                body["story"]["chars"][9]["form"] = json!(s.chars[9].form - 34);
            }
            // Phase 6 wrote the display label into the canonical record.
            // Preserve it for the training handoff, including older backups.
            let chapter = legacy::chapter(s);
            body["chapter"] = json!(if trip { "III  Revisit" } else if past { legacy::third::chapter(s) } else if chapter == 4 && !eras::has(s, legacy::second::JOURNEY) {
                "II  Future"
            } else { legacy::CHAPTERS[chapter] });
            body["history"] = json!(eras::history(s));
            body["leader"] = json!(legacy::third::leader(s).ok_or("unknown fighter")?);
            body["progress"] = json!(s.ledger());
        } else if test {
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
        // R8 can still reproduce the original schema 1/2/3 records for the
        // supported data. A local rules or map edit gets its own binding.
        if !self.assets.is_empty() {
            body["assets"] = json!(self.assets);
        }
        crate::integrity::story(s)?;
        let check = digest(&body);
        body["checksum"] = json!(check);
        Ok(body)
    }

    pub fn checkpoint_pad(&self, w: &wf_core::world::World) -> bool {
        let Some(f) = &w.field else {return false};
        let Some(i) = w.player_idx(0) else {return false};
        let a = &w.pl_ref(i).a;
        self.pads.iter().any(|pad| pad.party && pad.active(&w.story) && pad.contains(
            (f.area.world, f.area.area, f.area.variant), a.x >> 8, a.y >> 8, 0))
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
            return Err("incompatible campaign or content pack: restore the matching packs and overrides before retrying".into());
        }
        let check = v.as_object_mut().and_then(|obj| obj.remove("checksum")).ok_or("missing checksum")?;
        if check != digest(&v) { return Err("Trilogy checksum mismatch".into()) }
        v["checksum"] = check;
        if v["assets"].as_str().unwrap_or_default() != self.assets {
            return Err("incompatible campaign assets: restore the matching maps and gameplay data".into());
        }
        // v1 saved numeric area ids. Convert in memory, leave disk alone
        // until the player saves again and the normal backup has succeeded.
        let field = if self.expansion.is_some() { v["room"].as_str().and_then(fields::location) } else { None };
        let area = if let Some((_,n,_)) = field {
            n
        } else if schema == 1 {
            match v["area"].as_i64() {
                Some(n @ 1..=2) => n as i32,
                _ => return Err("unknown legacy room".into()),
            }
        } else {
            self.pack.rooms.iter().position(|r| v["room"] == r.id).ok_or("unknown Trilogy room")? as i32 + 1
        };
        let (x, y) = serde_json::from_value(v["spawn"].clone()).map_err(|_| "invalid spawn")?;
        let (world, area, variant) = if let Some(loc) = field {loc} else if self.pack.id == era_test::ID {
            let (w,a) = era_test::location((area-1) as usize).ok_or("unknown era location")?;
            (w,a,1)
        } else { (WORLD, area,1) };
        let mut d = SaveData {
            world, area, variant, x, y,
            flag: v["flag"].as_bool().ok_or("invalid flag")?,
            story: serde_json::from_value(v["story"].clone()).map_err(|_| "invalid story")?,
        };
        if schema >= 3 {
            let ledger = serde_json::from_value(v["progress"].clone()).map_err(|_| "invalid Trilogy ledger")?;
            d.story.progress.0 = Some(Box::new(ledger));
        }
        if self.expansion.is_some() {
            if let Some(c) = d.story.chars.get_mut(9) {
                if matches!(c.form,21 | 22) { c.form += 34 }
            }
        }
        if self.record(&d, schema)? != v { return Err("inconsistent Trilogy record".into()) }
        let mut saves = Saves::default();
        saves.set(0, Some(d));
        let bytes = saves.slot_bytes(0);
        storage::validate(0, &bytes)?;
        Ok(bytes)
    }
}
