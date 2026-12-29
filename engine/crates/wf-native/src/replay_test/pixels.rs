//! Record a real input run. For a new cel, compare the complete framebuffer
//! with the exact same view minus that single draw. Never step a second world.
use super::{fs, io, json, App, Path, Write};
use std::collections::HashMap;
use wf_core::world::Body;
use wf_view::FrameSel;

#[derive(Clone, Debug, PartialEq, Eq, Hash)]
struct Key {
    room: Option<i32>,
    sheet: i32,
    frame: u16,
    facing: u8,
    raw: i32,
    flip: bool,
}

pub(super) struct Sample {
    path: std::path::PathBuf,
    log: io::BufWriter<fs::File>,
    tries: HashMap<Key, (usize, usize)>,
    paths: HashMap<String, i32>,
    count: usize,
}
impl Sample {
    pub(super) fn new(dir: &Path) -> Self {
        let path = dir.join("pixels");
        fs::create_dir(&path).unwrap();
        Self {
            path,
            log: io::BufWriter::new(fs::File::create_new(dir.join("pixels.jsonl")).unwrap()),
            tries: HashMap::new(),
            paths: HashMap::new(),
            count: 0,
        }
    }

    fn attempt(&mut self, key: &Key, tick: usize) -> bool {
        let (last, count) = self.tries.entry(key.clone()).or_default();
        if *count == usize::MAX || (*count > 0 && tick - *last < (*count).min(64)) {
            return false;
        }
        *count += 1;
        *last = tick;
        true
    }

    pub(super) fn observe(&mut self, app: &mut App, tick: usize) {
        app.sim.view(&mut app.view);
        if app.view.boot.is_some()
            || app.view.fade_black > 0
            || app.view.palette_fade.is_some_and(|p| p.level > 0)
        {
            return;
        }
        let mut todo = Vec::new();
        let w = app
            .sim
            .as_any()
            .unwrap()
            .downcast_ref::<super::StorySim>()
            .unwrap()
            .world();
        if w.field
            .as_ref()
            .is_some_and(|f| f.mode != wf_core::field::Mode::Normal)
        {
            return;
        }
        // Shared campaign cels can play distinct roles on different maps.
        let room = w
            .field
            .as_ref()
            .filter(|f| f.area.world == 99)
            .map(|f| f.area.area as i32);
        if self.paths.is_empty() {
            for s in w.data.sprites.values() {
                self.paths.insert(format!("sprites/{}", s.id), s.index);
            }
        }
        let area = w
            .field
            .as_ref()
            .map(|f| (f.area.world, f.area.area, f.area.variant));
        if let Some(menu) = &app.view.menu {
            for (idx, s) in menu.objs.iter().enumerate() {
                let Some(&sheet) = self.paths.get(&s.sheet) else {
                    continue;
                };
                let key = Key {
                    room,
                    sheet,
                    frame: s.frame,
                    facing: 4,
                    raw: 0,
                    flip: s.hflip,
                };
                if self.attempt(&key, tick) {
                    todo.push((key, Some(idx), "menu"));
                }
            }
        } else {
            for (idx, s) in app.view.sprites.iter().enumerate() {
                let Some(&sheet) = self.paths.get(&s.sheet) else {
                    continue;
                };
                let FrameSel::Frame { index: frame, flip } = s.frame else {
                    continue;
                };
                let entity = w.find(s.entity);
                let facing = entity.and_then(|i| w.actor(i)).map_or(4, |a| a.facing);
                let (raw, kind) = match entity.map(|i| &w.ents[i].body) {
                    Some(Body::Player(p)) => (p.ap.raw, "player"),
                    Some(Body::Enemy(e)) => (e.ea.pos.raw, "enemy"),
                    _ => (
                        entity
                            .and_then(|i| w.actor(i))
                            .and_then(|a| a.anim_raw(&w.data))
                            .unwrap_or(0),
                        "actor",
                    ),
                };
                let key = Key {
                    room,
                    sheet,
                    frame,
                    facing,
                    raw,
                    flip: flip ^ s.mirror,
                };
                if self.attempt(&key, tick) {
                    todo.push((key, Some(idx), kind));
                }
            }
            if let Some(id) = app.view.dialog.as_ref().and_then(|d| d.portrait) {
                let key = Key {
                    room,
                    sheet: -1,
                    frame: id,
                    facing: 4,
                    raw: 0,
                    flip: false,
                };
                if self.attempt(&key, tick) {
                    todo.push((key, None, "dialog"));
                }
            }
        }
        if todo.is_empty() {
            return;
        }
        let fit = app.render(0, 240, 160);
        let full = app.renderer.fb.clone();
        let width = fit.view_w as usize;
        let height = fit.view_h as usize;
        let mut saved = false;
        for (key, idx, kind) in todo {
            match idx {
                Some(idx) if kind == "menu" => {
                    let item = app.view.menu.as_mut().unwrap().objs.remove(idx);
                    app.render(0, 240, 160);
                    app.view.menu.as_mut().unwrap().objs.insert(idx, item);
                }
                Some(idx) => {
                    let item = app.view.sprites.remove(idx);
                    app.render(0, 240, 160);
                    app.view.sprites.insert(idx, item);
                }
                None => {
                    let portrait = app.view.dialog.as_mut().unwrap().portrait.take();
                    app.render(0, 240, 160);
                    app.view.dialog.as_mut().unwrap().portrait = portrait;
                }
            }
            let mut changed = 0;
            let mut bounds = [width, height, 0, 0];
            for (p, (a, b)) in full.iter().zip(&app.renderer.fb).enumerate() {
                if a != b {
                    let (x, y) = (p % width, p / width);
                    bounds = [
                        bounds[0].min(x),
                        bounds[1].min(y),
                        bounds[2].max(x + 1),
                        bounds[3].max(y + 1),
                    ];
                    changed += 1;
                }
            }
            if changed == 0 {
                continue;
            }
            if !saved {
                super::super::write_png(
                    &self.path.join(format!("{tick}.png")),
                    &full,
                    width,
                    height,
                );
                saved = true;
            }
            let record = json!({"tick":tick,"area":area,"sheet":key.sheet,"frame":key.frame,
                "dir":key.facing,"raw":key.raw,"flip":key.flip,"kind":kind,"pixels":changed,"bounds":bounds});
            writeln!(self.log, "{record}").unwrap();
            self.tries.insert(key, (tick, usize::MAX));
            self.count += 1;
        }
        app.renderer.fb = full;
    }
}
impl Drop for Sample {
    fn drop(&mut self) {
        self.log.flush().unwrap();
        eprintln!("R4 visible {}", self.count);
    }
}
