//! Older imports kept the exhibit dialogue but omitted the computed viewer nodes.
//! Rebuild just those graphs in memory, without altering the installed pack or save identity.
use super::{BTreeMap, Packs};
use serde_json::Value;
use std::fmt::Write;

pub(super) fn restore(packs: &Packs, files: &mut BTreeMap<String, String>) -> Result<(), String> {
    let mut catalog = None;
    for (event, first, count) in [(519, 43, 25), (520, 68, 15)] {
        let path = format!("scripts/events/s{event}.rhai");
        let Some(src) = files.get_mut(&path) else { continue };
        if !src.contains(&format!("return 2 + 3 * (p(0) - {first});"))
            || src.matches("#{ node:").count() != 2
            || packs.packs.iter().skip(1).any(|p| p.src.exists(&path))
        {
            continue;
        }
        let Some(at) = src.find("    ]") else { continue };
        if catalog.is_none() {
            let Some(raw) = packs.read("text/dialog.json") else { continue };
            catalog = Some(serde_json::from_slice::<Value>(&raw).map_err(|e| e.to_string())?);
        }
        let lines = catalog.as_ref().unwrap()["lines"].as_array().ok_or("missing exhibit dialogue")?;
        let mut graph = String::new();
        for i in 0..count {
            let title = 2 + 3 * i;
            for node in [title, title + 1] {
                let id = format!("s{event}.{node}");
                let text = lines.iter()
                    .find(|row| row["id"] == id && row["next"] == node + 1)
                    .and_then(|row| row["text"].as_str())
                    .ok_or_else(|| format!("missing exhibit dialogue {id}"))?;
                // The title uses two packed colour commands. Preserve them in the script notation.
                let text = text.replace("{color 7}", "{0008}{0007}").replace("{color 2}", "{0008}{0002}");
                let quoted = serde_json::to_string(&text).map_err(|e| e.to_string())?;
                writeln!(graph, "        #{{ node: {node}, say: {quoted}, box: 0, next: {} }},", node + 1).unwrap();
            }
            writeln!(graph, "        #{{ node: {}, end: 0 }},", title + 2).unwrap();
        }
        src.insert_str(at, &graph);
    }
    Ok(())
}
