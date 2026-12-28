//! Local ALFE travel index. Area numbers come from the cartridge's zone and
//! room pair. Keep direct layout links separate from conditional objects.
//! The runtime chooses which links are appropriate to the guided story.
use super::*;
use std::collections::BTreeMap;

const AREAS: usize = 0x409368;
const COUNT: usize = 327;
const FLIGHT: usize = 176;

pub(super) fn install(two: &Path, dir: &Path) -> Result<()> {
    let d = cartridge(two, TWO)?;
    let links = index(&d)?;
    install_pack(
        dir,
        "legacy-travel",
        "legacy-travel-overrides",
        "Legacy II field links",
        json!([TWO]),
        |stage| {
            fs::create_dir_all(stage).map_err(|e| e.to_string())?;
            // Training uses a save-compatible name from the older I pack.
            // An existing edit there sits below travel in the pack order.
            let custom = dir.join("legacy-one-overrides/maps/legacy_training/map.json");
            let edited_training = custom.try_exists().map_err(|e| e.to_string())?;
            write_maps(&d, stage, edited_training)?;
            put(stage, "travel.json", &Value::Array(links))
        },
    )
}

fn layout(d: &[u8], area: usize) -> usize {
    ptr(d, ptr(d, area + 44)) - 4
}

// ALFE stores camera rates and layer origins in units of 1/1024 px.
// Rebase whole tiles during extraction and retain the exact remainder
// and parallax rates for the renderer.
const UNIT: usize = 1024;
const TILE: usize = 8 * UNIT;
#[derive(Clone, Copy)]
pub(super) struct Scroll {
    rate: [usize; 2],
    origin: [usize; 2],
}
impl Scroll {
    pub(super) fn read(d: &[u8], layer: usize) -> Self {
        Self {
            rate: [word(d, layer + 4), word(d, layer + 8)],
            origin: [word(d, layer + 12), word(d, layer + 16)],
        }
    }
    pub(super) fn tiles(self) -> [usize; 2] {
        self.origin.map(|n| n / TILE)
    }
    fn shifted(self) -> bool {
        self.rate != [UNIT; 2] || self.origin != [0; 2]
    }
    pub(super) fn apply(self, layer: &mut Value) {
        let properties = layer["properties"].as_array_mut().unwrap();
        for (axis, name) in ["x", "y"].into_iter().enumerate() {
            let rate = self.rate[axis];
            let offset = self.origin[axis] % TILE;
            if rate != UNIT {
                properties.push(json!({"name":format!("scroll_rate_{name}"),"type":"float",
                    "value":rate as f64 / UNIT as f64}));
            }
            if offset != 0 {
                properties.push(
                    json!({"name":format!("scroll_offset_{name}_px"),"type":"float",
                    "value":offset as f64 / UNIT as f64}),
                );
            }
        }
    }
}

fn blends(control: usize, layers: usize) -> bool {
    control & 0xc0 == 0x40 && control & layers != 0 && (control >> 8) & layers != 0
}

// A map-only overlay shares the existing atlas, collision, placements and
// animations. It neither rewrites the II pack nor touches user overrides.
fn destinations(id: &str, edited_training: bool) -> impl Iterator<Item = &str> {
    std::iter::once(id).chain((id == "l2_000" && !edited_training).then_some("legacy_training"))
}

// ALFE factory 0x4fcd loads a single 32x32 screen from the pointer at +28.
// Unlike a chunked layer, the renderer repeats all 256 pixels on both axes.
// Never infer a grid from velocity bytes, crop the screen, or rebase its origin.
fn wrap_layer(d: &[u8], layer: usize, bg: usize, tile_count: usize) -> Result<Value> {
    let h = d.get(layer..layer + 32).ok_or("short record")?;
    if word(h, 0) != 0x08004fcd {
        return Err("different resource kind".into());
    }
    let [rx, ry, ox, oy, vx, vy] = [4, 8, 12, 16, 20, 24].map(|k| word(h, k) as i32);
    // ALFE update 0x4f76 uses the rate at +4 for both axes. The reserved
    // second rate is identical on all 46 records in the supported revision.
    if rx != ry {
        return Err("unexpected camera axes".into());
    }
    let p = word(h, 28)
        .checked_sub(0x08000000)
        .ok_or("no screen pointer")?;
    let header = d.get(p..p + 8).ok_or("screen pointer outside image")?;
    if word(header, 0) > 2 || word(header, 4) != 2048 {
        return Err("not a single WFZ screen".into());
    }
    let (screen, _) = lz::decompress(d, p).map_err(|e| e.to_string())?;
    if screen.len() != 2048 {
        return Err("incomplete screen".into());
    }
    let mut cells = Vec::with_capacity(1024);
    for i in 0..1024 {
        let tile = u16_at(&screen, 2 * i);
        if (tile & 1023) >= tile_count {
            return Err("screen exceeds field atlas".into());
        }
        cells.push(gid(tile));
    }
    let mut properties = props(&[("bg", bg), ("priority", 3)]);
    let values = properties.as_array_mut().unwrap();
    values.push(json!({"name":"kind","type":"string","value":"wrap"}));
    for (name, raw) in [
        ("scroll_rate_x", rx),
        ("scroll_rate_y", rx),
        ("scroll_offset_x_px", ox),
        ("scroll_offset_y_px", oy),
        ("velocity_x_px_per_frame", vx),
        ("velocity_y_px_per_frame", vy),
    ] {
        values.push(json!({"name": name,"type":"float","value":raw as f64 / UNIT as f64}));
    }
    Ok(
        json!({"type":"tilelayer","name":format!("BG{bg}"),"width":32,"height":32,
        "data":cells,"opacity":1,"visible":true,"x":0,"y":0,"properties":properties}),
    )
}

fn write_maps(d: &[u8], stage: &Path, edited_training: bool) -> Result<()> {
    let mut wrap_count = 0;
    let mut alternates = Vec::new();
    let mut late_wrap = 0;
    for (i, slot) in (0..COUNT)
        .filter(|&i| i != FLIGHT)
        .flat_map(|i| (0..d[AREAS + 56 * i + 2] as usize).map(move |slot| (i, slot)))
    {
        let area = AREAS + i * 56;
        let m = ptr(d, ptr(d, area + 44) + 4 * slot) - 4;
        if slot == 1 {
            if ptr(d, area + 40) != 0x3ed92a {
                return Err(format!("Unrecognized Legacy II layout selector for {i}"));
            }
            alternates.push(i);
        }
        let mut layers = 0;
        let mut shifted = false;
        let mut special = Vec::new();
        for bg in 0..4 {
            let layer = ptr(d, m + 24 + 4 * bg);
            if ptr(d, layer) == 0x4fcd {
                special.push((bg, layer));
            }
            if ptr(d, layer) != 0x56a1 {
                continue;
            }
            let chunks = d[layer + 20] as usize * d[layer + 21] as usize;
            if (0..chunks).any(|j| word(d, layer + 24 + 4 * j) != 0) {
                layers |= 1 << bg;
                shifted |= Scroll::read(d, layer).shifted();
            }
        }
        let control = u16_at(d, m + 4);
        if slot == 0 && !shifted && !blends(control, layers) && special.is_empty() {
            continue;
        }
        let mut room = second_layout(d, i, false, true, slot)?;
        if slot == 1 {
            room.id.push_str("_late");
            // Write the independent atlas and collision with the full-sized
            // layers. Repeating layers are appended to map.json below.
            room.write(stage)?;
        }
        if !special.is_empty() {
            // A failed decode aborts staging before the prior pack is replaced.
            for (bg, layer) in special {
                let data = wrap_layer(d, layer, bg, room.tiles.len() / 64)
                    .map_err(|e| format!("Legacy II area {i} BG{bg}: {e}"))?;
                room.layers.push(data);
                layers |= 1 << bg;
                if slot == 0 {
                    wrap_count += 1;
                } else {
                    late_wrap += 1;
                }
            }
            room.layers
                .sort_by_key(|l| std::cmp::Reverse(l["name"].as_str().unwrap().to_owned()));
        }
        let mut map = room.map();
        if blends(control, layers) {
            let values = props(&[
                ("bldcnt", control),
                ("blend_eva", d[m + 6] as usize),
                ("blend_evb", d[m + 7] as usize),
            ]);
            map["properties"]
                .as_array_mut()
                .unwrap()
                .extend(values.as_array().unwrap().iter().cloned());
        }
        for name in destinations(&room.id, edited_training) {
            let dir = stage.join("maps").join(name);
            fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
            put(&dir, "map.json", &map)?;
        }
    }
    if alternates != [7, 8, 9, 11, 12, 13, 15, 19, 103] || late_wrap != 1 {
        return Err("Unexpected Legacy II alternate field inventory".into());
    }
    if wrap_count != 46 {
        return Err(format!(
            "Unexpected repeating background count: {wrap_count}"
        ));
    }
    Ok(())
}

fn bounds(d: &[u8], i: usize) -> [i32; 2] {
    let [x, y] = xy(d, layout(d, AREAS + 56 * i) + 12);
    [x as i32 + 239, y as i32 + 159]
}

struct Label {
    at: [i32; 2],
    local: u8,
    slot: u8,
    level: u8,
    // None for a display without a matching level predicate. Some
    // predicates also ask for a particular story flag to be clear.
    check: Option<Option<usize>>,
}

impl Label {
    fn nearby(&self, [l, t, r, b]: [i32; 4]) -> bool {
        let [x, y] = self.at;
        // Labels can sit one 8px tile inside a doorway (notably area 211).
        (l - 8..r + 8).contains(&x) && (t - 8..b + 8).contains(&y)
    }

    fn info(&self) -> Value {
        json!({"at":self.at,"local":self.local,"slot":self.slot,"level":self.level,
               "matched":self.check.is_some(),"clear":self.check.flatten()})
    }
}

// Read only the short predicate grammar shared with tools/audit/second.py.
// Never run a program or treat a displayed level as an enforced minimum.
fn predicate(code: &[u8], slot: u8, level: u8) -> Option<Option<usize>> {
    let code = code.strip_prefix(&[2, 0x0b, 0, slot, 0x0b, 0, slot, 2, 0x16, 0])?;
    let [minimum, comparison, 4, tail @ ..] = code else {
        return None;
    };
    let minimum = match comparison {
        0x0d => minimum.checked_add(1)?,
        0x0e => *minimum,
        _ => return None,
    };
    if minimum != level {
        return None;
    }
    match tail {
        [0x11, ..] => Some(None),
        [0, flag, 2, 0x14, 4, 0x11, ..] => Some(Some(*flag as usize)),
        [1, hi, lo, 2, 0x14, 4, 0x11, ..] if *hi >= 128 && *lo < 128 && lo & 1 == 0 => {
            Some(Some((usize::from(hi & 127) * 128 + usize::from(*lo)) / 2))
        }
        _ => None,
    }
}

fn labels(d: &[u8], a: usize) -> Vec<Label> {
    (0..d[a + 7] as usize)
        .map(|k| {
            let p = ptr(d, a + 32) + 8 * k;
            let [local, level, slot] = [d[p + 4], d[p + 6], d[p + 7]];
            let check = (0..d[a + 5] as usize).find_map(|n| {
                let obj = ptr(d, ptr(d, a + 24) + 4 * n);
                if d[obj + 4] != local {
                    return None;
                }
                let address = word(d, obj).checked_sub(0x08000000)?;
                predicate(d.get(address..)?, slot, level)
            });
            Label {
                at: xy(d, p).map(|x| x as i32),
                local,
                slot,
                level,
                check,
            }
        })
        .collect()
}

// The low nibble indexes the button table (down, up, left, right).
// Doors optionally override the landing direction using a one-based high
// nibble. Edges keep the direction and translate the actor's position by
// the difference between the destination origin and the trigger origin.
fn land_facing(mode: u8) -> u8 {
    match mode >> 4 {
        0 => mode,
        facing => facing - 1,
    }
}

fn index(d: &[u8]) -> Result<Vec<Value>> {
    let mut zones = BTreeMap::new();
    for i in 0..COUNT {
        let a = AREAS + i * 56;
        if zones.insert([d[a], d[a + 1]], i).is_some() {
            return Err("Ambiguous Legacy II area pair".into());
        }
    }
    let mut links = vec![];
    let (mut direct, mut candidates, mut signs, mut checks) = (0, 0, 0, 0);
    for i in 0..COUNT {
        let a = AREAS + 56 * i;
        let m = layout(d, a);
        let labels = labels(d, a);
        signs += labels.len();
        checks += labels.iter().filter(|g| g.check.is_some()).count();
        let mut objects = vec![];
        for k in 0..word(d, m + 68) {
            objects.push((ptr(d, ptr(d, m + 72) + k * 4), None));
            direct += 1;
        }
        for k in 0..d[a + 3] as usize {
            let pair = ptr(d, a + 16) + k * 8;
            let obj = ptr(d, pair + 4);
            if matches!(ptr(d, obj), 0xc233 | 0xd9c3) {
                objects.push((obj, Some(word(d, pair))));
                candidates += 1;
            }
        }
        let rect =
            |p: usize| std::array::from_fn::<_, 4, _>(|n| u16_at(d, p + 8 + n * 2) as i16 as i32);
        // An interior gate can be remote from all exits. Keep this uncertainty
        // visible instead of applying its level to every departure in the area.
        let review = labels
            .iter()
            .any(|label| !objects.iter().any(|(p, _)| label.nearby(rect(*p))));
        for (p, condition) in objects {
            let kind = match ptr(d, p) {
                0xc233 => "door",
                0xd9c3 => "edge",
                _ => return Err("Unknown Legacy II field link".into()),
            };
            let to = *zones
                .get(&[d[p + 17], d[p + 18]])
                .ok_or("Missing Legacy II destination")?;
            let mode = d[p + 16];
            let at = xy(d, p + 20).map(|v| v as i32);
            let [l, t, r, b] = rect(p);
            let [w, h] = bounds(d, i);
            let [dw, dh] = bounds(d, to);
            if ptr(d, p + 4) != 0xd8af
                || i == FLIGHT
                || to == FLIGHT
                || l >= r
                || t >= b
                || r <= 0
                || b <= 0
                || r > w
                || b > h
                || at[0] >= dw
                || at[1] >= dh
                || mode & 15 > 3
                || land_facing(mode) > 3
                || (kind == "edge" && mode > 3)
            {
                return Err(format!("Invalid Legacy II field link {i} to {to}"));
            }
            let relevant = |g: &Label| g.nearby(rect(p)) || (i == 323 && to == 324);
            let gate = labels
                .iter()
                .find(|g| relevant(g) && g.check.is_some())
                .map(Label::info);
            let review = review || labels.iter().any(|g| relevant(g) && g.check.is_none());
            links.push(json!({"from":i,"to":to,"rect":rect(p),"at":at,"facing":mode&3,"mode":mode,"land_facing":land_facing(mode),
                "arrival":d[p+19],"kind":kind,"condition":condition,"gate":gate,"review":review,
                "labels":labels.iter().map(Label::info).collect::<Vec<_>>() }));
        }
    }
    if (direct, candidates, signs, checks) != (586, 69, 22, 19) {
        return Err(format!(
            "Unexpected Legacy II link or gate count ({direct}/{candidates}/{signs}/{checks})"
        ));
    }
    Ok(links)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn special_screen_preserves_signed_motion_flips_and_its_full_period() {
        let mut d = vec![0u8; 40 + 2048];
        for (i, v) in [
            0x08004fcd_i32,
            512,
            512,
            -2048,
            9216,
            -128,
            256,
            0x08000020,
            0,
            2048,
        ]
        .into_iter()
        .enumerate()
        {
            d[4 * i..4 * i + 4].copy_from_slice(&v.to_le_bytes());
        }
        d[2086..].copy_from_slice(&0x0c01_u16.to_le_bytes());
        let got = wrap_layer(&d, 0, 3, 2).unwrap();
        assert_eq!(got["data"].as_array().unwrap().len(), 1024);
        assert_eq!(got["data"][1023], 0xc0000002_u32);
        assert_eq!(got["properties"][2]["value"], "wrap");
        assert_eq!(got["properties"][5]["value"], -2.0);
        assert_eq!(got["properties"][7]["value"], -0.125);
        assert!(wrap_layer(&d, 0, 3, 1).is_err());
        assert!(wrap_layer(&d[..2087], 0, 3, 2).is_err());
        for pos in [0, 8, 28, 36] {
            let mut bad = d.clone();
            bad[pos] ^= 1;
            assert!(wrap_layer(&bad, 0, 3, 2).is_err());
        }
    }

    #[test]
    fn training_alias_preserves_prior_map_edits_and_the_numbered_layout() {
        assert_eq!(
            destinations("l2_000", false).collect::<Vec<_>>(),
            ["l2_000", "legacy_training"]
        );
        assert_eq!(destinations("l2_000", true).collect::<Vec<_>>(), ["l2_000"]);
        assert_eq!(
            destinations("l2_001", false).collect::<Vec<_>>(),
            ["l2_001"]
        );
    }

    #[test]
    fn background_scroll_preserves_whole_tiles_and_subtile_pixels() {
        let mut record = [0; 20];
        for (i, value) in [1024_u32, 512, 192 * 1024, 202 * 1024]
            .into_iter()
            .enumerate()
        {
            record[4 + 4 * i..8 + 4 * i].copy_from_slice(&value.to_le_bytes());
        }
        let scroll = Scroll::read(&record, 0);
        assert_eq!(scroll.tiles(), [24, 25]);
        let mut layer = json!({"properties":props(&[("priority",3)])});
        scroll.apply(&mut layer);
        assert_eq!(
            layer["properties"],
            json!([
                {"name":"priority","type":"int","value":3},
                {"name":"scroll_rate_y","type":"float","value":0.5},
                {"name":"scroll_offset_y_px","type":"float","value":2.0}
            ])
        );
    }

    #[test]
    fn alpha_needs_both_backgrounds() {
        assert!(blends(0x1e41, 0b1011));
        assert!(!blends(0x1e41, 0b1010));
        assert!(!blends(0x1e41, 0b0001));
        assert!(!blends(0x1040, 0b1111));
    }

    #[test]
    fn door_overrides_are_one_based() {
        assert_eq!(land_facing(2), 2);
        assert_eq!(land_facing(0x11), 0);
        assert_eq!(land_facing(0x41), 3);
    }

    #[test]
    fn gate_display_needs_an_agreeing_predicate() {
        let mut code = vec![2, 11, 0, 3, 11, 0, 3, 2, 22, 0, 29, 13, 4, 17];
        assert_eq!(predicate(&code, 3, 30), Some(None));
        assert_eq!(predicate(&code, 3, 29), None);
        assert_eq!(predicate(&code, 4, 30), None);
        code.pop();
        code.extend([1, 132, 52, 2, 20, 4, 17]);
        assert_eq!(predicate(&code, 3, 30), Some(Some(282)));
        code.pop();
        assert_eq!(predicate(&code, 3, 30), None);
    }

    #[test]
    fn labels_stay_at_their_own_door() {
        let g = Label {
            at: [40, 24],
            local: 2,
            slot: 4,
            level: 20,
            check: Some(None),
        };
        assert!(g.nearby([32, 0, 49, 17]));
        assert!(!g.nearby([64, 0, 81, 17]));
    }
}
