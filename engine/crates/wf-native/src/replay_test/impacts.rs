//! Test-only combat observer. A sample is a step of the original world.
//! Rendering with one layer removed measures its actual visible pixels.
use super::{fs, io, json, App, Path, StorySim, Value, Write};
use std::collections::BTreeSet;
use wf_core::{
    contact_trace,
    world::{Body, Event},
};

pub(super) struct Sample {
    log: io::BufWriter<fs::File>,
    photos: Option<std::path::PathBuf>,
    label: String,
    seen: BTreeSet<String>,
    next: bool,
}

impl Sample {
    pub(super) fn new(dir: &Path) -> Self {
        let photos = std::env::var_os("WF_R5_PHOTOS").map(|_| {
            let path = dir.join("photos");
            fs::create_dir(&path).unwrap();
            path
        });
        Self {
            log: io::BufWriter::new(fs::File::create_new(dir.join("impacts.jsonl")).unwrap()),
            photos,
            label: String::new(),
            seen: BTreeSet::new(),
            next: false,
        }
    }

    pub(super) fn select(&mut self, label: &str) {
        self.log.flush().unwrap();
        assert!(label.len() < 80 && label.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_'));
        self.label = if label == "off" { String::new() } else { label.into() };
        self.next = false;
        self.seen.clear();
        contact_trace::enable(!self.label.is_empty());
    }

    pub(super) fn start_step(&self, app: &App) {
        if !self.label.is_empty() {
            let sim = app.sim.as_any().unwrap().downcast_ref::<StorySim>().unwrap();
            contact_trace::start_step(sim.world());
        }
    }

    pub(super) fn observe(&mut self, app: &mut App, frame: usize, held: u16) {
        if self.label.is_empty() {
            return;
        }
        let hits = contact_trace::drain();
        let mut capture = self.next;
        self.next = false;
        let mut incoming = false;
        let mut outgoing = false;
        for hit in &hits {
            if let Some(dmg) = hit.damage {
                incoming |= dmg > 0 && hit.target_type.is_none();
                outgoing |= dmg > 0 && hit.target_type.is_some();
                self.next |= self.seen.insert(format!(
                    "hit{:?}-{}-{}-{}",
                    hit.target_type, hit.shot.is_some(), hit.blocking, dmg > 0,
                ));
            }
        }
        self.next |= incoming && outgoing;
        // Timing search uses many short attempts. Keep all hits and measure
        // presentation when the two sides deal damage together.
        let scan = self.label.ends_with("_scan");
        if scan && !(incoming && outgoing) {
            if hits.iter().any(|hit| hit.damage.is_some()) {
                writeln!(self.log, "{}", json!({"frame":frame,"probe":self.label,"hits":hits})).unwrap();
            }
            return;
        }
        app.sim.view(&mut app.view);
        let w = app.sim.as_any().unwrap().downcast_ref::<StorySim>().unwrap().world();
        let mut units = Vec::new();
        let mut ids = BTreeSet::new();
        let mut shots = Vec::new();
        let mut hands = Vec::new();
        let mut show_cue = false;
        for ent in w.ents.iter().filter(|e| !e.removed) {
            let id = ent.id;
            match &ent.body {
                Body::Player(p) => {
                    ids.insert(id);
                    units.push(json!([id, -1, p.rec.hp, p.hp_acc.acc, p.a.px(), p.a.py(),
                        p.ap.raw, p.ap.frame, p.a.blocking, p.a.hittable, p.a.flash,
                        format!("{:?}", p.state), p.form, p.rec.ep]));
                }
                Body::Enemy(e) => {
                    ids.insert(id);
                    let (raw, cel) = contact_trace::pose_for(e);
                    if (23..=25).contains(&raw) && e.ty >= 500 {
                        show_cue |= self.seen.insert(format!("cue{}-{}", e.ty, raw));
                    }
                    units.push(json!([id, e.ty, e.hp1024, e.max_hp1024, e.a.px(), e.a.py(),
                        raw, cel, e.a.blocking, e.a.hittable, e.a.flash, e.ai.top_state(),
                        e.stunned, e.defeated]));
                }
                Body::Hand(h) => {
                    ids.insert(id);
                    show_cue |= self.seen.insert(format!("hand{}", h.t.min(16)));
                    hands.push((id, h.t, h.hit, h.a.px(), h.a.py(), h.a.sprite));
                }
                Body::Shot(s) => {
                    ids.insert(id);
                    if s.t >= 2 {
                        show_cue |= self.seen.insert(format!("shot{}-{}", s.team, s.kind_name()));
                    }
                    shots.push((id, s.owner, s.team, s.kind_name(), s.px(), s.py(), s.t));
                }
                _ => {}
            }
        }
        for hit in &hits {
            ids.extend([hit.target, hit.attacker, hit.source]);
        }
        ids.remove(&0);
        let bars: Vec<_> = app.view.boss_bars.iter().map(|b| (b.y, b.fill)).collect();
        let events: Vec<_> = w.events.iter().filter(|e| matches!(
            e, Event::Damage { .. } | Event::DamageRoll { .. } | Event::SkillStart { .. } | Event::SkillEnd
        )).collect();
        capture |= self.next || show_cue || self.seen.insert("start".into())
            || (!bars.is_empty() && self.seen.insert("bar".into()));
        let mut row = json!({
            "frame":frame, "tick":w.frame, "held":held, "probe":self.label,
            "area":w.field.as_ref().map(|f| (f.area.world,f.area.area,f.area.variant)),
            "units":units, "hits":hits, "events":events, "shots":shots, "hands":hands,
            "bars":bars, "timer":app.view.timer,
            "camera":app.view.cameras.first().map(|c| (c.x, c.y)),
        });
        if capture {
            let name = format!("{}-{frame}.png", self.label);
            row["pixels"] = measure(app, ids, self.photos.as_ref().map(|d| d.join(name)));
        }
        writeln!(self.log, "{row}").unwrap();
    }
}

fn measure(app: &mut App, ids: BTreeSet<u32>, file: Option<std::path::PathBuf>) -> Value {
    let fit = app.render(0, 240, 160);
    let (width, height) = (fit.view_w as usize, fit.view_h as usize);
    let full = app.renderer.fb.clone();
    if let Some(path) = file {
        super::super::write_png(&path, &full, width, height);
    }
    let difference = |app: &mut App| {
        app.render(0, 240, 160);
        let mut count = 0;
        let mut bounds = [width, height, 0, 0];
        for (p, (a, b)) in full.iter().zip(&app.renderer.fb).enumerate() {
            if a != b {
                let (x, y) = (p % width, p / width);
                bounds = [bounds[0].min(x), bounds[1].min(y),
                          bounds[2].max(x + 1), bounds[3].max(y + 1)];
                count += 1;
            }
        }
        json!([count, bounds])
    };
    let mut layers = json!({});
    let sprites = std::mem::take(&mut app.view.sprites);
    for id in ids {
        if sprites.iter().any(|s| s.entity == id) {
            app.view.sprites = sprites.iter().filter(|s| s.entity != id).cloned().collect();
            layers[id.to_string()] = difference(app);
        }
    }
    app.view.sprites = sprites;
    if !app.view.guided_impacts.is_empty() {
        let marks = std::mem::take(&mut app.view.guided_impacts);
        layers["impact"] = difference(app);
        app.view.guided_impacts = marks;
    }
    if !app.view.boss_bars.is_empty() {
        let bars = std::mem::take(&mut app.view.boss_bars);
        layers["bar"] = difference(app);
        app.view.boss_bars = bars;
    }
    if let Some(timer) = app.view.timer.take() {
        layers["timer"] = difference(app);
        app.view.timer = Some(timer);
    }
    app.renderer.fb = full;
    layers
}
