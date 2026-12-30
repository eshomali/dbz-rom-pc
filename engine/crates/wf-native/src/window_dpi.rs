//! Exercise winit's actual per-window DPI notification path on a private
//! desktop. This does not change a display setting or emulate monitor hardware.
use super::*;
use winit::{
    dpi::LogicalSize,
    platform::{pump_events::EventLoopExtPumpEvents, windows::EventLoopBuilderExtWindows},
    raw_window_handle::{HasWindowHandle, RawWindowHandle},
};

#[link(name = "user32")]
extern "system" {
    fn SendMessageW(hwnd: isize, msg: u32, wparam: usize, lparam: isize) -> isize;
}

fn pump(el: &mut EventLoop<()>, shell: &mut Shell) {
    let before = Instant::now();
    while before.elapsed() < Duration::from_millis(250) {
        el.pump_app_events(Some(Duration::from_millis(12)), shell);
    }
}

#[test]
#[ignore = "requires imported Classic content and an isolated desktop, use tests/r9_windows.py --dpi"]
fn win32_scale_changes() {
    let profile = PathBuf::from(std::env::var_os("WF_R9_DESKTOP").unwrap()).join("dpi");
    std::fs::create_dir(&profile).unwrap();
    let mut args = default_args(profile);
    args.content = std::env::var_os("WF_R9_CONTENT").unwrap().into();
    args.cli_mode = true;
    args.story = Some("1-10".into());
    args.headless = false;
    args.mute = true;
    args.no_mods = true;
    lab::configure(&mut args).unwrap();
    let mut shell = Shell {
        input: window_input::Gate::default(),
        metrics: window_metrics::Metrics::new(),
        phase: Phase::NeedRom(None),
        window: None,
        surface: None,
        last: Instant::now(),
        ui: Vec::new(),
        args,
        quit: false,
        mouse_at: (0.0, 0.0),
    };
    shell.start();
    assert!(matches!(shell.phase, Phase::Ready(_)), "Failed to enter the Classic field");
    let mut el = EventLoop::builder().with_any_thread(true).build().unwrap();
    pump(&mut el, &mut shell);
    let window = shell.window.clone().unwrap();
    let RawWindowHandle::Win32(handle) = window.window_handle().unwrap().as_raw() else { panic!() };
    for (w, h, wide) in [(480, 320, false), (640, 360, true)] {
        let Phase::Ready(r) = &mut shell.phase else { panic!() };
        r.app.mode = if wide { ViewMode::Pc { zoom: 0 } } else { ViewMode::Gba { scale: 0 } };
        let _ = window.request_inner_size(LogicalSize::new(w, h));
        pump(&mut el, &mut shell);
        for dpi in [96usize, 120, 144, 192, 96] {
            let factor = dpi as f64 / 96.0;
            let (ww, wh) = ((w as f64 * factor) as u32, (h as f64 * factor) as u32);
            let rect = [20i32, 20, 20 + ww as i32, 20 + wh as i32];
            // SAFETY: synchronous WM_DPICHANGED on our own thread and
            // live HWND. Four LONGs have the layout of the suggested RECT.
            unsafe {
                SendMessageW(handle.hwnd.get(), 0x02e0, dpi | (dpi << 16), rect.as_ptr() as isize);
            }
            pump(&mut el, &mut shell);
            let Phase::Ready(r) = &shell.phase else { panic!() };
            let (x, y, z) = r.fit;
            println!("DPI {dpi} wide {wide} client {:?} view {x}x{y} @{z}", r.shown);
            assert_eq!(window.scale_factor(), factor);
            assert_eq!(r.shown, (ww, wh));
            assert!(x >= 240 && y >= 160 && z >= 1 && x*z <= ww && y*z <= wh);
            if wide {
                assert!(ww - x*z < z && wh - y*z < z);
            } else {
                assert_eq!((x, y, z), (240, 160, (ww / 240).min(wh / 160)));
            }
        }
    }
}
