//! Sample real enemy draws on disposable branches after an ordinary patrol activation.
//! Keep only the first observation per sheet and action. Never force a pose or hit.
use super::{input, session, World};
use std::{cell::RefCell, collections::BTreeMap};
use wf_core::{view, world::Body};
use wf_app::{story::StorySim, App};
use wf_view::{FrameSel, RenderView, Sim, SpriteDraw};

const ACTIONS: [i32; 5] = [1, 2, 5, 8, 10];
const DIRECTIONS: [u16; 4] = [input::RIGHT, input::DOWN, input::LEFT, input::UP];

// Type 15 can attempt a block against a nearby swing. Its 90-tick cooldown
// starts on leaving block. Vary the retreat and the first strike to give
// the enemy time to chase, then close distance without moving either actor
// directly. The first three routes are wait, Ki and melee.
fn buttons(plan: usize, tick: usize, dx: i32, dy: i32) -> u16 {
    if plan == 0 || tick < 3 {
        return 0;
    }
    let toward = if dx.abs() >= dy.abs() {
        if dx > 0 { 0 } else { 2 }
    } else if dy > 0 { 1 } else { 3 };
    let attack = if plan == 1 { input::B } else { input::A };
    if plan < 3 {
        return DIRECTIONS[toward] | if tick % 18 == 6 { attack } else { 0 };
    }
    let trial = plan - 3;
    let retreat = [78, 94, 110, 126, 142, 158][trial / 6];
    if tick < retreat {
        let offset = [2, 1, 3, 0, 1, 3][trial % 6];
        return if offset == 0 || dx.abs().max(dy.abs()) > 55 {
            0
        } else if trial % 6 >= 4 {
            DIRECTIONS[(toward + offset) % 4] | DIRECTIONS[(toward + 2) % 4]
        } else {
            DIRECTIONS[(toward + offset) % 4]
        };
    }
    let strike = (tick - retreat) % 15 == (trial * 7) % 15;
    DIRECTIONS[toward] | if strike { attack } else { 0 }
}

// A detached display uses the same campaign overlays as the native window.
// Load a read-only copy via the normal snapshot codec. Neither display sim
// advances. Require the exact state hash and draw before comparing pixels.
struct Display {
    source: StorySim,
    app: App,
}

impl Display {
    fn new(world: &World) -> Self {
        let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../../..")
            .canonicalize()
            .unwrap();
        let mut args = crate::default_args(root.join("checks"));
        args.content = std::env::var_os("WF_LEGACY_TEST_CONTENT")
            .map(Into::into)
            .unwrap_or_else(|| root.join("userdata/content"));
        args.campaign = wf_core::legacy::ID.into();
        args.story_launch = Some(None);
        crate::lab::configure(&mut args).unwrap();
        let packs = crate::load_packs(&args).unwrap();
        let source = StorySim::with_session(&packs, session(world)).unwrap();
        let display = StorySim::with_session(&packs, session(world)).unwrap();
        Self { source, app: App::new(packs, Box::new(display)) }
    }

    fn changed(&mut self, world: &World, index: usize, draw: &SpriteDraw) -> usize {
        self.source.session = session(world);
        let app = &mut self.app;
        assert!(app.sim.restore(&self.source.snapshot().unwrap()));
        assert_eq!(app.sim.state_hash(), world.state_hash());
        app.sim.view(&mut app.view);
        assert_eq!(&app.view.sprites[index], draw);
        app.render(0, 240, 160);
        let full = app.renderer.fb.clone();
        let item = app.view.sprites.remove(index);
        app.render(0, 240, 160);
        let changed = full.iter().zip(&app.renderer.fb).filter(|(a, b)| a != b).count();
        app.view.sprites.insert(index, item);
        app.render(0, 240, 160);
        assert!(app.renderer.fb == full, "repeat render differed");
        changed
    }
}

#[derive(Default)]
struct Coverage {
    visits: usize,
    seen: [bool; ACTIONS.len()],
    visible: [bool; ACTIONS.len()],
    attempts: [u8; ACTIONS.len()],
}

thread_local! {
    static DISPLAY: RefCell<Option<Display>> = RefCell::new(None);
    static RECORDS: RefCell<BTreeMap<i32, Coverage>> = RefCell::new(BTreeMap::new());
}

pub(super) fn observe(world: &World, ty: i32) {
    let sheet = world.data.enemy(ty).unwrap().sprite.unwrap();
    // These five guided sheets predate the field expansion.
    if matches!(sheet, 1041 | 1042 | 1044 | 1246 | 1346) {
        return;
    }
    RECORDS.with(|records| {
        let mut records = records.borrow_mut();
        let entry = records.entry(sheet).or_default();
        if entry.visits >= 3 || entry.visible.iter().all(|v| *v) {
            return;
        }
        entry.visits += 1;
        let sprite = world.data.sprite(sheet).unwrap();
        let path = format!("sprites/{}", sprite.id);
        let mut frames = BTreeMap::new();
        for (index, action) in ACTIONS.into_iter().enumerate() {
            let anim = sprite.anim_raw(action).unwrap();
            for facing in 0..4 {
                for step in anim.steps(facing) {
                    let prior = frames.insert(step.frame, index);
                    assert!(prior.is_none() || prior == Some(index), "ambiguous frame on {sheet}");
                }
            }
        }
        for plan in 0..39 {
            if plan >= 3 && matches!(sheet, 1090 | 1097) {
                break;
            }
            let mut s = session(world);
            for tick in 0..360 {
                let w = &s.world;
                let Some((id, foe)) = w.ents.iter().find_map(|e| match &e.body {
                    Body::Enemy(n) if !e.removed && n.ty == ty => Some((e.id, n)),
                    _ => None,
                }) else { break };
                let mut screen = RenderView::default();
                view::render_view(w, &mut screen);
                for (index, draw) in screen.sprites.iter().enumerate() {
                    if draw.entity != id || draw.sheet != path {
                        continue;
                    }
                    let FrameSel::Frame { index: frame, .. } = draw.frame else { continue };
                    let idx = frames[&frame];
                    let raw = ACTIONS[idx];
                    if !entry.seen[idx] {
                        entry.seen[idx] = true;
                        eprintln!("R5 patrol pose {sheet} {raw} {frame} {ty} {plan} {tick}");
                    }
                    if entry.visible[idx] || entry.attempts[idx] >= 64 || screen.boot.is_some()
                        || screen.menu.is_some() || screen.fade_black > 0
                        || screen.palette_fade.is_some_and(|p| p.level > 0)
                    {
                        continue;
                    }
                    entry.attempts[idx] += 1;
                    let changed = DISPLAY.with(|cell| {
                        cell.borrow_mut().get_or_insert_with(|| Display::new(w)).changed(w, index, draw)
                    });
                    if changed > 0 {
                        entry.visible[idx] = true;
                        eprintln!("R5 patrol pixels {sheet} {raw} {frame} {ty} {plan} {tick} {changed}");
                    }
                }
                if entry.visible.iter().all(|v| *v) {
                    return;
                }
                let Some(player) = w.player_idx(0) else { break };
                let p = &w.pl_ref(player).a;
                let dx = (foe.a.x - p.x) >> 8;
                let dy = (foe.a.y - p.y) >> 8;
                s.step(&[buttons(plan, tick, dx, dy)]);
            }
        }
    });
}
