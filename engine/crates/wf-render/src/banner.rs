//! The area-name banner (`ui/banner.json`; object ctor `0x0800BF34`, vt `0x0804B528`): a 240x16 8bpp strip
//! (background picture `ui/images/banner.png`) with the area name centred in the `small` font (shadow colour 1 at
//! (+1, +1), then colour 2, per glyph), shown as 8 affine OBJs at y 128, priority 0, for 239 frames; while the
//! object's timer is <= 16 the OBJs' matrix d = 0x1000 / timer collapses the strip onto its centre line.

use wf_content::image::{decode_indexed, Indexed};
use wf_content::Packs;

use crate::ui::{units, Font};

pub const Y: i32 = 128;
pub const W: usize = 240;
pub const H: usize = 16;
pub const PRIORITY: u8 = 0;
/// Visible frames (timer 240, decremented before every draw, removed at 0).
pub const FRAMES: u32 = 239;

/// Native travel selector. Outlined corner brackets keep the map art visible
/// and stand out against both starfields and bright planets.
pub(super) const CURSOR: usize = 45;

pub(super) fn destination_cursor() -> Vec<u32> {
    let mut px = vec![0; CURSOR * CURSOR];
    for (inset, colour) in [(0, 0xff151126), (1, 0xffffdf38)] {
        for y in inset..4 - inset {
            for x in inset..11 - inset {
                for (u, v) in [(x, y), (y, x)] {
                    for col in [u, CURSOR - 1 - u] {
                        for row in [v, CURSOR - 1 - v] {
                            px[row * CURSOR + col] = colour;
                        }
                    }
                }
            }
        }
    }
    px
}

#[test]
fn destination_cursor_leaves_the_selected_art_visible() {
    let px = destination_cursor();
    assert_eq!(px.len(), CURSOR * CURSOR);
    assert_eq!(px[px.len() / 2], 0);
    for row in [1, CURSOR - 2] {
        for col in [1, CURSOR - 2] {
            assert_eq!(px[row * CURSOR + col], 0xffffdf38);
        }
    }
    assert_ne!(px[0], 0);
    assert_ne!(px[0], px[CURSOR + 1]);
}

/// Keep the stock anchor outside guided fields. Inside them, use the same
/// HUD, objective and travel-hint lanes as wf-app's Legacy overlay.
pub(super) fn position(b: &wf_view::BannerView, y: i32, x: i32, h: i32, vx: i32, vy: i32) -> Option<i32> {
    let Some(focus) = b.guided else { return Some(y) };
    let hero = (focus.hero.0 + 7 - vx, focus.hero.1 + 3 - vy);
    let target = focus.target.map(|(u, v)| (u + 7 - vx, v + 4 - vy));
    let (start, end, anchor) = if hero.1 > h - 31 { (60, h, 60) } else { (28, h - 34, h - 50) };
    let clear = |row: i32, (ax, ay): (i32, i32), above: i32| {
        ax + 18 < x || ax - 18 >= x + W as i32 || row > ay + 7 || row + H as i32 <= ay - above
    };
    let safe = |&row: &i32| {
        row >= start && row + H as i32 <= end && clear(row, hero, 32)
            && target.is_none_or(|at| clear(row, at, 36))
    };
    // Keep the title stationary where possible. If no full lane is
    // available, leave the actors visible and let the banner timer run.
    [y, anchor, start, end - H as i32].into_iter().chain(start..end).find(safe)
}

#[test]
fn guided_banner_avoids_actors_and_hud() {
    let mut b = wf_view::BannerView::default();
    assert_eq!(position(&b, Y, 0, 160, 0, 0), Some(Y));
    b.guided = Some(wf_view::BannerFocus { hero: (160, 128), target: Some((112, 144)) });
    assert_eq!(position(&b, Y, 0, 160, 0, 0), Some(60)); // North Hut
    assert_eq!(position(&b, Y, 0, 160, 0, 56), Some(110)); // scrolled
    assert_eq!(position(&b, 208, 40, 240, 0, 0), Some(190)); // wide
    assert_eq!(position(&b, 60, 0, 160, 0, 0), Some(60)); // safe custom anchor
    assert_eq!(position(&b, Y, 0, 64, 0, 0), None); // no room
}

pub struct Banner {
    bg: Indexed,
    font: Font,
    cache: Option<(String, Vec<u8>)>,
}

impl Banner {
    pub fn load(packs: &Packs) -> Option<Banner> {
        let bg = decode_indexed(&packs.read("ui/images/banner.png")?).ok()?;
        let font = Font::load(packs, "small").ok()?;
        Some(Banner { bg, font, cache: None })
    }

    /// The strip's palette indices for `text` (`0x0800BE90`: string drawer `0x0803DADA` mode 1 at (120, 11)).
    fn surface(&mut self, text: &str) -> &[u8] {
        if self.cache.as_ref().is_none_or(|(t, _)| t != text) {
            let mut idx = self.bg.idx.clone();
            idx.resize(W * H, 0);
            let u = units(text);
            let w = self.font.measure(&u) as i32;
            let mut pen = 120 - (w + 1) / 2;
            let top = 11 - self.font.ascent;
            for &c in &u {
                if let Some(Some(g)) = self.font.glyphs.get(c as usize) {
                    for (dx, dy, col) in [(1, 1, 1u8), (0, 0, 2u8)] {
                        for &(gx, gy) in &g.px {
                            let (x, y) = (pen + gx as i32 + dx, top + gy as i32 + dy);
                            if x >= 0 && y >= 0 && (x as usize) < W && (y as usize) < H {
                                idx[y as usize * W + x as usize] = col;
                            }
                        }
                    }
                    pen += g.w as i32 + 1;
                } else {
                    pen += 1;
                }
            }
            self.cache = Some((text.to_string(), idx));
        }
        &self.cache.as_ref().unwrap().1
    }

    /// The banner as it appears `t` frames after its first draw: ARGB 240x16 (alpha 0 = transparent), or None
    /// once it is gone.
    pub fn frame(&mut self, text: &str, t: u32) -> Option<Vec<u32>> {
        if t >= FRAMES {
            return None;
        }
        let timer = (FRAMES - t) as i32;
        let pd = if timer > 16 { 0x100 } else { 0x1000 / timer };
        let pal = self.bg.palette.clone();
        let src = self.surface(text).to_vec();
        let mut out = vec![0u32; W * H];
        // every OBJ (32x16, the last 16x16) is 16 px high: rows map around its centre line y 8
        for y in 0..H as i32 {
            let ty = ((pd * (y - 8)) >> 8) + 8;
            if !(0..H as i32).contains(&ty) {
                continue;
            }
            for x in 0..W {
                let c = src[ty as usize * W + x];
                if c != 0 {
                    // top byte = OBJ palette index (the strip's colours are OBJ palette entries)
                    out[y as usize * W + x] = (pal.get(c as usize).copied().unwrap_or(0) & 0xFF_FFFF) | (c as u32) << 24;
                }
            }
        }
        Some(out)
    }
}
