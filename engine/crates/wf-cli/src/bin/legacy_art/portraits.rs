//! Status portraits from the verified local Legacy II cartridge. These are
//! linear 8-bit images, unlike the tiled actor frames in the same game.
use super::super::*;

pub(super) fn convert(two: &[u8], base: &Path) -> Result<()> {
    let dir = base.join("portraits");
    fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    let palette: Vec<Rgb> = two[0x3ecea4..0x3ecea4 + 768]
        .chunks_exact(3)
        .map(|rgb| [rgb[0], rgb[1], rgb[2]])
        .collect();
    for id in [48, 50, 51, 52, 54, 56, 91, 92, 93, 94] {
        let block = ptr(two, 0x3ec9f4 + 4 * id);
        let (pixels, _) = lz::decompress(two, block).map_err(|e| e.to_string())?;
        if pixels.len() != 64 * 64 {
            return Err(format!("Invalid Legacy II portrait {id}"));
        }
        fs::write(
            dir.join(format!("legacy_{id:03}.png")),
            encode_png_indexed(64, 64, &pixels, &palette, true),
        )
        .map_err(|e| e.to_string())?;
    }
    Ok(())
}
