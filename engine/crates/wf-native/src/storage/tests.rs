use super::*;
use wf_core::{menu::save::SaveData, story::Story};

struct Temp(Profile);

impl Temp {
    fn new() -> Self {
        let dir = unique(&std::env::temp_dir().join("wf-slot-tests"), "dir");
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
    let mut saves = Saves::default();
    saves.set(0, Some(SaveData {
        story: Story::default(), world: 1, area: 10, variant: 0, x, y: 120, flag: true,
    }));
    saves.slot_bytes(0)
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
    let mut writer = Writer { last: 7, files: load(&dir.0).unwrap(), failed: None, recovery: Recovery::default() };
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
