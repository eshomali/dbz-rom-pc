//! Serialized snapshots (save states, rewind, rollback across processes): the world without its static data
//! (game data, map grids, compiled AI trees), encoded with postcard. `World::clone()` is the in-process snapshot;
//! this is the byte form. Static parts are re-attached from the `GameData` on restore.

use crate::battle::{arena_runtime, BattleState};
use crate::content::GameData;
use crate::input::InputFrame;
use crate::rng::Rng;
use crate::world::{
    Body, Camera, Collision, Entity, EntityId, Globals, Options, Stats, World, MAX_PLAYERS,
};
use serde::{Deserialize, Serialize};
use std::sync::Arc;

const MAGIC: u32 = 0x5746_4331; // "WFC1"

#[derive(Serialize, Deserialize)]
struct WorldSer {
    magic: u32,
    frame: u32,
    ents: Vec<Entity>,
    next_id: u32,
    rng: Rng,
    input: [InputFrame; MAX_PLAYERS],
    cameras: [Camera; MAX_PLAYERS],
    modal: Option<Vec<EntityId>>,
    link_get: Option<crate::fieldobj::LinkGet>,
    g: Globals,
    enemy_layer: Option<Vec<u8>>,
    arena: String,
    stats: Stats,
    players: Vec<EntityId>,
    enemies: Vec<EntityId>,
    serial: u32,
    opts: Options,
    battle: BattleState,
    story: crate::story::Story,
    scene: crate::scene::Scene,
    field: Option<Box<crate::field::Field>>,
    walk_layer: Option<Vec<u8>>,
    modk: crate::modkit::ModState,
    menu: crate::menu::Menu,
    saves: crate::menu::save::Saves,
    sound: crate::sndsim::SoundSim,
}

pub fn to_bytes(w: &World) -> Vec<u8> {
    let s = WorldSer {
        magic: MAGIC,
        frame: w.frame,
        ents: w.ents.clone(),
        next_id: w.next_id,
        rng: w.rng,
        input: w.input,
        cameras: w.cameras.clone(),
        modal: w.modal.clone(),
        link_get: w.link_get.clone(),
        g: w.g.clone(),
        enemy_layer: w.col.as_ref().map(|c| c.enemy.clone()),
        arena: w.arena.id.clone(),
        stats: w.stats.clone(),
        players: w.players.clone(),
        enemies: w.enemies.clone(),
        serial: w.serial,
        opts: w.opts.clone(),
        battle: w.battle.clone(),
        story: w.story.clone(),
        scene: w.scene.clone(),
        field: w.field.clone(),
        walk_layer: w.col.as_ref().and_then(|c| c.walk.clone()),
        modk: w.modk.clone(),
        menu: w.menu.clone(),
        saves: w.saves.clone(),
        sound: w.sound.clone(),
    };
    if w.data.curve().is_trilogy() {
        let slots: Vec<_> = s.saves.slots.iter()
            .map(|slot| slot.as_ref().and_then(|d| d.story.ledger())).collect();
        let payload = (&s, s.story.ledger(), slots);
        let Ok(mut bytes) = postcard::to_allocvec(&payload) else { return Vec::new() };
        // Keep the old TL3 layout, including its optional contact trailer.
        if let Some(f) = s.field.as_ref().filter(|f| !f.legacy_contact.clear()) {
            let Ok(contact) = postcard::to_allocvec(&f.legacy_contact) else { return Vec::new() };
            bytes.extend_from_slice(b"IHP");
            bytes.extend_from_slice(&contact);
        }
        // A rewind during dialogue or a transition must resume the same
        // controller. These fields are skipped in the classic Field layout.
        if let Some(f) = s.field.as_ref().filter(|f| {
            f.journey != crate::legacy::Panel::Closed || f.drop_held || f.coins_moved
        }) {
            let transient = (f.journey, f.drop_held, f.coins_moved);
            let Ok(extra) = postcard::to_allocvec(&transient) else { return Vec::new() };
            bytes.extend_from_slice(b"FL1");
            bytes.extend_from_slice(&extra);
        }
        return [b"TL3".as_slice(), &bytes].concat();
    }
    postcard::to_allocvec(&s).unwrap_or_default()
}

pub fn from_bytes(data: &Arc<GameData>, bytes: &[u8]) -> Option<World> {
    let s: WorldSer = if data.curve().is_trilogy() {
        type Progress = Option<Box<crate::campaign::Ledger>>;
        let ((mut state, active, slots), tail) =
            postcard::take_from_bytes::<(WorldSer, Progress, Vec<Progress>)>(bytes.strip_prefix(b"TL3")?).ok()?;
        let tail = if let Some(bytes) = tail.strip_prefix(b"IHP") {
            let (contact, rest) = postcard::take_from_bytes(bytes).ok()?;
            state.field.as_mut()?.legacy_contact = contact;
            rest
        } else {
            tail
        };
        if !tail.is_empty() {
            let (extra, rest) = postcard::take_from_bytes(tail.strip_prefix(b"FL1")?).ok()?;
            if !rest.is_empty() { return None }
            let f = state.field.as_mut()?;
            (f.journey, f.drop_held, f.coins_moved) = extra;
        }
        if slots.len() != state.saves.slots.len() { return None }
        state.story.progress.0 = active;
        for (slot, ledger) in state.saves.slots.iter_mut().zip(slots) {
            if let Some(d) = slot { d.story.progress.0 = ledger; }
        }
        state
    } else {
        postcard::from_bytes(bytes).ok()?
    };
    if s.magic != MAGIC {
        return None;
    }
    let (arena, _) = arena_runtime(data, &s.arena);
    let mut w = World::new(Arc::clone(data), s.rng, arena);
    let field_map = s
        .field
        .as_ref()
        .and_then(|f| crate::field::rebuild_arena(data, f));
    if let Some((arena, _)) = &field_map {
        w.arena = arena.clone();
    }
    let map = match field_map {
        Some((_, m)) => Some(m),
        None => data.maps.get(&w.arena.map).cloned(),
    };
    w.col = match (s.enemy_layer, map) {
        (Some(layer), Some(m)) => {
            let mut c = Collision::new(m);
            c.enemy = layer;
            c.walk = s.walk_layer;
            Some(c)
        }
        _ => None,
    };
    w.frame = s.frame;
    w.ents = s.ents;
    w.next_id = s.next_id;
    w.input = s.input;
    w.cameras = s.cameras;
    w.modal = s.modal;
    w.link_get = s.link_get;
    w.g = s.g;
    w.stats = s.stats;
    w.players = s.players;
    w.enemies = s.enemies;
    w.serial = s.serial;
    w.opts = s.opts;
    w.battle = s.battle;
    w.story = s.story;
    w.scene = s.scene;
    crate::scene::reapply_areas(&mut w);
    w.field = s.field;
    w.modk = s.modk;
    w.menu = s.menu;
    w.saves = s.saves;
    w.sound = s.sound;
    for e in w.ents.iter_mut() {
        if let Body::Enemy(en) = &mut e.body {
            for st in en.ai.stack.iter_mut() {
                st.tree = data.states.get(&st.state).cloned().unwrap_or_else(|| {
                    Arc::new(crate::ai::compile_behaviour(st.state, &Default::default()))
                });
            }
        }
    }
    Some(w)
}
