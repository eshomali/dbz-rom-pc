//! Status portraits from the verified local Legacy II cartridge. These are
//! linear 8-bit images, unlike the tiled actor frames in the same game.
use super::super::*;
use std::collections::BTreeSet;

// The original ALFE player form stores a portrait byte with an index bias of
// eight. Keep the old jacket portrait 91 addressable for existing overrides.
// 56 belongs to Goku's halo form, imported for the mallet drill in Legacy I.
fn faces(two: &[u8]) -> Result<BTreeSet<usize>> {
    let mut ids = BTreeSet::from([56, 91]);
    for form in (0..=5).chain(12..=18) {
        let at = 0x1d967c + form * 20 + 2;
        let id = two
            .get(at)
            .and_then(|byte| byte.checked_sub(8))
            .ok_or_else(|| format!("Invalid Legacy II portrait selector for player form {form}"))?;
        ids.insert(id as usize);
    }
    Ok(ids)
}

pub(super) fn convert(two: &[u8], base: &Path) -> Result<()> {
    let dir = base.join("portraits");
    fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    let palette: Vec<Rgb> = two[0x3ecea4..0x3ecea4 + 768]
        .chunks_exact(3)
        .map(|rgb| [rgb[0], rgb[1], rgb[2]])
        .collect();
    for id in faces(two)? {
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

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn status_portraits_follow_the_form_table() {
        let mut two = vec![0; 0x1d967c + 19 * 20];
        for (form, id) in (0..=5)
            .chain(12..=18)
            .zip([48, 50, 51, 52, 53, 54, 90, 92, 93, 92, 93, 94, 95])
        {
            two[0x1d967c + form * 20 + 2] = id + 8;
        }
        assert_eq!(
            faces(&two).unwrap(),
            BTreeSet::from([48, 50, 51, 52, 53, 54, 56, 90, 91, 92, 93, 94, 95])
        );
        two[0x1d967c + 2] = 7;
        assert!(faces(&two).is_err());
    }
}
