//! Render real menu pages from the current route point. No physical slots are written.
use super::{legacy, World};
use wf_core::menu::{charsel::CharSelect, save, status::Status, Page};
use wf_view::{MenuObj, MenuOp};

pub(super) fn verify(w: &World, goal: &legacy::Step) {
    if w.data.sprite(1254).is_none() {
        return;
    }
    // Independent expected portraits, including both ages of Future Trunks.
    let current = w.story.current;
    let form = w.story.chars[current as usize].form;
    let (sheet, face) = match goal.id {
        "i.gregory" => (1053, 56),
        "ii.training" => (918, 95),
        // The direct route can reach Frieza before the form earned in the
        // scout fight expires. Check the exact art for the retained form.
        "ii.frieza" => match (current, form) {
            (9, 55) => (912, 90),
            (9, 56) => (917, 94),
            _ => panic!("unexpected fighter {current} form {form} at Frieza"),
        },
        "ii.pass" => (905, 54),
        _ => return,
    };
    assert_eq!(legacy::art::look(&w.story, form), Some(sheet), "{}", goal.id);
    let record = |role: &str, sheet: i32, frame: u16| {
        let row = serde_json::json!({
            "goal": goal.id, "room": w.field.as_ref().unwrap().area.area,
            "stage": legacy::combat::phase(&w.story) + 1, "role": role, "sheet": sheet,
            "frame": frame, "form": form, "era": true, "probe": true
        });
        eprintln!("R4 draw {row}");
    };

    let status = Status::new(w);
    assert_eq!(status.char_index(), current, "{}", goal.id);
    let page = status.view(w, w.data.menu.as_ref().unwrap());
    let portrait = format!("portraits/legacy_{face:03}.png");
    assert!(
        page.layers.iter().flat_map(|l| &l.ops).any(|op| matches!(op,
            MenuOp::Image {path, frame:0, fw:64, fh:64, x:16, y:64, ..} if *path == portrait
        )),
        "{} missing {portrait}",
        goal.id
    );
    record("status", face, 0);

    let check = |role: &str, objs: Vec<MenuObj>, x, y| {
        let path = format!("sprites/{}", w.data.sprite(sheet).unwrap().id);
        let figure = objs
            .iter()
            .find(|o| o.sheet == path && (o.x, o.y) == (x, y))
            .unwrap_or_else(|| panic!("{} {role} missing {path} at {x},{y}", goal.id));
        if sheet == 1053 {
            assert!(
                objs.iter()
                    .any(|o| o.sheet == "effects/halo" && (o.x, o.y) == (x, y - 45)),
                "{role} mallet halo"
            );
        }
        record(role, sheet, figure.frame);
    };
    // The stock switch screen presents the native eight only. Status and
    // save lists also contain persistent mod party slots (Future Trunks).
    if current < 8 {
        let mut rng = w.rng;
        let selection = CharSelect::new(w, &mut rng);
        let fig = &selection.oam[selection.sel];
        assert_eq!(fig.ch, current);
        check("menu", selection.objs(w), fig.x, fig.y);
    }

    let mut copy = w.clone();
    copy.saves = save::Saves::default();
    copy.saves.set(0, Some(save::save_data(w, false)));
    let bytes = copy.saves.slot_bytes(0);
    copy.saves.set_slot_bytes(0, &bytes);
    let mut list = save::GameList::new(&copy, 0, 0, false);
    list.build_figs(&copy);
    list.tick_figs();
    let k = list.summaries[0].ids.iter().position(|&id| id == current).unwrap();
    check("save", list.fig_objs(&copy), 18 + 16 * k as i32, 68);
}
