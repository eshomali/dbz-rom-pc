//! Guided campaign menu art. The field, title and save list can each show a
//! different era, so resolve each figure from the story it represents.
use super::save::GameList;
use crate::{
    content::AnimStep,
    eras, lab,
    legacy::{self, art},
    world::World,
};

fn enabled(w: &World) -> bool {
    legacy::enabled(&w.data) && w.data.sprite(art::FIRST_PLAYER).is_some()
}

fn guided(w: &World) -> bool {
    w.field.as_ref().is_some_and(|f| f.area.world == lab::WORLD)
        && enabled(w)
        && !eras::has(&w.story, eras::SECOND)
}

// The persistent party clones have no entry in the stock menu forms table.
// Borrow only the label and default face, leaving their stats and forms alone.
pub(super) fn menu_form(w: &World, form: i32) -> i32 {
    if !guided(w) {
        return form;
    }
    match form {
        54 => 49, // Piccolo
        55 => 21, // Future Trunks
        56 => 22,
        _ => form,
    }
}

fn portrait_id(sheet: i32) -> Option<u8> {
    Some(match sheet {
        900 => 50,
        901 | 902 => 51,
        903 => 48,
        904 => 54,
        905 => 52,
        912 | 918 => 91,
        913 | 915 => 92,
        914 | 916 => 93,
        917 => 94,
        1053 => 56,
        // The body swap retains Goku's identity on his status page.
        _ => return None,
    })
}

pub(super) fn portrait(w: &World, form: i32) -> Option<String> {
    if !guided(w) {
        return None;
    }
    let id = portrait_id(art::look(&w.story, form)?)?;
    Some(format!("portraits/legacy_{id:03}.png"))
}

pub(super) fn current(w: &World, character: i32) -> Option<i32> {
    if !guided(w) {
        return None;
    }
    let form = w.story.chars.get(character as usize)?.form;
    art::look(&w.story, form)
}

pub(super) fn saved(w: &World, list: &GameList, draw: u32) -> Option<i32> {
    if !enabled(w) {
        return None;
    }
    // GameList::build_figs counts every party member in the two visible
    // rows, even if a missing stock form kept one from becoming a figure.
    let (slot, form) = list
        .summaries
        .iter()
        .enumerate()
        .skip(list.first as usize)
        .take(2)
        .filter(|(_, row)| row.exists)
        .flat_map(|(slot, row)| row.party.iter().map(move |&(form, _)| (slot, form)))
        .nth(draw as usize)?;
    let save = w.saves.slot(slot)?;
    if save.world != lab::WORLD {
        return None;
    }
    art::look(&save.story, form)
}

// Use the stock clock, halo, shadow and VRAM allocation. Only the body and
// its atlas coordinates are substituted, with the same clamping as in play.
pub(super) fn figure(
    w: &World,
    look: Option<i32>,
    raw: i32,
    dir: u8,
    frame: usize,
) -> Option<(&str, &AnimStep)> {
    let sprite = w.data.sprite(look?)?;
    let steps = sprite.anim_raw(raw)?.steps(dir);
    let step = steps.get(frame).or_else(|| steps.last())?;
    Some((&sprite.id, step))
}

#[cfg(test)]
mod tests {
    use super::portrait_id;

    #[test]
    fn status_faces_follow_the_outfit_and_transformation() {
        assert_eq!(portrait_id(903), Some(48));
        assert_eq!(portrait_id(902), Some(51));
        assert_eq!(portrait_id(905), Some(52));
        assert_eq!(portrait_id(904), Some(54));
        assert_eq!(portrait_id(918), portrait_id(912));
        assert_ne!(portrait_id(913), portrait_id(914));
        assert_ne!(portrait_id(916), portrait_id(917));
        assert_eq!(portrait_id(1046), None);
        assert_eq!(portrait_id(1053), Some(56));
    }
}
