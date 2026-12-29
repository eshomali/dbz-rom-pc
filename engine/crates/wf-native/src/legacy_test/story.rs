//! Assert party and progression at real arrivals. Negative probes mutate
//! temporary snapshots only, never the world supplying the input recording.
use super::*;
use wf_core::campaign::Quest;
use wf_core::story::Story;

// Drive the actual reading controls. Completed pages are available only
// through Flight and can never replay a scene's rewards.
fn read(sim: &mut Run, goal: &legacy::Step, complete: bool) {
    let Some(step) = legacy::steps().position(|q| q.id == goal.id) else { return };
    let Some((_, _, count)) = legacy::encounters::dialogue(sim.world(), step, complete, 0) else { return };
    let before = sim.world().story.ledger().unwrap().clone();
    sim.press(if complete { SELECT } else { A });
    sim.press(wf_view::buttons::L);
    if complete {
        for _ in 0..legacy::steps().count() {
            if sim.hud().panel == (Panel::Dialogue { step, complete, page: 0 }) { break }
            sim.press(LEFT);
        }
    }
    for page in 0..count {
        assert_eq!(sim.hud().panel, Panel::Dialogue { step, complete, page });
        let (speaker, text, _) = legacy::encounters::dialogue(sim.world(), step, complete, page).unwrap();
        if goal.id == "i.island.roshi" && !complete && page < 2 {
            assert_eq!(speaker, ["Master Roshi", "Goku"][page]);
        }
        assert!(text.lines().count() <= 3 && text.lines().all(|l| l.chars().count() <= 34));
        sim.press(A);
    }
    assert_eq!(sim.hud().panel, if complete { Panel::Flight { row: 0, choice: 0 } } else { Panel::Talk });
    sim.press(B);
    assert_eq!(sim.hud().panel, Panel::Closed);
    assert_eq!(sim.world().story.ledger().unwrap(), &before);
    let phase = if complete { "complete" } else { "approach" };
    eprintln!("R3 dialogue {} {phase} pages {count}", goal.id);
}

fn branch(sim: &mut Run, probe: impl FnOnce(&mut Run)) {
    let start = sim.app.sim.snapshot().unwrap();
    let offset = sim.buttons.len();
    let hash = sim.app.sim.state_hash();
    probe(sim);
    assert!(sim.app.sim.restore(&start));
    sim.buttons.truncate(offset);
    assert_eq!(sim.app.sim.state_hash(), hash);
}

fn meetings(sim: &mut Run, lab: &lab::Lab) {
    let cases = [
        ("i.tien", 4, 7), ("i.chiaotzu", 4, 7), ("i.yamcha", 5, 7),
        ("i.puar", 5, 7), ("i.river.warning", 4, 0), ("i.solar", 6, 0),
    ];
    for (n, (id, room, gain)) in cases.into_iter().enumerate() {
        let prior = sim.world().story.chars[0].rec.xp;
        let open = |sim: &mut Run| {
            let h = sim.hud();
            let rows = legacy::flight(&sim.world().story, h.room, 4, 0, h.extended);
            assert_eq!((rows[4].name, rows[4].count), ("Meet", cases.len() - n));
            sim.press(SELECT);
            for _ in 0..4 { sim.press(DOWN) }
            sim.press(A);
            sim.ready();
            assert_eq!(sim.hud().room, room);
            assert_eq!(sim.hud().panel, Panel::Meeting { n, page: 0 });
        };
        let visible = |sim: &Run, present: bool| {
            if n >= 4 { return }
            let w = sim.world();
            let mut out = wf_view::RenderView::default();
            wf_core::view::render_view(w, &mut out);
            let sheet = w.data.sprite([255, 56, 293, 224][n]).unwrap();
            let mut matches = out.sprites.iter().filter(|s| s.entity == u32::MAX - 32 - n as u32);
            if present {
                let actor = matches.next().expect("missing optional visitor");
                assert_eq!(actor.sheet, format!("sprites/{}", sheet.id));
                let (x, y) = sim.hud().hero;
                assert!((1..=25).contains(&(x.abs_diff(actor.x) + y.abs_diff(actor.y))));
            }
            assert!(matches.next().is_none());
        };
        open(sim);
        visible(sim, true);
        sim.press(B);
        assert_eq!(sim.hud().panel, Panel::Closed);
        if n < 4 {
            assert!(legacy::encounters::hint(sim.world(), &sim.hud()).is_some());
            sim.press(A | wf_view::buttons::L);
            assert_eq!(sim.hud().panel, Panel::Meeting { n, page: 0 });
            sim.press(B);
        }
        assert_eq!(sim.world().story.chars[0].rec.xp, prior);
        side_paths::reload(sim, lab);
        open(sim);
        let count = legacy::encounters::page(sim.world(), n, 0).unwrap().2;
        for p in 0..count {
            assert_eq!(sim.hud().panel, Panel::Meeting { n, page: p });
            let (_, text, _) = legacy::encounters::page(sim.world(), n, p).unwrap();
            assert!(!text.trim().is_empty() && text.lines().count() <= 3);
            assert!(!sim.world().story.ledger().unwrap().rewards.contains(id));
            sim.press(A);
        }
        sim.ready();
        assert!(sim.world().story.ledger().unwrap().rewards.contains(id));
        visible(sim, false);
        side_paths::reload(sim, lab);
        visible(sim, false);
        assert_eq!(sim.world().story.chars[0].rec.xp, prior + gain);
        assert_eq!(sim.hud().goal.unwrap().id, "i.crater");
        eprintln!("R3 meeting {id} room {room} pages {count} xp {gain} saved once");
    }
    assert_eq!(legacy::flight(&sim.world().story, 6, 0, 0, true).len(), 4);
    assert!(legacy::encounters::learned(&sim.world().story));
}

fn delivery(sim: &mut Run, goal: &legacy::Step, lab: &lab::Lab) {
    use wf_core::world::Layer;
    let key = goal.id;
    let count = match key {
        "i.island.return" | "i.bridge.cross" | "i.spirit.guide" => 3,
        "i.detour.lab" => 2,
        _ => return,
    };
    let earned = side_paths::earnings(&sim.world().story);
    let stones = |w: &World| [432, 416, 400].map(|y| {
        w.col.as_ref().unwrap().test(Layer::Walk, 192, y, 224, y + 16)
    });
    let start = stones(sim.world());
    let mut orders = 0;
    for first in 0..count {
        for second in 0..count {
            if first == second { continue }
            let mut order = vec![first, second];
            if count == 3 { order.push(3 - first - second); }
            branch(sim, |sim| {
                sim.press(A);
                sim.press(RIGHT);
                let mut delivered = vec![false; count];
                for (step, &piece) in order.iter().enumerate() {
                    for _ in 0..count {
                        if sim.hud().panel == (Panel::Deliver { choice: piece }) { break }
                        sim.press(RIGHT);
                    }
                    assert_eq!(sim.hud().panel, Panel::Deliver { choice: piece });
                    if let Some((_, _, pages)) = legacy::encounters::piece(sim.world(), piece, 0) {
                        sim.press(wf_view::buttons::L);
                        for page in 0..pages {
                            assert_eq!(sim.hud().panel, Panel::Piece { choice: piece, page });
                            sim.press(A);
                        }
                        assert_eq!(sim.hud().panel, Panel::Deliver { choice: piece });
                    }
                    sim.press(A);
                    delivered[piece] = true;
                    if step + 1 == count { break }
                    assert!(legacy::encounters::piece(sim.world(), piece, 0).is_none());
                    for _ in 0..count {
                        if sim.hud().panel == (Panel::Deliver { choice: piece }) { break }
                        sim.press(LEFT);
                    }
                    sim.press(A); // A duplicate must not pay or complete.
                    assert_eq!(sim.hud().panel, Panel::Deliver { choice: piece });
                    assert_eq!(sim.hud().goal.unwrap().id, key);
                    sim.press(B);
                    side_paths::reload(sim, lab);
                    let flags = legacy::delivery::list(&sim.world().story, key);
                    assert_eq!(flags.into_iter().map(|(_, given)| given).collect::<Vec<_>>(), delivered);
                    assert_eq!(side_paths::earnings(&sim.world().story), earned);
                    if key == "i.bridge.cross" {
                        assert_eq!(stones(sim.world()), [0, 1, 2].map(|i| delivered[i] || start[i]));
                    }
                    sim.fly(0, 0);
                    for _ in 0..200 {
                        if sim.hud().near { break }
                        sim.hold(RIGHT, 1);
                    }
                    sim.hold(0, 6);
                    sim.press(A);
                    sim.press(wf_view::buttons::L);
                    assert_eq!(sim.hud().panel, Panel::Talk, "replayed a completed delivery");
                    sim.press(A);
                    assert!(matches!(sim.hud().panel, Panel::Deliver { .. }));
                }
                sim.ready();
                let book = sim.world().story.ledger().unwrap();
                assert_eq!(book.quests.get(key), Some(&Quest::Complete));
                assert!(!book.events.iter().any(|k| k.starts_with("i.part.")));
                side_paths::reload(sim, lab);
            });
            orders += 1;
        }
    }
    eprintln!("R3 delivery {key} {orders} orders, partial saves and duplicate rejection");
}

fn access(sim: &mut Run, id: &str, lab: &lab::Lab) {
    let h = sim.hud();
    let n = match id {
        "i.landing" | "i.yemma" | "i.revive" => 0,
        "i.bridge.first" | "i.bridge.cross" => 3,
        "i.rescue.girl" | "i.detour.cat" | "i.detour.pet" => 5,
        "i.crater" | "i.raditz" => 6,
        _ => return,
    };
    let rows = legacy::flight(&sim.world().story, h.room, 4, 0, h.extended);
    assert_eq!(rows.iter().find(|r| r.name == "Meet").map_or(0, |r| r.count), n, "{id}");
    if id == "i.landing" || id == "i.bridge.first" {
        reject(sim, lab, |s| { s.ledger_mut().unwrap().rewards.insert("i.solar".into()); });
    }
    // Enter first from Mountain Pass, then from town before the rescue.
    if matches!(id, "i.bridge.first" | "i.rescue.girl") {
        branch(sim, |sim| {
            let mut left = n;
            while left > 0 {
                sim.press(SELECT);
                for _ in 0..4 { sim.press(DOWN) }
                sim.press(A);
                sim.ready();
                let Panel::Meeting { n, .. } = sim.hud().panel else { panic!("missing visit") };
                let count = legacy::encounters::page(sim.world(), n, 0).unwrap().2;
                for _ in 0..count { sim.press(A); }
                sim.ready();
                side_paths::reload(sim, lab);
                left -= 1;
                let h = sim.hud();
                let rows = legacy::flight(&sim.world().story, h.room, 4, 0, h.extended);
                assert_eq!(rows.get(4).map_or(0, |r| r.count), left);
            }
        });
    }
    eprintln!("R3 early {id} visits {n}");
}

fn escape(sim: &mut Run, lab: &lab::Lab) {
    let xp = sim.world().story.chars[0].rec.xp;
    let kills = sim.world().stats.kills;
    sim.press(A);
    assert_eq!(sim.hud().panel, Panel::Talk);
    sim.press(SELECT);
    sim.ready();
    assert_eq!(sim.hud().goal.unwrap().id, "i.spirit.east");
    assert_eq!(sim.world().story.chars[0].rec.xp, xp);
    assert_eq!(sim.world().stats.kills, kills);
    assert!(wf_core::eras::has(&sim.world().story, "i.palace.escape"));
    side_paths::reload(sim, lab);
    for _ in 0..8 {
        let next = sim.hud().goal.unwrap();
        sim.complete(next, lab, "escape");
        if next.id == "i.fruit" {
            assert_eq!(sim.world().story.chars[0].rec.xp, xp + 80);
            side_paths::reload(sim, lab);
            eprintln!("R3 escape i.princess xp 0 saved");
            return;
        }
    }
    panic!("Did not make it out of HFIL");
}

pub(super) fn flash(sim: &mut Run, id: &str) {
    if !matches!(id, "i.landing" | "i.raditz" | "i.restore" | "i.frieza.first" | "ii.spar") {
        return;
    }
    branch(sim, |sim| {
        let allowed = matches!(id, "i.raditz" | "i.frieza.first");
        let paid = sim.world().stats.ep_spent;
        sim.press(SELECT | wf_view::buttons::L);
        assert_eq!(matches!(sim.hud().panel, Panel::Flare { .. }), allowed, "{id}");
        assert_eq!(sim.world().stats.ep_spent - paid, if allowed { 10 } else { 0 });
        if allowed {
            let enemy = sim.world().live_enemies()[0];
            let position = |sim: &Run| {
                let e = sim.world().en_ref(enemy);
                (e.a.x, e.a.y, e.ea.pos.raw, e.ea.pos.frame)
            };
            let start = position(sim);
            sim.hold(0, 20);
            assert_eq!(position(sim), start);
            sim.hold(0, 21);
            assert_eq!(sim.hud().panel, Panel::Closed);
        }
        eprintln!("R3 flare {id} usable {allowed}");
    });
}

// Observe both sides of each real confirmation. A saved slot must survive
// the campaign envelope as well as the classic inner payload.
fn state(sim: &Run, lab: &lab::Lab) -> serde_json::Value {
    use wf_core::campaign::Fighter::*;
    let w = sim.world();
    let s = &w.story;
    let mut saves = Saves::default();
    saves.set(0, Some(save_data(w, true)));
    let bytes = saves.slot_bytes(0);
    let encoded = lab.encode(&bytes).unwrap();
    assert_eq!(lab.decode(&encoded).unwrap(), bytes, "scene save did not round trip");
    let book = s.ledger().unwrap();
    let completed: Vec<_> = book.quests.iter().filter_map(|(k, &v)| (v == Quest::Complete).then_some(k)).collect();
    let active: Vec<_> = book.quests.iter().filter_map(|(k, &v)| (v == Quest::Active).then_some(k)).collect();
    let leader = &s.chars[s.current as usize];
    let hero = &book.roster[&Goku];
    if !wf_core::eras::has(s, wf_core::eras::SECOND) {
        assert!(!book.roster.contains_key(&KidTrunks));
        assert!(!s.chars[KidTrunks.slot()].in_party());
        assert_eq!(s.chars.iter().filter(|c| c.in_party()).count(), 1);
        assert!(leader.in_party());
        for (&who, member) in &book.roster {
            let body = &s.chars[who.slot()];
            assert_eq!(member.absent_until.is_none(), body.in_party());
            for &skill in &body.skills {
                assert!(book.available(who, skill), "unavailable {skill} for {who:?}");
            }
        }
    }
    serde_json::json!({
        "leader": s.current, "form": leader.form, "events": book.events, "rewards": book.rewards,
        "completed": completed, "active": active, "skills": leader.skills, "loadout": hero.loadout,
        "gohan_points": s.chars[1].rec.points, "future_level": s.chars[9].rec.level,
        "future_xp": s.chars[9].rec.xp, "goku_known": hero.learned.keys().collect::<Vec<_>>(),
        "goku_xp": s.chars[0].rec.xp,
    })
}

pub(super) fn before(sim: &mut Run, lab: &lab::Lab, goal: &legacy::Step, route: &str) -> serde_json::Value {
    let w = sim.world();
    let id = goal.id;
    assert!(!goal.label.trim().is_empty() && !goal.line.trim().is_empty());
    assert_eq!(w.story.ledger().unwrap().quests.get(id), Some(&Quest::Active));
    let before = state(sim, lab);
    if route == "full" {
        access(sim, id, lab);
        delivery(sim, goal, lab);
        branch(sim, |sim| {
            read(sim, goal, false);
            side_paths::reload(sim, lab);
        });
        match id {
            "i.crater" => branch(sim, |sim| meetings(sim, lab)),
            "i.princess" => branch(sim, |sim| escape(sim, lab)),
            _ => {}
        }
    }
    // Do not alter the direct controller recording used to enter Snake Way.
    if route == "full" {
        sim.press(A);
        assert_eq!(sim.hud().panel, Panel::Talk);
        sim.press(B);
        assert_eq!(sim.hud().panel, Panel::Closed);
        assert_eq!(sim.hud().goal.unwrap().id, id);
        assert_eq!(state(sim, lab), before, "cancelling changed {id}");
    }
    if route != "deferred" {
        reject(sim, lab, |s| s.current = if s.current == 0 { 9 } else { 0 });
    }
    before
}

fn revisit(sim: &mut Run, lab: &lab::Lab, goal: &legacy::Step) {
    let h = sim.hud();
    let row = |i| legacy::flight(&sim.world().story, h.room, 3, i, h.extended)[3];
    let Some(choice) = (0..row(0).count).find(|&i| row(i).destination() == Some(goal.room)) else {
        eprintln!("R3 return {} {} locked", goal.id, goal.room);
        return;
    };
    let earned = side_paths::earnings(&sim.world().story);
    sim.fly(3, choice);
    assert_eq!(sim.hud().room, goal.room);
    assert_ne!(sim.hud().goal.map(|q| q.id), Some(goal.id));
    let sheet = art::actors(sim.world(), true);
    side_paths::reload(sim, lab);
    assert_eq!(sim.hud().room, goal.room);
    assert_eq!(art::actors(sim.world(), false), sheet);
    assert_eq!(side_paths::earnings(&sim.world().story), earned);
    eprintln!("R3 return {} {} sheet {sheet}", goal.id, goal.room);
}

pub(super) fn after(sim: &mut Run, lab: &lab::Lab, goal: &legacy::Step, route: &str, before: serde_json::Value) {
    use wf_core::campaign::Fighter::*;
    if route == "full" && goal.id != legacy::second::EXIT {
        branch(sim, |sim| {
            read(sim, goal, true);
            side_paths::reload(sim, lab);
            revisit(sim, lab, goal);
        });
        eprintln!("R3 resume {} before after", goal.id);
    }
    let s = &sim.world().story;
    let book = s.ledger().unwrap();
    let after = state(sim, lab);
    assert_eq!(book.quests.get(goal.id), Some(&Quest::Complete));
    if goal.id != legacy::second::EXIT {
        assert_ne!(sim.hud().goal.map(|q| q.id), Some(goal.id));
    }
    match goal.id {
        "i.raditz" => assert_eq!(s.chars[0].form, 2),
        "i.revive" => assert_eq!(s.chars[0].form, 0),
        "i.ginyu" | "i.restore" => {
            assert_eq!(before["loadout"], after["loadout"]);
            assert_eq!(book.available(Goku, 15), goal.id == "i.restore");
            assert_eq!(s.chars[0].skills.contains(&15), goal.id == "i.restore");
            if goal.id == "i.ginyu" {
                reject(sim, lab, |s| {
                    s.ledger_mut().unwrap().roster.get_mut(&Goku).unwrap().restriction.as_mut().unwrap().until = "i.wrong".into();
                });
            }
        }
        "i.frieza.final" => assert_eq!(s.current, FutureTrunks.slot() as i32),
        "ii.return" => assert!(s.current == 0 && book.available(Goku, 14)),
        "ii.virus" | "ii.sacrifice" => assert!(!book.available(Goku, 7)),
        "ii.mastery" => assert!(book.roster[&Gohan].learned.contains_key(&20)),
        "ii.awaken" => assert_eq!(s.chars[1].form, 17),
        "ii.farewell" => assert_eq!(s.current, 9),
        legacy::second::EXIT => {
            for field in ["future_level", "future_xp", "gohan_points", "goku_known"] {
                assert_eq!(before[field], after[field], "lost {field} at the crossing");
            }
            assert_eq!(s.chars[0].skills, [7, 15, 14]);
            assert_eq!(s.chars[0].form, 2);
        }
        _ => {}
    }
    let area = goal.room.checked_sub(legacy::NAMES.len()).map_or_else(
        || if goal.id.starts_with("ii.") { 0 } else { goal.room },
        |index| legacy::second::AREAS[index].0,
    );
    eprintln!("R3 step {}", serde_json::json!({
        "route": route, "id": goal.id, "room": area, "icon": goal.icon, "leader": before["leader"],
        "before": before, "after": after,
    }));
}

fn reject(sim: &Run, lab: &lab::Lab, edit: impl FnOnce(&mut Story)) {
    let mut d = save_data(sim.world(), true);
    edit(&mut d.story);
    let mut copies = Saves::default();
    copies.set(0, Some(d));
    assert!(lab.encode(&copies.slot_bytes(0)).is_err());
}

pub(super) fn town(sim: &Run, key: &str) {
    let s = &sim.world().story;
    let q = &s.ledger().unwrap().quests;
    if key == "i.crater" {
        for id in ["i.rescue.home", "i.detour.sail", "i.detour.sue", "i.detour.pet"] {
            assert_eq!(q.get(id), Some(&Quest::Complete));
        }
    } else if key.starts_with("i.detour.") {
        let rows = legacy::flight(s, sim.hud().room, 3, 0, true);
        for index in 0..rows[3].count {
            assert_ne!(legacy::flight(s, sim.hud().room, 3, index, true)[3].value, legacy::NAMES[9]);
        }
    }
    if matches!(key, "i.yemma" | "i.beam" | "i.restore") {
        assert_eq!(legacy::flight(s, sim.hud().room, 2, 0, true)[2].count, 0);
    }
}

pub(super) fn review(sim: &Run, lab: &lab::Lab, key: &str, choices: &[&str]) {
    let s = &sim.world().story;
    let book = s.ledger().unwrap();
    let done = |id: &str| book.quests.get(id) == Some(&Quest::Complete);
    if done("ii.home") && !done("ii.mastery") || done("ii.sacrifice") {
        assert!(!choices.contains(&"Goku"), "{key}");
    }
    if !done("ii.city") {
        assert!(!choices.contains(&"Piccolo"), "{key}");
    }
    if !done("ii.cargo") {
        assert!(!choices.contains(&"Vegeta"), "{key}");
    }
    if done("ii.games") && !done("ii.victory") {
        let rows = legacy::flight(s, sim.hud().room, 2, 0, true);
        assert_eq!((rows[2].count, rows[3].count), (0, 0));
    }
    match key {
        "ii.virus" | "ii.pass" | "ii.awaken" | "ii.sacrifice" | "ii.victory" => {
            assert_eq!(choices, ["Gohan"]);
        }
        "ii.dende" | "ii.ball.4" | "ii.wishes" | "ii.games" | "ii.duel" => {
            assert_eq!(choices, ["Goku"]);
        }
        _ => {}
    }
    match key {
        "ii.mastery" => reject(sim, lab, |s| s.chars[1].form = 16),
        "ii.awaken" => reject(sim, lab, |s| s.chars[1].form = 17),
        "ii.ball.1" => reject(sim, lab, |s| {
            s.ledger_mut().unwrap().events.remove("ii.radar");
        }),
        "ii.wishes" => {
            for i in 1..=7 {
                let id = format!("ii.ball.{i}");
                assert!(done(&id));
                reject(sim, lab, |s| {
                    s.ledger_mut().unwrap().rewards.remove(&format!("collect.{id}"));
                });
            }
        }
        "ii.games" => {
            assert!(s.chars[0].rec.level >= 40 && done("ii.wishes"));
            reject(sim, lab, |s| {
                s.ledger_mut().unwrap().events.remove("ii.balls.returned");
            });
        }
        _ => {}
    }
}
