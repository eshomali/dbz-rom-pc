//! Keep window focus and device transitions out of the deterministic simulation.
use std::collections::HashSet;
use winit::keyboard::KeyCode;

#[derive(Default)]
pub(super) struct Gate {
    pub blurred: bool,
    held: HashSet<KeyCode>,
    wait_neutral: bool,
}

impl Gate {
    pub fn focus(&mut self, focused: bool) {
        self.blurred = !focused;
        if !focused {
            self.held.clear();
            self.wait_neutral = true;
        }
    }

    // On focus return winit can synthesize presses for keys held by another
    // application. A repeat is also unsafe until we have seen a fresh down.
    pub fn key(&mut self, code: KeyCode, down: bool, synthetic: bool, repeat: bool) -> bool {
        if self.blurred || (down && synthetic) {
            return false;
        }
        if !down {
            self.held.remove(&code);
        } else if repeat {
            return self.held.contains(&code);
        } else {
            self.held.insert(code);
        }
        true
    }

    pub fn release_pads(&mut self) {
        self.wait_neutral = true;
    }

    pub fn allow_pads(&mut self, neutral: bool) -> bool {
        if self.blurred {
            return false;
        }
        if self.wait_neutral {
            self.wait_neutral = !neutral;
            return false;
        }
        true
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn returning_from_another_window_needs_a_new_press() {
        let mut gate = Gate::default();
        let k = KeyCode::ArrowDown;
        assert!(gate.key(k, true, false, false));
        gate.focus(false);
        assert!(!gate.key(k, true, false, false));
        assert!(!gate.allow_pads(true));
        gate.focus(true);
        assert!(!gate.key(k, true, true, false));
        assert!(!gate.key(k, true, false, true));
        assert!(gate.key(k, false, true, false));
        assert!(gate.key(k, true, false, false));
        assert!(gate.key(k, true, false, true));
        assert!(!gate.allow_pads(false));
        assert!(!gate.allow_pads(true));
        assert!(gate.allow_pads(false));
    }

    #[test]
    fn unplug_replug_and_menu_confirm_need_neutral() {
        let mut gate = Gate::default();
        for _ in 0..3 {
            gate.release_pads();
            assert!(!gate.allow_pads(false));
            assert!(!gate.allow_pads(false));
            assert!(!gate.allow_pads(true));
            assert!(gate.allow_pads(false));
        }
    }
}
