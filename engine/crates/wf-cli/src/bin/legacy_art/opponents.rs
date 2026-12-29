//! Rebuild optional fight sheets from the verified local cartridges. The two
//! source formats and their move numbers differ from the battle engine's.
use super::super::*;

#[path = "poses.rs"]
mod poses;

const I: &[usize] = &[
    4, 9, 10, 12, 14, 15, 34, 35, 36, 37, 41, 42, 44, 46, 47, 53, 54, 56, 57, 60, 68, 70, 71, 73, 78, 84, 85, 86,
    87, 88, 91, 92, 93, 94, 103, 104,
];
const II: &[usize] = &[
    9, 11, 12, 14, 28, 29, 30, 31, 34, 46, 48, 50, 53, 54, 72, 76, 103, 121, 127, 128, 137, 146, 156,
];
const DIRS: [&str; 4] = ["down", "up", "left", "right"];
// Only actors absent from the existing guided sheets. A patrol reuses
// the same atlas as a guided encounter if the two reference the same actor.
const FIELD_I: &[usize] = &[28, 38, 39, 40, 43, 45, 80, 81, 90, 96, 97, 100, 101, 107];
const FIELD_II: &[usize] = &[
    7, 17, 18, 19, 37, 38, 39, 42, 44, 45, 47, 63, 77, 78, 79, 90, 91, 92, 96, 98, 105, 106,
    108, 109, 112, 113, 114, 115, 116, 118, 119, 122, 123, 124, 125, 126, 141, 142, 143, 144,
    148, 149,
];

pub(super) fn convert(one: &[u8], two: &[u8], base: &Path) -> Result<()> {
    for &actor in I.iter().chain(FIELD_I) {
        let record = ptr(one, 0x5c0c80 + 4 * one[0x15a709 + actor] as usize);
        let pal = ptr(one, record + 36);
        let palette: Vec<_> = (0..16).map(|i| bgr555(u16_at(one, pal + i * 2) as u16)).collect();
        export(
            base,
            1000 + actor,
            &palette,
            &Source {
                data: one,
                actor,
                table: ptr(one, record + 40),
                boxes: record + 4,
                footprint: xy(one, record),
                second: false,
            },
        )?;
    }
    let palette: Vec<_> = two[0x3ecea4..0x3ecea4 + 768]
        .chunks_exact(3)
        .map(|p| [p[0], p[1], p[2]])
        .collect();
    // No. 16 appears only as a witness during the crossing in ALFE 297.
    for actor in II.iter().chain(FIELD_II).copied().chain([8]) {
        let meta = ptr(two, 0x3b4e74 + actor * 4);
        export(
            base,
            1200 + actor,
            &palette,
            &Source {
                data: two,
                actor,
                table: meta + 76,
                boxes: meta + 12,
                footprint: [two[meta + 3] as usize, two[meta + 4] as usize],
                second: true,
            },
        )?;
    }
    Ok(())
}

struct Source<'a> {
    data: &'a [u8],
    actor: usize,
    table: usize,
    boxes: usize,
    footprint: [usize; 2],
    second: bool,
}

#[derive(Clone)]
struct Pose {
    row: usize,
    step: usize,
    offset: [i32; 2],
    w: usize,
    h: usize,
    pixels: Vec<u8>,
    fallback: Option<&'static str>,
    adaptation: Option<&'static str>,
    pad: i32,
}

impl Source<'_> {
    // Actors are positioned by the upper left of their floor footprint.
    // Keep the guided map clearance, but translate both the visible pixels
    // and each facing's original hurt rectangle by the same displacement.
    fn offset(&self) -> [i32; 2] {
        [8 - self.footprint[0] as i32 / 2, 8 - self.footprint[1] as i32]
    }

    fn body(&self) -> Result<Value> {
        let mut bounds = json!({});
        let offset = self.offset();
        for (dir, name) in DIRS.iter().enumerate() {
            let b = std::array::from_fn::<_, 4, _>(|k| {
                let i = dir * 4 + k;
                let coord = if self.second {
                    word(self.data, self.boxes + i * 4) as i32
                } else {
                    u16_at(self.data, self.boxes + i * 2) as i16 as i32
                };
                coord + offset[k % 2]
            });
            if b[0] >= b[2] || b[1] >= b[3] || b.iter().any(|v| !(-96..=96).contains(v)) {
                return Err(format!("Invalid actor {} bounds for {name}", self.actor));
            }
            bounds[*name] = json!(b);
        }
        Ok(bounds)
    }

    fn slot(&self, dir: usize, row: usize) -> usize {
        self.table + 4 * (4 * row + dir)
    }

    // Only the fixed animation lists of the verified actors are used here.
    // ALGE has single descriptors. ALFE lists 0,1,2,6 have 2,4,4,4 frames.
    fn read(&self, dir: usize, row: usize, step: usize) -> Result<Pose> {
        let d = self.data;
        let slot = self.slot(dir, row);
        let invalid = || format!("Unexpected actor {} row {row} step {step} direction {dir}", self.actor);
        if !(0x0800_0000..0x0880_0000).contains(&word(d, slot)) {
            return Err(invalid());
        }
        let at = ptr(d, slot) + 12 * step;
        let (x, y, w, h, flip_x, flip_y, src) = if self.second {
            if u16_at(d, at + 4) & 0x2000 == 0 {
                return Err(invalid());
            }
            (
                d[at] as i8 as i32,
                d[at + 1] as i8 as i32,
                d[at + 2] as usize,
                d[at + 3] as usize,
                d[at + 7] & 16 != 0,
                d[at + 7] & 32 != 0,
                ptr(d, at + 8),
            )
        } else {
            let [w, h] = xy(d, at + 4);
            (
                u16_at(d, at) as i16 as i32,
                u16_at(d, at + 2) as i16 as i32,
                w,
                h,
                d[at + 9] & 8 != 0,
                false,
                ptr(d, at + 12),
            )
        };
        if w == 0 || h == 0 || w > 64 || h > 64 || w % 8 != 0 || h % 8 != 0 {
            return Err(invalid());
        }
        let len = w * h;
        let block = if self.second && word(d, src) == 1 && word(d, src + 4) == len {
            let raw = lz::decompress(d, src).map_err(|e| e.to_string())?.0;
            if raw.len() != len {
                return Err(invalid());
            }
            raw
        } else {
            d[src..src + if self.second { len } else { len / 2 }].to_vec()
        };
        let mut pixels = vec![0; len];
        for v in 0..h {
            for u in 0..w {
                let a = if flip_x { w - 1 - u } else { u };
                let b = if flip_y { h - 1 - v } else { v };
                let i = (b / 8 * (w / 8) + a / 8) * 64 + b % 8 * 8 + a % 8;
                pixels[v * w + u] = if self.second {
                    block[i]
                } else {
                    (block[i / 2] >> (4 * (i % 2))) & 15
                };
            }
        }
        if pixels.iter().all(|&p| p == 0) {
            return Err(invalid());
        }
        Ok(Pose {
            row,
            step,
            offset: [x, y],
            w,
            h,
            pixels,
            fallback: None,
            adaptation: None,
            pad: 0,
        })
    }

    fn sequence(&self, dir: usize, key: &str, idle: &Pose) -> Result<Vec<Pose>> {
        let native = |row, step| self.read(dir, row, step);
        let has = |row| word(self.data, self.slot(dir, row)) != 0;
        let rest = || idle.clone();
        match key {
            "idle" => {
                let blink = if self.second { native(0, 1)? } else { rest() };
                let breathe = if blink.pixels == idle.pixels {
                    idle.bend("breathe", 0, 1, 0)
                } else {
                    blink
                };
                Ok(vec![rest(), breathe])
            }
            "walk" if self.second => (0..4).map(|i| native(1, i)).collect(),
            "walk" => {
                let lead = if has(1) {
                    native(1, 0)?
                } else {
                    idle.bend("step", 0, 1, 1)
                };
                let trail = if has(1) {
                    lead.clone()
                } else {
                    idle.bend("step", 0, 1, -1)
                };
                Ok(vec![rest(), lead, rest(), trail])
            }
            // The battle resolves the hit on entry. ALFE 5 is a short alternative
            // strike, absent on the wolf, horned dinosaur and patrol robot. Row 6
            // has the full follow-through in each direction on all selected actors.
            "attack1" if self.second && self.actor != 54 => {
                let impact = if matches!(self.actor, 46 | 146) { 1 } else { 2 };
                Ok(vec![
                    native(6, impact)?,
                    native(6, if impact == 1 { 2 } else { 3 })?,
                    native(6, 0)?,
                    rest(),
                ])
            }
            "attack1" if !self.second && has(3) && has(4) => {
                let a = native(3, 0)?;
                let b = native(4, 0)?;
                let (impact, retract) = if matches!(self.actor, 37 | 41 | 42 | 44 | 46) {
                    (a, b)
                } else {
                    (b, a)
                };
                let follow = if has(5) { native(5, 0)? } else { retract.clone() };
                // Several lists point to the same cel twice. Ease back from
                // contact rather than holding the only strike for eight ticks.
                let follow = if follow.pixels == impact.pixels {
                    impact.bend("follow", -facing(dir), 1, 0)
                } else {
                    follow
                };
                let recover = if impact.pixels == retract.pixels {
                    idle.bend("recover", facing(dir), 1, 0)
                } else {
                    retract
                };
                Ok(vec![impact, follow, recover, rest()])
            }
            "attack1" | "guard" | "windup" | "charge" | "release" => {
                poses::draw(self, idle, dir, key)
            }
            // The mentor's row 2 is transparent on three facings. Neither a
            // missing body nor the shared south-only cutscene fits a flinch.
            "hurt" if self.second && self.actor == 54 => Ok(vec![
                idle.bend("flinch", -3 * facing(dir), 2, 0),
                idle.bend("recoil", -2 * facing(dir), 1, 0),
                rest(),
            ]),
            "hurt" if self.second => Ok(vec![native(2, 1)?, native(2, 2)?, native(2, 3)?]),
            "hurt" => {
                // Some ALGE fighters store a front-facing damage cel for all
                // directions. Keep it facing down and avoid turning on impact.
                // Wolf variants share an impact and attack image in row 2.
                // Their hit sparks are in row 6.
                let row = if has(2) && !matches!(self.actor, 92..=94) {
                    Some(2)
                } else if has(6) {
                    Some(6)
                } else {
                    None
                };
                let hit = if let Some(row) = row {
                    let pose = native(row, 0)?;
                    if dir != 0 && pose.pixels == self.read(0, row, 0)?.pixels {
                        idle.bend("flinch", -3 * facing(dir), 2, 0)
                    } else {
                        pose
                    }
                } else {
                    idle.bend("flinch", -3 * facing(dir), 2, 0)
                };
                Ok(vec![hit, idle.bend("recoil", -2 * facing(dir), 1, 0), rest()])
            }
            _ => Err(format!("Unknown opponent animation {key}")),
        }
    }
}

// A 3/4 view has a small lateral weight transfer even facing up or down.
fn facing(dir: usize) -> i32 {
    if dir == 1 || dir == 2 {
        -1
    } else {
        1
    }
}

impl Pose {
    /// Pose a limited source cel around its own knee and hip lines. The head
    /// moves as one piece. Shorten the stance in the lower body only, keeping
    /// the ground line fixed. Padding accommodates overhang on either side.
    fn bend(&self, kind: &'static str, lean: i32, drop: usize, stride: i32) -> Self {
        let top = self.pixels.iter().position(|&v| v != 0).unwrap() / self.w;
        let bottom = self.pixels.iter().rposition(|&v| v != 0).unwrap() / self.w;
        let height = bottom - top + 1;
        let hip = top + height * 3 / 5;
        let leg = (bottom - hip).max(1);
        let drop = drop.min(leg / 2);
        let pad = lean.abs().max(stride.abs()) as usize;
        let w = self.w + 2 * pad;
        let mut pixels = vec![0; w * self.h];
        for y in top + drop..=bottom {
            let t = (bottom - y).min(leg - drop);
            let dy = (drop * t + (leg - drop) / 2) / (leg - drop);
            let delta = (lean - stride) * t as i32;
            let dx = stride + (delta + delta.signum() * ((leg - drop) / 2) as i32) / (leg - drop) as i32;
            let dst = y * w + (pad as i32 + dx) as usize;
            let src = (y - dy) * self.w;
            pixels[dst..dst + self.w].copy_from_slice(&self.pixels[src..src + self.w]);
        }
        Self {
            w,
            pixels,
            pad: pad as i32,
            fallback: Some(kind),
            ..self.clone()
        }
    }
}

fn export(base: &Path, number: usize, palette: &[Rgb], source: &Source<'_>) -> Result<()> {
    let tracks: [(&str, usize, bool, &[usize]); 8] = [
        ("idle", 1, true, &[120, 15]),
        ("walk", 2, true, &[8; 4]),
        ("attack1", 5, false, &[4; 4]),
        ("guard", 8, true, &[12, 18]),
        ("hurt", 10, false, &[5, 6, 5]),
        ("windup", 23, false, &[4, 8]),
        ("charge", 24, false, &[8, 8]),
        ("release", 25, false, &[4; 4]),
    ];
    let cameo = number == 1208;
    let field = (if source.second { FIELD_II } else { FIELD_I }).contains(&source.actor);
    let tracks = if cameo { &tracks[..2] } else if field { &tracks[..5] } else { &tracks[..] };
    const CELL: usize = 72; // a 64 px OBJ and up to four pixels of motion on each side
    let width = CELL * 4;
    let height = tracks.iter().map(|t| t.3.len()).sum::<usize>() * CELL;
    let mut pixels = vec![0; width * height];
    let mut animations = json!({});
    let mut frames = Vec::new();
    let mut idle = Vec::new();
    for dir in 0..4 {
        idle.push(source.read(dir, 0, 0)?);
    }
    let mut row = 0;
    for &(key, raw, looped, times) in tracks {
        let mut directions = json!({});
        for (dir, name) in DIRS.iter().copied().enumerate() {
            let poses = if cameo {
                // Preserve the original ALFE row even where idle frames coincide.
                (0..times.len()).map(|i| source.read(dir, raw - 1, i)).collect::<Result<Vec<_>>>()?
            } else if field && key == "guard" {
                let brace = idle[dir].bend("brace", facing(dir), 2, 0);
                vec![brace.clone(), brace]
            } else if field && number == 1242 && key == "walk" {
                // The original has no locomotion row for this actor.
                vec![idle[dir].clone(); 4]
            } else if field && number == 1242 && key == "attack1" {
                // This stationary actor's short table also ends before row
                // six. Use its own idle drawing for the contact and reset.
                let rest = &idle[dir];
                vec![
                    rest.bend("strike", 3 * facing(dir), 2, 0),
                    rest.bend("follow", 2 * facing(dir), 1, 0),
                    rest.bend("recover", facing(dir), 1, 0),
                    rest.clone(),
                ]
            } else {
                source.sequence(dir, key, &idle[dir])?
            };
            if poses.len() != times.len() {
                return Err(format!("Invalid {key} step count for {number}"));
            }
            let mut steps = vec![];
            for (i, pose) in poses.iter().enumerate() {
                if pose.w > CELL || pose.h > CELL {
                    return Err(format!("Oversize {key} pose for {number}"));
                }
                let (left, top) = (dir * CELL, (row + i) * CELL);
                for y in 0..pose.h {
                    let dst = (top + y) * width + left;
                    pixels[dst..dst + pose.w].copy_from_slice(&pose.pixels[y * pose.w..(y + 1) * pose.w]);
                }
                let [dx, dy] = source.offset();
                let x = pose.offset[0] + dx - pose.pad;
                let y = pose.offset[1] + dy;
                steps.push(json!({"frame":frames.len(),"duration_frames":times[i],"flip":false,"box":[x,y,pose.w,pose.h]}));
                frames.push(json!({
                    "x":left,"y":top,"w":pose.w,"h":pose.h,"anchor":{"x":-x,"y":-y},
                    "source":{"row":pose.row,"step":pose.step,"direction":name,"offset":pose.offset},
                    "fallback":pose.fallback,"adaptation":pose.adaptation
                }));
            }
            directions[name] = Value::Array(steps);
        }
        animations[key] = json!({"raw_index":raw,"loop":looped,"directions":directions});
        row += times.len();
    }
    let id = format!("{number}_era_actor_{:03}", source.actor);
    let dir = base.join("sprites").join(&id);
    fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    fs::write(
        dir.join("sheet.png"),
        encode_png_indexed(width as u32, height as u32, &pixels, palette, true),
    )
    .map_err(|e| e.to_string())?;
    let mut origin = json!({
        "game":if source.second {"ALFE"}else{"ALGE"},"actor":source.actor,"footprint":source.footprint
    });
    if cameo {
        origin["role"] = json!("cameo");
    } else if field {
        origin["role"] = json!("patrol");
    }
    put(
        &dir,
        "sprite.json",
        &json!({
            "id":id,"sprite_index":number,"category":if cameo {"npc"}else{"enemy"},"sheet":"sheet.png",
            "source":origin,
            "frames":frames,"animations":animations,"footprint":[16,8],"shadow":"shadow_10x4",
            "body_box":source.body()?,"header":{"nanims":if cameo {3}else if field {11}else{26},"flags3":4,"shadow":[16,8,10,4]}
        }),
    )
}
