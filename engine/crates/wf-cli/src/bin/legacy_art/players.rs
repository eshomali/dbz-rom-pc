//! ALFE player art, imported only after wf-legacy verifies the source revision.
//! The local sprite number is 900 + the form table index. Several forms point
//! at the same actor graphics but have different progression or revert targets.
use super::super::*;
use std::collections::BTreeMap;

const ACTIONS: [&str; 22] = [
    "idle",
    "walk",
    "dash",
    "kiblast",
    "attack1",
    "attack2",
    "attack3",
    "guard",
    "meditate",
    "hurt",
    "transform",
    "special_12",
    "react",
    "victory",
    "throw",
    "ko",
    "knockback",
    "knockdown",
    "special_charge",
    "special_release",
    "special_21",
    "special_beam",
];
const FACINGS: [&str; 4] = ["down", "up", "left", "right"];

// Buu raw index -> ALFE animation and its zero-based cels. Preserve the
// destination cel counts: player.rs uses them for hit recovery, KO and EP.
// Always adapt a pose within the selected outfit. Guard starts with the
// wind-up and gets its own grounded stance after placing all source cels.
fn track(raw: usize, form: usize) -> (usize, &'static [usize]) {
    let gohan = form < 6;
    let has_power_up = matches!(form, 0 | 2 | 5 | 12 | 13 | 15 | 18);
    let has_special = !matches!(form, 1 | 3 | 18);
    match raw {
        1 => (0, &[0, 1]),
        2 => (1, &[0, 1, 2, 3]),
        3 => (13, &[0, 1, 2, 3]),
        4 => (5, &[0, 1, 2]),
        5..=7 => (raw + 1, &[0, 1, 2, 3]),
        8 => (5, &[0]),
        9 if matches!(form, 0..=3) => (14, &[0, 1, 2, 3, 3, 3, 4, 4, 4, 1, 0]),
        9 if matches!(form, 12 | 13 | 15) => (14, &[0, 1, 2, 3]),
        9 => (0, &[0, 1, 0, 1]),
        10 => (2, &[0, 1, 2]),
        11 if has_power_up => (9, &[0, 1, 1, 2, 1, 2, 1, 2, 1, 2, 3]),
        11 => (5, &[0, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1]),
        12 if matches!(form, 5 | 14 | 16 | 17) => (21, &[0, 1, 2, 3]),
        12 => (2, &[1, 2, 3, 0]),
        13 if gohan => (4, &[1, 1]),
        13 => (5, &[0, 1]),
        14 if matches!(form, 4 | 18) => (0, &[0, 1]),
        14 => (11, &[0, 1]),
        15 if form != 18 => (4, &[0, 1, 2]),
        15 => (5, &[0, 1, 2]),
        16 if !matches!(form, 4 | 18) => (12, &[0, 1, 2, 3]),
        16 | 18 => (3, &[0, 1, 2, 3]),
        17 => (2, &[0, 1, 2, 3]),
        // Base Gohan's release has ten frames. His beam skill itself reads
        // raw 19, cels 1 and 2, for the extended arms during sustained fire.
        19 if gohan && has_special => (18, &[0, 1, 2]),
        19 => (5, &[0, 1, 2]),
        20 if gohan && has_special => (18, &[0, 1, 2, 3, 4, 5, 6, 4, 5, 6]),
        20 if gohan => (5, &[0, 1, 2, 1, 2, 1, 2, 1, 2, 1]),
        20 => (5, &[0, 1, 2]),
        21 if has_special => (16, &[0, 1, 2]),
        21 => (6, &[0, 1, 2]),
        22 if !gohan && has_special => (16, &[0, 1, 2, 3, 4, 5, 6, 3, 4, 5, 6]),
        22 if has_special => (18, &[0, 1, 2, 3, 4, 5, 6, 3, 4, 5, 6]),
        22 => (5, &[0, 1, 2, 1, 2, 1, 2, 1, 2, 1, 2]),
        _ => unreachable!("ACTIONS defines the supported Buu player slots"),
    }
}

fn duration(raw: usize, step: usize) -> usize {
    match raw {
        1 => [120, 15][step],
        4 => [13, 24, 24][step],
        5..=7 => [1, 4, 4, 4][step],
        9 if step < 4 => 32,
        18 => 32,
        _ => 8,
    }
}

const WIDTH: usize = 512;
const CELL: usize = 32;

#[derive(Default)]
struct Sheet {
    pixels: Vec<u8>,
    frames: Vec<Value>,
    // Repeated cels and shared facing lists keep a single atlas region.
    indices: BTreeMap<usize, usize>,
}

impl Sheet {
    fn insert(&mut self, d: &[u8], rec: usize) -> Result<usize> {
        if let Some(&n) = self.indices.get(&rec) {
            return Ok(n);
        }
        let x = d[rec] as i8 as i32;
        let y = d[rec + 1] as i8 as i32;
        let w = d[rec + 2] as usize;
        let h = d[rec + 3] as usize;
        if !matches!(w, 16 | 32) || h != CELL || u16_at(d, rec + 4) & 0x2000 == 0 {
            return Err(format!("Unexpected ALFE player geometry at {rec:#x}"));
        }
        let src = ptr(d, rec + 8);
        let (raw, _) = lz::decompress(d, src).map_err(|e| e.to_string())?;
        if raw.len() != w * h {
            return Err(format!("Unexpected ALFE player tile count at {src:#x}"));
        }
        let n = self.frames.len();
        let left = n * CELL % WIDTH;
        let top = n * CELL / WIDTH * CELL;
        if left == 0 {
            self.pixels.resize((top + CELL) * WIDTH, 0);
        }
        for row in 0..h {
            for col in 0..w {
                let u = if d[rec + 7] & 16 == 0 { col } else { w - col - 1 };
                let v = if d[rec + 7] & 32 == 0 { row } else { h - row - 1 };
                let tile = (v / 8) * (w / 8) + u / 8;
                self.pixels[(top + row) * WIDTH + left + col] = raw[64 * tile + 8 * (v % 8) + u % 8];
            }
        }
        self.frames.push(json!({
            "x":left,"y":top,"w":w,"h":h,"anchor":{"x":-x,"y":-y},
            "source_record":rec
        }));
        self.indices.insert(rec, n);
        Ok(n)
    }
    // Keep all 8B atlas positions and add a dedicated guard at the end.
    // Both source cels come from this outfit and facing. Lower the centre
    // of gravity without moving the soles. From the side, Gohan holds his
    // hands ahead of his face. Trunks keeps his arms tucked and braces on
    // the wider stance of the release cel, joining at the belt.
    fn guard(&mut self, base: usize, form: usize, dir: usize) -> Result<usize> {
        let side = dir >= 2;
        let trunks = form >= 12;
        let upper = base + if side && !trunks { 24 } else { 0 };
        let lower = base + if side { 24 } else { 0 };
        let upper_id = self.indices[&upper];
        let lower_id = self.indices[&lower];
        let id = self.frames.len();
        let left = id * CELL % WIDTH;
        let top = id * CELL / WIDTH * CELL;
        if left == 0 {
            self.pixels.resize((top + CELL) * WIDTH, 0);
        }
        let w = if side { CELL } else { CELL / 2 };
        for src in [upper_id, lower_id] {
            if self.frames[src]["w"] != w || self.frames[src]["anchor"] != self.frames[self.indices[&base]]["anchor"] {
                return Err(format!("Unexpected guard source for form {form} direction {dir}"));
            }
        }
        let seam = if trunks { 22 } else { 24 };
        let lean = match dir {
            2 => {
                if trunks {
                    -3
                } else {
                    -1
                }
            }
            3 => {
                if trunks {
                    3
                } else {
                    1
                }
            }
            _ => 0,
        };
        for y in 2..CELL {
            let source = if y < seam { upper_id } else { lower_id };
            let row = match y {
                2..=23 => y - 2,
                24..=26 => y - 1,
                _ => y,
            };
            let start = (source * CELL / WIDTH * CELL + row) * WIDTH + source * CELL % WIDTH;
            let dst = (top + y) * WIDTH + left;
            for x in 0..w {
                let px = self.pixels[start + x];
                if px != 0 {
                    let dx = x as i32 + if y < seam { lean } else { 0 };
                    if !(0..w as i32).contains(&dx) {
                        return Err(format!("Clipped guard for form {form} direction {dir}"));
                    }
                    self.pixels[dst + dx as usize] = px;
                }
            }
        }
        let mut frame = self.frames[upper_id].clone();
        frame["x"] = json!(left);
        frame["y"] = json!(top);
        frame["fallback"] = json!("brace");
        frame["source_records"] = json!([upper, lower]);
        self.frames.push(frame);
        Ok(id)
    }
}

fn player(d: &[u8], base: &Path, palette: &[Rgb], form: usize) -> Result<()> {
    let actor = d[0x1d967c + form * 20 + 1] as usize;
    let meta = ptr(d, 0x3b4e74 + 4 * actor);
    let mut sheet = Sheet::default();
    let mut animations = json!({});
    let mut body = json!({});
    for (col, facing) in FACINGS.into_iter().enumerate() {
        let r = meta + 12 + col * 16;
        body[facing] = json!(std::array::from_fn::<_, 4, _>(|k| word(d, r + 4 * k) as i32));
    }
    for (index, name) in ACTIONS.into_iter().enumerate() {
        let raw = index + 1;
        let (action, cels) = track(raw, form);
        // Buu's Masenko (skill 17) holds the hands overhead, then thrusts
        // them forward. Those two poses come from different ALFE tracks.
        let sources = if raw == 13 && form < 6 {
            vec![4, 5]
        } else {
            vec![action; cels.len()]
        };
        let mut directions = json!({});
        for (col, facing) in FACINGS.into_iter().enumerate() {
            let mut steps = Vec::new();
            for (step, (&cel, &row)) in cels.iter().zip(&sources).enumerate() {
                let slot = meta + 76 + 16 * row + 4 * col;
                if row >= d[meta + 2] as usize || word(d, slot) == 0 {
                    return Err(format!("Missing ALFE form {form} action {row} facing {facing}"));
                }
                let rec = ptr(d, slot) + 12 * cel;
                let frame = sheet.insert(d, rec)?;
                let bounds = [
                    d[rec] as i8 as i32,
                    d[rec + 1] as i8 as i32,
                    d[rec + 2] as i32,
                    d[rec + 3] as i32,
                ];
                steps.push(json!({"frame":frame,"duration_frames":duration(raw,step),"flip":false,"box":bounds}));
            }
            directions[facing] = Value::Array(steps);
        }
        animations[name] = json!({
            "raw_index":raw,"loop":!matches!(raw, 4..=7 | 18),"directions":directions,
            "source_actions":sources,"source_frames":cels
        });
    }
    for (dir, facing) in FACINGS.into_iter().enumerate() {
        let base = ptr(d, meta + 76 + 16 * 5 + 4 * dir);
        let frame = sheet.guard(base, form, dir)?;
        animations["guard"]["directions"][facing][0]["frame"] = json!(frame);
    }
    let number = 900 + form;
    let id = format!("{number}_era_player_{form:03}");
    let dir = base.join("sprites").join(&id);
    fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    let png = encode_png_indexed(
        WIDTH as u32,
        (sheet.pixels.len() / WIDTH) as u32,
        &sheet.pixels,
        palette,
        true,
    );
    fs::write(dir.join("sheet.png"), png).map_err(|e| e.to_string())?;
    put(
        &dir,
        "sprite.json",
        &json!({
            "id":id,"sprite_index":number,"category":"player","sheet":"sheet.png",
            "source_form":form,"source_actor":actor,"frames":sheet.frames,"animations":animations,
            "footprint":[16,8],"shadow":"shadow_10x4","body_box":body,
            "header":{"nanims":ACTIONS.len()+1,"flags3":4,"shadow":[16,8,10,4]}
        }),
    )
}

pub(super) fn convert(d: &[u8], base: &Path) -> Result<()> {
    let palette: Vec<Rgb> = d[0x3ecea4..0x3ecea4 + 768]
        .chunks_exact(3)
        .map(|p| [p[0], p[1], p[2]])
        .collect();
    for form in (0..=5).chain(12..=18) {
        player(d, base, &palette, form)?;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn core_actions_keep_the_player_state_lengths() {
        for form in (0..=5).chain(12..=18) {
            for (raw, count) in [
                (1, 2),
                (2, 4),
                (3, 4),
                (4, 3),
                (5, 4),
                (6, 4),
                (7, 4),
                (8, 1),
                (10, 3),
                (11, 11),
                (12, 4),
                (13, 2),
                (18, 4),
                (19, 3),
            ] {
                let (_, cels) = track(raw, form);
                assert_eq!(cels.len(), count, "form {form} raw {raw}");
            }
        }
    }

    #[test]
    fn guard_appends_without_moving_the_attack_or_feet() {
        let mut sheet = Sheet::default();
        sheet.pixels.resize(WIDTH * CELL, 0);
        for (index, record) in [100, 124].into_iter().enumerate() {
            sheet.indices.insert(record, index);
            sheet
                .frames
                .push(json!({"x":index * CELL, "y":0, "w":32,"anchor":{"x":8,"y":24}}));
            for y in 0..CELL {
                sheet.pixels[y * WIDTH + index * CELL + 12] = (index + 1) as u8;
            }
        }
        let old = sheet.pixels.clone();
        let id = sheet.guard(100, 12, 2).unwrap();
        assert_eq!(id, 2);
        for y in 0..CELL {
            let base = y * WIDTH;
            assert_eq!(sheet.pixels[base..base + 64], old[base..base + 64]);
        }
        assert_eq!(sheet.pixels[64 + 2 * WIDTH + 9], 1);
        assert_eq!(sheet.pixels[64 + 31 * WIDTH + 12], 2);
        assert_eq!(sheet.frames[id]["source_records"], json!([100, 124]));
        sheet.pixels[0] = 1;
        assert!(sheet.guard(100, 12, 2).is_err());
    }

    #[test]
    fn mirrored_tiles_preserve_offsets_and_share_repeated_cels() {
        // A stored 16x32 block with a different value in each of its 8 tiles.
        let mut d = vec![0u8; 20];
        d[..8].copy_from_slice(&[254, 232, 16, 32, 0, 0x20, 0, 0x30]);
        d[8..12].copy_from_slice(&0x0800_000cu32.to_le_bytes());
        d[16..20].copy_from_slice(&512u32.to_le_bytes());
        for value in 1..=8 {
            d.extend([value; 64]);
        }
        let mut sheet = Sheet::default();
        assert_eq!(sheet.insert(&d, 0).unwrap(), 0);
        assert_eq!(sheet.insert(&d, 0).unwrap(), 0);
        assert_eq!(sheet.frames.len(), 1);
        assert_eq!(sheet.frames[0]["anchor"], json!({"x":2,"y":24}));
        assert_eq!(sheet.pixels[0], 8);
        assert_eq!(sheet.pixels[8], 7);
        assert_eq!(sheet.pixels[31 * WIDTH + 15], 1);
        assert_eq!(sheet.pixels[16], 0);
    }
}
