//! Validated, per-file replacement for native saves. The previous complete
//! generation stays readable until the final rename, including on Windows.
use std::fs::{self, File, OpenOptions};
use std::io::{self, Read, Write};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};

use wf_app::{launcher::SLOTS, App};
use wf_core::menu::{options::Settings, save::Saves};

static SERIAL: AtomicU64 = AtomicU64::new(0);
const MAX_SIZE: u64 = 4 * 1024 * 1024;

fn path(root: &Path, i: usize) -> PathBuf {
    root.join(if i == SLOTS { "options.sav".into() } else { format!("slot{}.sav", i + 1) })
}

pub(crate) fn read(path: &Path) -> io::Result<Option<Vec<u8>>> {
    let file = match File::open(path) {
        Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(None),
        other => other?,
    };
    let mut bytes = Vec::new();
    file.take(MAX_SIZE + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAX_SIZE {
        return Err(io::Error::new(io::ErrorKind::InvalidData, "oversized save"));
    }
    Ok(Some(bytes))
}

pub(crate) fn validate(i: usize, bytes: &[u8]) -> Result<(), String> {
    if i == SLOTS {
        return match Settings::from_flash(bytes) {
            Some(_) if bytes.len() == 8 => Ok(()),
            _ => Err("invalid options".into()),
        };
    }
    let mut saves = Saves::default();
    saves.set_slot_bytes(i, bytes);
    let Some(s) = saves.slot(i) else { return Err("invalid save data".into()) };
    if s.story.chars.get(s.story.current as usize).is_none() || saves.slot_bytes(i) != bytes {
        return Err("incomplete or unsupported save".into());
    }
    Ok(())
}

fn sibling(path: &Path, suffix: &str) -> PathBuf {
    let mut s = path.as_os_str().to_owned();
    s.push(suffix);
    PathBuf::from(s)
}

fn unique(path: &Path, suffix: &str) -> PathBuf {
    let serial = SERIAL.fetch_add(1, Ordering::Relaxed);
    sibling(path, &format!(".{suffix}-{}-{serial}", std::process::id()))
}

fn write_new(path: &Path, bytes: &[u8]) -> io::Result<()> {
    let mut file = OpenOptions::new().write(true).create_new(true).open(path)?;
    let result = file.write_all(bytes).and_then(|_| file.sync_all());
    drop(file);
    if result.is_err() {
        let _ = fs::remove_file(path);
    }
    result
}

// Only temporary files created by this operation are eligible for cleanup.
fn replace(path: &Path, bytes: &[u8], before_publish: impl FnOnce() -> io::Result<()>) -> io::Result<()> {
    let tmp = unique(path, "tmp");
    write_new(&tmp, bytes)?;
    let result = (|| {
        if read(&tmp)?.as_deref() != Some(bytes) {
            return Err(io::Error::other("temporary save did not verify"));
        }
        before_publish()?;
        fs::rename(&tmp, path)
    })();
    if result.is_err() {
        let _ = fs::remove_file(&tmp);
    }
    result
}

pub(crate) fn publish(path: &Path, expected: Option<&[u8]>, next: Option<&[u8]>) -> io::Result<()> {
    if let Some(dir) = path.parent() {
        fs::create_dir_all(dir)?;
    }
    // Serialize the compare/backup/replace sequence across game processes.
    let lock = File::options().read(true).write(true).create(true).truncate(false)
        .open(sibling(path, ".lock"))?;
    lock.try_lock().map_err(|_| io::Error::other("another session is saving"))?;
    let current = read(path)?;
    if current.as_deref() == next {
        return Ok(());
    }
    if current.as_deref() != expected {
        return Err(io::Error::other("file changed on disk, reopen the game"));
    }
    let backup = || {
        if let Some(bytes) = &current {
            replace(&sibling(path, ".bak"), bytes, || Ok(()))?;
        }
        Ok(())
    };
    match next {
        Some(bytes) => replace(path, bytes, backup),
        None => {
            backup()?;
            fs::remove_file(path)
        }
    }
}

pub fn restore(root: &Path, slot: &str) -> Result<(), String> {
    let i = match slot {
        "1" => 0, "2" => 1, "3" => 2, "options" => SLOTS,
        _ => return Err("choose --restore-slot 1, 2, 3 or options".into()),
    };
    let path = path(root, i);
    let lock = File::options().read(true).write(true).create(true).truncate(false)
        .open(sibling(&path, ".lock")).map_err(|e| e.to_string())?;
    lock.try_lock().map_err(|_| "another session is saving")?;
    let bytes = read(&sibling(&path, ".bak")).map_err(|e| e.to_string())?.ok_or("no backup")?;
    validate(i, &bytes)?;
    if let Some(old) = read(&path).map_err(|e| e.to_string())? {
        if old == bytes { return Ok(()) }
        write_new(&unique(&path, "before-restore"), &old).map_err(|e| e.to_string())?;
    }
    replace(&path, &bytes, || Ok(())).map_err(|e| e.to_string())
}

pub fn load(root: &Path) -> Result<Vec<Vec<u8>>, String> {
    (0..=SLOTS).map(|i| {
        let p = path(root, i);
        let name = p.file_name().unwrap().to_string_lossy();
        let Some(bytes) = read(&p).map_err(|e| format!("{name} unreadable: {e}"))? else {
            return Ok(Vec::new());
        };
        validate(i, &bytes).map_err(|e| format!("{name}: {e}. Check the backup."))?;
        Ok(bytes)
    }).collect()
}

pub struct Writer {
    last: u32,
    files: Vec<Vec<u8>>,
    failed: Option<u32>,
}

impl Writer {
    pub fn new(app: &App) -> Self {
        let (last, files) = wf_app::launcher::saves_of(app).unwrap_or_default();
        Self { last, files, failed: None }
    }

    fn pending(&self, app: &App) -> Option<u32> {
        let story = app.sim.as_any()?.downcast_ref::<wf_app::story::StorySim>()?;
        let generation = story.session.world.saves.generation;
        (generation != self.last).then_some(generation)
    }

    fn commit(&mut self, root: &Path, generation: u32, files: Vec<Vec<u8>>) -> Result<(), String> {
        if self.files.len() != SLOTS + 1 || files.len() != self.files.len() {
            return Err("unexpected save layout".into());
        }
        for (i, bytes) in files.iter().enumerate() {
            if self.files[i] == *bytes { continue }
            if !bytes.is_empty() { validate(i, bytes)?; }
            let p = path(root, i);
            let old = &self.files[i];
            // Options have an in-memory default before their first disk write.
            let absent = i == SLOTS && read(&p).map_err(|e| e.to_string())?.is_none();
            let expected = (!old.is_empty() && !absent).then_some(old.as_slice());
            publish(&p, expected, (!bytes.is_empty()).then_some(bytes.as_slice()))
                .map_err(|e| format!("{}: {e}", p.file_name().unwrap().to_string_lossy()))?;
            self.files[i] = bytes.clone();
        }
        self.last = generation;
        self.failed = None;
        Ok(())
    }

    pub fn flush(&mut self, root: &Path, app: &App) -> Result<(), String> {
        let Some(generation) = self.pending(app) else { return Ok(()) };
        let (_, files) = wf_app::launcher::saves_of(app).ok_or("missing story session")?;
        let sim = app.sim.as_any().and_then(|s| s.downcast_ref::<wf_app::story::StorySim>())
            .ok_or("missing story session")?;
        for (i, bytes) in files.iter().take(SLOTS).enumerate() {
            if bytes.is_empty() && sim.session.world.saves.slot(i).is_some() {
                return Err(format!("slot {} failed to serialize", i + 1));
            }
        }
        self.commit(root, generation, files)?;
        eprintln!("saved the story slots ({})", root.display());
        Ok(())
    }

    /// During play, offer immediate retry once per failed generation. A pending
    /// save is retried on exit, which requires confirmation to discard it.
    pub fn window_flush(&mut self, root: &Path, app: &App, leaving: bool) -> bool {
        let Some(generation) = self.pending(app) else { return true };
        if !leaving && self.failed == Some(generation) { return false }
        while let Err(error) = self.flush(root, app) {
            self.failed = Some(generation);
            eprintln!("Save failed: {error}");
            let prompt = if leaving {
                "Leave without saving? Choose No to return to the game."
            } else {
                "Retry now? Choose No to continue and retry on the next save or exit."
            };
            let yes = rfd::MessageDialog::new().set_level(rfd::MessageLevel::Error)
                .set_title("Progress could not be saved")
                .set_description(format!("{error}\n\n{prompt}"))
                .set_buttons(rfd::MessageButtons::YesNo).show() == rfd::MessageDialogResult::Yes;
            if leaving { return yes }
            if !yes { return false }
        }
        true
    }
}

#[cfg(test)]
mod tests;
