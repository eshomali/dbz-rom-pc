//! Isolated field dispatcher probes. Use the installed loader and its trigger
//! priority. Stop at the queued callback without executing the scene.
use super::*;
use serde_json::json;
use wf_core::{
    field::FieldEvent,
    fieldcontent::{Cond, ObjDef},
    input::InputFrame,
    story,
    world::Event,
};

// Only literal flag reads are input candidates. The actual bytecode evaluator
// decides whether a combination works, then the real area loader checks again.
fn flags(code: &[u8]) -> Vec<i32> {
    let mut bits = Vec::new();
    for part in code.windows(4) {
        if let [0, n, 2, 0x1b | 0x1c] = *part {
            bits.push(n as i32);
        }
    }
    for part in code.windows(5) {
        if let [1, a, b, 2, 0x1b | 0x1c] = *part {
            if a & 128 != 0 && b & 129 == 0 {
                bits.push((((a & 127) as i32) << 6) + (b >> 1) as i32);
            }
        }
    }
    bits.sort();
    bits.dedup();
    assert!(bits.len() <= 8 && bits.iter().all(|f| (1..512).contains(f)));
    bits
}

fn stage(w: &mut World, cond: &Cond, enabled: bool) -> Option<Vec<i32>> {
    let bits = match cond {
        Cond::Always => return enabled.then(Vec::new),
        Cond::Never(_) => return (!enabled).then(Vec::new),
        Cond::FlagSet(n) | Cond::FlagSetConsume(n) => vec![if enabled { *n } else { -*n }],
        Cond::FlagClear(n) => vec![if enabled { -*n } else { *n }],
        Cond::Script(name) => {
            let field = w.data.field.as_ref().unwrap();
            let code = field.cond_code.get(name).unwrap();
            let ids = flags(code);
            let mut choice = None;
            'find: for who in 0..=4 {
                for mask in 0..(1usize << ids.len()) {
                    let mut values = Vec::new();
                    for (i, &f) in ids.iter().enumerate() {
                        let on = mask & (1 << i) != 0;
                        w.story.set_flag(f, on);
                        values.push(if on { f } else { -f });
                    }
                    if story::eval_condition(code, &w.story, who) == Some(enabled) {
                        choice = Some((who, values));
                        break 'find;
                    }
                }
            }
            let (who, values) = choice?;
            if who != field::leader_char(w) {
                w.story.current = who;
                let cs = &mut w.story.chars[who as usize];
                cs.form = w.data.chars.iter().find(|c| c.index == who).unwrap().form;
                cs.flags |= 1;
                cs.rec.hp = cs.rec.max_hp;
                let i = w.player_idx(0).unwrap();
                *w.pl(i) = field::make_player(w, 0, who);
            }
            values
        }
    };
    for &f in &bits {
        w.story.set_flag(f.abs(), f > 0);
    }
    Some(bits)
}

fn check(
    w: &World,
    obj: ObjRef,
    kind: &TriggerKind,
    xy: (i32, i32),
    key: u16,
    dir: u8,
    z: i32,
) -> bool {
    let mut w = w.clone();
    w.events.clear();
    let Some(i) = w.player_idx(0) else {
        return false;
    };
    let a = &mut w.pl(i).a;
    a.x = xy.0 << 8;
    a.y = xy.1 << 8;
    a.facing = dir;
    if let Some(fly) = &mut w.field.as_mut().unwrap().flight {
        fly.z = z << 10;
    }
    w.input[0] = InputFrame::from_held(key, 0);
    field::trigger_check(&mut w);
    match kind {
        TriggerKind::Message { value, .. } => w.field.as_ref().unwrap().label == Some(*value),
        _ => w.events.iter().any(|event| match event {
            Event::Field(FieldEvent::Run {
                run,
                cause: Cause::Trigger { obj: at },
                slot: 0,
            }) if *at == obj => match (run, kind) {
                (Callback::Script(s), TriggerKind::Script(t))
                | (Callback::Event(s), TriggerKind::Event(t)) => s == t,
                _ => false,
            },
            _ => false,
        }),
    }
}

fn probe(base: &World, room: (i32, i32), variant: i32, o: &ObjDef) {
    let ObjKind::Trigger { rect, act, kind } = &o.kind else {
        return;
    };
    let callback = match kind {
        TriggerKind::Script(s) | TriggerKind::Event(s) => s.clone(),
        TriggerKind::Message { id, value } => format!("label:{id}:{value}"),
        _ => return,
    };
    let ObjRef::List(0, index) = o.at else { return };
    let (world, area) = room;
    let (key, dir, z) = match *act {
        Activation::Button(dir) => (A, dir.unwrap_or(0), 0),
        Activation::Altitude(lo, hi) => (0, 0, (lo + hi) / 2),
        Activation::Unknown(0x0800_71a7) => (UP, 1, 0),
        Activation::Unknown(0x0802_266f) => (A, 0, 0),
        Activation::Touch | Activation::TouchOnce | Activation::Unknown(0x0800_7791) => (0, 0, 32),
        _ => panic!("unrecognized activation {act:?}"),
    };
    let mut out = json!({
        "id":format!("{world}-{area}.0.{index}"), "variant":variant, "callback":callback,
        "rect":[rect.x0, rect.y0, rect.x1, rect.y1], "key":key,"dir":dir,"altitude":z,
        "activated":false
    });
    let (cx, cy) = rect.center();
    let load = |w: &mut World| {
        field::attach_host(w, false);
        field::warp(w, world, area, variant, cx, cy, false);
        let f = w.field.as_ref().unwrap();
        assert_eq!(
            (f.area.world, f.area.area, f.area.variant),
            (world, area, variant)
        );
        f.triggers.iter().any(|t| t.obj == o.at)
    };
    let mut w = base.clone();
    if (world, area, index) == (2, 47, 0) {
        w.story.add_supply(40, 1);
        out["negative_supplies"] = json!([40]);
    }
    if let Some(bits) = stage(&mut w, &o.cond, false) {
        out["negative_flags"] = json!(bits);
        out["negative_leader"] = json!(field::leader_char(&w));
        out["absent"] = json!(!load(&mut w));
    }
    let mut w = base.clone();
    // Key items and prior scenes are staged only in the positive attempt.
    let supplies: &[i32] = match (world, area, index) {
        (8, 44, 1) | (8, 47, 2) | (8, 65, 1) => &[37],
        (14, 2, 1) => &[39],
        _ => &[],
    };
    for &s in supplies {
        w.story.add_supply(s, 1);
    }
    let prior: &[i32] = match (world, area, index) {
        (20, 2, 1) => &[134],
        (14, 2, 1) => &[100],
        (8, 2, 1 | 2) => &[162],
        (10, 1, 3 | 4) => &[166],
        (11, 1, 2 | 3) => &[169],
        (13, 1, 3 | 4) => &[119],
        (14, 1, 2 | 3) => &[175],
        (15, 1, 3 | 4) => &[178],
        (20, 4, 1) => &[185],
        _ => &[],
    };
    for &f in prior {
        w.story.set_flag(f, true);
    }
    out["supplies"] = json!(supplies);
    out["prior"] = json!(prior);
    let staged = if matches!(o.cond, Cond::Never(_)) {
        // Test the constructor separately, never equate this with a natural spawn.
        assert!(!load(&mut w));
        field::spawn_map_object(&mut w, o.at, true);
        out["constructed"] = json!(true);
        w.field
            .as_ref()
            .unwrap()
            .triggers
            .iter()
            .any(|t| t.obj == o.at)
    } else if let Some(bits) = stage(&mut w, &o.cond, true) {
        out["flags"] = json!(bits);
        out["leader"] = json!(field::leader_char(&w));
        load(&mut w)
    } else {
        false
    };
    out["present"] = json!(staged);
    if staged && matches!((world, area, index), (1, 17, 2) | (9, 15, 1)) {
        // A larger one-shot rectangle precedes this action. Run the real
        // trigger scan and event retirement, without executing scene logic.
        let i = w.player_idx(0).unwrap();
        w.pl(i).a.x = cx << 8;
        w.pl(i).a.y = cy << 8;
        w.input[0] = InputFrame::default();
        field::trigger_check(&mut w);
        let first = ObjRef::List(0, 0);
        assert_eq!(w.field.as_ref().unwrap().once_pending, Some(first));
        field::set_busy(&mut w, true);
        field::set_busy(&mut w, false);
        assert!(!w
            .field
            .as_ref()
            .unwrap()
            .triggers
            .iter()
            .any(|t| t.obj == first));
        out["retired"] = json!(0);
    }
    if staged {
        let (x0, y0, x1, y1) = (rect.x0, rect.y0, rect.x1 - 1, rect.y1 - 1);
        for xy in [(cx, cy), (x0, y0), (x0, y1), (x1, y0), (x1, y1)] {
            if check(&w, o.at, kind, xy, key, dir, z) {
                out["activated"] = json!(true);
                out["point"] = json!(xy);
                out["outside_rejected"] =
                    json!(!check(&w, o.at, kind, (rect.x1, xy.1), key, dir, z));
                if key != 0 {
                    out["key_required"] = json!(!check(&w, o.at, kind, xy, 0, dir, z));
                }
                if matches!(act, Activation::Button(Some(_))) {
                    out["facing_required"] = json!(!check(&w, o.at, kind, xy, key, dir ^ 1, z));
                }
                if let Activation::Altitude(lo, hi) = *act {
                    out["bounds_rejected"] = json!(
                        !check(&w, o.at, kind, xy, key, dir, lo)
                            && !check(&w, o.at, kind, xy, key, dir, hi)
                    );
                }
                break;
            }
        }
    }
    eprintln!("R2 triggerIII {out}");
}

pub(super) fn run(sim: &StorySim) {
    let w = sim.world();
    for (&room, area) in &w.data.field.as_ref().unwrap().areas {
        if room.0 > 22 {
            continue;
        }
        for variant in 1..=area.maps.len() as i32 {
            for obj in &area.objects {
                probe(w, room, variant, obj);
            }
        }
    }
}
