//! Correct stock Trilogy handlers in memory. Keep Classic, mod scripts,
//! extracted content and the save identity intact.
use super::{BTreeMap, Packs};

pub(super) fn restore(packs: &Packs, scripts: &[Option<String>], files: &mut BTreeMap<String, String>) {
    if !packs.packs.iter().any(|p| p.info.id == wf_core::legacy::ID) {
        return;
    }
    let overridden = |path: &str| packs.packs.iter().skip(1).any(|p| {
        p.src.exists(path) || p.src.exists(&format!("{path}.derive.json"))
    });
    // Only the straw branch has the wrong setter. Keep the stock energy
    // calculation, consumption, clamping and transformed character gauges.
    for item in 10..=19 {
        let Some(Some(id)) = scripts.get(item) else { continue };
        let path = format!("scripts/inline/{id}.rhai");
        if overridden(&path) {
            continue;
        }
        let Some(src) = files.get_mut(&path) else { continue };
        if src.contains("if is_equipped(118) != 0 {")
            && src.contains("set_energy(get_energy() + ")
            && src.contains(&format!("take_item({item});"))
            && src.matches("set_hp(get_energy() + ").count() == 1
        {
            *src = src.replace("set_hp(get_energy() + ", "set_energy(get_energy() + ");
        }
    }
    // Rhai's signed i32 expressions cannot represent a full u32 wallet.
    // Send the delta to the shared saturating wallet operation instead.
    for (id, delta) in [(2, "+ 1"), (38, "+ 100"), (229, "+ p(1)"), (179, "- 5500")] {
        let path = format!("scripts/events/s{id:03}.rhai");
        if overridden(&path) {
            continue;
        }
        let Some(src) = files.get_mut(&path) else { continue };
        let old = format!("set_zenie(get_zenie() {delta});");
        if src.matches(&old).count() != 1 {
            continue;
        }
        if id == 179 {
            // A separate NPC sells item 23 outside Shop. Decline before
            // accepting payment for a full stack. A negative getter denotes
            // a balance above i32::MAX, which always covers this purchase.
            let check = "if get_zenie() >= 5500 {";
            if !src.contains(check) || !src.contains("give_item(23);") {
                continue;
            }
            *src = src.replace(check, "if item_count(23) >= 255 { return 8; }
    if get_zenie() < 0 || get_zenie() >= 5500 {");
        }
        let change = delta.trim_start_matches("+ ").replace("- ", "-");
        *src = src.replace(&old, &format!("adjust_zenie({change});"));
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use wf_content::{MemSource, Pack, PackInfo};

    fn pack(id: &str, files: MemSource) -> Pack {
        Pack { info: PackInfo { id: id.into(), ..Default::default() }, src: Box::new(files) }
    }

    #[test]
    fn only_trilogy_stock_drinks_and_wallet_operations_change() {
        let mut packs = Packs { packs: vec![pack("base", MemSource::default())], warnings: vec![] };
        let mut files = BTreeMap::new();
        let mut scripts = vec![None; 21];
        for item in 9..=20 {
            scripts[item] = Some(format!("test{item}"));
            let src = format!("if is_equipped(118) != 0 {{ set_hp(get_energy() + 5); }}
                else {{ set_energy(get_energy() + 4); }} take_item({item});");
            files.insert(format!("scripts/inline/test{item}.rhai"), src);
        }
        let sale = "scripts/events/s179.rhai";
        files.insert(sale.into(), "if get_zenie() >= 5500 { give_item(23); set_zenie(get_zenie() - 5500); }".into());
        for (id, delta) in [(2, "1"), (38, "100"), (229, "p(1)")] {
            files.insert(format!("scripts/events/s{id:03}.rhai"), format!("set_zenie(get_zenie() + {delta});"));
        }
        let original = files.clone();
        restore(&packs, &scripts, &mut files);
        assert_eq!(files, original);
        packs.packs.push(pack(wf_core::legacy::ID, MemSource::default()));
        restore(&packs, &scripts, &mut files);
        for item in 9..=20 {
            let path = format!("scripts/inline/test{item}.rhai");
            if (10..=19).contains(&item) {
                assert_eq!(files[&path], original[&path].replace("set_hp(", "set_energy("));
            } else {
                assert_eq!(files[&path], original[&path]);
            }
        }
        assert!(files[sale].contains("item_count(23) >= 255"));
        assert!(files[sale].contains("adjust_zenie(-5500)"));
        for (id, delta) in [(2, "1"), (38, "100"), (229, "p(1)")] {
            assert_eq!(files[&format!("scripts/events/s{id:03}.rhai")], format!("adjust_zenie({delta});"));
        }
        let fixed = files.clone();
        restore(&packs, &scripts, &mut files);
        assert_eq!(files, fixed);
        let overrides = original.keys().map(|k| (k.clone(), Vec::new())).collect();
        packs.packs.push(pack("custom", MemSource(overrides)));
        files = original.clone();
        restore(&packs, &scripts, &mut files);
        assert_eq!(files, original);
    }
}
