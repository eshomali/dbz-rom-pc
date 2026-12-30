//! Per-mount directory index for the extracted base pack.
use std::collections::HashSet;
use std::time::Instant;
use wf_app::wf_content::{FileSource, Packs};

pub(super) struct Timer(&'static str, Option<Instant>);

impl Timer {
    pub(super) fn new(stage: &'static str) -> Self {
        Self(stage, std::env::var_os("WF_STARTUP_TIMING").map(|_| Instant::now()))
    }
}

impl Drop for Timer {
    fn drop(&mut self) {
        if let Some(start) = self.1 {
            eprintln!("startup: {} {} ms", self.0, start.elapsed().as_millis());
        }
    }
}

// A normal lookup also checks every ancestor's deletion marker, patch and
// derivation. Most of these paths do not exist. A single directory pass
// avoids thousands of failed file opens without caching the file contents.
struct Indexed {
    source: Box<dyn FileSource>,
    paths: Vec<String>,
    names: HashSet<String>,
}

impl Indexed {
    fn new(source: Box<dyn FileSource>) -> Self {
        let paths = source.list();
        let names = paths.iter().map(|path| path.to_ascii_lowercase()).collect();
        Self { source, paths, names }
    }

    fn may_exist(&self, name: &str) -> bool {
        // Let the filesystem handle non-canonical paths and Unicode case rules.
        if !name.is_ascii() || name.contains('\\') || name.starts_with("./")
            || name.contains("/./") || name.contains("//")
        {
            return true;
        }
        if name.bytes().any(|c| c.is_ascii_uppercase()) {
            self.names.contains(&name.to_ascii_lowercase())
        } else {
            self.names.contains(name)
        }
    }
}

impl FileSource for Indexed {
    fn list(&self) -> Vec<String> {
        self.paths.clone()
    }

    fn read(&self, path: &str) -> Option<Vec<u8>> {
        if self.may_exist(path) { self.source.read(path) } else { None }
    }

    fn exists(&self, path: &str) -> bool {
        self.may_exist(path) && self.source.exists(path)
    }
}

pub(super) fn index_base(packs: &mut Packs) {
    let src = &mut packs.packs[0].src;
    let base = std::mem::replace(src, Box::new(wf_app::wf_content::MemSource::default()));
    *src = Box::new(Indexed::new(base));
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicUsize, Ordering};
    use std::sync::Arc;
    use wf_app::wf_content::MemSource;

    struct Probe(Arc<AtomicUsize>);

    impl FileSource for Probe {
        fn list(&self) -> Vec<String> {
            vec!["maps/Test.json".into()]
        }

        fn read(&self, name: &str) -> Option<Vec<u8>> {
            let n = self.0.fetch_add(1, Ordering::Relaxed);
            name.eq_ignore_ascii_case("maps/test.json").then(|| vec![n as u8])
        }
    }

    #[test]
    fn missing_markers_skip_disk_but_positive_reads_stay_live() {
        let calls = Arc::new(AtomicUsize::new(0));
        let src = Indexed::new(Box::new(Probe(calls.clone())));
        assert!(!src.exists("maps.delete"));
        assert_eq!(src.read("maps/test.json.derive.json"), None);
        assert_eq!(calls.load(Ordering::Relaxed), 0);
        assert_eq!(src.read("maps/test.json"), Some(vec![0]));
        assert_eq!(src.read("maps/Test.json"), Some(vec![1]));
    }

    #[test]
    fn each_mount_preserves_derivation_patching_and_folder_deletion() {
        for value in [1, 2] {
            let mut base = MemSource::default();
            base.0.insert("pack.json".into(), b"{}".to_vec());
            base.0.insert("a.json".into(), format!(r#"{{"v":{value}}}"#).into_bytes());
            base.0.insert("b.json.derive.json".into(), br#"{"from":"a.json"}"#.to_vec());
            base.0.insert("old/data".into(), vec![42]);
            let mut overlay = MemSource::default();
            overlay.0.insert("b.patch.json".into(), br#"{"extra":true}"#.to_vec());
            overlay.0.insert("old.delete".into(), vec![]);
            let mut packs = Packs::new(vec![Box::new(base), Box::new(overlay)]).unwrap();
            index_base(&mut packs);
            let json: serde_json::Value = serde_json::from_slice(&packs.read("b.json").unwrap()).unwrap();
            assert_eq!(json, serde_json::json!({"v":value, "extra":true}));
            assert_eq!(packs.read("old/data"), None);
        }
    }
}
