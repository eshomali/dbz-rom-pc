//! Build directional action cels on the locally decoded sprite, in its own
//! palette. All coordinates below are relative to the actor's footprint.
//! The renderer never has to move the actor to animate an arm or a paw.
use super::{Pose, Result, Source};

type Point = (i32, i32);
// Outline, shaded edge, midtone, highlight. Zero always means transparent.
type Ink = [u8; 4];

fn ink(id: usize) -> Ink {
    match id {
        1004 => [1, 4, 3, 2],
        1009 => [15, 5, 2, 1],
        1010 => [7, 6, 4, 2],
        1012 => [1, 6, 4, 3],
        1014 => [9, 3, 14, 15],
        1015 | 1053 | 1084 => [1, 5, 4, 3],
        1034..=1037 => [1, 8, 5, 15],
        1041 => [1, 13, 12, 11],
        1047 => [12, 8, 13, 14],
        1054 => [10, 6, 8, 14],
        1057 => [1, 4, 3, 2],
        1060 => [4, 2, 2, 7],
        1068..=1071 | 1078 => [1, 5, 4, 3],
        1073 => [1, 6, 5, 3],
        1086..=1088 => [1, 7, 6, 4],
        1091 => [1, 4, 3, 9],
        1000..=1199 => [1, 2, 14, 15],
        1228..=1230 => [1, 42, 132, 129],
        1231 => [1, 215, 13, 9],
        1246 | 1248 | 1234 | 1212 | 1214 | 1337 => [1, 14, 10, 2],
        1254 => [23, 21, 114, 116],
        1327 | 1346 => [1, 113, 20, 17],
        1303 => [1, 42, 132, 129],
        _ => [23, 21, 114, 116],
    }
}

#[derive(Clone, Copy, PartialEq)]
enum Move {
    Guard,
    Windup,
    Charge,
    Reach,
    Release,
}

struct Canvas {
    pose: Pose,
    origin: Point,
    colors: Ink,
}

impl Canvas {
    fn new(base: Pose, offset: [i32; 2], colors: Ink, kind: &'static str) -> Self {
        // Original offsets include the atlas trim. Expand the canvas around
        // the old cell, without changing either its anchor or the floor line.
        let x = base.offset[0] - base.pad + offset[0];
        let y = base.offset[1] + offset[1];
        let left = x.min(-16);
        let right = (x + base.w as i32).max(32);
        let top = y.min(-28);
        let bottom = (y + base.h as i32).max(14);
        let (w, h) = ((right - left) as usize, (bottom - top) as usize);
        let mut pixels = vec![0; w * h];
        for (k, line) in base.pixels.chunks_exact(base.w).enumerate() {
            let start = ((y - top) as usize + k) * w + (x - left) as usize;
            pixels[start..start + base.w].copy_from_slice(line);
        }
        Self {
            pose: Pose {
                w,
                h,
                pixels,
                fallback: None,
                adaptation: Some(kind),
                pad: 0,
                offset: [left - offset[0], top - offset[1]],
                ..base
            },
            origin: (left, top),
            colors,
        }
    }

    fn dot(&mut self, x: i32, y: i32, color: u8) {
        let (x, y) = ((x - self.origin.0) as usize, (y - self.origin.1) as usize);
        if x < self.pose.w && y < self.pose.h {
            self.pose.pixels[y * self.pose.w + x] = color;
        }
    }

    // Pixel-length interpolation avoids gaps in diagonal sleeves. Draw the
    // silhouette first so the elbow doesn't leave a seam at the joint.
    fn arm(&mut self, arm: [Point; 3], size: i32) {
        let [edge, shade, mid, light] = self.colors;
        for (radius, color) in [(size + 1, edge), (size, shade), (size - 1, mid)] {
            for pair in arm.windows(2) {
                let [(x, y), (u, v)] = [pair[0], pair[1]];
                let n = (u - x).abs().max((v - y).abs()).max(1);
                for k in 0..=n {
                    let (a, b) = (x + (u - x) * k / n, y + (v - y) * k / n);
                    for i in -radius..=radius {
                        for j in -radius..=radius {
                            if i * i + j * j <= radius * radius + radius / 2 {
                                self.dot(a + i, b + j, color);
                            }
                        }
                    }
                }
            }
        }
        let (x, y) = arm[2];
        for i in -size..=size {
            self.dot(x + i, y, mid);
            self.dot(x + i, y - 1, if i <= 0 { light } else { mid });
        }
        self.dot(x - 1, y, light);
        self.dot(x + 1, y + 1, edge);
    }

    fn spark(&mut self, (x, y): Point, radius: i32, bright: u8) {
        let [_, shade, mid, _] = self.colors;
        for u in -radius..=radius {
            for v in -radius..=radius {
                let d = u * u + v * v;
                if d <= radius * radius {
                    self.dot(
                        x + u,
                        y + v,
                        if d <= (radius - 1).pow(2) {
                            bright
                        } else if v > 0 {
                            shade
                        } else {
                            mid
                        },
                    );
                }
            }
        }
        for (u, v) in [(1, 0), (-1, 0), (0, 1), (0, -1)] {
            self.dot(x + u * (radius + 2), y + v * (radius + 2), bright);
        }
    }

    fn hands(&mut self, dir: usize, motion: Move, phase: i32, chest: i32, scale: i32) {
        let reach = matches!(motion, Move::Reach | Move::Release);
        let s = if dir == 2 { -1 } else { 1 };
        let extent = if reach { [12, 8, 5][phase as usize] } else { 5 };
        let h = chest;
        if dir >= 2 {
            let shoulder = (8, h);
            let (elbow, fist) = match motion {
                Move::Guard => ((8 + s * 4, h + 2), (8 + s * 7, h - 3 + phase)),
                Move::Windup => ((8 - s * (4 + phase), h + 2), (8 - s * 2, h + 4 - phase)),
                Move::Charge => ((8 + s * 2, h + 4), (8 + s * 6, h + 1 - phase)),
                _ => (
                    (8 + s * (extent / 2), h + phase),
                    (8 + s * extent, h + phase - 1),
                ),
            };
            self.arm([shoulder, elbow, fist], scale);
        } else {
            for side in [-1, 1] {
                let shoulder = (8 + side * 4, h);
                if dir == 1 {
                    // From behind, keep the head and back in front of the fists.
                    let x = 8 + side * (if reach { 8 + phase } else { 6 });
                    self.arm(
                        [
                            shoulder,
                            (x, h + 3),
                            (x + side, h - if reach { 6 - 2 * phase } else { 2 - phase }),
                        ],
                        scale,
                    );
                } else {
                    let (x, y) = match motion {
                        Move::Guard => (2 + phase, -2 + phase),
                        Move::Windup => (7 + phase, 3 - phase),
                        Move::Charge => (3, 2 - phase),
                        _ => (3, if side < 0 { 1 } else { extent - 6 }),
                    };
                    self.arm(
                        [shoulder, (8 + side * 5, h + 2), (8 + side * x, h + y)],
                        scale,
                    );
                }
            }
        }
    }

    // The mentor fights with his right arm only. His sleeve, the blue
    // wristband and the hand occupy different pixels on each facing.
    fn mentor(&mut self, dir: usize, motion: Move, phase: i32, h: i32) {
        let s = [-1, 1, -1, 1][dir];
        let stretch = [12, 9, 6][phase as usize];
        let shoulder = (8 + s * if dir < 2 { 5 } else { -1 }, h - 1);
        let (elbow, fist) = match (motion, dir) {
            (Move::Guard, _) => ((8 + s * 6, h + 2), (8 + s * 4, h - 3 + phase)),
            (Move::Windup, _) => ((8 + s * 8, h + 1), (8 + s * 5, h + 3 - phase)),
            (Move::Charge, _) => ((8 + s * 6, h + 3), (8 + s * 3, h - phase)),
            (_, 0) => ((2, h + 3), (6, h + stretch - 7)),
            (_, 1) => ((14, h), (14, h - stretch + 5)),
            _ => ((8 + s * 5, h), (8 + s * stretch, h + phase - 1)),
        };
        self.arm([shoulder, elbow, fist], 1);
        let (x, y) = elbow;
        self.dot(x, y - 1, 79);
        self.dot(x, y, 80);
        self.dot(x, y + 1, 215);
    }
}

fn mentor_base(idle: &Pose, dir: usize) -> Result<Pose> {
    if (idle.w, idle.h) != (16, 32) {
        return Err("Unexpected mentor canvas".into());
    }
    let mut p = idle.clone();
    for y in 19..=25 {
        for x in 0..16 {
            let v = &mut p.pixels[y * 16 + x];
            let u = if dir == 2 { 15 - x } else { x };
            if (dir == 0 && x <= 3 || dir == 1 && x >= 12) && y <= 24 {
                *v = 0;
            } else if dir >= 2 && (3..=8).contains(&u) && y >= 20 && *v != 0 {
                *v = if u == 3 {
                    0
                } else if y <= 22 {
                    215
                } else if u == 4 {
                    35
                } else {
                    33
                };
            }
        }
    }
    Ok(p)
}

pub(super) fn draw(source: &Source<'_>, idle: &Pose, dir: usize, key: &str) -> Result<Vec<Pose>> {
    let id = if source.second { 1200 } else { 1000 } + source.actor;
    let (motion, kind, count) = match key {
        "guard" => (Move::Guard, "guard", 2),
        "windup" => (Move::Windup, "windup", 2),
        "charge" => (Move::Charge, "charge", 2),
        "release" => (Move::Release, "release", 3),
        "attack1" => (Move::Reach, "gesture", 3),
        _ => return Err(format!("unexpected pose {key}")),
    };
    let [sx, sy] = [[0, 1], [0, -1], [-1, 0], [1, 0]][dir];
    let top = idle.pixels.iter().position(|&c| c != 0).unwrap() / idle.w;
    let bottom = idle.pixels.iter().rposition(|&c| c != 0).unwrap() / idle.w;
    let height = (bottom - top + 1) as i32;
    let chest = match id {
        1014 => -6,
        1053 => -5,
        1010 | 1009 | 1047 => -1,
        1254 => -6,
        1228..=1230 | 1234 => -15,
        _ => 8 - (height * 43 / 100),
    };
    let bright = match id {
        1054 | 1014 => 15,
        1009 => 13,
        1091 => 9,
        1200.. => 2,
        _ => 15,
    };
    let mut result = Vec::new();
    for phase in 0..count {
        let striking = matches!(motion, Move::Reach | Move::Release);
        let (lean, drop) = match motion {
            Move::Guard => (1, 3 - phase),
            Move::Windup => (-1 - phase, 1 + phase),
            Move::Charge => (phase - 1, 2 - phase),
            _ => (3 - phase, 2 - phase / 2),
        };
        let offset = source.offset();
        // A rush uses a different silhouette. Preserve the hovering insect's
        // own ground mark and leave the animal's running legs articulated.
        let core = if striking && matches!(id, 1054 | 1060) && phase != 2 {
            source.read(dir, 1, 0)?
        } else if id == 1254 {
            mentor_base(idle, dir)?.bend(kind, sx * lean, drop as usize, 0)
        } else if id == 1327 {
            // Full-width horned head: dip without rescaling or cutting the frill.
            idle.bend(kind, 0, drop as usize, 0)
        } else {
            idle.bend(kind, sx * lean, drop as usize, 0)
        };
        let mut pen = Canvas::new(core, offset, ink(id), kind);
        let h = (chest + drop).min(2);
        match id {
            1254 => pen.mentor(dir, motion, phase, h),
            1054 | 1060 => {
                let y = if id == 1054 { -6 } else { 2 };
                let extent = if striking { 10 - 2 * phase } else { 4 + phase };
                let side = if motion == Move::Windup { -1 } else { 1 };
                // Two short rows of displaced air behind the pounce.
                for sign in [-1, 1] {
                    for j in 0..(extent / 2) {
                        let trail = (extent - j) * side;
                        let cross = sign * (3 + (j == 0) as i32);
                        pen.dot(
                            8 - sx * trail + sy * cross,
                            y - sy * trail + sx * cross,
                            if j == 0 { bright } else { pen.colors[2] },
                        );
                    }
                }
                if striking && phase == 0 {
                    pen.spark((8 + 9 * sx, y + sy * 7), 2, bright);
                }
            }
            1092..=1094 | 1246 | 1327 | 1346 => {
                // Spinning energy, the patrol bot, horned dinosaur and wolf
                // brace behind the leading edge rather than sprouting arms.
                let r = match id {
                    1327 => 26,
                    1346 => 12,
                    _ => 8,
                };
                let x = 8 + sx * (r - phase);
                let y = (h + sy * (r / 2) + if sy == -1 { 2 * phase } else { 0 }).min(5);
                let edge = if motion == Move::Windup || phase == 1 {
                    pen.colors[1]
                } else {
                    pen.colors[3]
                };
                for k in -4i32..=4 {
                    let arc = 1 - k.abs() / 2;
                    pen.dot(x + sy * k + sx * arc, y + sx * k + sy * arc, edge);
                }
            }
            // The original two-handed mallet must stay in the player's grip.
            1053 => {}
            _ => pen.hands(dir, motion, phase, h, if height >= 39 { 2 } else { 1 }),
        }
        if motion == Move::Charge || (motion == Move::Release && phase == 0) {
            // Use the same source bounds as enemy::hand_point, not the atlas
            // centre. The cue vanishes after the first release cel.
            let body = source.body()?;
            let pair = &body[super::DIRS[dir]];
            let [l, t, r, b] = std::array::from_fn(|i| pair[i].as_i64().unwrap() as i32);
            let cx = (l + r) >> 1;
            let cy = (t + b) >> 1;
            let origin = [(cx, 0), (cx, cy), (l, cy), (r, cy)][dir];
            pen.spark(
                origin,
                if motion == Move::Release {
                    4
                } else {
                    phase + 2
                },
                bright,
            );
        }
        result.push(pen.pose);
    }
    if count == 3 {
        result.push(idle.clone());
    }
    Ok(result)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn arms_have_a_direction_and_do_not_change_the_floor() {
        let mut pixels = vec![0; 16 * 32];
        for row in pixels.chunks_exact_mut(16).skip(6) {
            row[5..11].fill(1);
        }
        let idle = Pose {
            row: 0,
            step: 0,
            offset: [0, -24],
            w: 16,
            h: 32,
            pixels,
            fallback: None,
            adaptation: None,
            pad: 0,
        };
        let mut poses = std::collections::BTreeSet::new();
        for dir in 0..4 {
            let mut pen = Canvas::new(idle.clone(), [0, 0], [1, 2, 3, 4], "gesture");
            pen.hands(dir, Move::Reach, 0, -4, 1);
            let p = pen.pose;
            let bottom = p.pixels.iter().rposition(|&v| v != 0).unwrap() / p.w;
            assert_eq!(bottom as i32 + p.offset[1], 7);
            assert!(p.pixels.contains(&4));
            assert!(poses.insert(p.pixels));
        }
    }
}
