//! Optional test observer of attack delivery. Nothing here lives in World,
//! save data or snapshots. The receiver is sampled before its reaction,
//! including shots removed during the same simulation step.
use crate::geom::Rect;
use crate::world::{Body, Event, HitMsg, World};
use serde::Serialize;
use std::cell::{Cell, RefCell};

thread_local! {
    static LOG: RefCell<Option<Vec<Contact>>> = const { RefCell::new(None) };
    // The renderer predicts beam impacts on a cloned World. Never include
    // those previews in the record of combat on the actual session.
    static LIVE: Cell<*const World> = const { Cell::new(std::ptr::null()) };
}

pub fn enable(on: bool) {
    LIVE.with(|live| live.set(std::ptr::null()));
    LOG.with(|log| *log.borrow_mut() = on.then(Vec::new));
}

pub fn start_step(world: &World) {
    LIVE.with(|live| live.set(std::ptr::from_ref(world)));
}

pub fn drain() -> Vec<Contact> {
    LIVE.with(|live| live.set(std::ptr::null()));
    LOG.with(|log| log.borrow_mut().as_mut().map(std::mem::take).unwrap_or_default())
}

#[derive(Serialize)]
pub struct Contact {
    pub target: u32,
    pub target_type: Option<i32>,
    pub source: u32,
    pub attacker: u32,
    pub shot: Option<&'static str>,
    pub attack: Rect,
    pub receiver: Rect,
    pub foot: bool,
    pub sub: u8,
    pub kind: u8,
    pub blocking: bool,
    pub hittable: bool,
    pub accepted: bool,
    pub damage: Option<i64>,
    pub roll: Option<i64>,
    pub prior: String,
    pub result: String,
    #[serde(skip)]
    offset: usize,
}

fn pose(body: &Body) -> String {
    match body {
        Body::Player(p) => format!("{:?}", p.state),
        Body::Enemy(e) => format!("{}:{}", e.ai.top_state().unwrap_or_default(), e.ea.pos.raw),
        _ => String::new(),
    }
}

pub(crate) fn before(w: &World, k: usize, msg: &HitMsg) -> Option<Contact> {
    if !LIVE.with(|live| std::ptr::eq(live.get(), w)) {
        return None;
    }
    let entity = &w.ents[k];
    let (actor, ty) = match &entity.body {
        Body::Player(p) if msg.team != 1 => (&p.a, None),
        Body::Enemy(e) if matches!(msg.team, 1 | 2) => (&e.a, Some(e.ty)),
        _ => return None,
    };
    let receiver = if msg.foot {
        actor.foot_box()
    } else if ty.is_some() {
        actor.body_box_ground()
    } else {
        actor.body_box()
    };
    let shot = w.find(msg.source).and_then(|i| match &w.ents[i].body {
        Body::Shot(s) => Some(s.kind_name()),
        Body::Mod(_) => Some("mod"),
        _ => None,
    });
    Some(Contact {
        target: entity.id,
        target_type: ty,
        source: msg.source,
        attacker: msg.attacker,
        shot,
        attack: msg.rect,
        receiver,
        foot: msg.foot,
        sub: msg.atk.sub,
        kind: msg.atk.kind,
        blocking: actor.blocking && (msg.dir ^ 1) == actor.facing,
        hittable: actor.hittable,
        accepted: false,
        damage: None,
        roll: None,
        prior: pose(&entity.body),
        result: String::new(),
        offset: w.events.len(),
    })
}

pub(crate) fn after(w: &World, mut hit: Contact, accepted: bool) {
    hit.accepted = accepted;
    if let Some(i) = w.find(hit.target) {
        hit.result = pose(&w.ents[i].body);
    }
    for e in w.events.iter().skip(hit.offset) {
        match *e {
            Event::DamageRoll { target, dmg } if target == hit.target => hit.roll = Some(dmg),
            Event::Damage { target, attacker, dmg, .. }
                if target == hit.target && attacker == hit.attacker =>
            {
                hit.damage = Some(dmg);
                break;
            }
            _ => {}
        }
    }
    LOG.with(|log| log.borrow_mut().as_mut().unwrap().push(hit));
}
/// The very pose used by the guided renderer, or the animation controller's
/// current raw position for a stock actor.
pub fn pose_for(e: &crate::enemy::Enemy) -> (i32, i32) {
    crate::legacy::combat::action_pose(e).unwrap_or((e.ea.pos.raw, e.ea.pos.frame))
}
