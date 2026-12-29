//! Checks at the desktop save boundary. Legacy postcard bytes and Trilogy
//! schema 3 keep their simulation representation. No file is upgraded on read.
use crate::storage;
use wf_core::menu::save::{Saves, TRILOGY};
use wf_core::story::{Story, CHARS, EQUIPMENT_MAX, FLAG_BYTES, SUPPLIES};

const MAGIC: &[u8] = b"WF-CLASSIC-1\0";

// A digest for detecting accidental corruption, not authentication.
pub fn seal(raw: &[u8]) -> Vec<u8> {
    [MAGIC, wf_rom::sha1_hex(raw).as_bytes(), raw].concat()
}

pub fn classic(bytes: &[u8]) -> Result<&[u8], String> {
    let raw = if let Some(rest) = bytes.strip_prefix(MAGIC) {
        let (sum, payload) = rest.split_at_checked(40).ok_or("truncated Classic save")?;
        if wf_rom::sha1_hex(payload).as_bytes() != sum {
            return Err("Classic checksum mismatch".into());
        }
        payload
    } else if bytes.starts_with(b"WF-CLASSIC-") {
        return Err("unsupported Classic save version".into());
    } else {
        bytes
    };
    if raw.starts_with(TRILOGY) {
        return Err("Trilogy data in Classic profile".into());
    }
    let mut slots = Saves::default();
    slots.set_slot_bytes(0, raw);
    let d = slots.slot(0).ok_or("invalid save data")?;
    if d.story.chars.len() != CHARS || d.story.flags.len() != FLAG_BYTES
        || !(0..=255).contains(&d.world) || !(0..=255).contains(&d.area)
        || !(0..=255).contains(&d.variant) || !(-32..=65536).contains(&d.x)
        || !(-32..=65536).contains(&d.y)
    {
        return Err("invalid Classic location or roster".into());
    }
    story(&d.story)?;
    Ok(raw)
}

pub fn story(s: &Story) -> Result<(), String> {
    if s.quests.len() != 40 || s.flags.len() < FLAG_BYTES || s.flags.len() > 8192
        || s.supplies.len() > SUPPLIES || s.equipment.len() > EQUIPMENT_MAX
        || s.chars.get(s.current as usize).is_none()
        || s.levelup_char.is_some() || s.fusion_xp_left.is_some()
    {
        return Err("invalid save structure or unfinished level transition".into());
    }
    if let Some(book) = s.ledger() {
        // Empty slots use the first entry of each of the four equipment tables.
        if s.supplies.len() != SUPPLIES
            || s.equipment.iter().chain(&book.storage).any(|id|
                !(1..=161).contains(id) || wf_core::campaign::EMPTY.contains(id))
        {
            return Err("invalid campaign inventory".into());
        }
    }
    for (index, c) in s.chars.iter().enumerate() {
        let r = &c.rec;
        // A benched fighter keeps the selection in their preferred loadout
        // while the field temporarily has no active moves for them.
        let choices = if !c.in_party() && c.skills.is_empty() {
            s.ledger().and_then(|book| book.roster.iter()
                .find(|(id, _)| id.slot() == index))
                .map_or(0, |(_, member)| member.loadout.len())
        } else {
            c.skills.len()
        };
        if s.ledger().is_some() && c.equip != [0; 4]
            && ![0..44, 44..77, 77..112, 112..162].iter().zip(c.equip).all(|(range, id)| range.contains(&id))
        {
            return Err("equipment does not fit its slot".into());
        }
        if c.skills.len() != c.skill_levels.len() || c.skill_cur.len() > c.skills.len()
            || c.sel < 0 || c.sel as usize >= choices.max(1)
            || c.skills.iter().enumerate().any(|(i, id)| c.skills[..i].contains(id))
            || c.skills.iter().any(|i| !(1..=23).contains(i))
            || c.skill_levels.iter().any(|i| !(0..=2).contains(i))
            || c.skill_cur.iter().zip(&c.skill_levels).any(|(&v, &rank)| v < 0 || v > rank)
        {
            return Err("invalid skill selection or rank".into());
        }
        if !(0..=200).contains(&r.level) || r.xp < 0 || r.points < 0
            || r.hp < 0 || r.ep < 0 || r.hp > r.max_hp || r.ep > r.max_ep
            || [r.str_,r.pow,r.end,r.spd].iter().any(|&n| n < 0)
        {
            return Err("invalid fighter statistics".into());
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use wf_core::menu::save::SaveData;

    fn slot(story: Story) -> Vec<u8> {
        let mut saves = Saves::default();
        saves.set(0, Some(SaveData { story, world: 1, area: 10, variant: 1, x: 122, y: 100, flag: true }));
        saves.slot_bytes(0)
    }

    #[test]
    fn old_classic_bytes_load_and_new_writes_detect_legal_value_damage() {
        let mut story = Story::default();
        story.zenie = 100;
        let raw = slot(story.clone());
        assert_eq!(classic(&raw).unwrap(), raw);
        let mut wrapped = seal(&raw);
        assert_eq!(classic(&wrapped).unwrap(), raw);
        story.zenie = 101;
        let changed = slot(story);
        assert!(classic(&changed).is_ok());
        wrapped[MAGIC.len()+40..].copy_from_slice(&changed);
        assert!(classic(&wrapped).unwrap_err().contains("checksum"));
        assert!(classic(MAGIC).is_err());
        assert!(classic(b"WF-CLASSIC-99").is_err());
    }

    #[test]
    fn a_fresh_checksum_does_not_make_impossible_saves_valid() {
        let mut s = Story::default();
        s.chars[0].rec.hp = s.chars[0].rec.max_hp + 1;
        assert!(classic(&seal(&slot(s))).is_err());
        let mut s = Story::default();
        s.chars[0].sel = 1;
        assert!(classic(&seal(&slot(s))).is_err());
        let mut s = Story::default();
        s.chars[0].skills.push(1);
        s.chars[0].skill_levels.push(3);
        assert!(classic(&seal(&slot(s))).is_err());
        let mut s = Story::default();
        s.current = -1;
        assert!(classic(&seal(&slot(s))).is_err());
    }
}

/// Interactive desktop only. Never choose a file on behalf of the player.
pub fn offer_recovery(profile: &storage::Profile) {
    use rfd::{MessageButtons, MessageDialog, MessageDialogResult, MessageLevel};
    if storage::load(profile).is_ok() {
        return;
    }
    let choices = storage::recovery_choices(profile);
    let mut restored = Vec::new();
    for (slot, command, frames) in choices {
        if restored.contains(&slot) { continue; }
        let source = match command {
            "--restore-slot" => "manual backup",
            "--recover-slot" => "crossing checkpoint",
            "--recover-previous" => "previous checkpoint",
            _ => continue,
        };
        let question = if let Some(frames) = frames {
            let seconds = frames / 60;
            format!("Save slot {slot} could not be loaded. Restore the {source}?\nPlay time  {}h {:02}m {:02}s",
                seconds / 3600, seconds / 60 % 60, seconds % 60)
        } else {
            "The saved options could not be loaded. Restore the backup?".into()
        };
        let answer = MessageDialog::new()
            .set_title("Save recovery")
            .set_level(MessageLevel::Warning)
            .set_description(format!(
                "{question}\n\nThe current file will be preserved. Choose No to skip this copy or Cancel to stop recovery."
            ))
            .set_buttons(MessageButtons::YesNoCancel).show();
        match answer {
            MessageDialogResult::No => continue,
            MessageDialogResult::Yes => {}
            _ => break,
        }
        let result = if command == "--recover-previous" {
            storage::restore_previous(profile, &slot)
        } else {
            storage::restore(profile, &slot, command == "--recover-slot")
        };
        match result {
            Ok(()) => restored.push(slot),
            Err(e) => {
                MessageDialog::new().set_title("Recovery failed").set_description(e)
                    .set_level(MessageLevel::Error).show();
                break;
            }
        }
    }
}
