//! Mount every native room and variant, including scene-only backgrounds.
//! Leave the queued scene alone. The separate walk tests check control.
use super::*;

pub(super) fn run(sim: &mut StorySim) {
    let start = sim.save_mem();
    let data = Arc::clone(&sim.world().data);
    let db = data.field.as_ref().unwrap();
    let mut count = 0;
    for ((world, area), def) in &db.areas {
        if *world > 22 {
            continue;
        }
        for (i, key) in def.maps.iter().enumerate() {
            sim.load_mem(&start);
            let map = &db.maps[key];
            let variant = (i + 1) as i32;
            let to = field::AreaId {
                world: *world,
                area: *area,
                variant,
            };
            let w = &mut sim.session.world;
            let (x, y) = map.start_pos;
            let loads = w.field.as_ref().unwrap().loads;
            field::load_area(w, to, x, y, None);
            let f = w.field.as_ref().unwrap();
            assert_ne!(f.loads, loads);
            assert_eq!(f.area, to);
            assert_eq!(f.map, *key);
            assert_eq!(f.camera_max, map.camera_max);
            assert_eq!(f.props.len(), map.props.len());
            assert!(w.col.is_some());
            let triggers: Vec<_> = f
                .triggers
                .iter()
                .filter_map(|t| {
                    if let ObjRef::List(0, n) = t.obj {
                        Some(n)
                    } else {
                        None
                    }
                })
                .collect();
            eprintln!(
                "R2 layoutIII {}",
                serde_json::json!({
                    "area":def.key,"variant":variant,"map":key,"camera":f.camera_max,
                    "props":f.props.len(),"flight":map.three_d,"triggers":triggers,
                })
            );
            count += 1;
        }
    }
    sim.load_mem(&start);
    assert_eq!(count, 458);
}
