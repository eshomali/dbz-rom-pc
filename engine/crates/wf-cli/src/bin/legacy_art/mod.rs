//! A separate optional import preserves the content fingerprints of existing slots.
use super::*;

mod opponents;
mod players;
mod portraits;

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
            opponents::convert(&one, &two, stage)?;
            players::convert(&two, stage)?;
            portraits::convert(&two, stage)
        },
    )
}
