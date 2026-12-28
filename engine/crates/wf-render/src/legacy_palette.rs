//! Private Legacy sheets retain their original RGB in the field. Only the
//! menu surfaces and hit remaps require an equivalent Buu palette entry.
use std::collections::HashMap;

pub(super) fn era_sheet(id: &str) -> bool {
    let Some((number, role)) = id.split_once("_era_") else {
        return false;
    };
    match number.parse::<u16>() {
        Ok(900..=905 | 912..=918) => role.starts_with("player_"),
        Ok(1000..=1104 | 1200..=1356) => role.starts_with("actor_"),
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
        assert!(era_sheet("913_era_player_013"));
        assert!(era_sheet("1211_era_actor_011"));
        assert!(!era_sheet("007_android_18"));
        assert!(!era_sheet("700_legacy_000"));
        assert!(!era_sheet("900_mod_character"));
    }
}
