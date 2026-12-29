//! Build the guided fighters' states in the same interpreter as the stock
//! enemies. Every state uses the ordinary hurt tree, including while casting.
use crate::{
    ai::{BehTree, CNode, Params, K, P},
    content::GameData,
};
use std::sync::Arc;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Style {
    Spar,
    Rush,
    Heavy,
    Counter,
    Skirmish,
    Volley,
    Duel,
    Pressure,
    Final,
    Frieza,
    EarlyPressure,
}
use Style::*;
const ALL: &[Style] = &[Spar, Rush, Heavy, Counter, Skirmish, Volley, Duel, Pressure, Final, Frieza, EarlyPressure];
const BASE: u16 = 3000;
const STRIDE: u16 = 6;

fn style(id: &str, phase: usize) -> Style {
    match (id, phase) {
        ("i.landing" | "i.city.north" | "ii.spar" | "ii.gravity" | "ii.highway" | "ii.training.end", _) => Spar,
        ("i.bubbles" | "i.burter" | "i.detour.wing" | "ii.pepper" | "ii.eighteen" | "ii.yamcha", _)
        | ("ii.juniors", 1)
        | ("ii.seventeen", 0) => Rush,
        ("i.nappa" | "i.recoome" | "ii.dino" | "ii.camp" | "ii.first.chamber" | "ii.second.form", _)
        | ("ii.juniors", 3) => Heavy,
        ("i.city.last" | "i.restore" | "ii.virus" | "ii.nineteen" | "ii.gero" | "ii.track" | "ii.trail", _)
        | ("ii.perfect", 0)
        | ("ii.seventeen", 1) => Counter,
        (
            "i.princess" | "i.gregory" | "i.city.park" | "i.jeice" | "i.ship.road" | "ii.scout" | "ii.cliff"
            | "ii.ball.4" | "ii.future.18" | "ii.tien" | "i.frieza.first",
            _,
        )
        | ("ii.juniors", 2) => Skirmish,
        ("i.frieza.third" | "ii.frieza" | "ii.cooler" | "ii.fall", _) | ("ii.duel", 1) => Volley,
        (
            "i.raditz" | "i.ginyu" | "i.detour.guard" | "ii.second.chamber" | "ii.future.17" | "ii.dream"
            | "ii.imperfect",
            _,
        )
        | ("i.vegeta" | "ii.duel" | "ii.juniors", 0) => Duel,
        ("i.frieza.second", _) => EarlyPressure,
        ("ii.future.cell", _) | ("i.vegeta" | "ii.perfect", 1) | ("ii.seventeen", 2) => Pressure,
        ("i.frieza.final", _) => Frieza,
        ("ii.victory", _) => Final,
        _ => panic!("missing tactics for {id}/{phase}"),
    }
}
pub(super) fn start(id: &str, phase: usize) -> u16 {
    BASE + STRIDE * style(id, phase) as u16
}

/// The current AI instruction supplies the visible tell. Never retime the
/// strike, alter the animation controller, or paint over hit reactions.
pub(crate) fn action_pose(enemy: &crate::enemy::Enemy) -> Option<(i32, i32)> {
    let active = enemy.ai.stack.last()?;
    if !(BASE..BASE + STRIDE * ALL.len() as u16).contains(&active.state) {
        return None;
    }
    let tree = &active.tree.nodes;
    let sequence = tree.first()?;
    if sequence.k != K::Sequence || enemy.stunned || enemy.defeated {
        return None;
    }
    let index = active.rt.first()?.i as usize;
    let action = *sequence.kids.get(index)? as usize;
    let tick = active.rt.get(action)?.f;
    let pose = &enemy.ea.pos;
    match (tree.get(action)?.k, pose.raw) {
        (K::KiBlast, 8) => Some((24, i32::from(tick >= 8))),
        (K::KiBlast, 5) => Some((25, pose.frame)),
        (K::HeavyStrike, 5) if tick < 60 => Some((23, i32::from(tick >= 30))),
        (K::StandStill, 1) => Some((23, 0)),
        (K::Wait, 1) => {
            let next = *sequence.kids.get(index + 1)? as usize;
            (tree.get(next)?.k == K::MeleeAttack).then_some((23, i32::from(tick >= 3)))
        }
        _ => None,
    }
}

// A typed tree builder keeps the interpreter's parameters in their original
// units (speed in 24.8 pixels/tick, radius squared and time in field ticks).
struct Node(K, Params, Vec<Node>);
fn action(k: K) -> Node {
    Node(k, Params::default(), vec![])
}
fn branch(k: K, kids: Vec<Node>) -> Node {
    Node(k, Params::default(), kids)
}
fn test(k: K, child: Node) -> Node {
    branch(k, vec![child])
}
fn go(id: u16) -> Node {
    action(K::GotoState).with(P::State, id.into())
}
fn wait(ticks: i64) -> Node {
    action(K::Wait).with(P::Frames, ticks)
}

impl Node {
    fn with(mut self, key: P, value: i64) -> Self {
        self.1.set(key, value);
        self
    }
    fn append(self, tree: &mut BehTree) -> u16 {
        let n = tree.nodes.len();
        tree.nodes.push(CNode {
            k: self.0,
            name: format!("{:?}", self.0),
            addr: 0,
            p: self.1,
            kids: vec![],
            script: 0,
            call: String::new(),
            args: vec![],
        });
        let kids = self.2.into_iter().map(|child| child.append(tree)).collect();
        tree.nodes[n].kids = kids;
        n as u16
    }
}

fn states(s: Style, base: u16) -> [Node; STRIDE as usize] {
    use K::*;
    let (speed, windup, recovery) = match s {
        Spar => (200, 12, 38),
        Rush => (382, 4, 25),
        Heavy => (214, 0, 36),
        Counter => (246, 8, 28),
        Skirmish => (232, 10, 26),
        Volley => (248, 10, 24),
        Duel => (272, 8, 28),
        Pressure => (335, 5, 21),
        // Second-form Frieza still closes faster than a duel. At low HP
        // his combination also has a visible startup before the first hit.
        EarlyPressure => (295, 11, 30),
        // The final Frieza approach is visibly faster than the preceding
        // three forms. Keep Cell's finish on its own cadence.
        Frieza => (356, 7, 23),
        Final => (288, 7, 23),
    };
    let (strike, shoot, guard, retreat, combo) = (base + 1, base + 2, base + 3, base + 4, base + 5);
    let mut decisions = vec![];
    if matches!(s, Counter | Duel | Final | Frieza) {
        let threat = if s == Counter {
            IfPlayerBlastIncoming
        } else {
            IfPlayerAttackingMe
        };
        decisions.push(test(IfCooldown2Over, test(threat, go(guard))).with(P::Frames, 100));
    }
    if matches!(s, Pressure | EarlyPressure | Final | Frieza) {
        decisions.push(test(IfHpBelow, test(IfPlayerInMeleeRange, go(combo))).with(P::Frac, 32768));
    }
    decisions.push(test(IfPlayerInMeleeRange, go(strike)));
    if matches!(s, Skirmish | Volley | Duel | Pressure | EarlyPressure | Final | Frieza) {
        let gap = if s == Skirmish { 100 } else { 145 };
        decisions.push(
            test(
                IfCooldownOver,
                test(IfPlayerWithin, test(IfAxisAligned, go(shoot))).with(P::R2, 128 * 128),
            )
            .with(P::Frames, gap),
        );
    }
    decisions.push(action(ChasePlayer).with(P::Speed, speed));
    let mut attack = vec![action(FacePlayer)];
    if s == Heavy {
        // The native heavy strike holds the attack pose for sixty ticks,
        // then checks the player's current position before applying damage.
        attack.push(action(HeavyStrike));
    } else {
        attack.extend([action(StandStill), wait(windup), action(MeleeAttack)]);
    }
    attack.extend([wait(recovery), go(if s == Skirmish { retreat } else { base })]);
    let mut cast = vec![action(MarkTime), action(KiBlast)];
    if matches!(s, Volley | Final | Frieza) {
        cast.extend([wait(6), action(KiBlast)]);
    }
    cast.extend([wait(16), go(base)]);
    let mut chain = vec![];
    if s == EarlyPressure {
        chain.extend([action(FacePlayer), action(StandStill), wait(windup)]);
    }
    chain.extend([
        action(MeleeAttack), wait(if s == EarlyPressure { 12 } else { 6 }),
        action(MeleeAttack), wait(32), go(base),
    ]);
    [
        branch(Selector, decisions),
        branch(Sequence, attack),
        branch(Sequence, cast),
        branch(
            Sequence,
            vec![
                action(MarkTime2),
                branch(ParallelAny, vec![action(Block), wait(20)]),
                go(strike),
            ],
        ),
        branch(
            Sequence,
            vec![
                branch(
                    ParallelAny,
                    vec![action(BackOffFacingPlayer).with(P::Speed, 320), wait(20)],
                ),
                go(base),
            ],
        ),
        branch(Sequence, chain),
    ]
}

pub(super) fn install(data: &mut GameData) -> Result<(), String> {
    // Standard damage, block and knockback. The criminal's full aux tree
    // would change to its own escape state near death.
    let hit = data.aux.get(&12).ok_or("Missing standard hit reaction")?.clone();
    for &s in ALL {
        let base = BASE + STRIDE * s as u16;
        for (offset, node) in states(s, base).into_iter().enumerate() {
            let state = base + offset as u16;
            if data.states.contains_key(&state) || data.aux.contains_key(&state) {
                return Err(format!("Combat state {state} already in use"));
            }
            let mut tree = BehTree { state, nodes: vec![] };
            node.append(&mut tree);
            data.states.insert(state, Arc::new(tree));
            data.aux.insert(state, Arc::clone(&hit));
        }
    }
    Ok(())
}

#[test]
fn every_stage_has_a_controller_and_every_style_is_used() {
    let mut used = std::collections::BTreeSet::new();
    for q in crate::legacy::all_steps().filter(|q| q.level != 0) {
        for stage in 0..super::stages(q.id) {
            used.insert(start(q.id, stage));
        }
    }
    assert_eq!(used.len(), ALL.len());
}
