//! ALGE conversation markers. All are stationary and never used for combat.
//! Read the four original resting poses, even for actors that share art.
use super::super::*;

const CAST: &[usize] = &[0, 7, 8, 13, 33, 51, 63, 65, 69, 72, 82, 106];

pub(super) fn convert(one: &[u8], stage: &Path) -> Result<()> {
    const SIDE: usize = 32;
    const WIDTH: usize = SIDE * 4;
    for &actor in CAST {
        let record = ptr(one, 0x5c0c80 + 4 * one[0x15a709 + actor] as usize);
        let table = ptr(one, record + 40);
        let color = ptr(one, record + 36);
        let palette: Vec<_> = (0..16).map(|i| bgr555(u16_at(one, color + 2 * i) as u16)).collect();
        let footprint = xy(one, record);
        if footprint != [16, 8] {
            return Err(format!("Unexpected marker footprint for actor {actor}"));
        }
        let mut pixels = vec![0u8; WIDTH * SIDE];
        let mut frames = Vec::new();
        let mut directions = json!({});
        let mut bounds = json!({});
        let signed = |at| u16_at(one, at) as i16 as i32;
        for (dir, name) in ["down", "up", "left", "right"].into_iter().enumerate() {
            let row = ptr(one, table + 4 * dir);
            let (x, y) = (signed(row), signed(row + 2));
            let [w, h] = xy(one, row + 4);
            if !matches!(w, 16 | 32) || !matches!(h, 16 | 32) {
                return Err(format!("Unsupported marker size for actor {actor}"));
            }
            let src = ptr(one, row + 12);
            let flip = one[row + 9] & 8 != 0;
            let left = dir * SIDE;
            for v in 0..h {
                for u in 0..w {
                    let col = if flip { w - u - 1 } else { u };
                    let i = (v / 8 * (w / 8) + col / 8) * 64 + v % 8 * 8 + col % 8;
                    pixels[v * WIDTH + left + u] = (one[src + i / 2] >> (4 * (i & 1))) & 15;
                }
            }
            let rect = std::array::from_fn::<_, 4, _>(|i| signed(record + 4 + dir * 8 + 2 * i));
            bounds[name] = json!(rect);
            frames.push(json!({
                "x":left,"y":0,"w":w,"h":h,"anchor":{"x":-x,"y":-y},
                "source":{"row":0,"step":0,"direction":name,"offset":[x,y]}
            }));
            directions[name] = json!([{"frame":dir,"duration_frames":120,"flip":false,"box":[x,y,w,h]}]);
        }
        let number = 1000 + actor;
        let id = format!("{number}_era_actor_{actor:03}");
        let dir = stage.join("sprites").join(&id);
        fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
        fs::write(
            dir.join("sheet.png"),
            encode_png_indexed(WIDTH as u32, SIDE as u32, &pixels, &palette, true),
        )
        .map_err(|e| e.to_string())?;
        put(
            &dir,
            "sprite.json",
            &json!({
                "id":id,"sprite_index":number,"category":"npc","sheet":"sheet.png",
                "source":{"game":"ALGE","actor":actor,"footprint":footprint,"role":"cameo"},
                "frames":frames,"animations":{"idle":{"raw_index":1,"loop":true,"directions":directions}},
                "footprint":footprint,"shadow":"shadow_10x4","body_box":bounds,
                "header":{"nanims":2,"flags3":4,"shadow":[16,8,10,4]}
            }),
        )?;
    }
    Ok(())
}
