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
    legacy::enabled(&w.data)
}

fn guided(w: &World) -> bool {
    w.field.as_ref().is_some_and(|f| f.area.world == lab::WORLD) && enabled(w) && !eras::has(&w.story, eras::SECOND)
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

// The US Legacy II form record's portrait byte minus eight. Actor 1254
// ships with the expanded face table. For an older pack, display the
// actual field figure when the matching portrait was not imported.
fn portrait_id(sheet: i32, expanded: bool) -> Option<u8> {
    Some(match sheet {
        900 => 48,
        901 => 50,
        902 => 51,
        903 => 52,
        904 if expanded => 53,
        905 => 54,
        912 if expanded => 90,
        913 | 915 => 92,
        914 | 916 => 93,
        917 => 94,
        918 if expanded => 95,
        1053 => 56,
        // The body swap retains Goku's identity on his status page.
        _ => return None,
    })
}

pub(super) enum Face {
    Portrait(String),
    Figure(wf_view::MenuObj),
    Stock,
    Absent,
}

pub(super) fn face(w: &World, form: i32) -> Face {
    if !guided(w) {
        return Face::Stock;
    }
    let Some(outfit) = art::look(&w.story, form) else {
        return Face::Stock;
    };
    let sheet = art::resolve(w, &w.story, form);
    if let Some(id) = sheet.and_then(|id| portrait_id(id, w.data.sprite(1254).is_some())) {
        return Face::Portrait(format!("portraits/legacy_{id:03}.png"));
    }
    if !matches!(outfit, 900..=905 | 912..=918) {
        return Face::Stock;
    }
    // A missing face must not substitute Kid Trunks or adult Gohan.
    let Some((sheet, step)) = figure(w, sheet, 1, 0, 0) else {
        return Face::Absent;
    };
    Face::Figure(wf_view::MenuObj {
        sheet: format!("sprites/{}", sheet.id),
        frame: step.frame,
        hflip: step.flip,
        x: 40,
        y: 104,
        ..Default::default()
    })
}

pub(super) fn current(w: &World, character: i32) -> Option<i32> {
    if !guided(w) {
        return None;
    }
    let form = w.story.chars.get(character as usize)?.form;
    art::resolve(w, &w.story, form)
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
    art::resolve(w, &save.story, form)
}

// Keep the stock clock, shadow and VRAM allocation. Clamp to the same
// displayed step as in play, including its mallet halo clearance.
pub(super) fn figure(
    w: &World,
    look: Option<i32>,
    raw: i32,
    dir: u8,
    frame: usize,
) -> Option<(&crate::content::Sprite, &AnimStep)> {
    let sprite = w.data.sprite(look?)?;
    let steps = sprite.anim_raw(raw).or_else(|| sprite.anim_raw(1))?.steps(dir);
    let step = steps.get(frame).or_else(|| steps.last())?;
    Some((sprite, step))
}

#[cfg(test)]
mod tests {
    use super::portrait_id;

    #[test]
    fn status_faces_follow_the_outfit_and_transformation() {
        let sheets = (900..=905).chain(912..=918);
        let ids = [48, 50, 51, 52, 53, 54, 90, 92, 93, 92, 93, 94, 95];
        for (sheet, id) in sheets.zip(ids) {
            assert_eq!(portrait_id(sheet, true), Some(id));
            let prior = (!matches!(sheet, 904 | 912 | 918)).then_some(id);
            assert_eq!(portrait_id(sheet, false), prior);
        }
        for expanded in [false, true] {
            assert_eq!(portrait_id(1046, expanded), None);
            assert_eq!(portrait_id(1053, expanded), Some(56));
            assert_eq!(portrait_id(828, expanded), None);
            assert_eq!(portrait_id(260, expanded), None);
        }
    }
}
