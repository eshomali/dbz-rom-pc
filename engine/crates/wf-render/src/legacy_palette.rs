//! Private Legacy sheets retain their original RGB in the field. Only the
//! menu surfaces and hit remaps require an equivalent Buu palette entry.
use std::collections::HashMap;

pub(super) fn era_sheet(id: &str) -> bool {
    // Without the art layer these three original actors double as player
    // figures. The stock OBJ palette has no exact entries for many colors.
    if matches!(id, "446_legacy_046" | "753_legacy_053" | "828_legacy_128") {
        return true;
    }
    let Some((number, role)) = id.split_once("_era_") else {
        return false;
    };
    match number.parse::<u16>() {
        Ok(900..=905 | 912..=918) => role.starts_with("player_"),
        Ok(1000..=1106 | 1200..=1356) => role.starts_with("actor_"),
        _ => false,
    }
}

fn distance(a: u32, b: u32) -> u32 {
    let diff = |shift: u32| ((a >> shift) & 255).abs_diff((b >> shift) & 255).pow(2);
    diff(16) + diff(8) + diff(0)
}

pub(super) fn nearest_opaque(palette: &[u32], rgb: u32) -> u8 {
    (1..palette.len().min(256))
        .min_by_key(|&i| distance(palette[i], rgb))
        .unwrap_or(1) as u8
}

#[derive(Default)]
pub(super) struct Flash {
    nearest: HashMap<u32, u32>,
}

impl Flash {
    // The hit maps share one OBJ palette. Search once per unfamiliar
    // colour, independent of the flash stage. Break ties by RGB so hash
    // iteration order cannot produce different frames between launches.
    pub(super) fn apply(&mut self, map: &HashMap<u32, u32>, rgb: u32) -> u32 {
        if let Some(&out) = map.get(&rgb) {
            return out;
        }
        let key = *self.nearest.entry(rgb).or_insert_with(|| {
            map.keys()
                .copied()
                .min_by_key(|&color| (distance(color, rgb), color))
                .unwrap_or(rgb)
        });
        match map.get(&key) {
            Some(&out) if out != key => out,
            _ => rgb,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn legacy_hit_remap_follows_flash_stage_without_tinting_identity() {
        let mut flash = Flash::default();
        let mut map = HashMap::from([(0x11, 0xaa), (0x13, 0xbb)]);
        assert_eq!(flash.apply(&map, 0x13), 0xbb);
        assert_eq!(flash.apply(&map, 0x12), 0xaa);
        map.insert(0x11, 0xcc);
        assert_eq!(flash.apply(&map, 0x12), 0xcc);
        map.insert(0x11, 0x11);
        assert_eq!(flash.apply(&map, 0x12), 0x12);
        assert_eq!(flash.nearest.len(), 1);
    }

    #[test]
    fn guided_actors_and_fallback_figures_share_the_private_palette_path() {
        for id in ["446_legacy_046", "753_legacy_053", "828_legacy_128"] {
            assert!(era_sheet(id));
        }
        assert!(!era_sheet("828_mod_128"));
        assert!(era_sheet("913_era_player_013"));
        for (base, end) in [(1000, 1106), (1200, 1356)] {
            for sheet in base..=end {
                assert!(era_sheet(&format!("{sheet}_era_actor_{:03}", sheet - base)));
            }
        }
        assert!(!era_sheet("007_android_18"));
        assert!(!era_sheet("700_legacy_000"));
        assert!(!era_sheet("900_mod_character"));
    }
}
