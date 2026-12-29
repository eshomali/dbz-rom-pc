//! Convert verified local cartridges into private Tiled packs.
//! Layout references and revision IDs are recorded in docs/INVENTORY.md.
use serde_json::{json, Value};
use std::{
    env, fs,
    path::{Path, PathBuf},
};
use wf_maps::collision::rle;
use wf_rom::{
    gfx::{bgr555, encode_png_indexed, Rgb},
    lz, sha1_hex,
};

#[path = "legacy_art/mod.rs"]
mod art;
#[path = "wf-legacy/legacy_travel.rs"]
mod legacy_travel;

type Result<T> = std::result::Result<T, String>;
const ONE: &str = "a3c8c76742f11fc6a3f6e3fcca20992458cac0b5";
const TWO: &str = "18e0715dec419f3501c301511530d2edcd590f8b";

fn cartridge(path: &Path, expected: &str) -> Result<Vec<u8>> {
    let file = fs::read(path).map_err(|e| format!("Cannot read input: {e}"))?;
    if file.len() != 8388608 || sha1_hex(&file) != expected {
        return Err("Expected the standalone USA revision 0 cartridges in order I, II.".into());
    }
    Ok(file)
}

// Offsets below apply only after verifying the exact source revision.
fn u16_at(d: &[u8], i: usize) -> usize {
    u16::from_le_bytes(d[i..i + 2].try_into().unwrap()) as usize
}
fn word(d: &[u8], i: usize) -> usize {
    u32::from_le_bytes(d[i..i + 4].try_into().unwrap()) as usize
}
fn ptr(d: &[u8], i: usize) -> usize {
    word(d, i) - 0x08000000
}
fn xy(d: &[u8], i: usize) -> [usize; 2] {
    [u16_at(d, i), u16_at(d, i + 2)]
}

/// BIOS streams can be nested. The two selected areas use four combinations
/// of Huffman, LZ77, runs and byte deltas.
fn expand(d: &[u8], flags: u8) -> Result<Vec<u8>> {
    let size = word(d, 0) >> 8;
    if size == 0 || size > 65536 {
        return Err("invalid tile block length".into());
    }
    let mut out = Vec::with_capacity(size);
    let mut p = 4;
    match (flags, d[0]) {
        (0x10, 0x24 | 0x28) => {
            let width = d[0] as usize & 15;
            p = 4 + 2 * (d[4] as usize + 1);
            let (mut node, mut amount, mut value) = (5, 0, 0u8);
            while out.len() < size {
                let bits = word(d, p);
                p += 4;
                for bit in (0..32).rev() {
                    let side = (bits >> bit) & 1;
                    let branch = d[node];
                    node = (node & !1) + 2 * (1 + (branch & 63) as usize) + side;
                    if branch & (128 >> side) != 0 {
                        value |= d[node] << amount;
                        amount += width;
                        node = 5;
                        if amount == 8 {
                            out.push(value);
                            if out.len() == size {
                                break;
                            }
                            amount = 0;
                            value = 0;
                        }
                    }
                }
            }
        }
        (8, 0x10) => {
            while out.len() < size {
                let control = d[p];
                p += 1;
                for bit in (0..8).rev() {
                    if out.len() >= size {
                        break;
                    }
                    if control & (1 << bit) == 0 {
                        out.push(d[p]);
                        p += 1;
                    } else {
                        let len = (d[p] >> 4) + 3;
                        let offset = ((d[p] as usize & 15) << 8) + d[p + 1] as usize + 1;
                        p += 2;
                        for _ in 0..len {
                            out.push(out[out.len() - offset]);
                        }
                    }
                }
            }
        }
        (4, 0x30) => {
            while out.len() < size {
                let control = d[p];
                p += 1;
                let n = (control & 127) as usize;
                if control >= 128 {
                    out.resize(out.len() + n + 3, d[p]);
                    p += 1;
                } else {
                    out.extend_from_slice(&d[p..p + n + 1]);
                    p += n + 1;
                }
            }
        }
        (1, 0x81) => {
            let mut value = 0u8;
            for &b in &d[4..4 + size] {
                value = value.wrapping_add(b);
                out.push(value);
            }
        }
        _ => return Err("unsupported Legacy I stream".into()),
    }
    out.truncate(size);
    Ok(out)
}

fn grid(d: &[u8], stride: usize, w: usize, h: usize) -> Vec<u8> {
    (0..w * h)
        .map(|i| {
            let bit = i / w * stride + i % w;
            d[bit / 8] >> (bit % 8) & 1
        })
        .collect()
}

fn gid(tile: usize) -> u32 {
    ((tile as u32 & 1023) + 1) | ((tile as u32 & 1024) << 21) | ((tile as u32 & 2048) << 19)
}

fn props(values: &[(&str, usize)]) -> Value {
    Value::Array(
        values
            .iter()
            .map(|(k, v)| json!({"name": k, "type":"int", "value":v}))
            .collect(),
    )
}

struct Room {
    id: String,
    w: usize,
    h: usize,
    layers: Vec<Value>,
    palette: Vec<Rgb>,
    tiles: Vec<u8>,
    animations: Vec<Value>,
    animated_tiles: Vec<Value>,
    masks: Value,
    source: Value,
}

impl Room {
    fn layer(&mut self, bg: usize, data: Vec<u32>) {
        // The field draws actors at OBJ priority 3. Order the scenery by BG
        // number within that plane so opaque ground never covers a character.
        self.layers
            .push(json!({"type":"tilelayer", "name":format!("BG{bg}"), "width":self.w,
            "height":self.h, "data": data, "opacity":1, "visible":true, "x":0, "y":0,
            "properties":props(&[("bg",bg),("priority",3)])}));
    }

    // Full map reference for editing. This is generated in the private pack only.
    fn preview(&self) -> Vec<u8> {
        let mut pixels = vec![0u8; self.w * self.h * 64];
        for layer in &self.layers {
            for (i, entry) in layer["data"].as_array().unwrap().iter().enumerate() {
                let value = entry.as_u64().unwrap() as usize;
                if value == 0 {
                    continue;
                }
                let tile = ((value & 0x0fffffff) - 1) * 64;
                for y in 0..8 {
                    for x in 0..8 {
                        let tx = if value & 0x80000000 == 0 { x } else { 7 - x };
                        let ty = if value & 0x40000000 == 0 { y } else { 7 - y };
                        let color = self.tiles[tile + ty * 8 + tx];
                        if color != 0 {
                            pixels[(i / self.w * 8 + y) * self.w * 8 + (i % self.w) * 8 + x] = color;
                        }
                    }
                }
            }
        }
        encode_png_indexed((self.w * 8) as u32, (self.h * 8) as u32, &pixels, &self.palette, false)
    }

    fn map(&self) -> Value {
        json!({"type":"map","orientation":"orthogonal","renderorder":"right-down",
            "width":self.w,"height":self.h,"tilewidth":8,"tileheight":8,"layers":self.layers,
            "tilesets":[{"firstgid":1,"source":"tiles.tsj"}],
            "properties":props(&[("world_w_px",self.w*8),("world_h_px",self.h*8),
                ("camera_max_x",self.w*8-240),("camera_max_y",self.h*8-160)])})
    }

    fn write(&self, base: &Path) -> Result<()> {
        let dir = base.join("maps").join(&self.id);
        fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
        fs::write(dir.join("preview.png"), self.preview()).map_err(|e| e.to_string())?;
        let count = self.tiles.len() / 64;
        let mut atlas = vec![0u8; count.div_ceil(16) * 128 * 8];
        for (i, tile) in self.tiles.chunks_exact(64).enumerate() {
            for y in 0..8 {
                let first = (i / 16 * 8 + y) * 128 + (i % 16) * 8;
                atlas[first..first + 8].copy_from_slice(&tile[y * 8..y * 8 + 8]);
            }
        }
        fs::write(
            dir.join("tiles.png"),
            encode_png_indexed(128, (atlas.len() / 128) as u32, &atlas, &self.palette, true),
        )
        .map_err(|e| e.to_string())?;
        put(
            &dir,
            "tiles.tsj",
            &json!({"type":"tileset","name":self.id,"tilewidth":8,"tileheight":8,
            "properties":[{"name":"tile_animations","type":"string","value":json!(self.animations).to_string()}],
            "tiles":self.animated_tiles,"tilecount":count,"columns":16,"image":"tiles.png","imagewidth":128,"imageheight":atlas.len()/128}),
        )?;
        put(&dir, "map.json", &self.map())?;
        put(&dir, "collision.json", &self.masks)?;
        put(
            &dir,
            "objects.json",
            &json!({"map":self.id,"areas":[],"props":[],"exits":[]}),
        )?;
        put(&dir, "source.json", &self.source)?;
        println!(
            "{}  {} x {} tiles, layers: {}",
            self.id,
            self.w,
            self.h,
            self.layers.len()
        );
        Ok(())
    }
}

fn put(dir: &Path, file: &str, value: &Value) -> Result<()> {
    fs::write(dir.join(file), value.to_string()).map_err(|e| e.to_string())
}

// Each 30 x 20 screen can swap in a different bank at tile 346. Flatten
// those banks into one Tiled atlas, preserving the two flip bits separately.
fn screens(mut selectors: Vec<u8>) -> Vec<u8> {
    let mut current = selectors.iter().copied().find(|&v| v != 0).unwrap_or(0);
    for n in &mut selectors {
        if *n != 0 {
            current = *n;
        }
        *n = current;
    }
    selectors
}

fn tileset(d: &[u8], record: usize) -> Result<Vec<u8>> {
    let mut bytes = d[ptr(d, record)..].to_vec();
    for flag in [16, 8, 4, 1] {
        if d[record + 4] & flag != 0 {
            bytes = expand(&bytes, flag)?;
        }
    }
    // Area 35 writes a partial final tile in its first bank. Apply the
    // byte copy before the second bank overwrites the shared range.
    if bytes.is_empty() || bytes.len() > 750 * 64 {
        return Err(format!("invalid bank size {}", bytes.len()));
    }
    Ok(bytes)
}

fn legacy_room(d: &[u8], index: usize, full: bool) -> Result<Room> {
    let area = ptr(d, 0x1ca09c + index * 4);
    let [w, h] = xy(d, area + 4);
    let selectors = ptr(d, area + 24);
    let banks = screens(d[selectors..selectors + (w / 30) * (h / 20)].to_vec());
    let mut tiles = vec![0u8; 896 * 64];
    let common = tileset(d, ptr(d, area + 48))?;
    tiles[146 * 64..146 * 64 + common.len()].copy_from_slice(&common);
    let mut offsets = [0; 4];
    for bank in 1..=3 {
        if !banks.contains(&(bank as u8)) {
            continue;
        }
        let extra = tileset(d, ptr(d, ptr(d, area + 28) + (bank - 1) * 4))?;
        if extra.len() != 550 * 64 {
            return Err(format!("incorrect extra tile bank size {}", extra.len()));
        }
        let dest = if bank == 1 { 346 } else { tiles.len() / 64 };
        offsets[bank] = dest - 346;
        tiles.resize((dest + 550) * 64, 0);
        tiles[dest * 64..].copy_from_slice(&extra);
    }
    let mask = |offset| rle(&grid(&d[ptr(d, area + offset)..], w, w, h));
    let pal = ptr(d, area + 44);
    let c = ptr(d, area + 20);
    let mut triggers = Vec::new();
    for i in 0..word(d, c + 24) {
        let t = ptr(d, ptr(d, c + 28) + 4 * i);
        let mut zone = json!({"rect":[u16_at(d,t+4),u16_at(d,t+6),u16_at(d,t+8),u16_at(d,t+10)]});
        if full {
            zone["mode"] = json!(d[t + 12]);
            zone["rect"] = json!([4, 6, 8, 10].map(|k| u16_at(d, t + k) as i16));
        }
        match word(d, t) {
            0x0800356d => zone["to"] = json!([u16_at(d, t + 14), u16_at(d, t + 16), u16_at(d, t + 18)]),
            0x080042b5 if full => zone["hp"] = json!(word(d, t + 16) as i32),
            0x080061d1 if full => zone["message"] = json!(true),
            0x080061b1 if full => zone["talk"] = json!([d[t + 13], d[t + 14]]),
            0x080061b1 => zone["event"] = json!(u16_at(d, t + 14)),
            _ => return Err("unknown island trigger".into()),
        }
        triggers.push(zone);
    }
    let actors: Vec<_> = (0..word(d, c + 8))
        .map(|i| {
            let a = ptr(d, c + 12) + 12 * i;
            json!({"at":xy(d,a),"sprite":d[a+4],"condition":d[a+5],"conversation":d[a+9]})
        })
        .collect();
    let mut r = Room {
        id: if full {
            format!("l1_{index:02}")
        } else {
            ["legacy_island", "legacy_house"][index].into()
        },
        w,
        h,
        tiles,
        layers: vec![],
        animations: Vec::new(),
        animated_tiles: Vec::new(),
        palette: (0..256).map(|i| bgr555(u16_at(d, pal + i * 2) as u16)).collect(),
        masks: json!({"width":w,"height":h,"walk":mask(8),"flight":mask(12),"shot":mask(16)}),
        source: json!({"game":1,"index":index,"spawn":xy(d,c+40),"actors":actors,"zones":triggers}),
    };
    if full {
        let records = |offset: usize| {
            let count = word(d, c + offset);
            (0..count).map(move |j| ptr(d, c + offset + 4) + j * 8)
        };
        let pickups: Vec<_> = records(16).map(|v| json!({"at":xy(d,v),"item":word(d,v+4)})).collect();
        let obstacles: Vec<_> = records(32)
            .map(|v| json!({"at":xy(d,v+4),"kind":u16_at(d,v),"group":u16_at(d,v+2)}))
            .collect();
        r.source["pickups"] = json!(pickups);
        r.source["obstacles"] = json!(obstacles);
        r.source["banks"] = json!(banks);
        for (j, v) in r.source["actors"].as_array_mut().unwrap().iter_mut().enumerate() {
            let at = ptr(d, c + 12) + 12 * j;
            v["kind"] = json!(d[at + 8]);
            v["flag"] = json!(u16_at(d, at + 6));
            v["entry"] = json!(d[at + 10]);
        }
        let mut first = u16_at(d, c + 2);
        let count = u16_at(d, c + 4);
        let frames = d[c + 7] as usize + 1;
        if count > 0 {
            if first >= 346 {
                first += offsets[banks[0] as usize];
            }
            if count % frames != 0 || first + count > r.tiles.len() / 64 || d[c + 1] == 0 {
                return Err("invalid animation group".into());
            }
            let duration = (64 + d[c + 1] as usize / 2) / (d[c + 1] as usize);
            let mut ids = vec![vec![]; count];
            for step in 0..frames {
                for (k, anim) in ids.iter_mut().enumerate() {
                    let src = (first + k / frames * frames + (k + step) % frames) * 64;
                    anim.push(json!({"tileid":r.tiles.len()/64,"duration":(duration*1000+30)/60}));
                    r.tiles.extend_from_within(src..src + 64);
                }
            }
            for (k, anim) in ids.into_iter().enumerate() {
                r.animated_tiles.push(json!({"id":first+k,"animation":anim}));
            }
            r.animations
                .push(json!({"dest_tile":first,"tiles":count,"frames_duration":vec![duration;frames]}));
        }
    }
    for bg in (1..=3).rev() {
        let table = ptr(d, area + 28 + 4 * bg);
        let mut layer = vec![0; w * h];
        for (i, dest) in layer.iter_mut().enumerate() {
            let (x, y) = (i % w, i / w);
            let entry = table + 4 * ((y / 20) * (w / 30) + x / 30);
            if word(d, entry) != 0 {
                let v = u16_at(d, ptr(d, entry) + 2 * ((y % 20) * 30 + x % 30));
                if v & 1023 >= 146 {
                    let bank = banks[(y / 20) * (w / 30) + x / 30];
                    let offset = if v & 1023 >= 346 { offsets[bank as usize] } else { 0 };
                    if (v & 1023) + offset >= r.tiles.len() / 64 {
                        return Err(format!("tile out of range for {index}"));
                    }
                    *dest = gid(v) + offset as u32;
                }
            }
        }
        if layer.iter().any(|&v| v != 0) {
            r.layer(bg, layer);
        }
    }
    Ok(r)
}

fn training(d: &[u8]) -> Result<Room> {
    second_room(d, 0, true)
}

fn second_room(d: &[u8], index: usize, training: bool) -> Result<Room> {
    // Keep the original campaign export stable for existing saves. Only the
    // optional travel pack requests corrected background origins.
    second_field(d, index, training, false)
}

fn second_field(d: &[u8], index: usize, training: bool, travel: bool) -> Result<Room> {
    second_layout(d, index, training, travel, 0)
}

fn second_layout(d: &[u8], index: usize, training: bool, travel: bool, slot: usize) -> Result<Room> {
    let area = 0x409368 + 56 * index;
    if slot >= d[area + 2] as usize {
        return Err(format!("Missing Legacy II layout {index}/{slot}"));
    }
    let m = ptr(d, ptr(d, area + 44) + 4 * slot) - 4;
    let get = |p| lz::decompress(d, p).map(|r| r.0).map_err(|e| e.to_string());
    let ids = get(ptr(d, m + 76))?;
    let mut pages = std::collections::BTreeMap::new();
    let mut tiles = vec![];
    let mut next = 0;
    for delta in ids.chunks_exact(2) {
        let id = next + u16_at(delta, 0);
        next = id + 1;
        let pg = id / 256;
        if let std::collections::btree_map::Entry::Vacant(slot) = pages.entry(pg) {
            slot.insert(get(ptr(d, ptr(d, m + 80) + 4 * pg))?);
        }
        let start = id % 256 * 64;
        tiles.extend_from_slice(&pages[&pg][start..start + 64]);
    }
    // Map header limits are inclusive camera positions. Map 176 has a
    // dedicated flight renderer and no normal field collision.
    let [cx, cy] = xy(d, m + 12);
    if !(1..=1809).contains(&cx) || !(1..=1889).contains(&cy) || cx % 8 != 1 || cy % 8 != 1 {
        return Err("unsupported camera range".into());
    }
    let (w, h) = ((cx + 239) / 8, (cy + 159) / 8);
    let source = if training {
        let npc = ptr(d, ptr(d, area + 20));
        let scene = ptr(d, ptr(d, area + 16) + 4);
        if xy(d, scene + 12) != [384, 768] || (w, h) != (48, 96) || word(d, npc) != 0x0800b711 {
            return Err("unexpected training layout".into());
        }
        json!({"game":2,"index":0,"zone":d[area],"area":d[area+1],"spawn":xy(d,m+52),
          "actors":[{"at":xy(d,npc+8),"sprite":word(d,npc+16)}],
          "entry_event":ptr(d,scene+16),"talk_event":ptr(d,npc+12)})
    } else {
        let mut actors = vec![];
        for i in 0..d[area + 4] as usize {
            let obj = ptr(d, ptr(d, area + 20) + 4 * i);
            let kind = match ptr(d, obj) {
                0xe77f => "enemy",
                0xb711 => "npc",
                0xd6df => "walker",
                _ => return Err("unknown actor".into()),
            };
            let mut record =
                json!({"kind":kind,"at":xy(d,obj+if kind=="enemy"{12}else{8}),"sprite":word(d,obj+if kind=="walker"{12}else{16})});
            if kind == "enemy" {
                record["class"] = json!(word(d, obj + 8))
            }
            actors.push(record);
        }
        json!({"game":2,"index":index,"zone":d[area],"area":d[area+1],"spawn":xy(d,m+52),
              "actors":actors,"conditional_count":d[area+3]})
    };
    let mut room = Room {
        id: if training {
            "legacy_training".into()
        } else {
            format!("l2_{index:03}")
        },
        w,
        h,
        layers: vec![],
        animations: Vec::new(),
        animated_tiles: Vec::new(),
        tiles,
        palette: d[0x3ecba4..0x3ecba4 + 768]
            .chunks_exact(3)
            .map(|p| [p[0], p[1], p[2]])
            .collect(),
        masks: json!({"width":w,"height":h,"walk":rle(&grid(&get(ptr(d,m+56))?,256,w,h)),
                     "shot":rle(&grid(&get(ptr(d,m+60))?,256,w,h))}),
        source,
    };
    // High VRAM slots come from the animation table. Each frame is a
    // headerless WFZ stream following a 60 Hz duration and padding.
    for i in 0..word(d, m + 16) {
        let def = ptr(d, ptr(d, m + 20) + 4 * i);
        let count = d[def + 1] as usize;
        let dest = u16_at(d, def + 2);
        room.tiles.resize(room.tiles.len().max((dest + count) * 64), 0);
        let mut durations = Vec::new();
        let mut frames = vec![Vec::new(); count];
        for j in 0..d[def] as usize {
            let frame = ptr(d, def + 4 + 4 * j);
            let duration = u16_at(d, frame);
            let mut buf = vec![1, 0, 0, 0, 0, 0, 0, 0];
            buf.extend_from_slice(&d[frame + 4..frame + 4 + 65536]);
            let (decoded, _) = lz::decompress(&buf, 0).map_err(|e| e.to_string())?;
            if decoded.len() != count * 64 {
                return Err("invalid animation length".into());
            }
            if j == 0 {
                room.tiles[dest * 64..(dest + count) * 64].copy_from_slice(&decoded);
            }
            let first = room.tiles.len() / 64;
            room.tiles.extend_from_slice(&decoded);
            durations.push(duration);
            for (k, list) in frames.iter_mut().enumerate() {
                list.push(json!({"tileid":first+k,"duration":(duration*1000+30)/60}));
            }
        }
        for (k, list) in frames.into_iter().enumerate() {
            room.animated_tiles.push(json!({"id":dest+k,"animation":list}));
        }
        room.animations
            .push(json!({"dest_tile":dest,"tiles":count,"frames_duration":durations}));
    }
    for bg in (0..4).rev() {
        let l = ptr(d, m + 24 + 4 * bg);
        // Only chunked backgrounds contain a tile pointer grid. The other
        // factory is a scrolling effect with unrelated data at +20.
        match ptr(d, l) {
            0x4fcd => continue,
            0x56a1 => {}
            _ => return Err("unknown background".into()),
        }
        let mut layer = vec![0; w * h];
        let cols = d[l + 20] as usize;
        let scroll = travel.then(|| legacy_travel::Scroll::read(d, l));
        let [dx, dy] = scroll.map_or([0, 0], |s| s.tiles());
        for chunk in 0..cols * d[l + 21] as usize {
            let p = l + 24 + 4 * chunk;
            if word(d, p) == 0 {
                continue;
            }
            let bytes = get(ptr(d, p))?;
            if bytes.len() != 2048 {
                return Err("invalid map chunk length".into());
            }
            for i in 0..1024 {
                let (x, y) = (chunk % cols * 32 + i % 32, chunk / cols * 32 + i / 32);
                // Crop after translating; the right and bottom chunks can
                // extend past the nominal field width and height.
                if x >= dx && y >= dy && x - dx < w && y - dy < h {
                    // Map entries outside the uploaded VRAM bank are transparent.
                    let v = u16_at(&bytes, i * 2);
                    if (v & 1023) < room.tiles.len() / 64 {
                        layer[(y - dy) * w + x - dx] = gid(v);
                    }
                }
            }
        }
        if layer.iter().any(|&v| v != 0) {
            room.layer(bg, layer);
            if let Some(s) = scroll {
                s.apply(room.layers.last_mut().unwrap());
            }
        }
    }
    Ok(room)
}

// Private, typed placement and progression references. Never copy code
// pointers, dialogue, executable callbacks or song data into a campaign.
fn quest_index(d: &[u8]) -> Result<Value> {
    let links = |at: usize| (0..word(d, at)).map(move |k| ptr(d, ptr(d, at + 4) + 4 * k));
    let rect = |at: usize| [0, 2, 4, 6].map(|v| u16_at(d, at + v) as i16);
    let mut quests = Vec::new();
    for id in 0..75 {
        let addr = ptr(d, 0x5439e0 + id * 4);
        let mut tasks = Vec::new();
        for v in links(addr + 4) {
            let (kind, fields) = match ptr(d, v) - 0x166000 {
                0xad0 => ("item", json!({"item":d[v+6],"at":xy(d,v+8)})),
                0xae0 => ("obstacle", json!({"item":u16_at(d,v+6),"rect":rect(v+8)})),
                0xb10 | 0xb70 => (
                    if ptr(d, v) == 0x166b10 {
                        "deliver"
                    } else {
                        "deliver_kind"
                    },
                    json!({"item":d[v+6],"actor":d[v+7],"talk":&d[v+8..v+10]}),
                ),
                0xb40 => ("place", json!({"group":d[v+6],"slot":d[v+7],"rect":rect(v+8)})),
                0xb60 => ("actor", json!({"actor":d[v+6],"talk":&d[v+7..v+10],"at":xy(d,v+10)})),
                0xb80 => ("zone", json!({"rect":rect(v+12),"mode":d[v+20]})),
                0xb98 => ("defeat", json!({"actor":d[v+6]})),
                0xba8 => ("activate", json!({"actor":d[v+6]})),
                0xbc0 => ("after", json!({"quest":d[v+6]})),
                0xbd0 => ("talk", json!({"talk":&d[v+6..v+8]})),
                0xbe8 => ("escort", json!({"follower":d[v+6],"actor":d[v+7],"at":xy(d,v+12)})),
                _ => return Err(format!("unrecognized task in quest {id}")),
            };
            tasks.push(json!({"id":d[v+4],"area":d[v+5],"kind":kind,"args":fields}));
        }
        let mut actions = Vec::new();
        for v in links(addr + 12) {
            let (kind, fields) = match ptr(d, v) - 0x166000 {
                0xac0 => ("talk", json!(&d[v + 4..v + 6])),
                0xac8 => ("item", json!(d[v + 4])),
                0xaf0 => ("scene", json!(d[v + 4])),
                0xaf8 => ("speed", json!(d[v + 4])),
                0xb00 => ("music_cue", Value::Null),
                0xb08 => ("warp", json!([word(d, v + 4), u16_at(d, v + 8), u16_at(d, v + 10)])),
                0xb20 => ("end", Value::Null),
                0xb28 => ("learn", json!(d[v + 4])),
                0xb30 => ("leave", json!(&d[v + 4..v + 6])),
                0xb38 => ("entry", json!(&d[v + 4..v + 6])),
                0xb50 => ("actor", json!(&d[v + 4..v + 7])),
                0xb58 => ("open", json!({"area":d[v+12],"rect":rect(v+4)})),
                0xb90 => ("xp", json!(word(d, v + 4) as i32)),
                0xbb8 => (
                    "exit",
                    json!({"area":d[v+4],"item":d[v+5],"rect":rect(v+12),
                    "mode":d[v+20],"to":[u16_at(d,v+22),u16_at(d,v+24),u16_at(d,v+26)]}),
                ),
                0xbe0 => (
                    "trigger",
                    json!({"area":d[v+4],"rect":rect(v+12),"mode":d[v+20],"scene":d[v+21]}),
                ),
                _ => return Err(format!("unrecognized action in quest {id}")),
            };
            actions.push(json!({"kind":kind,"args":fields}));
        }
        quests.push(json!({"id":id,"named":word(d,addr)!=0,"tasks":tasks,"actions":actions}));
    }
    Ok(json!({"quests":quests,"actor_flags":&d[0x543988..0x5439e0]}))
}

// Use the local first-game artwork only for missing cast. Each frame keeps
// its own signed foot offset. The battle system still drives all movement,
// contacts, guard timing, hit reactions and attack windows.
fn actor_sheet(d: &[u8], base: &Path, actor: usize) -> Result<()> {
    let record = ptr(d, 0x5c0c80 + 4 * d[0x15a709 + actor] as usize);
    let table = ptr(d, record + 40);
    let pal = ptr(d, record + 36);
    let palette: Vec<_> = (0..16).map(|i| bgr555(u16_at(d, pal + i * 2) as u16)).collect();
    let mut pixels = vec![0u8; 256 * 384];
    let mut frames = Vec::new();
    let mut geometry = Vec::new();
    for cell in 0..24 {
        let addr = table + cell * 4;
        let at = if word(d, addr) != 0 {
            addr
        } else if word(d, table + (cell % 4) * 4) != 0 {
            table + (cell % 4) * 4
        } else {
            table
        };
        if word(d, at) == 0 {
            return Err(format!("no idle for actor {actor}"));
        }
        let frame = ptr(d, at);
        let x = u16_at(d, frame) as i16 as i32;
        let y = u16_at(d, frame + 2) as i16 as i32;
        let [w, h] = xy(d, frame + 4);
        if w == 0 || h == 0 || w > 64 || h > 64 || w % 8 != 0 || h % 8 != 0 {
            return Err(format!("invalid actor {actor} frame"));
        }
        let (left, top) = ((cell % 4) * 64, (cell / 4) * 64);
        let raw = ptr(d, frame + 12);
        for row in 0..h {
            for col in 0..w {
                let rx = if d[frame + 9] & 8 != 0 { w - col - 1 } else { col };
                let tile = row / 8 * (w / 8) + rx / 8;
                let pixel = d[raw + 32 * tile + 4 * (row % 8) + rx % 8 / 2] >> (4 * (rx % 2));
                pixels[(top + row) * 256 + left + col] = pixel & 15;
            }
        }
        geometry.push(json!([x, y, w, h]));
        frames.push(json!({"x":left,"y":top,"w":w,"h":h,"anchor":{"x":-x,"y":-y}}));
    }
    save_sheet(base, actor, false, pixels, palette, frames, geometry)
}

fn save_sheet(
    base: &Path,
    actor: usize,
    two: bool,
    pixels: Vec<u8>,
    palette: Vec<Rgb>,
    frames: Vec<Value>,
    geometry: Vec<Value>,
) -> Result<()> {
    let mut animations = json!({});
    for (key, num, repeats, rows) in [
        ("idle", 1, true, &[(0, 120), (0, 15)][..]),
        ("walk", 2, true, &[(0, 8), (1, 8), (0, 8), (1, 8)]),
        ("attack1", 5, false, &[(3, 4), (4, 4), (5, 4), (0, 4)]),
        ("guard", 8, true, &[(0, 8)]),
        ("hurt", 10, false, &[(0, 8), (2, 8), (0, 8)]),
    ] {
        let mut directions = json!({});
        for (dir, column) in [("down", 0), ("up", 1), ("left", 2), ("right", 3)] {
            directions[dir] = Value::Array(
                rows.iter()
                    .map(|&(row, t)| {
                        let f: usize = row * 4 + column;
                        json!({"frame":f,"duration_frames":t,"flip":false,"box":geometry[f]})
                    })
                    .collect(),
            );
        }
        animations[key] = json!({"raw_index":num,"loop":repeats,"directions":directions});
    }
    let number = if two { 700 + actor } else { 400 + actor };
    let id = format!("{number}_legacy_{actor:03}");
    let dir = base.join("sprites").join(&id);
    fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    fs::write(
        dir.join("sheet.png"),
        encode_png_indexed(256, 384, &pixels, &palette, true),
    )
    .map_err(|e| e.to_string())?;
    put(
        &dir,
        "sprite.json",
        &json!({"id":id,"sprite_index":number,"category":"enemy","sheet":"sheet.png",
        "frames":frames,"animations":animations,"footprint":[16,8],"shadow":"shadow_10x4",
        "body_box":{"down":[0,-22,16,8]},"header":{"nanims":11,"flags3":4,"shadow":[16,8,10,4]}}),
    )
}

// The second game's actor table points to four directional frame lists
// per animation. Frame data is 8bpp OBJ tile order, sometimes WFZ-compressed.
fn second_sheet(d: &[u8], base: &Path, actor: usize) -> Result<()> {
    let meta = ptr(d, 0x3b4e74 + 4 * actor);
    let palette = d[0x3ecea4..0x3ecea4 + 768]
        .chunks_exact(3)
        .map(|p| [p[0], p[1], p[2]])
        .collect();
    let mut pixels = vec![0; 256 * 384];
    let mut frames = vec![];
    let mut boxes = vec![];
    for (row, (anim, n)) in [(0, 0), (1, 1), (2, 0), (5, 0), (5, 1), (5, 2)].into_iter().enumerate() {
        for col in 0..4 {
            let key = meta + 76 + 4 * (anim * 4 + col);
            let rec = if anim < d[meta + 2] as usize && word(d, key) != 0 {
                ptr(d, key) + n * 12
            } else {
                ptr(d, meta + 76 + 4 * col)
            };
            let x = d[rec] as i8 as i32;
            let y = d[rec + 1] as i8 as i32;
            let width = d[rec + 2] as usize;
            let height = d[rec + 3] as usize;
            if width == 0
                || height == 0
                || width > 64
                || height > 64
                || width % 8 != 0
                || height % 8 != 0
                || u16_at(d, rec + 4) & 0x2000 == 0
            {
                return Err(format!(
                    "Unexpected Legacy II graphics {actor}, row {row}, direction {col}"
                ));
            }
            let src = ptr(d, rec + 8);
            let len = width * height;
            let raw = if word(d, src) == 1 && word(d, src + 4) == len {
                lz::decompress(d, src).map_err(|e| e.to_string())?.0
            } else {
                d[src..src + len].to_vec()
            };
            if raw.len() != len {
                return Err("invalid actor block".into());
            }
            let (left, top) = (col * 64, row * 64);
            for v in 0..height {
                for u in 0..width {
                    let a = if d[rec + 7] & 16 == 0 { u } else { width - u - 1 };
                    let b = if d[rec + 7] & 32 == 0 { v } else { height - v - 1 };
                    pixels[(top + v) * 256 + left + u] = raw[(b / 8 * width / 8 + a / 8) * 64 + b % 8 * 8 + a % 8];
                }
            }
            boxes.push(json!([x, y, width, height]));
            frames.push(json!({"x":left,"y":top,"w":width,"h":height,"anchor":{"x":-x,"y":-y}}));
        }
    }
    save_sheet(base, actor, true, pixels, palette, frames, boxes)
}
fn install_two(path: &Path, dir: &Path) -> Result<()> {
    let d = cartridge(path, TWO)?;
    install_pack(
        dir,
        "legacy-two",
        "legacy-two-overrides",
        "Legacy II campaign",
        json!([TWO]),
        |stage| {
            let skins = [
                9, 12, 14, 28, 29, 30, 31, 34, 48, 50, 103, 121, 127, 146, 156, 128, 137, 53, 72,
            ];
            for actor in skins {
                second_sheet(&d, stage, actor)?
            }
            let mut areas = vec![];
            for i in 0..327 {
                let a = 0x409368 + i * 56;
                let field = i != 176;
                areas.push(json!({"index":i,"zone":d[a],"area":d[a+1],"field":field}));
                if field {
                    second_room(&d, i, false)
                        .and_then(|r| r.write(stage))
                        .map_err(|e| format!("Legacy II area {i}: {e}"))?;
                }
            }
            let journal: Vec<_> = (0..43)
                .map(|i| json!({"id":i,"category":word(&d,0x6d68dc+i*16)}))
                .collect();
            put(
                stage,
                "journey.json",
                &json!({"actors":skins,"areas":areas,"journal":journal}),
            )
        },
    )
}

fn install(one: &Path, two: &Path, dir: &Path, full: bool) -> Result<()> {
    let a = cartridge(one, ONE)?;
    let b = cartridge(two, TWO)?;
    let (id, overrides, name) = if full {
        ("legacy-one", "legacy-one-overrides", "Legacy I campaign")
    } else {
        ("legacy-samples", "legacy-overrides", "Legacy field samples")
    };
    install_pack(dir, id, overrides, name, json!([ONE, TWO]), |stage| {
        for n in 0..if full { 42 } else { 2 } {
            legacy_room(&a, n, full)
                .and_then(|room| room.write(stage))
                .map_err(|e| format!("Legacy I area {n}: {e}"))?;
        }
        training(&b)?.write(stage)?;
        if full {
            let mut objectives = quest_index(&a)?;
            let skins = [
                84, 91, 73, 85, 12, 56, 46, 34, 35, 36, 37, 86, 87, 88, 47, 60, 9, 92, 93, 94, 68, 70, 71, 15, 14,
                4, 57, 78, 103, 104, 10, 54,
            ];
            for actor in skins {
                actor_sheet(&a, stage, actor)?
            }
            objectives["actors"] = json!(skins);
            put(stage, "objectives.json", &objectives)?;
        }
        Ok(())
    })
}

fn install_pack(
    dir: &Path,
    id: &str,
    overrides: &str,
    name: &str,
    inputs: Value,
    generate: impl FnOnce(&Path) -> Result<()>,
) -> Result<()> {
    let pack = dir.join(id);
    let custom = dir.join(overrides);
    fs::create_dir_all(&custom).map_err(|e| e.to_string())?;
    if !custom.join("pack.json").exists() {
        put(
            &custom,
            "pack.json",
            &json!({"id":overrides,"format_version":1,
             "name":"My Legacy overrides","depends":[id]}),
        )?;
    }
    let serial = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let stage = dir.join(format!(".legacy-import-{serial}"));
    let prior = dir.join(format!(".legacy-previous-{serial}"));
    generate(&stage)?;
    // Packs resolve dependencies before sorting by id. Load corrections
    // after the original II maps and below the player's own overrides.
    let depends = if id == "legacy-travel" { vec!["base", "legacy-two"] } else { vec!["base"] };
    let revision = if id == "legacy-art" { 3 } else { 1 };
    put(
        &stage,
        "pack.json",
        &json!({"id":id,"format_version":1,
        "name":name,"depends":depends,"revision":revision,"inputs":inputs}),
    )?;
    let replacing = pack.exists();
    if replacing {
        let old: Value = serde_json::from_slice(
            &fs::read(pack.join("pack.json")).map_err(|_| "refusing to replace an unknown folder")?,
        )
        .map_err(|_| "invalid prior manifest")?;
        if old["id"] != id {
            return Err("unrecognized previous pack".into());
        }
        fs::rename(&pack, &prior).map_err(|e| e.to_string())?;
    }
    if let Err(e) = fs::rename(&stage, &pack) {
        if replacing {
            fs::rename(&prior, &pack).map_err(|e| format!("Restore failed: {e}"))?;
        }
        return Err(e.to_string());
    }
    if replacing {
        println!("Preserved prior generated pack in {}", prior.display());
    }
    println!("{name} installed. Local overrides retained.");
    Ok(())
}

fn main() {
    let args: Vec<PathBuf> = env::args_os().skip(1).map(PathBuf::from).collect();
    let result = match args.as_slice() {
        [flag,two,dir] if flag.as_os_str()=="--campaign-two"=>install_two(two,dir),
        [flag, two, dir] if flag.as_os_str() == "--campaign-travel" => legacy_travel::install(two, dir),
        [flag, one, two, dir] if flag.as_os_str() == "--campaign-art" => art::install(one, two, dir),
        [one, two, dir] => install(one, two, dir, false),
        [flag, one, two, dir] if flag.as_os_str() == "--campaign-one" => install(one, two, dir, true),
        _ => Err("Usage: wf-legacy [--campaign-one|--campaign-art] <Legacy I.gba> <Legacy II.gba> <content folder> or wf-legacy --campaign-two|--campaign-travel <Legacy II.gba> <content folder>".into()),
    };
    if let Err(error) = result {
        eprintln!("{error}");
        std::process::exit(1);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bios_streams_decode_known_synthetic_tiles() {
        assert_eq!(expand(&[0x30, 5, 0, 0, 128, 7, 1, 4, 8], 4).unwrap(), [7, 7, 7, 4, 8]);
        assert_eq!(expand(&[0x10, 5, 0, 0, 32, 4, 5, 0, 1], 8).unwrap(), [4, 5, 4, 5, 4]);
        assert_eq!(expand(&[0x81, 3, 0, 0, 255, 2, 3], 1).unwrap(), [255, 1, 4]);
        assert_eq!(
            expand(&[0x24, 2, 0, 0, 1, 192, 8, 3, 0, 0, 0, 0x50], 16).unwrap(),
            [0x38, 0x38]
        );
        assert!(expand(&[0x30, 5, 0, 0], 8).is_err());
    }

    #[test]
    fn sparse_screen_banks_keep_the_last_active_set() {
        assert_eq!(screens(vec![0, 2, 0, 1, 3, 0]), [2, 2, 2, 1, 3, 3]);
        assert_eq!(screens(vec![0, 0]), [0, 0]);
    }

    #[test]
    fn grid_stride_and_flip_axes_are_preserved() {
        assert_eq!(grid(&[0b101, 0b010], 8, 3, 2), [1, 0, 1, 0, 1, 0]);
        assert_eq!(gid(0x409), 0x8000000a);
        assert_eq!(gid(0x809), 0x4000000a);
    }
}
