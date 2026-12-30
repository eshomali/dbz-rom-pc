//! Classic importer. A process that exits between the two directory renames
//! leaves a known recovery point. Incomplete extractions are never mounted.
use std::{
    collections::BTreeMap,
    fs::{self, File},
    io::{self, Write},
    path::{Path, PathBuf},
    time::{SystemTime, UNIX_EPOCH},
};

const PREVIOUS: &str = ".base-swap-previous";

fn unique(root: &Path, name: &str) -> PathBuf {
    let stamp = SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_nanos();
    root.join(format!(".{name}-{}-{stamp}", std::process::id()))
}

// Refuse links at the boundaries owned by the importer. In particular,
// symlink_metadata on a Windows junction need not report a symbolic link.
fn exists(path: &Path) -> io::Result<bool> {
    let meta = match fs::symlink_metadata(path) {
        Ok(m) => m,
        Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(false),
        Err(e) => return Err(e),
    };
    #[cfg(windows)]
    let linked = {
        use std::os::windows::fs::MetadataExt;
        meta.file_attributes() & 0x400 != 0 // FILE_ATTRIBUTE_REPARSE_POINT
    };
    #[cfg(not(windows))]
    let linked = meta.is_symlink();
    if linked {
        return Err(io::Error::other(format!("refusing to replace a link at {}", path.display())));
    }
    Ok(true)
}

fn manifest(base: &Path) -> io::Result<serde_json::Value> {
    let path = base.join("pack.json");
    exists(&path)?;
    let bytes = crate::storage::read(&path)?.ok_or_else(|| io::Error::other(format!(
        "unrecognized folder at {}. Move it aside before importing", base.display())))?;
    let doc: serde_json::Value = serde_json::from_slice(&bytes)?;
    let source = doc["source_rom"]["sha1"].as_str().unwrap_or_default();
    if doc["id"] != "base" || !wf_rom::is_supported_sha1(source)
        || !doc["generated_by"].as_str().is_some_and(|s| s.starts_with("wf-extract "))
    {
        return Err(io::Error::other(format!("unrecognized Classic pack at {}", base.display())));
    }
    Ok(doc)
}

pub(super) fn current(base: &Path) -> bool {
    manifest(base).is_ok_and(|m| m["generated_by"] == super::EXTRACTOR && m["format_version"] == 1)
}

fn lock(root: &Path) -> io::Result<File> {
    let path = root.join(".base-import.lock");
    exists(&path)?;
    let file = File::options().create(true).truncate(false).read(true).write(true).open(path)?;
    file.try_lock().map_err(|_| io::Error::other("another session is importing Classic"))?;
    Ok(file)
}

fn restore(root: &Path) -> io::Result<()> {
    let base = root.join("base");
    let old = root.join(PREVIOUS);
    if !exists(&base)? && exists(&old)? {
        manifest(&old)?;
        fs::rename(&old, base)?;
    }
    Ok(())
}

pub(super) fn recover(root: &Path) -> io::Result<()> {
    // A normal launch needs no write access. Read-only preview packs may
    // themselves be junctions and do not participate in import recovery.
    if root.join("base").try_exists()? || !root.join(PREVIOUS).try_exists()? {
        return Ok(());
    }
    exists(root)?;
    let _lock = lock(root)?;
    restore(root)
}

// The cache is optional. Never truncate a user's existing file or follow
// a link. Publish complete bytes only, so a failed write can be retried.
pub(super) fn cache(data: &Path, bytes: &[u8]) {
    let cache = data.join("rom.gba");
    if exists(data).is_err() || exists(&cache).unwrap_or(true) || fs::create_dir_all(data).is_err() {
        return;
    }
    let temp = unique(data, "rom-import");
    let Ok(mut f) = File::create_new(&temp) else { return };
    let complete = f.write_all(bytes).and_then(|_| f.sync_all()).is_ok();
    drop(f);
    if complete {
        let _ = fs::hard_link(&temp, &cache);
    }
    let _ = fs::remove_file(temp);
}

pub(super) struct Import {
    root: PathBuf,
    _lock: File,
}

impl Import {
    pub(super) fn begin(root: &Path) -> io::Result<Self> {
        exists(root)?;
        fs::create_dir_all(root)?;
        let guard = lock(root)?;
        restore(root)?;
        let base = root.join("base");
        if exists(&base)? {
            manifest(&base)?;
        }
        Ok(Self { root: root.to_owned(), _lock: guard })
    }

    pub(super) fn publish(self, files: &BTreeMap<String, Vec<u8>>) -> io::Result<()> {
        let stage = unique(&self.root, "base-import");
        fs::create_dir(&stage)?;
        for (name, bytes) in files {
            let path = stage.join(name);
            fs::create_dir_all(path.parent().unwrap())?;
            File::create_new(&path)?.write_all(bytes)?;
        }
        if !current(&stage) {
            return Err(io::Error::other("new Classic manifest failed validation"));
        }
        self.swap(&stage)
    }

    fn swap(&self, stage: &Path) -> io::Result<()> {
        let base = self.root.join("base");
        let old = self.root.join(PREVIOUS);
        let replacing = exists(&base)?;
        if replacing {
            manifest(&base)?;
            if exists(&old)? {
                manifest(&old)?;
                fs::rename(&old, unique(&self.root, "base-previous"))?;
            }
            fs::rename(&base, &old)?;
        }
        if let Err(e) = fs::rename(stage, &base) {
            if replacing {
                fs::rename(&old, &base).map_err(|rollback| io::Error::other(format!(
                    "{e}. Cannot restore {}: {rollback}. Close other sessions and restart", old.display())))?;
            }
            return Err(e);
        }
        if replacing {
            let backup = unique(&self.root, "base-previous");
            // If the last rename fails, the previous pack is still safe.
            let kept = if fs::rename(&old, &backup).is_ok() { backup } else { old };
            eprintln!("Preserved previous Classic pack at {}", kept.display());
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Sandbox(PathBuf);

    impl Sandbox {
        fn create(tag: &str) -> Self {
            let parent = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../checks/r9/import");
            fs::create_dir_all(&parent).unwrap();
            let dir = unique(&parent.canonicalize().unwrap(), tag);
            fs::create_dir(&dir).unwrap();
            Self(dir)
        }
    }

    fn pack(marker: u8) -> BTreeMap<String, Vec<u8>> {
        let manifest = serde_json::json!({
            "id": "base", "format_version": 1, "generated_by": crate::EXTRACTOR,
            "source_rom": {"sha1": wf_rom::BUU_US_SHA1}
        });
        BTreeMap::from([
            ("pack.json".into(), serde_json::to_vec(&manifest).unwrap()),
            ("tables/marker".into(), vec![marker]),
        ])
    }

    #[test]
    fn interruption_rollback_and_competing_import() {
        let root = Sandbox::create("rollback").0;
        let base = root.join("base");
        Import::begin(&root).unwrap().publish(&pack(1)).unwrap();
        let writer = Import::begin(&root).unwrap();
        assert!(Import::begin(&root).is_err());
        assert!(writer.swap(&root.join("missing-stage")).is_err());
        assert!(current(&base));
        drop(writer);
        fs::rename(&base, root.join(PREVIOUS)).unwrap();
        recover(&root).unwrap();
        assert_eq!(fs::read(base.join("tables/marker")).unwrap(), [1]);
        assert!(Import::begin(&root).unwrap().publish(&BTreeMap::new()).is_err());
        assert!(current(&base));
        // Simulate termination after the swap, before archiving the previous pack.
        fs::rename(&base, root.join(PREVIOUS)).unwrap();
        fs::create_dir(&base).unwrap();
        fs::write(base.join("pack.json"), &pack(2)["pack.json"]).unwrap();
        recover(&root).unwrap();
        assert!(root.join(PREVIOUS).exists());
        Import::begin(&root).unwrap().publish(&pack(3)).unwrap();
        assert_eq!(fs::read(base.join("tables/marker")).unwrap(), [3]);
        assert_eq!(fs::read_dir(&root).unwrap().flatten().filter(|item|
            item.file_name().to_string_lossy().starts_with(".base-previous-")).count(), 2);
    }

    #[test]
    fn unknown_folders_and_existing_cache_survive() {
        let root = Sandbox::create("unknown").0;
        fs::create_dir(root.join("base")).unwrap();
        fs::write(root.join("base/user-data"), b"untouched").unwrap();
        assert!(Import::begin(&root).is_err());
        assert_eq!(fs::read(root.join("base/user-data")).unwrap(), b"untouched");
        cache(&root, b"first");
        cache(&root, b"second");
        assert_eq!(fs::read(root.join("rom.gba")).unwrap(), b"first");
    }
}
