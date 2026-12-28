//! Party and timeline rules shared by Flight, arrivals and the save codec.
use super::{
    all_steps, current, done, eras, heal, second, shown, AreaId, Change, GameData, Move, Quest, Story, World,
};
use crate::{
    campaign::Fighter::{self, *},
    rng::Rng,
};
const TEAM: [(Fighter, &str); 5] = [
    (Goku, "Goku"),
    (Gohan, "Gohan"),
    (Piccolo, "Piccolo"),
    (Vegeta, "Vegeta"),
    (FutureTrunks, "Trunks"),
];
pub(super) const TIMELINE: &str = "ii.timeline";
const BALLS: [&str; 7] = [
    "ii.ball.1", "ii.ball.2", "ii.ball.3", "ii.ball.4", "ii.ball.5", "ii.ball.6", "ii.ball.7",
];

// Pre-hunt slots that have already entered the Games keep their actual
// history. Do not insert missing rewards, rewind the story or re-run fights.
pub(super) fn historical(s: &Story, key: &str) -> bool {
    (matches!(key, "ii.dende" | "ii.wishes") || BALLS.contains(&key))
        && !eras::has(s, TIMELINE)
        && s.ledger().is_some_and(|b| b.quests.contains_key("ii.games"))
}

const RESERVE: &str = "ii.reserve";
const RETURN: &str = "ii.future.revisit";
const PICCOLO: i32 = 54;
const SALE: [(&str, i32, u32); 3] = [
    ("Rice ball  125 Z", 1, 125),
    ("Burger  350 Z", 3, 350),
    ("Steak  1550 Z", 7, 1550),
];
type Entry = (&'static str, Change, usize);

#[test]
fn hunt_preserves_existing_save_markers() {
    use super::{battle, shown};
    let mut old = 0;
    let mut new = 0;
    for (i, q) in all_steps().enumerate() {
        let index = if BALLS.contains(&q.id) || matches!(q.id, "ii.dende" | "ii.wishes") {
            new += 1;
            156 + new
        } else {
            old += 1;
            old - 1
        };
        assert_eq!((shown(i), battle(i)), (10200 + index, 10400 + index), "{}", q.id);
    }
    assert_eq!((old, new), (157, 9));
}

pub(super) fn install(data: &mut GameData) -> Result<(), String> {
    super::third::install(data)?;
    // Keep the Classic guest and its no-XP flag intact. Only this campaign
    // has a persistent Piccolo with his own moves, XP, gear and party slot.
    let mut form = data.form(49).ok_or("Missing Piccolo")?.clone();
    if data.form(PICCOLO).is_some() || data.chars.iter().any(|c| c.index == Piccolo.slot() as i32) {
        return Err("Legacy party slot in use".into());
    }
    let mut c = data.chars.iter().find(|c| c.index == 1).ok_or("Missing Gohan")?.clone();
    c.name = "Piccolo".into();
    c.index = Piccolo.slot() as i32;
    c.form = PICCOLO;
    c.forms = vec![PICCOLO];
    c.skills = vec![7, 17];
    c.in_party = false;
    form.id = PICCOLO;
    form.char_ = c.index;
    form.flags |= 16;
    data.forms.push(form);
    data.chars.push(c);
    // The second-stage breakthrough uses the alternate Super Gohan form
    // with a higher power bonus. It is only granted by the arena event.
    let ss = data
        .forms
        .iter_mut()
        .find(|f| f.id == 17)
        .ok_or("Missing Super Gohan")?;
    ss.b_pow += 7;
    ss.b_str += 4;
    Ok(())
}
pub(super) fn future(s: &Story) -> bool {
    !done(s, "ii.depart.future") || done(s, "ii.farewell") && !done(s, "ii.report")
}
pub(super) fn unlocked(s: &Story, room: usize) -> bool {
    // Training and the three future maps use their own visit history.
    if room < 42 || (room <= 45) != future(s) {
        return false;
    }
    // Pre-8E slots could rest on the island before the shore fight.
    if room == second::room(298) && current(s).is_some_and(|i| all_steps().nth(i).unwrap().id == "ii.seventeen") {
        return true;
    }
    all_steps().any(|q| q.room == room && s.ledger().is_some_and(|b| b.quests.contains_key(q.id)))
}
pub(super) fn open(s: &Story) -> bool {
    done(s, "ii.city") && !future(s)
}
pub(super) fn offers(s: &Story, room: usize) -> Vec<Entry> {
    SALE.iter()
        .enumerate()
        .filter_map(|(i, &(label, item, price))| {
            (open(s) && s.zenie >= price && s.supply(item) < i32::from(crate::story::SUPPLY_MAX)).then_some((
                label,
                Change::Buy(i),
                room,
            ))
        })
        .collect()
}
// Offers are ordered by price. A full cheap stack can leave room for
// the next item even when the current wallet cannot pay for it.
pub(super) fn unavailable(s: &Story) -> &'static str {
    match SALE.iter().position(|&(_, item, _)| s.supply(item) < i32::from(crate::story::SUPPLY_MAX)) {
        Some(0) => "Need 125 Z",
        Some(1) => "Need 350 Z",
        Some(2) => "Need 1550 Z",
        _ => "Bag full",
    }
}
pub(super) fn buy(s: &mut Story, id: usize) {
    if !offers(s, 0).iter().any(|v| v.1 == Change::Buy(id)) {
        return;
    }
    let (_, item, price) = SALE[id];
    s.add_zenie(-i64::from(price));
    s.add_supply(item, 1);
}
fn lead(s: &Story) -> Option<Fighter> {
    TEAM.iter().find(|(id, _)| id.slot() == s.current as usize).map(|t| t.0)
}
fn required(s: &Story) -> Option<Fighter> {
    let id = all_steps().nth(current(s)?)?.id;
    match id {
        "ii.virus" | "ii.pass" if eras::has(s, TIMELINE) => Some(Gohan),
        "ii.games" if eras::has(s, TIMELINE) => Some(Goku),
        "ii.home" | "ii.virus" | "ii.duel" | "ii.dende" | "ii.ball.4" | "ii.wishes" => Some(Goku),
        "ii.dream" | "ii.second.chamber" | "ii.mastery" | "ii.juniors" | "ii.awaken" | "ii.fall"
        | "ii.sacrifice" | "ii.victory" => Some(Gohan),
        "ii.gravity" | "ii.nineteen" | "ii.eighteen" | "ii.second.form" => Some(Vegeta),
        "ii.gero" | "ii.union" | "ii.imperfect" | "ii.seventeen" | "ii.absorb17" | "ii.cooler" => Some(Piccolo),
        "ii.blueprints" | "ii.first.chamber" | "ii.perfect" | "ii.repair" => Some(FutureTrunks),
        _ => None,
    }
}
fn absence(s: &Story, id: Fighter) -> Option<&'static str> {
    match id {
        Goku if !eras::has(s, eras::RETURNED) => Some(eras::RETURNED),
        Goku if done(s, "ii.sacrifice") => Some("iii.other_world"),
        Goku if done(s, "ii.virus") && !done(s, "ii.cure") => Some("ii.cure"),
        Goku if eras::has(s, TIMELINE) && done(s, "ii.home") && !done(s, "ii.mastery") => Some("ii.mastery"),
        Piccolo if eras::has(s, TIMELINE) && !done(s, "ii.city") => Some("ii.city"),
        Vegeta if eras::has(s, TIMELINE) && !done(s, "ii.cargo") => Some("ii.cargo"),
        FutureTrunks if eras::has(s, eras::RETURNED) && !done(s, "ii.south") => Some(RETURN),
        _ => None,
    }
}
fn eligible(s: &Story, id: Fighter) -> bool {
    s.ledger().is_some_and(|l| l.roster.contains_key(&id))
        && absence(s, id).is_none()
        && (!future(s) || id == FutureTrunks)
        // The post-Games scene now defaults to Piccolo. Older saves
        // and players returning to the farewell as Gohan remain valid.
        && (!current(s).is_some_and(|i| all_steps().nth(i).unwrap().id == "ii.farewell")
            || matches!(id, Piccolo | Gohan))
        && required(s).is_none_or(|target| target == id)
}
pub(super) fn party(s: &Story, room: usize) -> Vec<Entry> {
    TEAM.iter()
        .filter_map(|&(id, name)| eligible(s, id).then_some((name, Change::Leader(id.slot()), room)))
        .collect()
}
pub(super) fn select(s: &mut Story, id: Fighter) {
    if lead(s) != Some(id) {
        s.ledger_mut().unwrap().roster.get_mut(&id).unwrap().absent_until = None;
        let moved = s.handoff(id, RESERVE, true);
        debug_assert!(moved);
    }
    // Project only the active fighter onto the Classic party. Story
    // absences differ from reserves that can be recalled through Flight.
    for (who, _) in TEAM {
        if who == id {
            continue;
        }
        let until = absence(s, who).unwrap_or(RESERVE);
        if let Some(member) = s.ledger_mut().unwrap().roster.get_mut(&who) {
            member.absent_until = Some(until.into());
        }
    }
    s.apply_party();
}
pub(super) fn choose(s: &mut Story, slot: usize) {
    if let Some((who, _)) = TEAM.into_iter().find(|(id, _)| id.slot() == slot && eligible(s, *id)) {
        select(s, who)
    }
}
pub(super) fn assign(s: &mut Story) {
    if !eras::has(s, second::JOURNEY) {
        return;
    }
    let id = lead(s)
        .filter(|&id| eligible(s, id))
        .or_else(|| TEAM.into_iter().find(|&(id, _)| eligible(s, id)).map(|t| t.0))
        .expect("No eligible leader");
    select(s, id);
}
fn unlock(s: &mut Story, id: Fighter, event: &str, form: i32, skills: &[i32]) {
    s.event(event);
    s.learn(
        id,
        20,
        Move {
            event: Some(event.into()),
            ..Default::default()
        },
    );
    s.set_loadout(id, skills);
    let c = &mut s.chars[id.slot()];
    c.form = form;
    c.ss_gauge = c.rec.max_ep;
}
pub(super) fn reward(s: &mut Story, key: &str, data: &GameData, rng: &mut Rng) {
    match key {
        "ii.loss" => unlock(s, FutureTrunks, key, 56, &[7, 4, 20]),
        "ii.return" => {
            let ok = eras::return_to_earth(s);
            debug_assert!(ok);
        }
        "ii.home" => {
            for (id, skill) in [(Gohan, 17), (Vegeta, 2), (Piccolo, 17)] {
                let template = data.chars.iter().find(|c| c.index == id.slot() as i32).unwrap();
                s.register(id, template);
                s.catch_up(id, key, 32, data.curve(), template, rng);
                s.learn(id, skill, Move::default());
                s.set_loadout(id, &[7, skill]);
            }
        }
        "ii.city" => s.add_zenie(400),
        "ii.gravity" => unlock(s, Vegeta, key, 28, &[7, 2, 20]),
        "ii.training.end" => {
            // Three years of practice. Keep points and equipment the player
            // chose and give the younger fighter a sturdier training build.
            let r = &mut s.chars[Gohan.slot()].rec;
            r.max_hp += 15;
            r.hp = r.max_hp;
            r.str_ += 2;
            r.end += 2;
        }
        "ii.south" => s.event(RETURN),
        "ii.eighteen" => select(s, Piccolo),
        "ii.seventeen" => heal(s),
        "ii.second.form" => {
            select(s, FutureTrunks);
            heal(s);
        }
        "ii.union" => {
            s.event(key);
            let rec = &mut s.chars[Piccolo.slot()].rec;
            rec.max_hp += 18;
            rec.hp = rec.max_hp;
            rec.str_ += 3;
            rec.end += 2;
            s.learn(
                Piccolo,
                8,
                Move {
                    event: Some(key.into()),
                    ..Default::default()
                },
            );
            s.set_loadout(Piccolo, &[7, 17, 8]);
        }
        "ii.cure" => s.event(key),
        "ii.first.chamber" => {
            s.learn(Vegeta, 10, Move::default());
            s.set_loadout(Vegeta, &[7, 2, 20, 10]);
        }
        "ii.absorb17" | "ii.absorb18" | "ii.farewell" | "ii.report" => s.event(key),
        "ii.mastery" => {
            s.event(TIMELINE);
            s.learn(Gohan, 15, Move::default());
            unlock(s, Gohan, key, 16, &[7, 17, 20, 15]);
        }
        "ii.dende" => s.event("ii.radar"),
        "ii.wishes" => s.event("ii.balls.returned"),
        id if BALLS.contains(&id) => {
            s.ledger_mut().unwrap().rewards.insert(format!("collect.{id}"));
        }
        "ii.games" => s.event(eras::CELL[0]),
        "ii.awaken" => {
            s.event(key);
            s.learn(
                Gohan,
                6,
                Move {
                    event: Some(key.into()),
                    ..Default::default()
                },
            );
            s.set_loadout(Gohan, &[7, 6, 20, 15]);
            let c = &mut s.chars[Gohan.slot()];
            c.form = 17;
            c.ss_gauge = c.rec.max_ep;
            heal(s);
        }
        "ii.sacrifice" => s.event(eras::CELL[2]),
        "ii.victory" => {
            s.event(eras::CELL[1]);
            let gohan = &mut s.chars[Gohan.slot()];
            gohan.form = 10;
            gohan.ss_gauge = 0;
            select(s, Piccolo);
        }
        "ii.future.cell" => s.event(eras::CELL[3]),
        "ii.sleeve" | "ii.egg" | "ii.chip" | "ii.rescue" => {
            s.ledger_mut().unwrap().rewards.insert(format!("collect.{key}"));
            if key == "ii.rescue" {
                s.chars[Gohan.slot()].rec.points += 2
            }
        }
        "ii.music" => s.add_supply(3, 1),
        "ii.meal" => s.add_supply(7, 2),
        "ii.tien" => s.chars[Vegeta.slot()].rec.points += 1,
        "ii.repair" => s.chars[FutureTrunks.slot()].rec.points += 1,
        "ii.cooler" => s.chars[Piccolo.slot()].rec.points += 2,
        _ => {}
    }
}

// Commit the story and its random stream together only after the arrival
// has passed the same checks as a real save, including the four outcomes.
pub(super) fn depart(w: &mut World, from: AreaId) -> bool {
    let mut s = w.story.clone();
    let Some(i) = current(&s) else { return false };
    let q = all_steps().nth(i).unwrap();
    if q.id != second::EXIT
        || from.area != q.room as i32 + 1
        || !valid(&s)
        || !s.valid_party()
        || !s.ledger_mut().unwrap().finish(q.id, Quest::Complete)
    {
        return false;
    }
    s.set_flag(shown(i), false);
    s.event("iii.other_world");
    select(&mut s, Goku);
    if !eras::Crossing::ToOtherWorld.apply(&mut s, &w.data, &mut w.rng) {
        return false;
    }
    w.story = s;
    true
}
pub(super) fn valid(s: &Story) -> bool {
    let Some(l) = s.ledger() else { return false };
    let past = eras::has(s, eras::SECOND);
    if !done(s, "ii.training")
        || done(s, second::EXIT) != past
        || !l.roster.contains_key(&FutureTrunks)
        || !past && l.roster.len() != if done(s, "ii.home") { 5 } else { 2 }
        || ![
            (eras::RETURNED, "ii.return"),
            (RETURN, "ii.south"),
            ("ii.radar", "ii.dende"),
            ("ii.balls.returned", "ii.wishes"),
            (eras::CELL[0], "ii.games"),
            (eras::CELL[1], "ii.victory"),
            (eras::CELL[2], "ii.sacrifice"),
            (eras::CELL[3], "ii.future.cell"),
        ]
        .iter()
        .all(|&(event, q)| eras::has(s, event) == done(s, q))
        || ![
            "ii.loss",
            "ii.gravity",
            "ii.union",
            "ii.cure",
            "ii.absorb17",
            "ii.absorb18",
            "ii.mastery",
            "ii.awaken",
            "ii.farewell",
            "ii.report",
        ]
        .iter()
        .all(|id| eras::has(s, id) == done(s, id))
        || (!eras::has(s, TIMELINE) && l.quests.contains_key("ii.dende"))
        || (!past && done(s, "ii.ball.4") && s.chars[Goku.slot()].rec.level < 40)
        || !["ii.sleeve", "ii.egg", "ii.chip", "ii.rescue"]
            .iter()
            .chain(BALLS.iter())
            .all(|id| l.rewards.contains(&format!("collect.{id}")) == done(s, id))
    {
        return false;
    }
    if past {
        return super::third::valid(s);
    }
    for &(who, _) in &TEAM {
        let Some(m) = l.roster.get(&who) else {
            if who == Goku || done(s, "ii.home") {
                return false;
            }
            continue;
        };
        if who.slot() >= s.chars.len() {
            return false;
        }
        let form = s.chars[who.slot()].form;
        let correct = match who {
            Goku => m.learned.contains_key(&14) == done(s, "ii.return"),
            Gohan => {
                m.learned.contains_key(&20) == done(s, "ii.mastery")
                    && m.learned.contains_key(&6) == done(s, "ii.awaken")
                    && (form == 10 || form == 16 && done(s, "ii.mastery") || form == 17 && done(s, "ii.awaken"))
            }
            Vegeta => {
                m.learned.contains_key(&20) == done(s, "ii.gravity")
                    && (form == 26 || form == 28 && done(s, "ii.gravity"))
            }
            FutureTrunks => {
                m.learned.contains_key(&20) == done(s, "ii.loss")
                    && (form == 55 || form == 56 && done(s, "ii.loss"))
            }
            Piccolo => form == PICCOLO && m.learned.contains_key(&8) == done(s, "ii.union"),
            _ => false,
        };
        if !correct {
            return false;
        }
        let expected = if who.slot() == s.current as usize {
            None
        } else {
            Some(absence(s, who).unwrap_or(RESERVE))
        };
        if m.absent_until.as_deref() != expected {
            return false;
        }
    }
    lead(s).is_some_and(|id| eligible(s, id)) && current(s).is_some_and(|i| i >= super::steps().count())
}
