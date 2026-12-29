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
    // Yajirobe's four-bit counter tracks claimed chapter rewards. Charging
    // for an empty visit would spend the next chapter's bean in advance.
    let beans = "scripts/events/s230.rhai";
    if !overridden(beans) {
        if let Some(src) = files.get_mut(beans) {
            let charge = "set_flag_bits(350, 4, g(1) + 1);";
            let guarded = "if p(2) > 0 { set_flag_bits(350, 4, g(1) + 1); }";
            if src.contains("set_p(2, g(0) - g(1));")
                && src.contains("if p(2) <= 0 {")
                && src.matches(charge).count() == 1
                && !src.contains(guarded)
                && src.matches("give_item(21);").count() == 2
            {
                *src = src.replace(charge, guarded);
            }
        }
    }
    // The only Super Gloves chest is in a one-way chapter. After the ending,
    // Dende can return that pair once. The default choice leaves it with him.
    let dende = "scripts/events/s208.rhai";
    let chest = "scripts/events/s236.rhai";
    if !overridden(dende) && !overridden(chest)
        && files.get(chest).is_some_and(|s| s.contains("give_equipment(63);") && s.contains("set_flag(198);"))
    {
        if let Some(src) = files.get_mut(dende) {
            recover_gloves(src);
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

fn recover_gloves(src: &mut String) {
    let entry = "fn n0_main() {";
    if src.matches("#{ node:").count() != 11 || !src.contains("set_flag(40);") || !src.contains(entry) {
        return;
    }
    let Some(at) = src.find("    ]") else { return };
    src.insert_str(at, r#"        #{ node: 11, say: "I found the Super Gloves. Take them?\n-No\n-Yes", box: 25, next: 12 },
        #{ node: 12, code: "n12_", entry: "main", next: 13 },
        #{ node: 13, say: "You received the Super Gloves.", box: 0, next: 14 },
        #{ node: 14, end: 0 },
"#);
    *src = src.replacen(entry, "fn n0_main() {
    if get_flag(149) != 0 && not_flag(198) != 0 && equipment_count(63) == 0 { return 11; }", 1);
    src.push_str("
fn n12_main() {
    if get_menu_result() != 1 { return 14; }
    give_equipment(63);
    set_flag(198);
    return;
}
");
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
        let beans = "scripts/events/s230.rhai";
        files.insert(beans.into(), "give_item(21); set_p(2, g(0) - g(1)); set_flag_bits(350, 4, g(1) + 1);
            if p(2) <= 0 { return 9; } give_item(21);".into());
        let dende = "scripts/events/s208.rhai";
        let chest = "scripts/events/s236.rhai";
        let nodes = "#{ node: 0 },\n".repeat(11);
        files.insert(dende.into(), nodes + "    ]\nfn n0_main() { set_flag(40); }");
        files.insert(chest.into(), "give_equipment(63); set_flag(198);".into());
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
        assert!(files[beans].contains("if p(2) > 0 { set_flag_bits(350, 4, g(1) + 1); }"));
        assert!(files[dende].contains("get_flag(149) != 0 && not_flag(198) != 0 && equipment_count(63) == 0"));
        assert_eq!(files[dende].matches("give_equipment(63);").count(), 1);
        assert_eq!(files[chest], original[chest]);
        for (id, delta) in [(2, "1"), (38, "100"), (229, "p(1)")] {
            assert_eq!(files[&format!("scripts/events/s{id:03}.rhai")], format!("adjust_zenie({delta});"));
        }
        let fixed = files.clone();
        restore(&packs, &scripts, &mut files);
        assert_eq!(files, fixed);
        for path in [dende, chest] {
            let custom = [(format!("{path}.derive.json"), Vec::new())].into_iter().collect();
            packs.packs.push(pack("edit", MemSource(custom)));
            files = original.clone();
            restore(&packs, &scripts, &mut files);
            assert_eq!(files[dende], original[dende]);
            packs.packs.pop();
        }
        let overrides = original.keys().map(|k| (k.clone(), Vec::new())).collect();
        packs.packs.push(pack("custom", MemSource(overrides)));
        files = original.clone();
        restore(&packs, &scripts, &mut files);
        assert_eq!(files, original);
    }
}
