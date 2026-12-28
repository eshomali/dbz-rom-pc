#![windows_subsystem = "windows"]
// Launch the native console build in graphical mode with project-local data.
use std::{env, fs, io, path::PathBuf, process::{Command, Stdio}};
use std::os::windows::process::CommandExt;

const TRILOGY: bool = cfg!(trilogy);
const ONE: bool = cfg!(legacy_one) || TRILOGY;
const ERA_TEST: bool = cfg!(era_test);
const TRIAL: bool = cfg!(legacy_trials);
const LAB: bool = cfg!(trilogy_lab) || TRIAL || ERA_TEST || ONE;
const TITLE: &str = if TRILOGY { "Trilogy" } else if ONE { "Legacy I" } else if ERA_TEST { "Era Test" } else if TRIAL { "Legacy Trials" } else if LAB { "Trilogy Lab" } else { "Buu's Fury" };

#[link(name = "user32")]
extern "system" {
    fn MessageBoxW(hwnd: isize, text: *const u16, title: *const u16, flags: u32) -> i32;
}

fn run() -> io::Result<()> {
    let root = env::current_exe()?.parent().unwrap().to_owned();
    let mut data = root.join("userdata");
    let mut mute = false;
    if LAB {
        // An optional independent profile lets tests run the real launcher.
        let mut args = env::args_os().skip(1);
        while let Some(arg) = args.next() {
            if arg == "--data" {
                let path = args.next().filter(|s| !s.is_empty())
                    .ok_or_else(|| io::Error::other("Expected a folder after --data."))?;
                data = env::current_dir()?.join(path);
            } else if arg == "--mute" {
                mute = true;
            } else {
                return Err(io::Error::other("Import your game with the Classic launcher first."));
            }
        }
    }
    if TRILOGY && !root.join("userdata/content/legacy-two/pack.json").is_file() {
        return Err(io::Error::other("Install the Legacy II pack with wf-legacy --campaign-two first. See README.md."));
    }
    let input = root.join("input");
    let logs = if LAB { data.join("logs") } else { root.join("logs") };
    for dir in [&data, &input, &logs] {
        fs::create_dir_all(dir)?;
    }
    let log_path = logs.join(if ONE { "legacy-one.log" } else if ERA_TEST { "era-test.log" } else if TRIAL { "legacy-trials.log" } else if LAB { "trilogy-lab.log" } else { "play.log" });
    let log = fs::File::create(&log_path)?;
    let mut game = Command::new(root.join("bin/buus-fury.exe"));
    game.current_dir(&root)
        .env("WF_WINDOW", "1")
        .env_remove("WF_ROM")
        .args(["--window", "--launcher", "--data"]).arg(&data)
        .stdin(Stdio::null()).stdout(log.try_clone()?).stderr(log)
        .creation_flags(0x08000000); // CREATE_NO_WINDOW suppresses only the console.

    if LAB {
        let id = if ONE { "legacy-one" } else if ERA_TEST { "era-test" } else if TRIAL { "legacy-samples" } else { "trilogy-lab" };
        game.args(["--campaign", id, "--content"]).arg(root.join("userdata/content"));
        if mute { game.arg("--mute"); }
    } else if let Some(path) = env::args_os().nth(1) {
        game.arg(env::current_dir()?.join(PathBuf::from(path)));
    } else if !data.join("rom.gba").is_file() {
        let mut files = fs::read_dir(input)?.filter_map(Result::ok).map(|e| e.path())
            .filter(|p| p.is_file() && p.extension().is_some_and(|s| s.eq_ignore_ascii_case("gba")));
        if let (Some(only), None) = (files.next(), files.next()) {
            game.arg(only);
        }
    }
    let status = game.status()?;
    if !status.success() {
        // A missing campaign or base already opened a specific error dialog.
        if LAB && status.code() == Some(2) { std::process::exit(2); }
        return Err(io::Error::other(format!("Engine stopped with {status}. See {}.", log_path.display())));
    }
    Ok(())
}

fn main() {
    if let Err(err) = run() {
        let title: Vec<u16> = format!("{TITLE}\0").encode_utf16().collect();
        let text: Vec<u16> = format!("Unable to run {TITLE}.\n{err}\0").encode_utf16().collect();
        unsafe { MessageBoxW(0, text.as_ptr(), title.as_ptr(), 0x10); }
        std::process::exit(1);
    }
}
