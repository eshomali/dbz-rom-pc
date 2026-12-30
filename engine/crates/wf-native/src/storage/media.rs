//! Windows-only partial writes in the ignored native gameplay test.
use super::*;
use crate::{default_args, lab, load_packs, make_app};
use std::cell::Cell;

thread_local! {
    static TARGET: Cell<Option<&'static str>> = const { Cell::new(None) };
}

pub(super) fn write(file: &mut File, path: &Path, bytes: &[u8]) -> io::Result<()> {
    let Some(prefix) = TARGET.get() else {
        return file.write_all(bytes);
    };
    if !path
        .file_name()
        .unwrap()
        .to_string_lossy()
        .starts_with(prefix)
    {
        return file.write_all(bytes);
    }
    TARGET.set(None);
    let half = bytes.len() / 2;
    assert!(half > 0);
    file.write_all(&bytes[..half])?;
    file.sync_all()?;
    assert_eq!(file.metadata()?.len(), half as u64);
    // Inject ERROR_DISK_FULL without consuming the free space on a host volume.
    Err(io::Error::from_raw_os_error(112))
}

#[test]
#[ignore = "run tests/r8_media.py with disposable controller-earned profiles"]
fn gameplay_disk_full() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../..")
        .canonicalize()
        .unwrap();
    let base = PathBuf::from(std::env::var_os("WF_R8_MEDIA").unwrap())
        .canonicalize()
        .unwrap();
    assert!(base.starts_with(root.join("checks/r8close/media")));
    for (case, name, prefixes) in [
        (
            "manual",
            "slot1.sav",
            ["slot1.sav.tmp-", "slot1.sav.bak.tmp-"],
        ),
        (
            "crossing",
            "slot1.sav.checkpoint",
            ["slot1.sav.checkpoint.tmp-", "slot1.sav.checkpoint.bak.tmp-"],
        ),
    ] {
        let dir = base.join(case);
        let mut a = default_args(dir.clone());
        a.no_mods = true;
        a.content = root.join("userdata/content");
        a.campaign = wf_core::legacy::ID.into();
        a.story_launch = Some(Some(0));
        lab::configure(&mut a).unwrap();
        assert!(a.profile.root.canonicalize().unwrap().starts_with(&base));
        let mut app = make_app(&a, load_packs(&a).unwrap()).unwrap();
        let mut writer = Writer::new(&app);
        let primary = a.profile.root.join(name);
        let backup = sibling(&primary, ".bak");
        let before = fs::read(&primary).unwrap();
        let older = fs::read(&backup).unwrap();
        assert_ne!(before, older);
        let mut failures = 0;
        TARGET.set(Some(prefixes[0]));
        let inputs = fs::read_to_string(dir.join("inputs.txt")).unwrap();
        for pair in inputs.split_whitespace() {
            let (mask, count) = pair.split_once(',').unwrap();
            let mask = mask.parse::<u16>().unwrap();
            for _ in 0..count.parse::<usize>().unwrap() {
                app.sim.step(&[mask], &mut Vec::new());
                while let Err(error) = writer.flush(&a.profile, &app) {
                    assert!(error.contains("os error 112"), "{error}");
                    assert!(TARGET.get().is_none() && failures < 2);
                    assert_eq!(fs::read(&primary).unwrap(), before);
                    assert_eq!(fs::read(&backup).unwrap(), older);
                    assert!(fs::read_dir(&a.profile.root)
                        .unwrap()
                        .all(|f| { !f.unwrap().file_name().to_string_lossy().contains(".tmp-") }));
                    assert!(writer.pending(&a.profile, &app).is_some());
                    failures += 1;
                    TARGET.set(prefixes.get(failures).copied());
                }
                assert!(writer.pending(&a.profile, &app).is_none());
            }
        }
        assert_eq!(failures, 2);
        assert_ne!(fs::read(&primary).unwrap(), before);
        assert_eq!(fs::read(&backup).unwrap(), before);
        println!("PASS {case} partial writes, Windows 112 twice and same-frame retry");
    }
}
