//! Shared Windows controller mapping. Headless checks can supply physical
//! button names at the same boundary as gilrs and winit, without a driver.
use gilrs::Button as B;
use wf_app::input::{Bindings, KeyState};

const BUTTONS: [(B, u32); 14] = [
    (B::South, 0),
    (B::East, 1),
    (B::West, 2),
    (B::North, 3),
    (B::LeftTrigger, 4),
    (B::RightTrigger, 5),
    (B::LeftTrigger2, 6),
    (B::RightTrigger2, 7),
    (B::Select, 8),
    (B::Start, 9),
    (B::DPadUp, 12),
    (B::DPadDown, 13),
    (B::DPadLeft, 14),
    (B::DPadRight, 15),
];

pub fn pressed(is_down: impl Fn(B) -> bool) -> u32 {
    BUTTONS
        .iter()
        .filter(|(b, _)| is_down(*b))
        .fold(0, |bits, (_, i)| bits | 1 << i)
}

pub fn launcher(b: B) -> Option<&'static str> {
    Some(match b {
        B::DPadUp => "ArrowUp",
        B::DPadDown => "ArrowDown",
        B::DPadLeft => "ArrowLeft",
        B::DPadRight => "ArrowRight",
        B::South | B::Start => "Enter",
        B::East | B::Select => "Escape",
        B::LeftTrigger => "PageUp",
        B::RightTrigger => "PageDown",
        _ => return None,
    })
}

fn button(code: &str) -> Result<B, String> {
    BUTTONS
        .iter()
        .map(|&(b, _)| b)
        .find(|b| format!("{b:?}") == code)
        .ok_or_else(|| format!("unknown pad button {code}"))
}

pub fn scripted_launcher(code: &str) -> Result<&str, String> {
    match code.strip_prefix("Pad.") {
        Some(name) => launcher(button(name)?).ok_or_else(|| format!("no launcher action for {name}")),
        None => Ok(code),
    }
}

/// Physical controls in local headless input scripts, e.g. KeyX@3 or
/// Pad.DPadRight+Pad.East@10. Regular A3, R10, etc. keep their old meaning.
pub fn sample(bindings: &Bindings, chord: &str) -> Result<u16, String> {
    let mut keys = KeyState::default();
    let mut pad = Vec::new();
    for name in chord.split('+') {
        if let Some(b) = name.strip_prefix("Pad.") {
            pad.push(button(b)?);
        } else if bindings.key(name) != 0 {
            keys.set(name, true);
        } else {
            return Err(format!("unbound key {name}"));
        }
    }
    Ok(keys.buttons(bindings) | bindings.pad(pressed(|b| pad.contains(&b)), 0.0, 0.0))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn respects_custom_controls() {
        let mut bindings = Bindings::default();
        let action = sample(&bindings, "KeyX+ArrowRight").unwrap();
        assert_ne!(action, 0);
        assert_eq!(sample(&bindings, "Pad.East+Pad.DPadRight").unwrap(), action);
        assert_eq!(scripted_launcher("Pad.South").unwrap(), "Enter");
        bindings.rebind_key("A", "KeyQ");
        assert!(sample(&bindings, "KeyX").is_err());
        assert_eq!(sample(&bindings, "KeyQ+ArrowRight").unwrap(), action);
        bindings.pad.clear();
        assert_eq!(sample(&bindings, "Pad.East").unwrap(), 0);
        assert!(sample(&bindings, "Pad.Unknown").is_err());
    }
}
