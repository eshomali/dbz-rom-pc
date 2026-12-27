#![windows_subsystem = "windows"]
// Launch the native console build in graphical mode with project-local data.
use std::{env, fs, io, path::PathBuf, process::{Command, Stdio}};
use std::os::windows::process::CommandExt;

#[link(name = "user32")]
extern "system" {
    fn MessageBoxW(hwnd: isize, text: *const u16, title: *const u16, flags: u32) -> i32;
}

fn run() -> io::Result<()> {
    let root = env::current_exe()?.parent().unwrap().to_owned();
    let data = root.join("userdata");
    let input = root.join("input");
    let logs = root.join("logs");
    for dir in [&data, &input, &logs] {
        fs::create_dir_all(dir)?;
    }
    let log = fs::File::create(logs.join("play.log"))?;
    let mut game = Command::new(root.join("bin/buus-fury.exe"));
    game.current_dir(&root)
        .env("WF_WINDOW", "1")
        .env_remove("WF_ROM")
        .args(["--window", "--launcher", "--data"]).arg(&data)
        .stdin(Stdio::null()).stdout(log.try_clone()?).stderr(log)
        .creation_flags(0x08000000); // CREATE_NO_WINDOW suppresses only the console.

    if let Some(path) = env::args_os().nth(1) {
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
        return Err(io::Error::other(format!("Engine stopped with {status}. See logs\\play.log.")));
    }
    Ok(())
}

fn main() {
    if let Err(err) = run() {
        let title: Vec<u16> = "Buu's Fury\0".encode_utf16().collect();
        let text: Vec<u16> = format!("Unable to run Buu's Fury.\n{err}\0").encode_utf16().collect();
        unsafe { MessageBoxW(0, text.as_ptr(), title.as_ptr(), 0x10); }
        std::process::exit(1);
    }
}
