//! The guided rounds use ordinary damage resolution. A short tapered
//! streak and four sparks connect a wide hurt box to the visible body.
use super::{Renderer, L_OBJ};
use wf_view::GuidedImpact;

fn mark(hit: &GuidedImpact, mut dot: impl FnMut(i32, i32, u32)) {
    let (x, y) = hit.at;
    let dx = (hit.from.0 - x).clamp(-40, 40);
    let dy = (hit.from.1 - y).clamp(-40, 40);
    let length = dx.abs().max(dy.abs()).max(1);
    let age = i32::from(hit.age);
    let (rim, hot) = if hit.guard {
        (0x1868CE, 0x65E9FF)
    } else {
        (0xDC3F13, 0xFFCE28)
    };
    // The brightest point sits just inside the near edge of the torso.
    let (cx, cy) = (x + dx * 4 / length, y + dy * 4 / length);
    if age <= 1 {
        let reach = if age == 0 { length - 3 } else { length / 2 };
        let (px, py) = if dx.abs() >= dy.abs() { (0, 1) } else { (1, 0) };
        for n in 4..=reach {
            let (a, b) = (x + dx * n / length, y + dy * n / length);
            dot(a + px, b + py, rim);
            dot(a - px, b - py, hot);
            dot(a, b, 0xFFFFEF);
        }
    }
    // The white centre goes out first, then the flecks separate.
    let radius = if hit.guard { 4 } else { 5 };
    for (sx, sy) in [(1, 0), (-1, 0), (0, 1), (0, -1)] {
        for n in (age * 2)..=(radius + age) {
            let bend = n / 3;
            let a = cx + n * sx - bend * sy;
            let b = cy + n * sy + bend * sx;
            dot(a + sy, b - sx, rim);
            dot(a, b, if n < 3 { 0xFFFFFF } else { hot });
        }
    }
}

impl Renderer {
    pub(super) fn guided_impact(&mut self, hit: &GuidedImpact, vx: i32, vy: i32) {
        mark(hit, |x, y, colour| {
            let (a, b) = (x - vx, y - vy);
            if a >= 0 && b >= 0 && a < self.w as i32 && b < self.h as i32 {
                self.put(b as usize * self.w + a as usize, colour, L_OBJ, 0);
            }
        });
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn crosses_a_twenty_pixel_gap_but_does_not_linger() {
        for (dx, dy) in [(28, 0), (0, -28), (-28, 8), (0, 0)] {
            let mut hit = GuidedImpact { from: (dx, dy), at: (0, 0), guard: false, age: 0 };
            let mut pixels = Vec::new();
            mark(&hit, |x, y, _| pixels.push((x, y)));
            if dx != dy {
                for n in 4..=24 {
                    assert!(pixels.contains(&(dx * n / 28, dy * n / 28)));
                }
            }
            hit.age = 3;
            mark(&hit, |x, y, _| assert!(x.abs().max(y.abs()) <= 12));
        }
    }
}
