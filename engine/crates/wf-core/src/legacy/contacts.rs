//! One interaction and payment rule for the ordinary map and its guided visit.
use super::*;
use wf_view::{FrameSel, RenderView, SpriteDraw, SpriteEffect};

pub fn talk(id: u16) -> bool {
    matches!(
        id,
        206 | 1 | 33 | 134 | 56 | 218 | 219 | 221 | 211 | 291..=298
    )
}

pub fn physical(id: u16) -> bool {
    talk(id) || matches!(id, 4 | 218..=242 | 302 | 303 | 305 | 306)
}

pub(super) fn aliases(
    field: &crate::fieldcontent::FieldData,
) -> Result<Vec<(usize, usize, Point)>, String> {
    // These are the approach banks reachable by walking from the room's
    // doors. A nearest-tile search around the source point alone can select
    // a disconnected island. The Journal has its own landing in area 102.
    let mut out = Vec::new();
    for (area, id, point) in [
        (102, 224, (1200, 168)),
        (179, 227, (152, 120)),
        (271, 235, (240, 56)),
        (273, 225, (96, 472)),
        (308, 234, (296, 80)),
    ] {
        let room = travel::field_room(area);
        let Some(map) = field
            .area(WORLD, (room + 1) as i32)
            .and_then(|a| field.map_of(a, 1))
        else {
            continue;
        };
        let at = install::nearest(&field.collision(map), point, 0, &[])?;
        let n = (0..30).find(|&n| optional::stop(n).0 == id).unwrap();
        out.push((room, n, at));
    }
    Ok(out)
}

#[derive(Clone, Copy)]
pub struct Contact {
    pub index: usize,
    pub id: u16,
    pub at: Point,
}
impl Contact {
    pub fn entity(self) -> u32 {
        u32::MAX - 2000 - self.index as u32
    }
    pub fn title(self) -> &'static str {
        optional::stop(self.index).3
    }
    fn distance(self, (x, y): Point) -> u32 {
        self.at.0.abs_diff(x).max(self.at.1.abs_diff(y))
    }
}

pub fn visible(w: &World, h: &Hud) -> Vec<Contact> {
    if !h.extended
        || h.combat
        || h.room < NAMES.len()
        || optional::is_guest(w)
        || !eras::has(&w.story, second::JOURNEY)
    {
        return vec![];
    }
    if optional::is_field(h.room) {
        let index = h.room - optional::BASE;
        let id = optional::stop(index).0;
        if physical(id) {
            return vec![Contact {
                index,
                id,
                at: h.at.unwrap(),
            }];
        }
        return vec![];
    }
    let Some(area) = travel::source(h.room) else {
        return vec![];
    };
    let route = w
        .data
        .field
        .as_ref()
        .unwrap()
        .lab
        .as_ref()
        .unwrap()
        .legacy
        .as_ref()
        .unwrap();
    let mut out = vec![];
    for index in (0..39).chain(42..46).chain([52]) {
        let &optional::Stop(id, source, ..) = optional::stop(index);
        let at = if area == source && id != 224 {
            route.outings[index].at
        } else if let Some(&(_, _, at)) = route
            .aliases
            .iter()
            .find(|&&(r, n, _)| r == h.room && n == index)
        {
            at
        } else {
            continue;
        };
        if optional::blocked(&w.story, id).is_none() {
            out.push(Contact { index, id, at });
        }
    }
    out
}

pub fn near(w: &World, h: &Hud) -> Option<Contact> {
    visible(w, h)
        .into_iter()
        .filter(|c| c.distance(h.hero) <= REACH)
        .min_by_key(|c| c.distance(h.hero))
}

pub(super) fn tick(w: &mut World) -> bool {
    let k = w.input[0];
    let open = k.held & input::L != 0 && k.pressed & input::B != 0 && k.pressed & input::R == 0;
    if !open
        && !w
            .field
            .as_ref()
            .is_some_and(|f| matches!(f.journey, Panel::Contact { .. }))
    {
        return false;
    }
    let Some(h) = hud(w) else { return false };
    let next = match h.panel {
        Panel::Closed if open => {
            let Some(c) = near(w, &h) else { return false };
            Panel::Contact { index: c.index }
        }
        Panel::Contact { index } => {
            if k.pressed & (input::SELECT | input::B) != 0 {
                Panel::Closed
            } else if k.pressed & input::A != 0 {
                if let Some(c) = near(w, &h).filter(|c| c.index == index) {
                    optional::award(w, c.id);
                }
                Panel::Closed
            } else {
                h.panel
            }
        }
        _ => return false,
    };
    w.input[0] = Default::default();
    w.field.as_mut().unwrap().journey = next;
    true
}

pub(crate) fn draw(w: &World, out: &mut RenderView) {
    if !w
        .field
        .as_ref()
        .is_some_and(|f| f.area.world == WORLD && f.area.area > NAMES.len() as i32)
    {
        return;
    }
    let Some(h) = hud(w) else { return };
    if h.room == second::room(265) && !h.combat && !optional::is_guest(w) {
        if let Some(sp) = w.data.sprite(156) {
            if let Some(pose) = sp.anim_raw(1).and_then(|a| a.steps(0).first()) {
                out.sprites.push(SpriteDraw {
                    entity: u32::MAX - 2200,
                    sheet: format!("sprites/{}", sp.id),
                    frame: FrameSel::Frame {
                        index: pose.frame,
                        flip: pose.flip,
                    },
                    x: forage::TOWER.0,
                    y: forage::TOWER.1,
                    priority: 3,
                    mirror: false,
                    effect: SpriteEffect::None,
                });
            }
        }
    }
    for c in visible(w, &h) {
        let actor = match c.id {
            206 | 1 => 230,
            33 => {
                if w.data.sprite(1272).is_some() {
                    1272
                } else if w.data.sprite(772).is_some() {
                    772
                } else {
                    129
                }
            }
            218 => 84,
            134 | 219 => 170,
            56 => 171,
            221 => 135,
            211 | 298 => 253,
            291..=297 => 188,
            4 | 302 | 303 | 305 | 306 => continue, // the HUD draws the book and cups
            _ => 0,
        };
        let (sheet, index, flip) = if actor == 0 {
            ("effects/field_items".to_owned(), 22, false)
        } else {
            let Some(sp) = w.data.sprite(actor) else {
                continue;
            };
            let Some(pose) = sp.anim_raw(1).and_then(|a| a.steps(0).first()) else {
                continue;
            };
            (format!("sprites/{}", sp.id), pose.frame, pose.flip)
        };
        out.sprites.push(SpriteDraw {
            entity: c.entity(),
            sheet,
            frame: FrameSel::Frame { index, flip },
            x: c.at.0,
            y: c.at.1,
            priority: 3,
            mirror: false,
            effect: SpriteEffect::None,
        });
    }
}
