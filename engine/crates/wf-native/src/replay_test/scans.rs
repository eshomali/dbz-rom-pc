//! Discover and verify Scouter actions using controller-only branches from a
//! played prefix. No progression from a probe is merged with the base run.
use super::*;
use std::collections::{BTreeMap, BTreeSet};
use wf_core::{
    input::{A, DOWN, L, LEFT, RIGHT, SELECT, UP},
    menu::{self, scouter, Screen},
    world::{Body, World},
};

fn world(a: &App) -> &World {
    a.sim.as_any().unwrap().downcast_ref::<StorySim>().unwrap().world()
}

fn step(a: &mut App, keys: &mut Vec<(u16, usize)>, key: u16, n: usize) {
    keys.push((key, n));
    for _ in 0..n {
        a.sim.step(&[key], &mut Vec::new());
    }
}

fn aim(p: i32, v: i32, t: i32, low: u16, high: u16) -> u16 {
    let ahead = p + 4 * v;
    if ahead < t * 256 { high } else if ahead > t * 256 + 255 { low } else { 0 }
}

fn grid(a: &App) -> Option<&scouter::Scout> {
    let Screen::MapScreen(s) = world(a).menu.stack.last()? else { return None };
    s.scout.as_deref()
}

fn scan(a: &mut App, db: u16, frame: usize, pan: bool) -> Option<Value> {
    let mut keys = vec![];
    let bit = 0x380 + i32::from(db);
    let before = world(a).story.flag(bit);
    step(a,&mut keys,SELECT,1);
    step(a,&mut keys,0,95);
    step(a,&mut keys,L,1);
    step(a,&mut keys,0,95);
    let g = grid(a)?;
    // Keep one target while panning. Re-read its screen coordinates after
    // each ordinary D-pad step, including held directions at a grid edge.
    let (index, target) = g.recs.iter().enumerate().filter(|(_, rec)| {
        let [l, t, r, b] = rec.rect;
        rec.db == db && l < r && t < b
            && (pan || (l <= 224 && t <= 144 && r > 16 && b > 16))
    }).min_by_key(|(_, rec)| {
        if !pan { return 0; }
        let [l, t, r, b] = rec.rect;
        ((l + r) / 2 - 120).abs().max(((t + b) / 2 - 80).abs())
    })?;
    let initial = target.rect;
    let limit = if pan { 450 } else { 100 };
    for _ in 0..limit {
        let g=grid(a)?;
        if let Some(rec) = g.sel.and_then(|k|g.recs.get(k as usize)).filter(|r|r.db==db) {
            let rect=rec.rect;
            let cursor=[g.cx>>8,g.cy>>8];
            let hp=rec.hp;
            step(a,&mut keys,A,1);
            step(a,&mut keys,0,90);
            let w=world(a);
            let Screen::MapScreen(shown)=w.menu.shown.as_deref()? else{return None};
            let info=shown.info.as_deref()?;
            if info.db!=db || info.hp!=hp || !w.story.flag(bit) || info.oam.is_none() {return None;}
            let area=w.field.as_ref().map(|f|[f.area.world,f.area.area,f.area.variant]);
            return Some(json!({"at":frame,"steps":keys,"db":db,"area":area,"cursor":cursor,
                "hp":hp,"rect":rect,"initial":initial,"sprite":info.sprite,"prior":before,"flag":bit}));
        }
        let [l, t, r, b] = g.recs.get(index)?.rect;
        let (x, y) = ((l + r) / 2, (t + b) / 2);
        let (x, y) = if pan { (x, y) } else { (x.clamp(16, 224), y.clamp(16, 144)) };
        let mask=aim(g.cx,g.vx,x,LEFT,RIGHT)|aim(g.cy,g.vy,y,UP,DOWN);
        step(a,&mut keys,mask,1);
    }
    None
}

#[test]
#[ignore = "requires a private earned Continue slot, controller inputs and local content"]
fn survey() {
    let pan = std::env::var("WF_SCAN_PAN").as_deref() == Ok("1");
    let root=Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..").canonicalize().unwrap();
    let dir=Path::new(&std::env::var_os("WF_SCAN_DIR").unwrap()).canonicalize().unwrap();
    let checks=root.join("checks");
    assert!(dir!=checks && dir.starts_with(&checks) && !dir.join("saves").exists());
    let mut a=default_args(dir.clone());
    a.campaign=legacy::ID.into();
    a.no_mods=true;
    a.content=root.join("userdata/content");
    a.story_launch=Some(Some(0));
    lab::configure(&mut a).unwrap();
    fs::create_dir_all(&a.profile.root).unwrap();
    fs::copy(dir.join("start.sav"),a.profile.root.join("slot1.sav")).unwrap();
    let mut app=make_app(&a,load_packs(&a).unwrap()).unwrap();
    let mut log=io::BufWriter::new(fs::File::create_new(dir.join("hits.jsonl")).unwrap());
    let mut lookup=BTreeMap::new();
    let mut seen=BTreeMap::new();
    let mut tried=BTreeMap::new();
    let mut done:BTreeSet<u16>=serde_json::from_slice(&fs::read(dir.join("skip.json")).unwrap()).unwrap();
    let mut frame=0usize;
    let mut prev=0;
    for command in fs::read_to_string(dir.join("masks.txt")).unwrap().split_whitespace(){
        let (mask,n)=command.split_once(',').unwrap();
        let mask:u16=mask.parse().unwrap();
        let n:usize=n.parse().unwrap();
        assert!(mask<1024 && (1..=100000).contains(&n) && frame+n<=6000000);
        for _ in 0..n {
            app.sim.step(&[mask],&mut Vec::new());
            frame+=1;
            let prior=prev;
            prev=mask;
            let w=world(&app);
            let Some(f)=w.field.as_ref() else{continue};
            if f.area.world==99 {continue;}
            let Some(data)=scouter::data(w) else{continue};
            let cam=w.cameras[0].rect;
            let can=mask&SELECT==0 && prior&SELECT==0 && !menu::active(w) && !w.menu.scripted
                && !f.busy && f.item_get.is_none() && !f.held && f.flight.is_none()
                && matches!(f.mode,wf_core::field::Mode::Normal) && !wf_core::scene::frozen(w)
                && w.scene.depth==0 && w.player_idx(0).is_some_and(|i|w.pl_ref(i).rec.hp>0);
            let mut targets=vec![];
            for e in w.ents.iter().filter(|e|!e.removed) {
                let (a,ty)=match &e.body {
                    Body::Player(p)=>(&p.a,None),
                    Body::Enemy(p)=>(&p.a,Some(p.ty)),
                    Body::Hand(h)=>(&h.a,Some(54)),
                    Body::Npc(p)=>(&p.a,None),
                    _=>continue,
                };
                let Some(sp)=a.sprite else{continue};
                let Some(db)=*lookup.entry((sp,ty)).or_insert_with(||data.field_lookup(sp+9,ty,true).map(|n|n as u16)) else{continue};
                let x=(a.x>>8)-cam.x0;
                let y=(a.y>>8)-cam.y0;
                let row=seen.entry(db).or_insert([0usize;4]);
                row[0]+=1;
                if !can {continue;}
                row[1]+=1;
                if (0..=240).contains(&x) && (8..=184).contains(&y) {
                    row[2]+=1;
                } else if !pan {
                    continue;
                }
                if done.contains(&db) || targets.contains(&db){continue;}
                let attempt=tried.entry(db).or_insert((0,0));
                if frame<attempt.0 || attempt.1>=24{continue;}
                *attempt=(frame+24,attempt.1+1);
                row[3]+=1;
                targets.push(db);
            }
            if targets.is_empty(){continue;}
            let prefix=app.sim.snapshot().unwrap();
            let hash=app.sim.state_hash();
            for db in targets {
                if let Some(hit)=scan(&mut app,db,frame,pan) {
                    writeln!(log,"{hit}").unwrap();
                    log.flush().unwrap();
                    done.insert(db);
                }
                assert!(app.sim.restore(&prefix));
                assert_eq!(hash,app.sim.state_hash());
            }
        }
    }
    fs::write(dir.join("census.json"),serde_json::to_vec(&seen).unwrap()).unwrap();
    println!("Scouter {frame} frames, {} active entries, {} known",seen.len(),done.len());
}
