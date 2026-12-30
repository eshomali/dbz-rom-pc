//! Opt-in timings on stderr for local window tests. No paths, keys, audio
//! samples or save data. One row per successful software presentation.
use super::Running;
use std::sync::atomic::{AtomicU64, Ordering::Relaxed};
use std::time::Instant;

static CALLBACKS: AtomicU64 = AtomicU64::new(0);
static GAP_US: AtomicU64 = AtomicU64::new(0);

fn enabled() -> bool {
    std::env::var_os("WF_WINDOW_METRICS").is_some_and(|v| v == "1")
}

pub(super) fn audio_clock() -> impl FnMut() {
    let mut last = None::<Instant>;
    let measuring = enabled();
    move || {
        if measuring {
            if let Some(t) = last.replace(Instant::now()) {
                GAP_US.fetch_max(t.elapsed().as_micros() as u64, Relaxed);
            }
            CALLBACKS.fetch_add(1, Relaxed);
        }
    }
}

pub(super) struct Metrics {
    start: Option<Instant>,
    key: Option<Instant>,
}

impl Metrics {
    pub fn new() -> Self {
        Self { start: enabled().then(Instant::now), key: None }
    }

    pub fn key(&mut self) {
        if self.start.is_some() {
            self.key = Some(Instant::now());
        }
    }

    pub fn present(&mut self, r: &Running, blurred: bool, full: bool, dpi: f64) {
        let Some(start) = self.start else { return };
        let key_us = self.key.take().map_or(0, |t| t.elapsed().as_micros());
        let (w, h, scale) = r.fit;
        let (width, height) = r.shown;
        let pads = r.gilrs.as_ref().map_or(0, |g| g.gamepads().count());
        let buttons = if r.app.inputs.first().copied().unwrap_or_default() == 0 { 0 } else { 1 };
        eprintln!(
            "WF_PRESENT {} {} {width} {height} {w} {h} {scale} {dpi} {} {} {} {} {pads} {buttons} {key_us} {} {}",
            start.elapsed().as_micros(), r.app.sim.frame(), full as u8, blurred as u8,
            r.app.paused as u8, r.ctl.sys.open as u8, CALLBACKS.load(Relaxed), GAP_US.swap(0, Relaxed)
        );
    }

    pub fn enabled(&self) -> bool {
        self.start.is_some()
    }
}
