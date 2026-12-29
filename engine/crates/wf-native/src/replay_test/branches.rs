//! Explore alternative controller sequences from an earned prefix. The only
//! restore source is a snapshot taken here, in this process, before a branch.
use super::*;
use std::collections::{HashMap, HashSet};
use wf_core::world::Body;
use wf_view::FrameSel;

#[derive(Copy, Clone, Eq, PartialEq, Hash)]
struct Cel {
    sheet: i32,
    raw: i32,
    dir: u8,
    frame: u16,
    flip: bool,
    kind: &'static str,
    ty: i32,
}

fn story(app: &App) -> &StorySim {
    app.sim.as_any().unwrap().downcast_ref().unwrap()
}

struct Audit {
    target: HashSet<(i32, i32)>,
    seen: HashSet<Cel>,
    attempts: HashMap<Cel, usize>,
    names: HashMap<i32, String>,
    log: io::BufWriter<fs::File>,
    results: io::BufWriter<fs::File>,
    root: std::path::PathBuf,
    per_branch: bool,
    frames: bool,
    special: bool,
    written: HashSet<(i32, i32)>,
    todo: Vec<(u32, Cel, i32)>,
}

impl Audit {
    // Flight actors and Scouter objects are built from the current world,
    // unlike the presenter's one-tick delayed field sprites.
    fn projected(&mut self, app: &App, tick: usize) {
        let w = story(app).world();
        if let Some(wf_core::menu::Screen::MapScreen(s)) = w.menu.shown.as_deref() {
            let Some(info) = s.info.as_deref().or_else(|| {
                let db = s.db.as_ref()?;
                db.shown_prev.as_deref().or(db.spr.as_deref())
            }) else {
                return;
            };
            let Some((_, _, dir, pos)) = info.oam else {
                return;
            };
            let raw = info.anim.raw;
            let Some(sp) = w.data.sprite(info.sprite) else {
                return;
            };
            let Some(an) = sp.anim_raw(raw) else { return };
            let steps = an.steps(dir);
            let Some(st) = steps.get((pos.max(0) as usize).min(steps.len().saturating_sub(1)))
            else {
                return;
            };
            let c = Cel {
                sheet: sp.index,
                raw,
                dir,
                frame: st.frame,
                flip: st.flip,
                kind: "scouter",
                ty: i32::from(info.db),
            };
            if self.target.contains(&(sp.index, raw)) && !self.seen.contains(&c) {
                self.todo.push((0, c, raw));
            }
        } else if tick % 4 == 0
            && w.field
                .as_ref()
                .is_some_and(|f| (f.area.world, f.area.area) == (0, 50))
        {
            for (i, e) in w.ents.iter().enumerate() {
                let Body::Enemy(n) = &e.body else { continue };
                if e.removed {
                    continue;
                }
                let Some((sheet, raw, dir, frame, flip)) = wf_core::view::visible_motion(w, i)
                else {
                    continue;
                };
                let c = Cel {
                    sheet,
                    raw,
                    dir,
                    frame,
                    flip,
                    kind: "flight",
                    ty: n.ty as i32,
                };
                if self.target.contains(&(sheet, raw)) && !self.seen.contains(&c) {
                    self.todo.push((e.id, c, n.ea.pos.raw));
                }
            }
        }
    }

    fn step(&mut self, app: &mut App, label: &str, tick: usize, mask: u16) {
        // Presenter::before_step queues these sprites for the next screen.
        // Never look up their action after physics has already advanced.
        let w = story(app).world();
        let area = w
            .field
            .as_ref()
            .map(|f| (f.area.world, f.area.area, f.area.variant));
        self.todo.clear();
        if !self.special
            && w.field
                .as_ref()
                .is_some_and(|f| f.mode == wf_core::field::Mode::Normal)
        {
            for (i, e) in w.ents.iter().enumerate() {
                if e.removed {
                    continue;
                }
                let (kind, ty, controller) = match &e.body {
                    Body::Shot(s) => {
                        // Gotenks' summon is a projectile with its own actor atlas.
                        use wf_core::shots::{ShotKind, GHOST_SPRITE};
                        let ShotKind::Ghost(g) = &s.kind else {
                            continue;
                        };
                        let Some(sp) = w.data.sprite(GHOST_SPRITE) else {
                            continue;
                        };
                        let controller = g.ea.pos.raw;
                        let Some(track) = sp.anim_raw(controller).or_else(|| sp.anim_raw(1)) else {
                            continue;
                        };
                        let steps = track.steps(g.facing);
                        let k = (g.ea.pos.frame.max(0) as usize).min(steps.len().saturating_sub(1));
                        let Some(step) = steps.get(k) else { continue };
                        let cel = Cel {
                            kind: "summon",
                            ty: 13,
                            sheet: sp.index,
                            raw: track.raw,
                            dir: g.facing,
                            frame: step.frame,
                            flip: step.flip,
                        };
                        if self.target.contains(&(cel.sheet, cel.raw)) && !self.seen.contains(&cel)
                        {
                            self.todo.push((e.id, cel, controller));
                        }
                        continue;
                    }
                    Body::Player(p) => ("player", p.form, p.ap.raw),
                    Body::Enemy(n) => ("enemy", n.ty as i32, n.ea.pos.raw),
                    Body::Hand(_) => ("hand", -1, 0),
                    Body::Npc(n) => ("actor", -1, n.anim.raw),
                    _ => continue,
                };
                let Some((sheet, raw, dir, frame, flip)) = wf_core::view::visible_motion(w, i)
                else {
                    continue;
                };
                if !self.target.contains(&(sheet, raw)) {
                    continue;
                }
                let cel = Cel {
                    sheet,
                    raw,
                    dir,
                    frame,
                    flip,
                    kind,
                    ty,
                };
                if self.seen.contains(&cel) {
                    continue;
                }
                let n = self.attempts.entry(cel).or_default();
                *n += 1;
                if *n > 12 && *n % 12 != 0 {
                    continue;
                }
                self.todo.push((e.id, cel, controller));
            }
        }
        app.sim.step(&[mask], &mut Vec::new());
        assert!(
            story(app).errors.is_empty(),
            "{label} tick {tick}: {:?}",
            story(app).errors
        );
        if self.special {
            self.projected(app, tick);
        }
        if self.todo.is_empty() {
            return;
        }
        app.sim.view(&mut app.view);
        if app.view.boot.is_some()
            || app
                .view
                .menu
                .as_ref()
                .is_some_and(|m| !self.special || m.fade.is_some_and(|f| f.level > 0))
            || app.view.fade_black > 0
            || app.view.palette_fade.is_some_and(|f| f.level > 0)
            || app.view.palette_scale.is_some_and(|f| f.level > 0)
        {
            return;
        }
        let mut full = None;
        for &(id, c, controller) in &self.todo {
            if self.seen.contains(&c) {
                continue;
            }
            let name = self.names.get(&c.sheet);
            let Some(index) = (match c.kind {
                "scouter" => app.view.menu.as_ref().and_then(|m|m.objs.iter().position(|s|
                    name==Some(&s.sheet) && s.frame==c.frame && s.hflip==c.flip)),
                "flight" if app.view.menu.is_none() => {
                    let w = story(app).world();
                    let Some(Body::Enemy(n)) = w.ents.iter().find(|e|e.id==id).map(|e|&e.body) else { continue };
                    app.view.world_map.as_ref().and_then(|m|m.actors.iter().position(|s|
                      name==Some(&s.sheet) && s.frame==c.frame && s.flip==c.flip && s.x==n.a.x && s.y==n.a.y))
                }
                "flight" => None,
                _ => app.view.sprites.iter().position(|s|s.entity==id &&
                    name==Some(&s.sheet) && matches!(s.frame,FrameSel::Frame{index,flip} if index==c.frame && flip^s.mirror==c.flip))
            }) else {continue};
            let picture = full.get_or_insert_with(|| {
                let fit = app.render(0, 240, 160);
                assert_eq!((fit.view_w, fit.view_h), (240, 160));
                app.renderer.fb.clone()
            });
            macro_rules! omit {
                ($items:expr) => {{
                    let sprite = $items.remove(index);
                    app.render(0, 240, 160);
                    $items.insert(index, sprite);
                }};
            }
            match c.kind {
                "scouter" => omit!(app.view.menu.as_mut().unwrap().objs),
                "flight" => omit!(app.view.world_map.as_mut().unwrap().actors),
                _ => omit!(app.view.sprites),
            }
            let mut pixels = 0;
            let mut bounds = [240, 160, 0, 0];
            for (p, (a, b)) in picture.iter().zip(&app.renderer.fb).enumerate() {
                if a != b {
                    let (x, y) = (p % 240, p / 240);
                    bounds = [
                        bounds[0].min(x),
                        bounds[1].min(y),
                        bounds[2].max(x + 1),
                        bounds[3].max(y + 1),
                    ];
                    pixels += 1;
                }
            }
            if pixels == 0 {
                continue;
            }
            let file = if self.frames || self.written.insert((c.sheet, c.raw)) {
                let name = format!("pixels/{label}/{tick}.png");
                let dest = self.root.join(&name);
                if !dest.exists() {
                    super::super::write_png(&dest, picture, 240, 160);
                }
                assert!(dest.is_file());
                Some(name)
            } else {
                None
            };
            let row = json!({"tick":tick,"label":label,"area":area,"kind":c.kind,"ty":c.ty,
                "sheet":c.sheet,"raw":c.raw,"controller":controller,"dir":c.dir,"frame":c.frame,
                "flip":c.flip,"pixels":pixels,"bounds":bounds,"file":file});
            writeln!(self.log, "{row}").unwrap();
            self.seen.insert(c);
        }
        if let Some(fb) = full {
            app.renderer.fb = fb
        }
    }

    fn end(&mut self, app: &App, label: &str, tick: usize) {
        let row = json!({"label":label,"tick":tick,"hash":app.sim.state_hash(),
            "end":super::observe(app,tick,0,0)});
        writeln!(self.results, "{row}").unwrap();
        self.log.flush().unwrap();
        self.results.flush().unwrap();
    }
}

fn commands(row: &Value) -> impl Iterator<Item = u16> + '_ {
    row.as_array().unwrap().iter().flat_map(|step| {
        let mask = step[0].as_u64().unwrap();
        let count = step[1].as_u64().unwrap();
        assert!(mask < 1024 && (1..=100000).contains(&count));
        std::iter::repeat_n(mask as u16, count as usize)
    })
}

#[test]
#[ignore = "requires local packs, a private folder and a controller plan"]
fn play() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../..")
        .canonicalize()
        .unwrap();
    let dir = std::path::PathBuf::from(std::env::var_os("WF_REPLAY_DIR").unwrap())
        .canonicalize()
        .unwrap();
    let checks = root.join("checks");
    assert!(dir != checks && dir.starts_with(&checks) && !dir.join("saves").exists());
    let plan: Value = serde_json::from_slice(&fs::read(dir.join("plan.json")).unwrap()).unwrap();
    let mut a = default_args(dir.clone());
    a.no_mods = true;
    a.content = std::env::var_os("WF_LEGACY_TEST_CONTENT")
        .map(Into::into)
        .unwrap_or_else(|| root.join("userdata/content"));
    a.campaign = legacy::ID.into();
    let start = dir.join("start.sav");
    a.story_launch = Some(start.exists().then_some(0));
    lab::configure(&mut a).unwrap();
    fs::create_dir_all(&a.profile.root).unwrap();
    if start.exists() {
        fs::copy(start, a.profile.root.join("slot1.sav")).unwrap();
    }
    let mut app = make_app(&a, load_packs(&a).unwrap()).unwrap();
    fs::create_dir(dir.join("pixels")).unwrap();
    let mut audit = Audit {
        target: serde_json::from_value(plan["targets"].clone()).unwrap(),
        seen: HashSet::new(),
        attempts: HashMap::new(),
        names: story(&app)
            .world()
            .data
            .sprites
            .values()
            .map(|s| (s.index, format!("sprites/{}", s.id)))
            .collect(),
        log: io::BufWriter::new(fs::File::create_new(dir.join("pixels.jsonl")).unwrap()),
        results: io::BufWriter::new(fs::File::create_new(dir.join("results.jsonl")).unwrap()),
        root: dir,
        per_branch: plan["each"] == true,
        special: plan["special"] == true,
        frames: plan["frames"] == true,
        written: HashSet::new(),
        todo: vec![],
    };
    let mut base = commands(&plan["base"]);
    let mut tick = 0;
    let branches = plan["branches"].as_array().unwrap();
    let mut j = 0;
    while j < branches.len() {
        let at = branches[j]["at"].as_u64().unwrap() as usize;
        assert!(tick <= at);
        while tick < at {
            tick += 1;
            audit.step(&mut app, "base", tick, base.next().unwrap());
        }
        let prefix = app.sim.snapshot().unwrap();
        let hash = app.sim.state_hash();
        let mut seen = audit.per_branch.then(|| std::mem::take(&mut audit.seen));
        while j < branches.len() && branches[j]["at"] == at {
            let label = branches[j]["label"].as_str().unwrap();
            assert!(
                !label.is_empty()
                    && label
                        .bytes()
                        .all(|b| b.is_ascii_alphanumeric() || b == b'_' || b == b'-')
            );
            audit.attempts.clear();
            if audit.per_branch {
                audit.seen.clear();
            }
            let mut end = tick;
            for mask in commands(&branches[j]["steps"]) {
                end += 1;
                audit.step(&mut app, label, end, mask);
            }
            audit.end(&app, label, end);
            assert!(app.sim.restore(&prefix));
            assert_eq!(app.sim.state_hash(), hash, "failed to restore {label}");
            j += 1;
        }
        audit.attempts.clear();
        if let Some(old) = seen.take() {
            audit.seen = old;
        }
    }
    for mask in base {
        tick += 1;
        audit.step(&mut app, "base", tick, mask);
    }
    audit.end(&app, "base", tick);
}
