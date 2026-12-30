//! Opt-in timings on stderr for local window tests. No paths, keys, audio
//! samples or save data. One row per successful software presentation.
use super::Running;
use std::io::Write;
use std::sync::atomic::{AtomicU64, Ordering::Relaxed};
use std::sync::mpsc::{self, Receiver, SyncSender};
use std::time::{Duration, Instant};

static CALLBACKS: AtomicU64 = AtomicU64::new(0);
static GAP_US: AtomicU64 = AtomicU64::new(0);
static SIGNAL: AtomicU64 = AtomicU64::new(0);
static INVALID: AtomicU64 = AtomicU64::new(0);
// A single snapshot so a callback can't split a track ID from its start count.
// Low 16 bits are the song, or 0xffff for silence.
static MUSIC: AtomicU64 = AtomicU64::new(0xffff);

pub(super) fn observe_music(engine: &wf_app::audio::AudioEngine) {
    let (song, starts) = engine.music_status();
    MUSIC.store((starts << 16) | song.unwrap_or(0xffff) as u64, Relaxed);
}

pub(super) fn silent_probe() -> bool {
    enabled() && std::env::var_os("WF_WINDOW_SILENT_PROBE").is_some_and(|v| v == "1")
}

/// Count active buffers and invalid levels without recording samples.
pub(super) fn observe_mix(samples: &[f32]) {
    if samples.iter().any(|v| !v.is_finite() || v.abs() > 1.0) {
        INVALID.fetch_add(1, Relaxed);
    } else if samples.iter().any(|v| *v != 0.0) {
        SIGNAL.fetch_add(1, Relaxed);
    }
}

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

// A slow reader or a busy disk must never hold up presentation. Keep
// timestamps on the game thread and bound both memory and shutdown time.
struct Writer {
    sender: Option<SyncSender<String>>,
    done: Receiver<()>,
    dropped: u64,
}

impl Writer {
    fn new() -> Self {
        let (sender, rows) = mpsc::sync_channel::<String>(512);
        let (finished, done) = mpsc::channel();
        std::thread::spawn(move || {
            for row in rows {
                if writeln!(std::io::stderr(), "{row}").is_err() {
                    break;
                }
            }
            let _ = finished.send(());
        });
        Self { sender: Some(sender), done, dropped: 0 }
    }

    fn send(&mut self, mut row: String) {
        if self.dropped != 0 {
            row = format!("WF_DROPPED {}\n{row}", self.dropped);
        }
        if self.sender.as_ref().unwrap().try_send(row).is_err() {
            self.dropped += 1;
        } else {
            self.dropped = 0;
        }
    }
}

impl Drop for Writer {
    fn drop(&mut self) {
        self.sender.take();
        let _ = self.done.recv_timeout(Duration::from_millis(300));
    }
}

pub(super) struct Metrics {
    start: Option<Instant>,
    key: Option<Instant>,
    writer: Option<Writer>,
    probe: bool,
}

impl Metrics {
    pub fn new() -> Self {
        let start = enabled().then(Instant::now);
        Self { start, key: None, writer: start.map(|_| Writer::new()), probe: silent_probe() }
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
        let writer = self.writer.as_mut().unwrap();
        writer.send(format!(
            "WF_PRESENT {} {} {width} {height} {w} {h} {scale} {dpi} {} {} {} {} {pads} {buttons} {key_us} {} {}",
            start.elapsed().as_micros(), r.app.sim.frame(), full as u8, blurred as u8,
            r.app.paused as u8, r.ctl.sys.open as u8, CALLBACKS.load(Relaxed), GAP_US.swap(0, Relaxed)
        ));
        if self.probe {
            writer.send(format!("WF_MIX {} {}", SIGNAL.load(Relaxed), INVALID.load(Relaxed)));
            self.music("field");
        }
    }

    pub fn music(&mut self, phase: &str) {
        if !self.probe {
            return;
        }
        let snapshot = MUSIC.load(Relaxed);
        let song = (snapshot & 0xffff) as i32;
        self.writer.as_mut().unwrap().send(format!(
            "WF_MUSIC {phase} {} {} {} {}",
            if song == 0xffff { -1 } else { song }, snapshot >> 16,
            SIGNAL.load(Relaxed), INVALID.load(Relaxed)
        ));
    }

    pub fn enabled(&self) -> bool {
        self.start.is_some()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn full_pipe_never_waits_on_the_game_thread() {
        let (sender, rows) = mpsc::sync_channel(1);
        let (_, done) = mpsc::channel();
        let mut writer = Writer { sender: Some(sender), done, dropped: 0 };
        writer.send("first".into());
        writer.send("second".into());
        assert_eq!(writer.dropped, 1);
        assert_eq!(rows.recv().unwrap(), "first");
        writer.send("third".into());
        assert_eq!(rows.recv().unwrap(), "WF_DROPPED 1\nthird");
    }

    #[test]
    fn silent_probe_detects_signal_and_invalid_levels() {
        observe_mix(&[0.0, 0.0]);
        observe_mix(&[-0.5, 0.5]);
        observe_mix(&[1.01, 0.0]);
        observe_mix(&[f32::NAN, 0.0]);
        assert_eq!(SIGNAL.load(Relaxed), 1);
        assert_eq!(INVALID.load(Relaxed), 2);
    }
}
