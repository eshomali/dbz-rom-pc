//! Only known art files may live outside the campaign save fingerprints.
//! The optional overrides layer accepts replacement pixels, never rules.
use serde_json::Value;
use std::{collections::BTreeSet, path::Path};
use wf_app::wf_content::{Pack, Packs};

fn json(pack: &Pack, path: &str) -> Result<Value, String> {
    let bytes = pack
        .src
        .read(path)
        .ok_or_else(|| format!("Missing {} / {path}", pack.info.id))?;
    serde_json::from_slice(&bytes).map_err(|_| format!("Invalid {} / {path}", pack.info.id))
}

fn sheets(revision: u64) -> impl Iterator<Item = (i32, String)> {
    let players = (0..=5)
        .chain(12..=18)
        .map(|id| (900 + id, format!("player_{id:03}")));
    let one = [
        4, 9, 10, 12, 14, 15, 34, 35, 36, 37, 41, 42, 44, 46, 47, 53, 54, 56, 57, 60, 68, 70, 71,
        73, 78, 84, 85, 86, 87, 88, 91, 92, 93, 94, 103, 104,
    ];
    let two = [
        9, 11, 12, 14, 28, 29, 30, 31, 34, 46, 48, 50, 53, 72, 76, 103, 121, 127, 128, 137, 146,
        156,
    ];
    let actors = |offset, id| (offset + id, format!("actor_{id:03}"));
    players
        .chain(one.into_iter().map(move |id| actors(1000, id)))
        .chain(two.into_iter().map(move |id| actors(1200, id)))
        .chain((revision >= 2).then(|| actors(1200, 54)))
        .chain(
            [0, 7, 8, 13, 33, 51, 63, 65, 69, 72, 82, 106]
                .into_iter()
                .filter(move |_| revision >= 3)
                .map(move |id| actors(1000, id)),
        )
        .chain((revision >= 4).then(|| actors(1200, 8)))
        .chain(
            [28, 38, 39, 40, 43, 45, 80, 81, 90, 96, 97, 100, 101, 107]
                .into_iter().filter(move |_| revision >= 5).map(move |id| actors(1000, id)),
        )
        .chain(
            [7, 17, 18, 19, 37, 38, 39, 42, 44, 45, 47, 63, 77, 78, 79, 90, 91, 92, 96, 98,
             105, 106, 108, 109, 112, 113, 114, 115, 116, 118, 119, 122, 123, 124, 125, 126,
             141, 142, 143, 144, 148, 149]
                .into_iter().filter(move |_| revision >= 5).map(move |id| actors(1200, id)),
        )
        .map(|(index, name)| (index, format!("{index}_era_{name}")))
}

fn pack<'a>(packs: &'a Packs, key: &str) -> Result<&'a Pack, String> {
    packs
        .packs
        .iter()
        .find(|p| p.info.id == key)
        .ok_or_else(|| format!("Missing or invalid {key} manifest"))
}

pub(crate) fn validate(packs: &Packs, root: &Path) -> Result<(), String> {
    if !root.join("legacy-art").is_dir() {
        return Ok(());
    }
    let art = pack(packs, "legacy-art")?;
    let header = json(art, "pack.json")?;
    let legacy = json(pack(packs, "legacy-one")?, "pack.json")?;
    let revision = header["revision"].as_u64().unwrap_or(0);
    if !(1..=5).contains(&revision)
        || header["inputs"] != legacy["inputs"]
        || header["inputs"].as_array().is_none_or(|a| a.len() != 2)
    {
        return Err("Incompatible era artwork. Run wf-legacy --campaign-art again.".into());
    }
    let mut expected = BTreeSet::from(["pack.json".to_owned()]);
    for (index, name) in sheets(revision) {
        let file = format!("sprites/{name}/sprite.json");
        let info = json(art, &file)?;
        if info["id"] != name || info["sprite_index"] != index || info["sheet"] != "sheet.png" {
            return Err(format!("Invalid artwork index in {file}"));
        }
        expected.insert(file);
        expected.insert(format!("sprites/{name}/sheet.png"));
    }
    for id in [48, 50, 51, 52, 54, 56, 91, 92, 93, 94] {
        expected.insert(format!("portraits/legacy_{id:03}.png"));
    }
    if revision >= 2 {
        for id in [53, 90, 95] {
            expected.insert(format!("portraits/legacy_{id:03}.png"));
        }
    }
    let files: BTreeSet<_> = art.src.list().into_iter().collect();
    if let Some(path) = expected.symmetric_difference(&files).next() {
        return Err(format!(
            "Missing or unexpected legacy-art file {path}. Run wf-legacy --campaign-art again."
        ));
    }
    if root.join("legacy-art-overrides").is_dir() {
        let custom = pack(packs, "legacy-art-overrides")?;
        for path in custom.src.list() {
            if path != "pack.json" && (!path.ends_with(".png") || !expected.contains(&path)) {
                return Err(format!(
                    "Only matching PNGs belong in legacy-art-overrides, found {path}"
                ));
            }
            if path.ends_with(".png") {
                let base = art
                    .src
                    .read(&path)
                    .ok_or_else(|| format!("Missing {path}"))?;
                let replacement = custom
                    .src
                    .read(&path)
                    .ok_or_else(|| format!("Missing override {path}"))?;
                wf_rom::gfx::check_replacement(&base, &replacement)
                    .map_err(|e| format!("Incompatible legacy-art-overrides/{path}: {e}"))?;
            }
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn distinct_era_sheets() {
        let field: BTreeSet<_> = sheets(5).map(|(index, _)| index).collect();
        assert_eq!(field.len(), 141);
        assert!(field.contains(&1277) && field.contains(&1107));
        let mut extended: BTreeSet<_> = sheets(4).map(|(index, _)| index).collect();
        assert!(extended.is_subset(&field));
        assert_eq!(extended.len(), 85);
        assert!(extended.remove(&1208));
        let current: BTreeSet<_> = sheets(3).map(|(index, _)| index).collect();
        assert_eq!(extended, current);
        assert_eq!(current.len(), 84);
        assert!(current.contains(&1000) && current.contains(&1106));
        let mut keys: BTreeSet<_> = sheets(2).map(|(index, _)| index).collect();
        assert!(keys.is_subset(&current));
        assert!(keys.remove(&1254));
        assert_eq!(keys, sheets(1).map(|s| s.0).collect());
        assert_eq!(keys.len(), 71);
        for index in [900, 912, 918, 1046, 1053, 1211, 1246, 1276, 1327, 1346] {
            assert!(keys.contains(&index));
        }
    }
}
