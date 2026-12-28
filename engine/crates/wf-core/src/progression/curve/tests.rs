use super::*;

fn stock() -> Vec<i64> {
    (0..=150).map(|i| i * (i + 3) * 31).collect()
}

fn reference() -> Character {
    Character {
        index: 0, name: "Test".into(), level: 60, xp: 100,
        hp: 144, ep: 99, str_: 29, pow: 25, end: 22, spd: 42, form: 0,
        growth: [1 << 10, 65536, 0, 0, 1 << 10, 65536, 0, 0],
        skills: vec![], forms: vec![], equip: None, in_party: true,
    }
}

#[test]
fn all_thresholds_and_hud_edges_round_trip() {
    let base = stock();
    let table = trilogy_table(&base).unwrap();
    let rules = Curve { table: &table, first: 1 };
    assert_eq!(rules.at(0), None);
    assert_eq!(rules.at(201), None);
    assert_eq!(rules.level(-1), 1);
    assert_eq!(rules.at(60), Some(17_700));
    for level in 1..=200 {
        let xp = rules.at(level).unwrap();
        assert_eq!(rules.level(xp), level);
        if level > 1 {
            assert_eq!(rules.level(xp - 1), level - 1);
            assert_eq!(rules.remaining(xp - 1), 1);
        }
        if level > 60 {
            let i = (level - 50) as usize;
            assert_eq!(xp - rules.at(level - 1).unwrap(), base[i] - base[i - 1]);
        }
        let rec = Record { level, xp, ..Default::default() };
        assert_eq!(rules.bar(&rec), if level == CAP { 72 } else { 0 });
    }
    assert_eq!(rules.remaining(i64::MAX), 0);
    assert_eq!(rules.bar(&Record { level: 1, xp: 5, ..Default::default() }), 36);
    assert!(trilogy_table(&base[..100]).is_err());
    assert!(trilogy_table(&vec![0; 151]).is_err());
    let mut overflow = base;
    overflow[150] = i64::MAX;
    assert!(trilogy_table(&overflow).is_err());
}

#[test]
fn early_growth_preserves_allocations_and_reaches_each_reference_budget() {
    let table = trilogy_table(&stock()).unwrap();
    let rules = Curve { table: &table, first: 1 };
    for i in 0..9 {
        let mut c = reference();
        c.hp += i * 11;
        c.ep += i * 2;
        c.str_ += i;
        c.end -= i;
        let mut r = early_record(&c, 1);
        let mut rng = Rng::from_seed(42);
        let start = rng;
        r.str_ += 1;
        r.points -= 1;
        for lv in [15, 30, 45, 49, 50, 59, 60] {
            assert!(rules.raise(&mut r, lv, &c, &mut rng));
            assert_eq!(r.points, lv / 3);
            assert_eq!(r.str_, early_record(&c, lv).str_ + 1);
        }
        assert_eq!(rng, start);
        assert_eq!((r.max_hp, r.max_ep, r.spd), (c.hp, c.ep, c.spd));
        assert_eq!((r.str_ + 6, r.pow + 7, r.end + 7), (c.str_, c.pow, c.end));
        assert_eq!(r.points, 20);
        assert!(!rules.raise(&mut r, 50, &c, &mut rng));
    }
}

#[test]
fn batched_rewards_match_individual_levels_and_saturate_without_wrap() {
    let table = trilogy_table(&stock()).unwrap();
    let rules = Curve { table: &table, first: 1 };
    let c = reference();
    let mut a = early_record(&c, 1);
    let mut b = a.clone();
    let mut ra = Rng::from_seed(77);
    let mut rb = ra;
    assert!(rules.award(&mut a, i64::MAX, Some(&c), &mut ra));
    for level in 2..=CAP {
        assert!(rules.raise(&mut b, level, &c, &mut rb));
    }
    assert_eq!((a.clone(), ra), (b.clone(), rb));
    assert_eq!(a.points, 21 + 140 * 3);
    for gain in [i64::MIN, 0, 1, i64::MAX] {
        assert!(!rules.award(&mut a, gain, Some(&c), &mut ra));
        assert_eq!(a, b);
    }
    assert_eq!(crate::progression::xp_gain(i64::MAX, 512), i64::MAX);
}

#[test]
fn classic_keeps_the_original_floor_rolls_and_overflow_behavior() {
    let base = stock();
    let rules = Curve { table: &base, first: 50 };
    let c = reference();
    let mut a = crate::progression::new_game_record(&c);
    let mut b = a.clone();
    let mut rng = Rng::from_seed(82);
    let mut reference_rng = rng;
    assert_eq!(rules.level(0), 50);
    assert!(rules.raise(&mut a, 77, &c, &mut rng));
    level_up(&mut b, &c.growth, 60, 77, &mut reference_rng);
    b.xp = base[27];
    assert_eq!((a.clone(), rng), (b, reference_rng));
    a.xp = u32::MAX as i64;
    assert!(!rules.award(&mut a, 1, Some(&c), &mut rng));
    assert_eq!((a.xp, a.level), (0, 50));
}

#[test]
fn mandatory_returns_are_once_per_fighter_and_never_erase_training() {
    use crate::campaign::Fighter::*;
    let table = trilogy_table(&stock()).unwrap();
    let rules = Curve { table: &table, first: 1 };
    let mut rng = Rng::from_seed(1);
    let mut s = crate::story::Story::default();
    s.progress.0 = Some(Box::default());
    let c = reference();
    for id in [Goku, Gohan] { s.register(id, &c); }
    rules.award(&mut s.chars[0].rec, 12345, Some(&c), &mut rng);
    let prior = s.chars[0].rec.clone();
    assert!(!s.catch_up(Goku, "join", 30, rules, &c, &mut rng));
    assert!(!s.catch_up(Goku, "join", 60, rules, &c, &mut rng));
    assert_eq!(s.chars[0].rec, prior);
    assert!(s.catch_up(Gohan, "join", 30, rules, &c, &mut rng));
    assert_eq!(s.chars[1].rec, early_record(&c, 30));
    assert!(!s.catch_up(Gohan, "join", 45, rules, &c, &mut rng));
    assert_eq!(s.chars[1].rec.level, 30);
}
