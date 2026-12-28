//! Mounted prop tests. Inject engine combat messages, never a break callback,
//! a loot grant, or a postcondition. No walking or aim claims.
use super::*;
use wf_core::{
    damage::atk,
    fieldcontent::Cond,
    fieldobj::Deferred,
    geom::Rect,
    world::{deliver, Body, HitMsg},
};

// Direct mounts run outside the frame loop. Return actors held offstage
// before loading another condition fixture. Area-entry scenes are tested
// separately. The deferred *break* still runs under the ordinary host.
fn mount(w: &mut World, to: field::AreaId) {
    field::load_area(w, to, 0, 0, None);
    field::finish_arrival(w);
    assert!(w.player_idx(0).is_some(), "missing player {to:?}");
}

fn find(w: &World, at: ObjRef) -> Option<usize> {
    w.ents
        .iter()
        .position(|e| !e.removed && matches!(&e.body,Body::Breakable(b) if b.obj==at))
}

fn hit(w: &mut World, i: usize, rect: Rect, attack: u8, mult: i32) -> bool {
    let hero = w.player_idx(0).unwrap();
    let mut msg = HitMsg {
        team: 1,
        rect,
        dir: 0,
        mult,
        atk: atk(attack),
        attacker: w.ents[hero].id,
        att_stats: w.pl_ref(hero).a.stats,
        att_is_player: true,
        source: 0,
        crit: false,
        raw: 0,
        dmg: 0,
        no_react: false,
        foot: false,
    };
    deliver(w, i, &mut msg)
}

pub(super) fn run(sim: &mut StorySim) {
    let initial = sim.save_mem();
    let data = Arc::clone(&sim.world().data);
    let mut count = 0;
    for (&(world, area), def) in &data.field.as_ref().unwrap().areas {
        if world >= 99 {
            continue;
        }
        for o in &def.objects {
            let ObjKind::Breakable {
                prop,
                param_a,
                hits,
                on_break,
            } = &o.kind
            else {
                continue;
            };
            let ObjRef::List(2, index) = o.at else {
                unreachable!()
            };
            count += 1;
            for variant in 1..=def.maps.len() as i32 {
                let id = format!("{world}-{area}.2.{index}@{variant}");
                let to = field::AreaId {
                    world,
                    area,
                    variant,
                };
                let flag = match &o.cond {
                    Cond::Always => 0,
                    Cond::FlagClear(f) => *f,
                    Cond::Script(s) if s == "inline_0x080829F8" => 243,
                    _ => panic!("unmatched prop {id}"),
                };
                let cb = match on_break {
                    Some(Callback::Script(s) | Callback::Event(s)) => s.as_str(),
                    None => "-",
                };
                for injured in [0, 1] {
                    sim.load_mem(&initial);
                    let w = &mut sim.session.world;
                    // Match inline_0x08088154 on entry. Every trial
                    // starts before the lever, never with its result.
                    if matches!(cb, "s413" | "s418") {
                        assert_eq!(def.on_enter.as_deref(), Some("inline_0x08088154"));
                        w.story.set_flag(271, true);
                        w.story.set_flag(272, false);
                    }
                    if flag > 0 {
                        w.story.set_flag(flag, true);
                        mount(w, to);
                        assert!(find(w, o.at).is_none(), "ignored flag {id}");
                        w.story.set_flag(flag, false);
                    }
                    if flag == 243 {
                        w.story.supplies.resize(w.story.supplies.len().max(70), 0);
                        w.story.supplies[69] = 1;
                        mount(w, to);
                        assert!(find(w, o.at).is_none(), "ignored item {id}");
                        w.story.supplies[69] = 0;
                    }
                    mount(w, to);
                    let Some(i) = find(w, o.at) else {
                        eprintln!("R2 missIII {id} {injured}");
                        continue;
                    };
                    assert_eq!(w.field.as_ref().unwrap().area, to);
                    let hero = w.player_idx(0).unwrap();
                    let hp = w.pl_ref(hero).rec.max_hp - injured;
                    wf_core::player::script_set_hp(w, hero, hp);
                    let Body::Breakable(b) = &w.ents[i].body else {
                        unreachable!()
                    };
                    assert_eq!((b.prop, b.hp, b.mask), (*prop, *param_a, *hits));
                    let [x, y, r, bottom] = b.bx;
                    let solid = b.solid;
                    let entity = w.ents[i].id;
                    let box_ = Rect::new(x, y, r, bottom);
                    let sub = hits.trailing_zeros() as u8;
                    assert!(!hit(w, i, box_, sub, 0));
                    assert!(!hit(w, i, Rect::new(r, y, r + 8, bottom), sub, 1024));
                    if *hits != 3 {
                        assert!(!hit(w, i, box_, if sub == 0 { 1 } else { 0 }, 1024));
                    }
                    for left in (0..*param_a).rev() {
                        assert!(hit(w, i, box_, sub, 1024), "rejected {id}");
                        let Body::Breakable(b) = &w.ents[i].body else {
                            unreachable!()
                        };
                        assert_eq!((b.hp, b.broken), (left, left == 0));
                    }
                    assert!(!hit(w, i, box_, sub, 1024));
                    assert_eq!(w.pl_ref(hero).rec.hp, hp);
                    assert_eq!(w.field.as_ref().unwrap().deferred.iter().filter(|q|
                    matches!(q,Deferred::Break{at,entity:e} if *e==entity && *at==w.frame+16)).count(),1);
                    let start = sim.host().started.len();
                    let mut removed = false;
                    let mut open = false;
                    for tick in 0..3000 {
                        advance(
                            sim,
                            if tick > 16
                                && tick % 4 == 1
                                && (sim.host().running() || menu::active(sim.world()))
                            {
                                A
                            } else {
                                0
                            },
                            1,
                        );
                        let w = sim.world();
                        if !removed && w.find(entity).is_none() {
                            removed = true;
                            open = w.col.as_ref().unwrap().test(Layer::Walk, x, y, r, bottom);
                        }
                        if removed && !sim.host().running() && !menu::active(w) && tick >= 20 {
                            break;
                        }
                    }
                    let calls = sim.host().started[start..]
                        .iter()
                        .filter(|(_, name)| name == cb)
                        .count();
                    let busy = sim.host().running() || menu::active(sim.world());
                    let w = &mut sim.session.world;
                    let set = flag > 0 && w.story.flag(flag);
                    let item = w.story.supply(69);
                    let switch = u8::from(w.story.flag(271)) + 2 * u8::from(w.story.flag(272));
                    let hp_after = w.pl_ref(w.player_idx(0).unwrap()).rec.hp;
                    mount(w, to);
                    let reload = find(w, o.at).is_some_and(
                    |k| matches!(&w.ents[k].body,Body::Breakable(b) if !b.broken && b.hp==*param_a),
                );
                    eprintln!("R2 propIII {id} {injured} {prop} {param_a} {hits} {cb} {calls} {flag} {} {item} {} {} {} {} {} {hp} {hp_after} {switch}",u8::from(set),u8::from(removed),u8::from(open),u8::from(reload),u8::from(busy),u8::from(solid));
                }
            }
        }
    }
    sim.load_mem(&initial);
    assert_eq!(count, 125);
}
