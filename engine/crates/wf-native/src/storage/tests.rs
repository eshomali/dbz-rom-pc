use super::*;
use wf_core::{menu::save::SaveData, story::Story};

struct Temp(Profile);

impl Temp {
    fn new() -> Self {
        let checks = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../checks/r8/storage");
        fs::create_dir_all(&checks).unwrap();
        let dir = unique(&checks.canonicalize().unwrap().join("slots"), "dir");
        fs::create_dir(&dir).unwrap();
        Self(Profile { root: dir, lab: None })
    }
}

impl Drop for Temp {
    fn drop(&mut self) {
        // Each test owns exactly the directory it created above.
        let _ = fs::remove_dir_all(&self.0.root);
    }
}

fn slot(x: i32) -> Vec<u8> {
    timed(x, 0)
}

fn timed(x: i32, play_frames: u64) -> Vec<u8> {
    let mut saves = Saves::default();
    saves.set(0, Some(SaveData {
        story: Story { play_frames, ..Story::default() },
        world: 1, area: 10, variant: 0, x, y: 120, flag: true,
    }));
    saves.slot_bytes(0)
}

fn writer(profile: &Profile) -> Writer {
    Writer {
        last: 7,
        files: load(profile).unwrap(),
        failed: None,
        recovery: Recovery::default(),
    }
}

#[test]
fn missing_is_empty_but_invalid_is_never_empty() {
    let dir = Temp::new();
    let file = path(&dir.0.root, 0);
    assert!(load(&dir.0).unwrap().iter().all(Vec::is_empty));
    let mut trailing = slot(8);
    trailing.push(0);
    for invalid in [vec![], vec![1, 2, 3], trailing] {
        fs::write(&file, &invalid).unwrap();
        assert!(load(&dir.0).unwrap_err().contains("slot1.sav"));
        assert_eq!(fs::read(&file).unwrap(), invalid);
    }
    fs::remove_file(&file).unwrap();
    fs::create_dir(&file).unwrap();
    assert!(load(&dir.0).unwrap_err().contains("unreadable"));
}

#[test]
fn replace_delete_and_restore_preserve_bytes() {
    let dir = Temp::new();
    let file = path(&dir.0.root, 0);
    let (a, b) = (slot(1), slot(2));
    publish(&file, None, Some(&a)).unwrap();
    publish(&file, Some(&a), Some(&b)).unwrap();
    assert_eq!(fs::read(sibling(&file, ".bak")).unwrap(), a);
    fs::write(&file, b"damaged").unwrap();
    restore(&dir.0, "1", false).unwrap();
    assert_eq!(load(&dir.0).unwrap()[0], a);
    assert!(fs::read_dir(&dir.0.root).unwrap().flatten()
        .any(|f| f.file_name().to_string_lossy().contains(".before-restore-")
            && fs::read(f.path()).unwrap() == b"damaged"));
    publish(&file, Some(&a), None).unwrap();
    assert!(!file.exists());
    restore(&dir.0, "1", false).unwrap();
    assert_eq!(fs::read(&file).unwrap(), a);
    fs::write(sibling(&file, ".bak"), b"bad").unwrap();
    assert!(restore(&dir.0, "1", false).is_err());
    assert_eq!(fs::read(&file).unwrap(), a);
    assert!(restore(&dir.0, "../1", false).is_err());
}

#[test]
fn interrupted_replacement_and_orphaned_temps_leave_old_slot() {
    let dir = Temp::new();
    let file = path(&dir.0.root, 0);
    fs::write(&file, slot(1)).unwrap();
    for error in [io::ErrorKind::StorageFull, io::ErrorKind::PermissionDenied] {
        let err = replace(&file, &slot(2), || Err(io::Error::from(error))).unwrap_err();
        assert_eq!(err.kind(), error);
        assert_eq!(load(&dir.0).unwrap()[0], slot(1));
    }
    fs::write(sibling(&file, ".tmp-abandoned"), b"partial").unwrap();
    assert_eq!(load(&dir.0).unwrap()[0], slot(1));
}

#[test]
fn failed_generation_can_retry_without_rotating_an_unchanged_slot() {
    let dir = Temp::new();
    let other = path(&dir.0.root, 1);
    let mut writer = writer(&dir.0);
    let mut next = writer.files.clone();
    next[0] = slot(11);
    next[1] = slot(22);
    let lock = File::create(sibling(&other, ".lock")).unwrap();
    lock.try_lock().unwrap();
    assert!(writer.commit(&dir.0, 8, next.clone()).is_err());
    assert_eq!(writer.last, 7);
    assert_eq!(load(&dir.0).unwrap()[0], next[0]);
    drop(lock);
    writer.commit(&dir.0, 8, next.clone()).unwrap();
    assert_eq!(writer.last, 8);
    assert_eq!(load(&dir.0).unwrap(), next);
    assert!(!sibling(&path(&dir.0.root, 0), ".bak").exists());
}

#[test]
fn externally_changed_slot_is_not_clobbered() {
    let dir = Temp::new();
    let file = path(&dir.0.root, 0);
    fs::write(&file, slot(3)).unwrap();
    assert!(publish(&file, Some(&slot(1)), Some(&slot(2))).is_err());
    assert!(publish(&file, None, Some(&slot(2))).is_err());
    assert!(publish(&file, Some(&slot(1)), None).is_err());
    assert_eq!(fs::read(&file).unwrap(), slot(3));
}

#[test]
fn option_checksum_is_checked() {
    let dir = Temp::new();
    let file = path(&dir.0.root, SLOTS);
    let mut opts = Settings::default().to_flash();
    fs::write(&file, &opts).unwrap();
    assert!(load(&dir.0).is_ok());
    opts[4] ^= 0x80;
    fs::write(&file, &opts).unwrap();
    assert!(load(&dir.0).unwrap_err().contains("options.sav"));
}

#[test]
fn health_checks_every_copy_without_repairing_or_reviving_an_erased_slot() {
    let dir = Temp::new();
    let p = &dir.0;
    let first = path(&p.root, 0);
    let second = path(&p.root, 1);
    let third = path(&p.root, 2);
    let opts = path(&p.root, SLOTS);
    fs::write(&first, b"short").unwrap();
    fs::write(sibling(&first, ".bak"), timed(11, 121)).unwrap();
    fs::write(&second, timed(22, 812)).unwrap();
    fs::write(sibling(&second, ".bak"), b"damaged backup").unwrap();
    fs::write(sibling(&third, ".bak"), slot(33)).unwrap();
    fs::write(&opts, b"bad options").unwrap();
    fs::write(sibling(&opts, ".bak"), Settings::default().to_flash()).unwrap();
    let info = report(p);
    for column in [
        "slot1.sav: invalid", "slot1.sav.bak: valid play_frames=121",
        "slot2.sav: valid play_frames=812", "slot2.sav.bak: invalid",
        "slot3.sav: missing", "options.sav: invalid", "--restore-slot options",
    ] {
        assert!(info.contains(column), "{info}");
    }
    assert!(!info.contains("checkpoint"));
    assert_eq!(recovery_choices(p), vec![
        ("1".to_owned(), "--restore-slot", Some(121)), ("options".to_owned(), "--restore-slot", None),
    ]);
    let error = load(p).unwrap_err();
    assert!(error.contains("--restore-slot 1") && error.contains("--restore-slot options"));
    assert_eq!(fs::read(&first).unwrap(), b"short");
    assert!(!sibling(&first, ".lock").exists());
    assert!(restore_previous(p, "1").is_err());
    assert!(restore(p, "2", false).is_err());
    assert_eq!(fs::read(&second).unwrap(), timed(22, 812));
    restore(p, "1", false).unwrap();
    restore(p, "options", false).unwrap();
    assert!(recovery_choices(p).is_empty());
    let loaded = load(p).unwrap();
    assert_eq!(loaded[0], timed(11, 121));
    assert_eq!(loaded[1], timed(22, 812));
    assert!(loaded[2].is_empty());
}

#[test]
fn stale_clock_and_conflicting_sibling_are_caught_before_publishing() {
    let dir = Temp::new();
    let p = &dir.0;
    let first = path(&p.root, 0);
    let second = path(&p.root, 1);
    let third = path(&p.root, 2);
    fs::write(&first, timed(1, 210)).unwrap();
    fs::write(&second, timed(2, 500)).unwrap();
    fs::write(&third, timed(3, 80)).unwrap();
    let mut w = writer(p);
    let mut next = w.files.clone();
    next[0] = timed(11, 211);
    next[1] = timed(22, 499);
    assert!(w.commit(p, 8, next.clone()).unwrap_err().contains("elapsed time"));
    assert_eq!(fs::read(&first).unwrap(), timed(1, 210));
    assert_eq!(fs::read(&second).unwrap(), timed(2, 500));
    next[1] = timed(22, 501);
    fs::write(&second, timed(23, 502)).unwrap();
    assert!(w.commit(p, 8, next.clone()).unwrap_err().contains("changed on disk"));
    assert_eq!(w.last, 7);
    assert_eq!(fs::read(&first).unwrap(), timed(1, 210));
    next[1] = w.files[1].clone(); // Save slot one only. Slot two belongs to the other session.
    w.commit(p, 9, next.clone()).unwrap();
    assert_eq!(fs::read(&first).unwrap(), crate::integrity::seal(&next[0]));
    assert_eq!(fs::read(sibling(&first, ".bak")).unwrap(), timed(1, 210));
    assert_eq!(load(p).unwrap()[0], next[0]);
    assert_eq!(fs::read(&second).unwrap(), timed(23, 502));
    assert_eq!(fs::read(&third).unwrap(), timed(3, 80));
    assert!(!sibling(&second, ".bak").exists());
    assert!(!sibling(&third, ".bak").exists());
}

#[test]
fn interrupted_multi_file_retry_keeps_different_generation_backups() {
    let dir = Temp::new();
    let p = &dir.0;
    let first = path(&p.root, 0);
    let second = path(&p.root, 1);
    let third = path(&p.root, 2);
    fs::write(&first, timed(1, 100)).unwrap();
    fs::write(&second, timed(2, 200)).unwrap();
    fs::write(&third, timed(3, 300)).unwrap();
    let mut w = writer(p);
    let mut next = w.files.clone();
    next[0] = timed(11, 110);
    next[1] = timed(22, 210);
    let lock = writer_lock(&second).unwrap();
    assert!(w.commit(p, 8, next.clone()).is_err());
    let mixed = load(p).unwrap();
    assert_eq!(mixed[0], next[0]);
    assert_eq!(mixed[1], timed(2, 200));
    assert_eq!(fs::read(sibling(&first, ".bak")).unwrap(), timed(1, 100));
    drop(lock);
    w.commit(p, 8, next.clone()).unwrap();
    assert_eq!(load(p).unwrap(), next);
    assert_eq!(fs::read(sibling(&first, ".bak")).unwrap(), timed(1, 100));
    assert_eq!(fs::read(sibling(&second, ".bak")).unwrap(), timed(2, 200));
    assert_eq!(fs::read(&third).unwrap(), timed(3, 300));
}

#[test]
fn damaged_checkpoint_is_preserved_without_rotating_over_good_backup() {
    let dir = Temp::new();
    let file = sibling(&path(&dir.0.root, 0), ".checkpoint");
    fs::write(&file, b"damaged").unwrap();
    fs::write(sibling(&file, ".bak"), b"good older checkpoint").unwrap();
    publish_version(&file, Some(b"damaged"), Some(b"new checkpoint"), false).unwrap();
    assert_eq!(fs::read(&file).unwrap(), b"new checkpoint");
    assert_eq!(fs::read(sibling(&file, ".bak")).unwrap(), b"good older checkpoint");
    assert!(fs::read_dir(&dir.0.root).unwrap().flatten()
        .any(|f| f.file_name().to_string_lossy().contains(".before-repair-")
            && fs::read(f.path()).unwrap() == b"damaged"));
}

#[test]
fn oversized_primary_is_recoverable_without_truncating_the_original() {
    let dir = Temp::new();
    let file = path(&dir.0.root, 0);
    let old = vec![42; MAX_SIZE as usize + 1];
    fs::write(&file, &old).unwrap();
    fs::write(sibling(&file, ".bak"), slot(2)).unwrap();
    assert!(load(&dir.0).unwrap_err().contains("oversized"));
    restore(&dir.0, "1", false).unwrap();
    assert_eq!(fs::read(&file).unwrap(), slot(2));
    assert!(fs::read_dir(&dir.0.root).unwrap().flatten()
        .any(|f| f.file_name().to_string_lossy().contains(".before-restore-")
            && fs::read(f.path()).unwrap() == old));
}

#[cfg(windows)]
#[test]
fn windows_sharing_violation_preserves_original() {
    use std::os::windows::fs::OpenOptionsExt;
    let dir = Temp::new();
    let file = path(&dir.0.root, 0);
    fs::write(&file, slot(3)).unwrap();
    // Share read access but deny delete/replace.
    let held = File::options().read(true).share_mode(1).open(&file).unwrap();
    assert!(publish(&file, Some(&slot(3)), Some(&slot(4))).is_err());
    drop(held);
    assert_eq!(fs::read(&file).unwrap(), slot(3));
    publish(&file, Some(&slot(3)), Some(&slot(4))).unwrap();
}
