//! A separate optional import preserves the content fingerprints of existing slots.
use super::*;

mod cameos;
mod opponents;
mod players;
mod portraits;

// A revision can add rows to an atlas. Never install new frame indices
// beneath a user's older override unless both canvases still match.
fn check_overrides(stage: &Path, custom: &Path, relative: &Path) -> Result<()> {
    for entry in fs::read_dir(custom.join(relative)).map_err(|e| e.to_string())? {
        let entry = entry.map_err(|e| e.to_string())?;
        let key = relative.join(entry.file_name());
        let kind = entry.file_type().map_err(|e| e.to_string())?;
        if kind.is_dir() {
            check_overrides(stage, custom, &key)?;
        } else if key != Path::new("pack.json") {
            if !kind.is_file() || key.extension().and_then(|x| x.to_str()) != Some("png") {
                return Err(format!("Unexpected art override {}", key.display()));
            }
            let original = fs::read(stage.join(&key))
                .map_err(|_| format!("Unknown art override {}", key.display()))?;
            let replacement = fs::read(entry.path()).map_err(|e| e.to_string())?;
            wf_rom::gfx::check_replacement(&original, &replacement).map_err(|e| {
                format!(
                    "Update legacy-art-overrides/{} before installing: {e}",
                    key.display()
                )
            })?;
        }
    }
    Ok(())
}

pub(super) fn install(one: &Path, two: &Path, dir: &Path) -> Result<()> {
    let one = cartridge(one, ONE)?;
    let two = cartridge(two, TWO)?;
    install_pack(
        dir,
        "legacy-art",
        "legacy-art-overrides",
        "Trilogy era artwork",
        json!([ONE, TWO]),
        |stage| {
            cameos::convert(&one, stage)?;
            opponents::convert(&one, &two, stage)?;
            players::convert(&two, stage)?;
            portraits::convert(&two, stage)?;
            check_overrides(stage, &dir.join("legacy-art-overrides"), Path::new(""))
        },
    )
}
