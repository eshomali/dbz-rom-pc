use super::*;
use serde_json::json;

fn map() -> MapCollision {
    MapCollision {
        world_w: 128,
        world_h: 128,
        walk: vec![1; GRID * GRID],
        shot: vec![],
    }
}
#[test]
fn edge_offset_stops_at_first_break_in_walkable_ground() {
    let mut col = map();
    col.walk[10 * GRID + 4] = 0;
    let lane = Lane::new(&col, [0, 0, 9, 128], (32, 64));
    assert_eq!(lane.land((0, 64), (32, 64), (0, 30)), (32, 30));
    assert_eq!(lane.land((0, 64), (32, 64), (0, 112)), (32, 72));
    let east = Lane::new(&col, [0, 0, 128, 9], (64, 8));
    assert_eq!(east.land((64, 0), (64, 8), (120, 0)), (112, 8));
}
#[test]
fn no_landing_on_an_isolated_or_single_tile() {
    let mut col = map();
    col.walk.fill(0);
    col.walk[0] = 1;
    col.walk[1] = 1;
    assert_eq!(stand(&col, (0, 0)), None);
    col.walk[2] = 1;
    assert_eq!(stand(&col, (-15, -1)), Some((0, 0)));
}
#[test]
fn connecting_room_requires_two_resolved_directions() {
    let mut pack = campaign();
    assert!(extra_maps(&pack).unwrap().is_empty());
    // Same row counts as the supported revision. Most rows have a
    // condition or require review. A zero condition is still conditional.
    let mut raw = vec![];
    for i in 0..655 {
        raw.push(json!({"from":64,"to":66,"land_facing":0,"rect":[2,4,15,17],"at":[8,8],
            "kind":"door","review":true,"condition":(i>=586).then_some(0)}));
    }
    raw[0]["review"] = json!(false);
    raw[586]["review"] = json!(false);
    raw[586]["from"] = json!(66);
    raw[586]["to"] = json!(64);
    pack.source.push(json!({"travel":raw}));
    assert!(extra_maps(&pack).unwrap().is_empty());
    pack.source[0]["travel"][1] = json!({"from":66,"to":64,"land_facing":3,"rect":[2,4,15,17],
        "at":[8,8],"kind":"door","review":false,"condition":null});
    assert_eq!(extra_maps(&pack).unwrap(), vec!["l2_066"]);
    pack.source[0]["travel"][1]["gate"] = json!({"matched":true,"level":25,"slot":0,"clear":5});
    assert!(extra_maps(&pack).unwrap().is_empty());
    pack.source[0]["travel"][1]["gate"]["slot"] = json!(5);
    assert!(extra_maps(&pack).is_err());
    pack.source[0]["travel"] = json!([]);
    assert!(extra_maps(&pack).is_err());
}
