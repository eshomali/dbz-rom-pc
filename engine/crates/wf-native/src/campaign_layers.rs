//! Campaign map digests bind specific overlay folders, so Classic's
//! best-effort mod fallback is unsafe for the guided campaign.
use std::path::PathBuf;
use wf_app::wf_content::{err, Packs, Result};

pub(super) fn validate(folders: &[PathBuf], packs: &Packs) -> Result<()> {
    if let Some(problem) = packs.warnings.first() {
        return err(format!("Invalid campaign load order: {problem}"));
    }
    if packs.packs.len() != folders.len() + 1 {
        return err("Missing campaign layers. Reinstall the generated packs.");
    }
    for folder in folders {
        let id = folder.file_name().and_then(|v| v.to_str()).unwrap_or_default();
        // Check the identity in the actual folder as well as the resolved
        // list. A pair of swapped manifests could otherwise pass a set test.
        let path = folder.join("pack.json");
        let info = crate::storage::read(&path).ok().flatten()
            .and_then(|b| serde_json::from_slice::<serde_json::Value>(&b).ok());
        if !info.is_some_and(|m| m["id"] == id && m["format_version"] == 1) {
            return err(format!("Missing or incompatible campaign manifest: {}", path.display()));
        }
    }
    let order = |id: &str| packs.packs.iter().position(|p| p.info.id == id);
    for (below, above) in [
        ("legacy-samples", "legacy-overrides"),
        ("legacy-one", "legacy-one-overrides"),
        ("legacy-two", "legacy-two-overrides"),
        ("legacy-two", "legacy-travel"),
        ("legacy-travel", "legacy-travel-overrides"),
        ("legacy-travel", "legacy-two-overrides"),
        ("legacy-travel-overrides", "legacy-two-overrides"),
        ("legacy-art", "legacy-art-overrides"),
    ] {
        if let (Some(i), Some(j)) = (order(below), order(above)) {
            if i >= j {
                return err(format!("Invalid campaign load order: {below} must load before {above}"));
            }
        }
    }
    Ok(())
}
