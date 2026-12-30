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

mod health;
#[cfg(all(test, windows))]
mod media;
pub use health::{recovery_choices, report};

#[derive(Default)]
pub struct Profile {
    pub root: PathBuf,
    pub lab: Option<crate::lab::Lab>,
}

impl Profile {
    fn decode(&self, i: usize, bytes: Vec<u8>) -> Result<Vec<u8>, String> {
        if let Some(lab) = self.lab.as_ref().filter(|_| i < SLOTS) {
            return lab.decode(&bytes);
        }
        let bytes = if i < SLOTS {
            if bytes.starts_with(wf_core::menu::save::TRILOGY) {
                return Err("Trilogy data in Classic profile".into());
            }
            crate::integrity::classic(&bytes)?.to_vec()
        } else {
            bytes
        };
        validate(i, &bytes)?;
        Ok(bytes)
    }
}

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
    #[cfg(all(test, windows))]
    let written = media::write(&mut file, path, bytes);
    #[cfg(not(all(test, windows)))]
    let written = file.write_all(bytes);
    let result = written.and_then(|_| file.sync_all());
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

fn writer_lock(path: &Path) -> io::Result<File> {
    if let Some(dir) = path.parent() {
        fs::create_dir_all(dir)?;
    }
    // Serialize the compare/backup/replace sequence across game processes.
    let lock = File::options().read(true).write(true).create(true).truncate(false)
        .open(sibling(path, ".lock"))?;
    lock.try_lock().map_err(|_| io::Error::other("another session is saving"))?;
    Ok(lock)
}

pub(crate) fn publish(path: &Path, expected: Option<&[u8]>, next: Option<&[u8]>) -> io::Result<()> {
    publish_version(path, expected, next, true)
}

fn publish_version(path: &Path, expected: Option<&[u8]>, next: Option<&[u8]>, rotate: bool) -> io::Result<()> {
    let _lock = writer_lock(path)?;
    let current = read(path)?;
    if current.as_deref() == next {
        return Ok(());
    }
    if current.as_deref() != expected {
        return Err(io::Error::other("file changed on disk, reopen the game"));
    }
    let backup = || {
        if let Some(bytes) = &current {
            if rotate {
                replace(&sibling(path, ".bak"), bytes, || Ok(()))?;
            } else {
                // Never rotate a damaged checkpoint over a good older one.
                write_new(&unique(path, "before-repair"), bytes)?;
            }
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

pub fn restore(profile: &Profile, slot: &str, checkpoint: bool) -> Result<(), String> {
    restore_from(profile, slot, if checkpoint { ".checkpoint" } else { ".bak" })
}

pub fn restore_previous(profile: &Profile, slot: &str) -> Result<(), String> {
    restore_from(profile, slot, ".checkpoint.bak")
}

fn restore_from(profile: &Profile, slot: &str, suffix: &str) -> Result<(), String> {
    let i = match slot {
        "1" => 0, "2" => 1, "3" => 2, "options" => SLOTS,
        _ => return Err("choose --restore-slot 1, 2, 3 or options".into()),
    };
    let crossing = suffix.starts_with(".checkpoint");
    if crossing && (profile.lab.is_none() || i == SLOTS) {
        return Err("checkpoint recovery requires a Trilogy slot from 1 to 3".into());
    }
    let path = path(&profile.root, i);
    let _lock = writer_lock(&path).map_err(|e| e.to_string())?;
    // The checkpoint and its backup rotate under a different lock.
    let _crossing_lock = crossing.then(|| writer_lock(&sibling(&path, ".checkpoint")))
        .transpose().map_err(|e| e.to_string())?;
    let bytes = read(&sibling(&path, suffix)).map_err(|e| e.to_string())?
        .ok_or_else(|| format!("no {suffix} file for {slot}"))?;
    profile.decode(i, bytes.clone())?;
    // Preserve an oversized, damaged original without parsing it or loading
    // it unbounded into memory. A failed archive must leave the primary intact.
    if path.try_exists().map_err(|e| e.to_string())? {
        let mut old = File::open(&path).map_err(|e| e.to_string())?;
        let length = old.metadata().map_err(|e| e.to_string())?.len();
        if length == bytes.len() as u64 && read(&path).map_err(|e| e.to_string())?.as_ref() == Some(&bytes) {
            return Ok(());
        }
        let copy = unique(&path, "before-restore");
        let mut archive = File::create_new(&copy).map_err(|e| e.to_string())?;
        let copied = io::copy(&mut old, &mut archive).and_then(|size| {
            if size != length { return Err(io::Error::other("save changed during recovery")) }
            archive.sync_all()
        });
        drop(archive);
        if let Err(e) = copied {
            let _ = fs::remove_file(copy);
            return Err(format!("could not preserve original: {e}"));
        }
    }
    replace(&path, &bytes, || Ok(())).map_err(|e| e.to_string())
}

pub fn load(profile: &Profile) -> Result<Vec<Vec<u8>>, String> {
    let mut files = Vec::new();
    let mut errors = Vec::new();
    for i in 0..=SLOTS {
        match health::load_file(profile, i, "") {
            Ok(bytes) => files.push(bytes.unwrap_or_default()),
            Err(error) => errors.push(health::problem(profile, i, &error)),
        }
    }
    if errors.is_empty() { Ok(files) } else { Err(errors.join("\n")) }
}

/// Track a completed lab crossing independently from the player's manual
/// generation. Never capture the title placeholder, fades or an active event.
#[derive(Default)]
struct Recovery {
    room: Option<(usize, i32)>,
    old: [Option<Option<Vec<u8>>>; SLOTS],
    pending: std::collections::VecDeque<(usize, Vec<u8>)>,
    recent: Option<(usize, std::time::Instant)>,
}

impl Recovery {
    fn observe(&mut self, profile: &Profile, w: &wf_core::world::World) {
        let Some(f) = &w.field else { return };
        let test = profile.lab.as_ref().is_some_and(|lab| lab.pack.id == wf_core::era_test::ID);
        let opening = wf_core::legacy::enabled(&w.data) && wf_core::eras::has(&w.story, wf_core::eras::SECOND);
        let active = if test || opening {
            wf_core::eras::has(&w.story, wf_core::eras::START)
        } else {
            f.area.world == wf_core::lab::WORLD
        };
        if !active || wf_core::menu::title::on_title(w) {
            self.room = None;
            return;
        }
        let i = w.saves.current as usize;
        if wf_core::legacy::enabled(&w.data) {
            if !wf_core::legacy::safe(&w.story) || wf_core::legacy::optional::is_guest(w) { return }
            // A connecting map has no persistent room ID. Keep the previous
            // checkpoint until the player reaches another ordinary room.
            if f.area.world == wf_core::lab::WORLD && f.area.area > 0 {
                let room = (f.area.area - 1) as usize;
                if wf_core::legacy::travel::passage(room) || wf_core::legacy::optional::is_field(room)
                    || f.journey != wf_core::legacy::Panel::Closed { return }
            }
        }
        if i >= SLOTS || f.busy || f.arrival.is_some() || wf_core::menu::active(w)
            || !matches!(f.mode, wf_core::field::Mode::Normal)
        {
            return;
        }
        // For the era test, a new checkpoint is due only on a real era
        // change. Keep it while the player walks between ordinary rooms.
        let stage = if opening {
            if f.area.world == wf_core::lab::WORLD { return }
            wf_core::legacy::third::recovery_stage(&w.story)
        } else if test { wf_core::eras::stage(&w.story) } else { f.area.area };
        let current = (i, stage);
        if self.room == Some(current) { return }
        if opening && stage < -1 && self.room.is_some() && (w.scene.depth > 0
            || !profile.lab.as_ref().is_some_and(|lab|lab.checkpoint_pad(w))) { return }
        if self.old[i].is_none() {
            self.old[i] = read(&sibling(&path(&profile.root, i), ".checkpoint")).ok();
        }
        if let Some((prior, area)) = self.room.replace(current) {
            if prior == i && area != stage {
                let mut saves = Saves::default();
                let mut snapshot = wf_core::menu::save::save_data(w, true);
                if opening && stage == -1 {
                    if (f.area.world, f.area.area) != (1, 1) { return }
                    (snapshot.x, snapshot.y) = wf_core::eras::SNAKE_WAY;
                } else if test {
                    // Held movement during the fade must not move a recovery
                    // spawn off the safe tile. Manual saves keep live positions.
                    (snapshot.x, snapshot.y) = match stage {
                        1 => wf_core::era_test::TRAINING,
                        2 => wf_core::eras::SNAKE_WAY,
                        _ => return,
                    };
                }
                saves.set(i, Some(snapshot));
                // Preserve a failed write if the player continues to the next crossing.
                self.pending.push_back((i, saves.slot_bytes(i)));
            }
        }
    }

    fn flush(&mut self, profile: &Profile) -> Result<(), String> {
        while let Some((i, bytes)) = self.pending.front() {
            let lab = profile.lab.as_ref().ok_or("wrong checkpoint profile")?;
            let next = lab.encode(bytes)?;
            self.publish_checkpoint(profile, *i, next)?;
            self.pending.pop_front();
        }
        Ok(())
    }

    fn publish_checkpoint(&mut self, profile: &Profile, i: usize, next: Vec<u8>) -> Result<(), String> {
        let lab = profile.lab.as_ref().ok_or("wrong checkpoint profile")?;
        let file = sibling(&path(&profile.root, i), ".checkpoint");
        if self.old[i].is_none() {
            self.old[i] = Some(read(&file).map_err(|e| format!("checkpoint: {e}"))?);
        }
        let old = self.old[i].as_ref().and_then(Option::as_deref);
        lab.decode(&next).map_err(|e| format!("checkpoint: {e}"))?;
        let rotate = old.is_none_or(|b| lab.decode(b).is_ok());
        publish_version(&file, old, Some(&next), rotate).map_err(|e| format!("checkpoint: {e}"))?;
        self.old[i] = Some(Some(next));
        if lab.pack.id == wf_core::era_test::ID {
            self.recent = Some((i, std::time::Instant::now()));
        }
        eprintln!("saved crossing checkpoint ({})", file.display());
        Ok(())
    }
}

pub struct Writer {
    recovery: Recovery,
    last: u32,
    files: Vec<Vec<u8>>,
    failed: Option<u32>,
}

impl Writer {
    pub fn new(app: &App) -> Self {
        let (last, files) = wf_app::launcher::saves_of(app).unwrap_or_default();
        Self { last, files, failed: None, recovery: Recovery::default() }
    }

    pub fn checkpoint_notice(&self) -> Option<usize> {
        self.recovery.recent.filter(|(_, t)| t.elapsed().as_secs() < 3).map(|(i, _)| i + 1)
    }

    fn pending(&mut self, profile: &Profile, app: &App) -> Option<u32> {
        let story = app.sim.as_any()?.downcast_ref::<wf_app::story::StorySim>()?;
        let generation = story.session.world.saves.generation;
        if profile.lab.is_some() {
            self.recovery.observe(profile, &story.session.world);
        }
        (generation != self.last || !self.recovery.pending.is_empty()).then_some(generation)
    }

    fn commit(&mut self, profile: &Profile, generation: u32, files: Vec<Vec<u8>>) -> Result<(), String> {
        if self.files.len() != SLOTS + 1 || files.len() != self.files.len() {
            return Err("unexpected save layout".into());
        }
        // Check every change before touching disk. Each rename still has an
        // independent failure mode (locked file, full volume, another game).
        // Only record successful renames so retry leaves those backups alone.
        let mut writes = Vec::new();
        for (i, bytes) in files.iter().enumerate() {
            if self.files[i] == *bytes { continue }
            if !bytes.is_empty() { validate(i, bytes)?; }
            let p = path(&profile.root, i);
            let old = &self.files[i];
            // Compare decoded snapshots, then compare the exact bytes again
            // under the file lock. A migrated slot keeps its original backup.
            let disk = read(&p).map_err(|e| e.to_string())?;
            let current = match &disk {
                Some(b) => profile.decode(i, b.clone())?,
                None if i == SLOTS => Settings::default().to_flash(),
                None => Vec::new(),
            };
            if current != *old && current != *bytes {
                return Err(format!("{} changed on disk, reopen the game", p.display()));
            }
            let encoded = if i < SLOTS && !bytes.is_empty() {
                if !old.is_empty() && health::elapsed(bytes)? < health::elapsed(old)? {
                    return Err(format!("slot {} would lose elapsed time, reopen the game", i + 1));
                }
                let encoded = match &profile.lab {
                    Some(lab) => lab.encode(bytes)?,
                    None => crate::integrity::seal(bytes),
                };
                profile.decode(i, encoded.clone())?;
                encoded
            } else {
                bytes.clone()
            };
            writes.push((i, p, disk, encoded));
        }
        for (i, p, disk, encoded) in writes {
            publish(&p, disk.as_deref(), (!encoded.is_empty()).then_some(encoded.as_slice()))
                .map_err(|e| format!("{}: {e}", p.file_name().unwrap().to_string_lossy()))?;
            self.files[i] = files[i].clone();
        }
        self.last = generation;
        self.failed = None;
        Ok(())
    }

    pub fn flush(&mut self, profile: &Profile, app: &App) -> Result<(), String> {
        let Some(generation) = self.pending(profile, app) else { return Ok(()) };
        // An unavailable crossing copy must not prevent a manual save. Also
        // attempt a pending checkpoint if the primary slot could not be saved.
        let manual = if generation == self.last { Ok(()) } else {
            self.manual(profile, app, generation)
        };
        let checkpoint = self.recovery.flush(profile);
        match (manual, checkpoint) {
            (Err(first), Err(second)) => return Err(format!("{first}\n{second}")),
            (Err(error), _) | (_, Err(error)) => return Err(error),
            _ => {}
        }
        self.failed = None;
        Ok(())
    }

    fn manual(&mut self, profile: &Profile, app: &App, generation: u32) -> Result<(), String> {
        let (_, files) = wf_app::launcher::saves_of(app).ok_or("missing story session")?;
        let sim = app.sim.as_any().and_then(|s| s.downcast_ref::<wf_app::story::StorySim>())
            .ok_or("missing story session")?;
        for (i, bytes) in files.iter().take(SLOTS).enumerate() {
            if bytes.is_empty() && sim.session.world.saves.slot(i).is_some() {
                return Err(format!("slot {} failed to serialize", i + 1));
            }
        }
        self.commit(profile, generation, files)?;
        eprintln!("saved the story slots ({})", profile.root.display());
        Ok(())
    }

    /// During play, offer immediate retry once per failed generation. A pending
    /// save is retried on exit, which requires confirmation to discard it.
    pub fn window_flush(&mut self, profile: &Profile, app: &App, leaving: bool) -> bool {
        let Some(generation) = self.pending(profile, app) else { return true };
        if !leaving && self.failed == Some(generation) { return false }
        while let Err(error) = self.flush(profile, app) {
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
