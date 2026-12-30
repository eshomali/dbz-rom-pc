//! Story mode: a `wf-core` field session (areas, exits, NPCs, pickups, the world map) with the game's scripts run
//! by the Rhai runtime (`wf-script-rhai`, decompiled scripts from the content pack's `scripts/`) on the script host
//! (`wf-script-core`). Implements `wf_view::Sim`, so the shells treat it like the battle.
//!
//! Script timing follows the host contract (docs/script-host.md): the frame's objects + cutscene systems run
//! (`Session::step_world`), then scripts started this frame run and a blocked script resumes when its pending
//! action completes (`poll`), then `Session::step_post`. Scripts started by an area load (on-enter / on-leave)
//! and by triggers / talk / pickups / defeats arrive as `FieldEvent::Run` events; they are run in order, one at a
//! time (the game's event runner is single-threaded). Difference from the game: a load's scripts run right after
//! the load instead of inside it (the core's synchronous hook must be `Send`; the Rhai runtime is not), which only
//! matters for RNG draws inside those scripts.

use std::collections::BTreeMap;
use std::sync::Arc;

use wf_content::Packs;
use wf_core::content::GameData;
use wf_core::field::FieldConfig;
use wf_core::input::InputFrame;
use wf_core::session::Session;
use wf_core::world::{World, MAX_PLAYERS};
use wf_view::{Buttons, RenderView, Sim, SimEvent};

mod economy;
mod exhibits;
pub(crate) mod ring;

/// the GBA's load lengths per destination area (display frames without a logic frame; measured)
const LOAD_LAG: &str = include_str!("load_lag.json");

pub struct StorySim {
    pub session: Session,
    // Campaign scripts and party records stay suspended at the ring door.
    ring: Option<Box<Session>>,
    /// the script host: the same glue the segment harness replays the real game with (`wf_import::StoryHost`:
    /// nested on-enter scripts inside a script's warp, defeat-callback holds, the countdown ...)
    host: wf_import::StoryHost,
    prev: [u16; MAX_PLAYERS],
    /// scripts that failed to compile / run (shown by the shells' logs)
    pub errors: Vec<String>,
    /// audio of the initial load (song), emitted with the first step
    init_events: Vec<SimEvent>,
    /// the screen's one-frame lags (wf-core view::Presenter; the core's view does banner, fades, tile timers, the
    /// greyed icon, the dialogue animation)
    presenter: wf_core::view::Presenter,
    /// steps taken (`Sim::frame`: replays, rewind and rollback index their input logs by it - `World.frame` counts
    /// object passes and stands still in menus, holds and loads)
    steps: u64,
    /// how this sim was started (the title with its slot files, a slot's game, a new game at an area): the replay /
    /// save-state header's config (`control.rs`, [`STORY_KIND`]); [`StorySim::from_start`] rebuilds it. None =
    /// a harness start (an imported checkpoint): not recorded.
    pub start: Option<serde_json::Value>,
}

/// replay / save-state header `sim` of story mode (the config is [`StorySim::start`])
pub const STORY_KIND: &str = "wf-app/story";

/// slot files as hex strings (a story start's config)
pub fn hex_slots(slots: &[Vec<u8>]) -> Vec<String> {
    slots.iter().map(|b| b.iter().map(|x| format!("{x:02x}")).collect()).collect()
}

fn unhex_slots(v: &serde_json::Value) -> Vec<Vec<u8>> {
    v.as_array()
        .map(|a| {
            a.iter()
                .map(|s| {
                    let s = s.as_str().unwrap_or("");
                    (0..s.len() / 2).filter_map(|i| u8::from_str_radix(&s[2 * i..2 * i + 2], 16).ok()).collect()
                })
                .collect()
        })
        .unwrap_or_default()
}

/// [`StorySim::save_mem`]'s state
#[derive(Clone)]
pub struct StoryState {
    pub session: wf_core::session::Snapshot,
    ring: Option<Box<wf_core::session::Snapshot>>,
    pub host: wf_import::HostSnapshot,
    pub prev: [u16; MAX_PLAYERS],
    pub steps: u64,
}

/// `areas.json` key `"W-A"` -> (world, area)
pub fn parse_area(s: &str) -> Option<(i32, i32)> {
    let (w, a) = s.split_once('-')?;
    Some((w.trim().parse().ok()?, a.trim().parse().ok()?))
}

impl StorySim {
    /// A new game at `area` (`"1-1"` = Snakeway, where the game's play starts), or `story` to continue.
    pub fn new(packs: &Packs, area: (i32, i32), chars: Vec<i32>, seed: u32) -> Result<StorySim, String> {
        let start = serde_json::json!({"kind": "area", "area": [area.0, area.1], "chars": chars, "seed": seed});
        let data: Arc<GameData> = crate::battle::load_data(packs)?;
        if data.field.is_none() {
            return Err("this content has no world/ data (re-extract with the current extractor)".into());
        }
        // the dialogue font drives the typewriter / line fitter
        if let Ok(f) = wf_render::ui::Font::load(packs, "dialog") {
            wf_script_core::text::set_dialog_font((0..256u16).map(|c| f.advance(c)).collect());
        }
        let files: BTreeMap<String, String> = packs
            .list()
            .into_iter()
            .filter(|p| p.starts_with("scripts/") && (p.ends_with(".rhai") || p.ends_with(".text.json")))
            .filter_map(|p| packs.read(&p).and_then(|b| String::from_utf8(b).ok()).map(|s| (p, s)))
            .collect();
        if files.is_empty() {
            return Err("this content has no scripts/ (re-extract with the current extractor)".into());
        }
        let cfg = FieldConfig { world: area.0, area: area.1, chars, rng: wf_core::battle::RngInit::Seed(seed), ..Default::default() };
        let mut session = Session::new_field(Arc::clone(&data), cfg);
        // the app recreates no hardware slowdown: one step per game logic iteration (`Options::no_lag`)
        session.world.opts.no_lag = true;
        let mut s = Self::with_session(packs, session)?;
        s.start = Some(start);
        Ok(s)
    }

    /// Rebuild a sim from its [`StorySim::start`] (a replay's / save state's header config).
    pub fn from_start(packs: &Packs, start: &serde_json::Value) -> Result<StorySim, String> {
        let seed = start["seed"].as_u64().unwrap_or(1) as u32;
        let slots = unhex_slots(&start["slots"]);
        match start["kind"].as_str() {
            Some("title") => crate::launcher::title_sim(packs, &slots, seed),
            Some("slots") => crate::launcher::story_sim(packs, &slots, start["slot"].as_u64().map(|x| x as usize), seed),
            Some("area") => {
                let a = &start["area"];
                let area = (a[0].as_i64().unwrap_or(1) as i32, a[1].as_i64().unwrap_or(1) as i32);
                let chars = start["chars"].as_array().map(|v| v.iter().filter_map(|x| x.as_i64()).map(|x| x as i32).collect()).unwrap_or_default();
                StorySim::new(packs, area, chars, seed)
            }
            k => Err(format!("unknown story start {k:?}")),
        }
    }

    /// a header title for a story start
    pub fn start_title(start: &serde_json::Value) -> String {
        match start["kind"].as_str() {
            Some("title") => "Story (title)".into(),
            Some("slots") => match start["slot"].as_u64() {
                Some(i) => format!("Story (slot {})", i + 1),
                None => "Story (new game)".into(),
            },
            _ => format!("Story ({}-{})", start["area"][0], start["area"][1]),
        }
    }

    /// The in-process snapshot (rollback netcode, rewind): the session, the script host's between-frames state, the
    /// input edges and the step count - `Sim::snapshot` is its byte form.
    pub fn save_mem(&self) -> StoryState {
        StoryState {
            session: self.session.snapshot(),
            ring: self.ring.as_ref().map(|s| Box::new(s.snapshot())),
            host: self.host.snapshot(), prev: self.prev, steps: self.steps,
        }
    }
    pub fn load_mem(&mut self, s: &StoryState) {
        self.session.restore(&s.session);
        self.ring = s.ring.as_ref().and_then(|state| {
            let mut fight = ring::start(self.world())?;
            fight.restore(state);
            Some(fight)
        });
        self.presenter.reset();
        self.host.restore(&s.host);
        self.prev = s.prev;
        self.steps = s.steps;
        self.init_events.clear();
    }

    /// The session started mid-area (harnesses): no area banner for the current area.
    pub fn skip_area_banner(&mut self) {
        self.session.world.scene.banner = None;
        self.presenter.reset();
    }

    /// The launcher's Quick start: a New Game already chosen on the title (`saves.pending`) played unseen through
    /// the prologue (#4 -> #38, text boxes advanced with A) until Goku has control on Snake Way (1-1, no script
    /// running) - the game's own state there (#38's `forget_skill(0, 20)`: no Super Saiyan; zenie +100; journal,
    /// flags, party), then the sim restarts its step count. Deterministic: replays rebuild it from the same start.
    pub fn skip_prologue(&mut self) -> Result<(), String> {
        let mut ev = Vec::new();
        let mut started = false;
        for k in 0..30_000u32 {
            // A for one frame in four (the text boxes' typing and close)
            let keys = if k % 4 == 1 { wf_view::buttons::A } else { 0 };
            self.step(&[keys], &mut ev);
            ev.clear();
            let w = &self.session.world;
            let at = w.field.as_ref().map(|f| (f.area.world, f.area.area));
            started |= at == Some((0, 0)) || w.scene.depth > 0;
            if started
                && at == Some((1, 1))
                && w.scene.depth == 0
                && w.scene.dialog.as_ref().map_or(true, |d| d.phase == wf_core::scene::DialogPhase::Closed)
                && !wf_core::menu::active(w)
                && w.field.as_ref().is_some_and(|f| matches!(f.mode, wf_core::field::Mode::Normal))
            {
                // one idle frame: no A held into the player's control
                self.step(&[0], &mut ev);
                self.steps = 0;
                self.prev = [0; MAX_PLAYERS];
                self.presenter.reset();
                // the song the prologue left playing (Snake Way's), emitted with the first step
                self.init_events.clear();
                let song = self.session.world.scene.song;
                if song > 0 {
                    self.init_events.push(SimEvent::Audio(wf_view::AudioEvent::PlaySong(song as u16)));
                }
                return Ok(());
            }
        }
        Err("quick start: the prologue did not reach Snake Way".into())
    }

    /// Story mode around an existing field session (tests / harnesses that build the session themselves).
    pub fn with_session(packs: &Packs, mut session: Session) -> Result<StorySim, String> {
        if let Ok(f) = wf_render::ui::Font::load(packs, "dialog") {
            wf_script_core::text::set_dialog_font((0..256u16).map(|c| f.advance(c)).collect());
        }
        let mut files: BTreeMap<String, String> = packs
            .list()
            .into_iter()
            .filter(|p| p.starts_with("scripts/") && (p.ends_with(".rhai") || p.ends_with(".text.json")))
            .filter_map(|p| packs.read(&p).and_then(|b| String::from_utf8(b).ok()).map(|s| (p, s)))
            .collect();
        if files.is_empty() {
            return Err("this content has no scripts/ (re-extract with the current extractor)".into());
        }
        if packs.packs.iter().any(|p| p.info.id == wf_core::legacy::ID) {
            exhibits::restore(packs, &mut files)?;
        }
        if let Some(m) = &session.data.menu {
            economy::restore(packs, &m.inv.script, &mut files);
        }
        if packs.packs.iter().any(|p| p.info.id == wf_core::samples::ID) {
            for (id, line) in wf_core::samples::LINES {
                let text = serde_json::to_string(line).map_err(|e| e.to_string())?;
                let script = format!("fn event() {{ [#{{ node: 0, say: {text}, box: 0, next: 1 }}, #{{ node: 1, end: 0 }}] }}");
                files.insert(format!("scripts/events/s{id}.rhai"), script);
            }
        }
        wf_core::field::attach_host(&mut session.world, true);
        let mut host = wf_import::StoryHost::new(&session.data, &files)?;
        let mut init_events = Vec::new();
        wf_core::view::sim_events(&session.world, &mut init_events);
        // the first area's load scripts (gates, doors, bridges) before frame 0
        host.start(&mut session);
        let errors = host.errors.clone();
        Ok(StorySim { session, ring: None, host, prev: [0; MAX_PLAYERS], errors, init_events, presenter: Default::default(), steps: 0, start: None })
    }

    /// Story mode from a real-game checkpoint: the RAM of an area-entry cut imported ONCE (`wf_import`), then the
    /// app plays on with its own host and carries everything itself (the soak's chapter starts: ship, dungeons).
    /// A checkpoint start from a segment / recording document (its `init.ram` + `init.snd_phase`): the segment
    /// harness's own start (`wf_import::segment::start`: the area entry and the sound driver's state), then the app.
    pub fn from_segment(packs: &Packs, doc: &serde_json::Value) -> Result<StorySim, String> {
        let data: Arc<GameData> = crate::battle::load_data(packs)?;
        if let Ok(f) = wf_render::ui::Font::load(packs, "dialog") {
            wf_script_core::text::set_dialog_font((0..256u16).map(|c| f.advance(c)).collect());
        }
        let files: BTreeMap<String, String> = packs
            .list()
            .into_iter()
            .filter(|p| p.starts_with("scripts/") && (p.ends_with(".rhai") || p.ends_with(".text.json")))
            .filter_map(|p| packs.read(&p).and_then(|b| String::from_utf8(b).ok()).map(|s| (p, s)))
            .collect();
        step_code(packs);
        let (imp, host) = wf_import::segment::start(&data, &files, doc)?;
        let mut session = wf_import::StoryHost::session(&data, imp.world);
        wf_core::field::attach_host(&mut session.world, true);
        let errors = host.errors.clone();
        let mut prev = [0; MAX_PLAYERS];
        prev[0] = imp.prev_keys;
        Ok(StorySim { session, ring: None, host, prev, errors, init_events: Vec::new(), presenter: Default::default(), steps: 0, start: None })
    }

    pub fn from_import(packs: &Packs, ram: &wf_import::GbaRam) -> Result<StorySim, String> {
        let data: Arc<GameData> = crate::battle::load_data(packs)?;
        if let Ok(f) = wf_render::ui::Font::load(packs, "dialog") {
            wf_script_core::text::set_dialog_font((0..256u16).map(|c| f.advance(c)).collect());
        }
        let files: BTreeMap<String, String> = packs
            .list()
            .into_iter()
            .filter(|p| p.starts_with("scripts/") && (p.ends_with(".rhai") || p.ends_with(".text.json")))
            .filter_map(|p| packs.read(&p).and_then(|b| String::from_utf8(b).ok()).map(|s| (p, s)))
            .collect();
        step_code(packs);
        let mut host = wf_import::StoryHost::new(&data, &files)?;
        let imp = wf_import::import_emulator_state(&data, ram, &mut host).map_err(|e| format!("{e:?}"))?;
        host.prev_held = imp.prev_keys;
        let mut session = wf_import::StoryHost::session(&data, imp.world);
        wf_core::field::attach_host(&mut session.world, true);
        let errors = host.errors.clone();
        let mut prev = [0; MAX_PLAYERS];
        prev[0] = imp.prev_keys;
        Ok(StorySim { session, ring: None, host, prev, errors, init_events: Vec::new(), presenter: Default::default(), steps: 0, start: None })
    }

    /// A host that already plays the title, or goes straight to a field, must
    /// not replay the placeholder world's creation cue on the first step.
    pub fn skip_title_song(&mut self) {
        self.init_events.retain(|e| !matches!(e,
            SimEvent::Audio(wf_view::AudioEvent::PlaySong(id))
            if i32::from(*id) == wf_core::menu::title::TITLE_SONG
        ));
    }

    pub fn world(&self) -> &World {
        &self.session.world
    }

    pub fn ring(&self) -> Option<&World> {
        self.ring.as_ref().map(|s| &s.world)
    }

    /// the script host's state (timers, pending wait; harnesses)
    pub fn host(&self) -> &wf_import::StoryHost {
        &self.host
    }
}

/// the content's event / inline-script bytecode for the importer (`wf_import::host::set_step_code`, as the segment
/// harness's setup): a cut inside a running event node or an area's inline script continues from the action the
/// game's interpreter is at (without it the import drops the script - soak m_pg_g111: the world map landing's
/// inline script 0x0807364C holding the leader 67 frames)
fn step_code(packs: &Packs) {
    if let Some(b) = packs.read("scripts/bytecode.json") {
        wf_import::host::set_step_code(&b);
    }
}

/// A lab session stays isolated even while its placeholder title world is up.
pub fn lab_world(app: &crate::App) -> Option<&World> {
    let w = app.sim.as_any()?.downcast_ref::<StorySim>()?.world();
    w.data.field.as_ref()?.lab.as_ref()?;
    Some(w)
}

/// The return to the Lookout closes this route. Show the warning while the
/// player is still free to walk away from the south exit.
pub(crate) fn chamber_exit(w: &World) -> bool {
    wf_core::legacy::third::active(w)
        && !w.story.flag(198)
        && !wf_core::menu::active(w)
        && w.field.as_ref().is_some_and(|f| {
            (f.area.world, f.area.area) == (6, 20)
                && !f.busy && f.arrival.is_none() && matches!(f.mode, wf_core::field::Mode::Normal)
        })
        && w.player_idx(0).is_some_and(|i| {
            let a = &w.pl_ref(i).a;
            (a.x >> 8).abs_diff(408) <= 56 && (a.y >> 8) >= 448
        })
}

pub(crate) fn lab_marker(w: &World) -> Option<(i32, i32, i32)> {
    let field = w.field.as_ref()?;
    if wf_core::legacy::third::at_gate(w) || chamber_exit(w) { return Some((0,0,0)) }
    if field.area.world != wf_core::lab::WORLD || !matches!(field.mode, wf_core::field::Mode::Normal)
        || field.busy || wf_core::menu::active(w)
    {
        return None;
    }
    let index = field.area.area.checked_sub(1)? as usize;
    // Connecting passages and temporary Journal fields have no save pad.
    // Their markers, menus and drill prompts still need the overlay pass.
    if wf_core::legacy::enabled(&w.data) && wf_core::legacy::travel::passage(index) {
        return Some((0, 0, 0));
    }
    let &(x, y) = w.data.field.as_ref()?.lab.as_ref()?.pads.get(index)?;
    Some((x + 4, y + 4, if index == 0 { 1 } else { -1 }))
}

/// Draw in game pixels so integer scaling, widescreen and headless tests agree.
pub(crate) fn draw_trial(world: &World, fb: &mut [u32], w: usize, h: usize, vx: i32, vy: i32) {
    use wf_core::samples::{done, PADS};
    use wf_render::font::{draw_text, fill_rect, text_width};
    let Some(field) = &world.field else { return };
    let area = field.area.area;
    let dark = 0xff0b_1932;
    let gold = 0xffff_ce46;
    let cyan = 0xff7c_e7ff;
    let label = |fb: &mut [u32], x: i32, y: i32, text: &str, color: u32| {
        let width = text_width(text);
        let left = x - width / 2;
        fill_rect(fb, w, h, left - 3, y - 2, width + 6, 11, dark);
        fill_rect(fb, w, h, left - 3, y + 8, width + 6, 1, color);
        draw_text(fb, w, h, left, y, text, color);
    };
    let pad = |fb: &mut [u32], x: i32, y: i32, text: &str, color: u32| {
        let (x, y) = (x - vx, y - vy);
        for dx in [-1, 1] {
            for dy in [-1, 1] {
                let (u, v) = (x + dx * 14, y + dy * 13);
                for (sz, c) in [(4, dark), (2, color)] {
                    fill_rect(fb, w, h, u - 6 * dx.max(0), v - sz / 2, 7, sz, c);
                    fill_rect(fb, w, h, u - sz / 2, v - 6 * dy.max(0), sz, 7, c);
                }
            }
        }
        let label_y = if area == 2 { y - 25 } else { y + 17 };
        label(fb, x, label_y, text, color);
    };
    let s = &world.story;
    let eras = wf_core::era_test::enabled(&world.data);
    let returned = eras && wf_core::eras::has(s, wf_core::eras::RETURNED);
    let (x, y) = PADS[area as usize - 1];
    pad(fb, x, y, "SAVE", cyan);
    let (title, goal, target) = match area {
        1 if !done(s, 0) => ("I", "TALK TO ROSHI", Some((248, 236))),
        1 if !done(s, 1) => ("I", "CLEAR THE EAST BEACH", None),
        1 if returned => ("II", "RETURN TO KAME HOUSE", Some((234, 187))),
        1 if done(s, 6) => ("I", "BOTH TRIALS COMPLETE", None),
        1 => ("I", "ENTER KAME HOUSE", Some((234, 187))),
        2 if eras && done(s, 1) => {
            pad(fb, 108, 117, if returned { "III" } else { "II" }, gold);
            (if returned { "II" } else { "I" }, "SAVE BEFORE CROSSING", None)
        }
        2 => {
            pad(fb, 108, 117, "NOTE", gold);
            (
                "I",
                if done(s, 1) {
                    "READ THE NOTE"
                } else {
                    "HELP ROSHI OUTSIDE"
                },
                None,
            )
        }
        _ => {
            let (name, hint) = if done(s, 6) {
                ("HOME", "TRIAL COMPLETE")
            } else if !done(s, 3) {
                ("SWAP", "TALK TO GOHAN")
            } else if !done(s, 4) {
                ("SWAP", "SWITCH TO GOHAN")
            } else if !done(s, 5) {
                ("SWAP", "SPAR TO THE NORTH")
            } else if s.current == 1 {
                ("SWAP", "SWITCH TO TRUNKS")
            } else {
                ("SWAP", "REPORT TO GOHAN")
            };
            pad(fb, 236, 664, name, gold);
            (
                "II",
                hint,
                if s.current == 9 && !done(s, 6) && (!done(s, 3) || done(s, 5)) {
                    Some((168, 664))
                } else {
                    None
                },
            )
        }
    };
    if let Some((x, y)) = target {
        for j in 0..5 {
            fill_rect(fb, w, h, x - vx - 5 + j, y - vy - 40 + j, 11 - 2 * j, 2, dark);
            fill_rect(fb, w, h, x - vx - 4 + j, y - vy - 40 + j, 9 - 2 * j, 1, gold);
        }
    }
    let text = format!("{title}  {goal}");
    label(fb, w as i32 / 2, h as i32 - 12, &text, gold);
}

/// Outline the manual save zone and the direction to the other room.
pub(crate) fn draw_marker(fb: &mut [u32], w: usize, h: usize, x: i32, y: i32, dir: i32) {
    use wf_render::font::{draw_text, fill_rect, text_width};
    let dark = 0xff08_2445;
    let blue = 0xff29_b8ff;
    for dx in [-1, 1] {
        for dy in [-1, 1] {
            let (a, b) = (x + dx * 19, y + dy * 19);
            for (size, color) in [(4, dark), (2, blue)] {
                let pad = size / 2;
                fill_rect(fb, w, h, a - pad - 9 * dx.max(0), b - pad, 9 + size, size, color);
                fill_rect(fb, w, h, a - pad, b - pad - 9 * dy.max(0), size, 9 + size, color);
            }
        }
    }
    let label = "X SAVE";
    let half = text_width(label) / 2;
    fill_rect(fb, w, h, x - half - 3, y + 24, half * 2 + 6, 11, dark);
    draw_text(fb, w, h, x - half, y + 26, label, 0xffa1_edff);
    for i in [40, 47] {
        for (size, color) in [(4, dark), (2, 0xffff_ce46)] {
            for j in -5i32..=5 {
                fill_rect(fb, w, h, x + dir * (i - j.abs()) - size / 2, y + j - size / 2, size, size, color);
            }
        }
    }
}

impl Sim for StorySim {
    fn lag_hint(&self) -> u32 {
        // an area load in the last step: the GBA's load length into that area (measured on the real route,
        // load_lag.json via tools/db57/load_lag.py); 0 otherwise
        let Some(f) = self.session.world.field.as_ref() else { return 0 };
        if f.entered != self.session.world.frame {
            return 0;
        }
        let key = format!("{}-{}", f.area.world, f.area.area);
        let d: serde_json::Value = serde_json::from_str(LOAD_LAG).unwrap_or_default();
        d["areas"][&key].as_u64().or_else(|| d["default"].as_u64()).unwrap_or(0) as u32
    }

    fn step(&mut self, inputs: &[Buttons], events: &mut Vec<SimEvent>) {
        events.append(&mut self.init_events);
        let mut frames = [InputFrame::default(); MAX_PLAYERS];
        for (k, f) in frames.iter_mut().enumerate() {
            let h = inputs.get(k).copied().unwrap_or(0);
            *f = InputFrame::from_held(h, self.prev[k]);
            self.prev[k] = h;
        }
        if let Some(fight) = self.ring.as_mut() {
            if let Some(panel) = ring::step(&self.session.world, fight, frames[0], events) {
                self.session.world.field.as_mut().unwrap().journey = panel;
                self.ring = None;
                self.presenter.reset();
            }
            self.steps += 1;
            return;
        }
        self.presenter.before_step(&self.session.world);
        // one logic frame in the playthrough's host order (wf-import host.rs `step_inputs`)
        let seen = self.host.errors.len();
        // the title's New Game / Continue (and a game over's return to the title) replace the world: the new field
        // is this host's too (without the mark the core does not hold the field for talk / defeat / level-up events:
        // Yemma's office NPCs kept wandering in the frame s048 started)
        wf_core::field::attach_host(&mut self.session.world, true);
        // (on the title nothing of the old session's scripts runs on: wf-import `StoryHost::drop_scripts`)
        if wf_core::menu::title::on_title(&self.session.world) {
            self.host.drop_scripts();
        }
        self.host.step_inputs(&mut self.session, frames);
        self.ring = ring::start(self.world());
        self.errors.extend(self.host.errors[seen.min(self.host.errors.len())..].iter().cloned());
        wf_core::view::sim_events(&self.session.world, events);
        self.steps += 1;
    }

    fn view(&self, out: &mut RenderView) {
        if let Some(fight) = self.ring() {
            ring::view(self.world(), fight, out);
            return;
        }
        wf_core::view::render_view(&self.session.world, out);
        self.presenter.apply(out);
        // Legacy tiles and actor sheets have their own palettes. A Classic
        // indexed palette lookup would flash unrelated colors during travel.
        if wf_core::legacy::enabled(&self.session.world.data)
            && self.session.world.field.as_ref().is_some_and(|f| f.area.world == wf_core::lab::WORLD)
            && out.menu.is_none() && out.palette_scale.is_none()
        {
            out.palette_scale = out.palette_fade.take();
        }
    }
    fn frame(&self) -> u64 {
        self.steps
    }
    fn state_hash(&self) -> u64 {
        let hash = self.session.world.state_hash();
        self.ring().map_or(hash, |w| hash.rotate_left(17) ^ w.state_hash())
    }
    /// save states / rewind / rollback for story mode: the session (world, its input edges, outcome), the script
    /// host's between-frames state (the running thread, globals, host state, queue, suspended scripts) and this sim's
    /// input edges. "WFS1", u32 session length, the session bytes, u32 host length, the host (JSON), 4 x u16 prev, u64
    /// steps. Only an active Journal bout appends a second session after steps.
    /// The presenter's one-frame view lag is not kept: the first frame after a restore shows the restored state.
    fn snapshot(&self) -> Option<Vec<u8>> {
        let mut v = b"WFS1".to_vec();
        let s = self.session.snapshot_bytes();
        v.extend((s.len() as u32).to_le_bytes());
        v.extend(s);
        let h = serde_json::to_vec(&self.host.snapshot()).ok()?;
        v.extend((h.len() as u32).to_le_bytes());
        v.extend(h);
        for p in self.prev {
            v.extend(p.to_le_bytes());
        }
        v.extend(self.steps.to_le_bytes());
        if let Some(fight) = &self.ring {
            v.extend(fight.snapshot_bytes());
        }
        Some(v)
    }
    fn restore(&mut self, b: &[u8]) -> bool {
        let rd = |o: usize| -> Option<usize> { Some(u32::from_le_bytes(b.get(o..o + 4)?.try_into().ok()?) as usize) };
        if b.get(..4) != Some(b"WFS1".as_slice()) {
            return false;
        }
        let Some(sn) = rd(4) else { return false };
        let Some(sb) = b.get(8..8 + sn) else { return false };
        let Some(hn) = rd(8 + sn) else { return false };
        let Some(hb) = b.get(12 + sn..12 + sn + hn) else { return false };
        let Ok(hs) = serde_json::from_slice::<wf_import::host::HostSnapshot>(hb) else { return false };
        let o = 12 + sn + hn;
        if b.len() < o + 2 * MAX_PLAYERS { return false; }
        let Some(saved) = self.session.decode_snapshot(sb) else { return false };
        let mut ring = ring::start(&saved.world);
        if let Some(fight) = &mut ring {
            let Some(bytes) = b.get(o + 2 * MAX_PLAYERS + 8..) else { return false };
            if !fight.restore_bytes(bytes) || !fight.world.opts.pvp || fight.world.players.len() != 2
                || (0..2).any(|i| fight.world.player_idx(i).is_none())
            {
                return false;
            }
        }
        self.session.world = saved.world;
        self.session.prev = saved.prev;
        self.session.outcome = saved.outcome;
        self.ring = ring;
        self.host.restore(&hs);
        for k in 0..MAX_PLAYERS {
            self.prev[k] = u16::from_le_bytes([b[o + 2 * k], b[o + 2 * k + 1]]);
        }
        self.init_events.clear();
        self.presenter.reset();
        if let Some(s) = b.get(o + 2 * MAX_PLAYERS..o + 2 * MAX_PLAYERS + 8) {
            self.steps = u64::from_le_bytes(s.try_into().unwrap_or([0; 8]));
        }
        true
    }
    fn players(&self) -> usize {
        self.session.world.players.len().max(1)
    }
    /// the launcher reads the save slots (`launcher::saves_of`)
    fn as_any(&self) -> Option<&dyn std::any::Any> {
        Some(self)
    }
}

/// `App` running story mode.
pub fn app(packs: Packs, area: (i32, i32), chars: Vec<i32>, seed: u32) -> Result<crate::App, String> {
    let s = StorySim::new(&packs, area, chars, seed)?;
    Ok(crate::App::new(packs, Box::new(s)))
}
