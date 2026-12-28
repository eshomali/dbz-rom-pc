//! Convert three locations from verified local cartridges into a private Tiled pack.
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
    id: &'static str,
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

    fn write(&self, base: &Path) -> Result<()> {
        let dir = base.join("maps").join(self.id);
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
        put(
            &dir,
            "map.json",
            &json!({"type":"map","orientation":"orthogonal","renderorder":"right-down",
            "width":self.w,"height":self.h,"tilewidth":8,"tileheight":8,"layers":self.layers,
            "tilesets":[{"firstgid":1,"source":"tiles.tsj"}],
            "properties":props(&[("world_w_px",self.w*8),("world_h_px",self.h*8),
                ("camera_max_x",self.w*8-240),("camera_max_y",self.h*8-160)])}),
        )?;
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

fn island(d: &[u8], index: usize) -> Result<Room> {
    let area = ptr(d, 0x1ca09c + index * 4);
    let [w, h] = xy(d, area + 4);
    let mut tiles = vec![0u8; 896 * 64];
    for (record, slot, n) in [(ptr(d, area + 48), 146, 200), (ptr(d, ptr(d, area + 28)), 346, 550)] {
        let mut bytes = d[ptr(d, record)..].to_vec();
        for flag in [16, 8, 4, 1] {
            if d[record + 4] & flag != 0 {
                bytes = expand(&bytes, flag)?;
            }
        }
        if bytes.len() != n * 64 {
            return Err("incorrect tile bank".into());
        }
        tiles[slot * 64..(slot + n) * 64].copy_from_slice(&bytes);
    }
    let mask = |offset| rle(&grid(&d[ptr(d, area + offset)..], w, w, h));
    let pal = ptr(d, area + 44);
    let c = ptr(d, area + 20);
    let mut triggers = Vec::new();
    for i in 0..word(d, c + 24) {
        let t = ptr(d, ptr(d, c + 28) + 4 * i);
        let mut zone = json!({"rect":[u16_at(d,t+4),u16_at(d,t+6),u16_at(d,t+8),u16_at(d,t+10)]});
        match word(d, t) {
            0x0800356d => zone["to"] = json!([u16_at(d, t + 14), u16_at(d, t + 16), u16_at(d, t + 18)]),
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
        id: ["legacy_island", "legacy_house"][index],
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
    for bg in (1..=3).rev() {
        let table = ptr(d, area + 28 + 4 * bg);
        let mut layer = vec![0; w * h];
        for (i, dest) in layer.iter_mut().enumerate() {
            let (x, y) = (i % w, i / w);
            let entry = table + 4 * ((y / 20) * (w / 30) + x / 30);
            if word(d, entry) != 0 {
                let v = u16_at(d, ptr(d, entry) + 2 * ((y % 20) * 30 + x % 30));
                if v & 1023 >= 146 {
                    *dest = gid(v);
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
    let area = 0x409368;
    let m = ptr(d, ptr(d, area + 44)) - 4;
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
    let npc = ptr(d, ptr(d, area + 20));
    let scene = ptr(d, ptr(d, area + 16) + 4);
    let [width, height] = xy(d, scene + 12);
    if [width, height] != [384, 768] || word(d, npc) != 0x0800b711 {
        return Err("unexpected training layout".into());
    }
    let (w, h) = (width / 8, height / 8);
    let mut room = Room {
        id: "legacy_training",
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
        source: json!({"game":2,"index":0,"zone":d[area],"area":d[area+1],"spawn":xy(d,m+52),
                      "actors":[{"at":xy(d,npc+8),"sprite":word(d,npc+16)}],
                      "entry_event":ptr(d,scene+16),"talk_event":ptr(d,npc+12)}),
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
        let mut layer = vec![0; w * h];
        let cols = d[l + 20] as usize;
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
                if x < w && y < h {
                    // Map entries outside the uploaded VRAM bank are transparent.
                    let v = u16_at(&bytes, i * 2);
                    if (v & 1023) < room.tiles.len() / 64 {
                        layer[y * w + x] = gid(v);
                    }
                }
            }
        }
        if layer.iter().any(|&v| v != 0) {
            room.layer(bg, layer);
        }
    }
    Ok(room)
}

fn install(one: &Path, two: &Path, dir: &Path) -> Result<()> {
    let a = cartridge(one, ONE)?;
    let b = cartridge(two, TWO)?;
    let rooms = [island(&a, 0)?, island(&a, 1)?, training(&b)?];
    let pack = dir.join("legacy-samples");
    let custom = dir.join("legacy-overrides");
    fs::create_dir_all(&custom).map_err(|e| e.to_string())?;
    if !custom.join("pack.json").exists() {
        put(
            &custom,
            "pack.json",
            &json!({"id":"legacy-overrides","format_version":1,
             "name":"My Legacy overrides","depends":["legacy-samples"]}),
        )?;
    }
    let serial = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let stage = dir.join(format!(".legacy-import-{serial}"));
    let prior = dir.join(format!(".legacy-previous-{serial}"));
    for room in rooms {
        room.write(&stage)?;
    }
    put(
        &stage,
        "pack.json",
        &json!({"id":"legacy-samples","format_version":1,
        "name":"Legacy field samples","depends":["base"],"revision":1,"inputs":[ONE,TWO]}),
    )?;
    let replacing = pack.exists();
    if replacing {
        let old: Value = serde_json::from_slice(
            &fs::read(pack.join("pack.json")).map_err(|_| "refusing to replace an unknown folder")?,
        )
        .map_err(|_| "invalid prior manifest")?;
        if old["id"] != "legacy-samples" {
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
    println!("Legacy field samples installed. Local overrides retained.");
    Ok(())
}

fn main() {
    let args: Vec<PathBuf> = env::args_os().skip(1).map(PathBuf::from).collect();
    let result = match args.as_slice() {
        [one, two, dir] => install(one, two, dir),
        _ => Err("Usage: wf-legacy <Legacy I.gba> <Legacy II.gba> <content folder>".into()),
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
    fn grid_stride_and_flip_axes_are_preserved() {
        assert_eq!(grid(&[0b101, 0b010], 8, 3, 2), [1, 0, 1, 0, 1, 0]);
        assert_eq!(gid(0x409), 0x8000000a);
        assert_eq!(gid(0x809), 0x4000000a);
    }
}
