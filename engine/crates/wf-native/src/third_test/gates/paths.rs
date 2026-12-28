//! Optional geometry probes. Each starts from its own copy of the same campaign
//! state. Only input can trigger the exit after the staged approach is loaded.
use super::*;

pub(super) fn free(sim: &StorySim) -> bool {
    let w = sim.world();
    !sim.host().running()
        && !menu::active(w)
        && w.field.as_ref().is_some_and(|f| {
            !f.busy && f.arrival.is_none() && matches!(f.mode, field::Mode::Normal)
        })
}

pub(super) fn button_dir(dir: &str) -> (u16, i32) {
    match dir {
        "up" => (UP, 1),
        "down" => (DOWN, 0),
        "left" => (LEFT, 2),
        "right" => (RIGHT, 3),
        _ => panic!("invalid exit direction {dir}"),
    }
}

pub(super) fn walkable(sim: &StorySim) -> bool {
    let w = sim.world();
    let Some(i) = w.player_idx(0) else {
        return false;
    };
    let (x, y) = feet(sim);
    wf_core::player::fits(w, i, x, y)
}

// Take the first controllable frame after each load. Waiting a fixed extra
// second can turn an enemy hit into an apparent bad position or facing.
fn wait_for_control(sim: &mut StorySim, ticks: usize) -> bool {
    for _ in 0..ticks {
        advance(sim, 0, 1);
        if free(sim) {
            return true;
        }
    }
    false
}

fn trace(sim: &mut StorySim, row: &[&str], approach: &mut Vec<(i32, i32)>) -> &'static str {
    let int = |k: usize| row[k].parse::<i32>().unwrap();
    let (u, a, variant, x, y) = (int(1), int(2), int(3), int(4), int(5));
    let (v, b, target_variant) = (int(7), int(8), int(9));
    let (key, _) = button_dir(row[6]);
    let (_, facing) = button_dir(row[10]);
    field::warp_fade_slow(&mut sim.session.world, u, a, variant, x, y);
    if !wait_for_control(sim, 165) {
        return "entry busy";
    }
    let src = sim.world().field.as_ref().unwrap();
    if (src.area.world, src.area.area, src.area.variant) != (u, a, variant) {
        return "entry redirected";
    }
    if !walkable(sim) {
        return "entry blocked";
    }
    let loads = src.loads;
    // Some entrances automatically walk the player or displace them around a
    // prop. Walk back to the planned approach before testing the exit. Never
    // accept a fade, scene or a second load during this positioning step.
    for tick in 0..=32 {
        let (px, py) = feet(sim);
        approach.push((px, py));
        let (dx, dy) = (x - px, y - py);
        if dx.abs() + dy.abs() <= 1 {
            break;
        }
        if tick == 32 || dx.abs() + dy.abs() > 32 {
            return "entry moved";
        }
        let direction = if dx.abs() > dy.abs() {
            if dx > 0 {
                RIGHT
            } else {
                LEFT
            }
        } else if dy > 0 {
            DOWN
        } else {
            UP
        };
        advance(sim, direction, 1);
        if !free(sim) || sim.world().field.as_ref().unwrap().loads != loads || !walkable(sim) {
            return "entry moved";
        }
    }
    let mut fired = false;
    for _ in 0..48 {
        advance(sim, key, 1);
        if let Some(field::Mode::FadeOut { to, x, y, step, .. }) =
            sim.world().field.as_ref().map(|f| &f.mode)
        {
            // Conditional exits can share both a rectangle and a destination
            // room yet send the player to different positions inside it.
            if *step != 0
                || (to.world, to.area, to.variant) != (v, b, target_variant)
                || (int(13) == 0 && (*x, *y) != (int(11), int(12)))
            {
                return "other exit";
            }
            fired = true;
            break;
        }
        if !free(sim) {
            return "other activation";
        }
    }
    if !fired {
        return "no fade";
    }
    if !wait_for_control(sim, 130) {
        return "arrival busy";
    }
    let w = sim.world();
    let f = w.field.as_ref().unwrap();
    if f.loads == loads || (f.area.world, f.area.area) != (v, b) {
        return "redirected";
    }
    if target_variant > 0 && f.area.variant != target_variant {
        return "variant";
    }
    if !walkable(sim) {
        return "arrival blocked";
    }
    let (x, y) = feet(sim);
    let cam = w.camera(0);
    if x + 16 <= cam.x0 || x >= cam.x1 || y + 8 <= cam.y0 || y >= cam.y1 {
        return "outside camera";
    }
    if w.pl_ref(w.player_idx(0).unwrap()).a.facing as i32 != facing {
        return "facing";
    }
    let loaded = sim.save_mem();
    let arrival_load = f.loads;
    for key in [key, UP, DOWN, LEFT, RIGHT] {
        sim.load_mem(&loaded);
        for _ in 0..16 {
            advance(sim, key, 1);
            if !free(sim) || sim.world().field.as_ref().unwrap().loads != arrival_load {
                break;
            }
            let (nx, ny) = feet(sim);
            if (nx - x).abs() + (ny - y).abs() >= 4 && walkable(sim) {
                sim.load_mem(&loaded);
                return "cleared";
            }
        }
    }
    sim.load_mem(&loaded);
    "escape"
}

pub(super) fn run(sim: &mut StorySim, phase: &str) {
    let Some(file) = std::env::var_os("WF_R2_APPROACHES") else {
        return;
    };
    let file = Path::new(&file).canonicalize().unwrap();
    let root = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../../checks")
        .canonicalize()
        .unwrap();
    assert!(file.starts_with(root));
    let start = sim.save_mem();
    let lines = std::fs::read_to_string(file).unwrap();
    let mut count = 0;
    for line in lines.lines() {
        let row = line.split_whitespace().collect::<Vec<_>>();
        assert_eq!(row.len(), 14);
        sim.load_mem(&start);
        let mut approach = Vec::new();
        let outcome = trace(sim, &row, &mut approach);
        let w = sim.world();
        let camera = w.camera(0);
        let at = w
            .field
            .as_ref()
            .map(|f| (f.area.world, f.area.area, f.area.variant));
        let player = w.player_idx(0).map(|i| {
            let p = w.pl_ref(i);
            (
                p.a.px(),
                p.a.py(),
                p.a.facing as i32,
                p.form,
                p.rec.level,
                p.rec.xp,
            )
        });
        eprintln!(
            "R2 path {}",
            serde_json::json!({
                "phase":phase, "id":row[0].parse::<usize>().unwrap(), "variant":row[3].parse::<usize>().unwrap(),
                "status":outcome, "area":at, "player":player, "leader":w.story.current, "approach":approach,
                "camera":[camera.x0,camera.y0,camera.x1,camera.y1], "nodes":sim.host().trace_nodes(),
            })
        );
        count += 1;
    }
    assert!(count > 0 && count <= 950);
    sim.load_mem(&start);
}
