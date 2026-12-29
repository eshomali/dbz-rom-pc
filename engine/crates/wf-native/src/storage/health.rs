//! Inspect each recovery source with the same profile decoder used by Continue.
//! An absent primary may be an intentional deletion. Only a damaged primary
//! should cause an unsolicited prompt.
use super::*;

const SOURCES: [(&str, &str); 3] = [
    (".bak", "--restore-slot"),
    (".checkpoint", "--recover-slot"),
    (".checkpoint.bak", "--recover-previous"),
];

fn sources(profile: &Profile, i: usize) -> &'static [(&'static str, &'static str)] {
    if profile.lab.is_some() && i < SLOTS { &SOURCES } else { &SOURCES[..1] }
}

fn slot(i: usize) -> String {
    if i == SLOTS { "options".into() } else { (i + 1).to_string() }
}

pub(super) fn load_file(profile: &Profile, i: usize, suffix: &str) -> Result<Option<Vec<u8>>, String> {
    let file = sibling(&path(&profile.root, i), suffix);
    read(&file).map_err(|e| format!("unreadable: {e}"))?
        .map(|bytes| profile.decode(i, bytes)).transpose()
}

fn available(profile: &Profile, i: usize) -> impl Iterator<Item = (String, &'static str, Option<u64>)> + '_ {
    sources(profile, i).iter().filter_map(move |&(suffix, command)| {
        let bytes = load_file(profile, i, suffix).ok()??;
        let frames = if i == SLOTS { None } else { Some(elapsed(&bytes).ok()?) };
        Some((slot(i), command, frames))
    })
}

pub(super) fn problem(profile: &Profile, i: usize, error: &str) -> String {
    let name = path(&profile.root, i);
    let name = name.file_name().unwrap().to_string_lossy();
    let commands = available(profile, i)
        .map(|(slot, command, _)| format!("{command} {slot}"))
        .collect::<Vec<_>>();
    if commands.is_empty() {
        format!("{name}: {error}. No valid recovery copy found.")
    } else {
        format!("{name}: {error}. Recovery choices: {}", commands.join(" or "))
    }
}

pub fn recovery_choices(profile: &Profile) -> Vec<(String, &'static str, Option<u64>)> {
    (0..=SLOTS).filter(|&i| load_file(profile, i, "").is_err())
        .flat_map(|i| available(profile, i)).collect()
}

/// Only call on validated internal bytes. No external JSON or Classic seal
/// should ever be interpreted as an in-memory slot.
pub(super) fn elapsed(bytes: &[u8]) -> Result<u64, String> {
    let mut saves = Saves::default();
    saves.set_slot_bytes(0, bytes);
    saves.slot(0).map(|save| save.story.play_frames).ok_or_else(|| "missing save clock".into())
}

pub fn report(profile: &Profile) -> String {
    let mut lines = Vec::new();
    for i in 0..=SLOTS {
        let file = path(&profile.root, i);
        let name = file.file_name().unwrap().to_string_lossy();
        for &(suffix, command) in std::iter::once(&("", "")).chain(sources(profile, i)) {
            let state = match load_file(profile, i, suffix) {
                Ok(None) => "missing".to_owned(),
                Err(error) => format!("invalid ({error})"),
                Ok(Some(bytes)) => {
                    let mut info = "valid".to_owned();
                    if i < SLOTS {
                        if let Ok(frames) = elapsed(&bytes) {
                            info.push_str(&format!(" play_frames={frames}"));
                        }
                    }
                    if !command.is_empty() {
                        info.push_str(&format!("  {command} {}", slot(i)));
                    }
                    info
                }
            };
            lines.push(format!("{name}{suffix}: {state}"));
        }
    }
    lines.join("\n")
}
