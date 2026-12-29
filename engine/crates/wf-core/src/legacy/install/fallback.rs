//! A few stock NPCs double as guided opponents without the era art pack.
//! Give only their battle instances a short strike made from their own
//! cels. The stock definitions, texture paths and animation clocks survive.
use crate::content::{Anim, AnimStep, GameData, Sprite};

fn track(sprite: &mut Sprite, raw: i32, name: &str, dirs: [Vec<AnimStep>; 4]) {
    if sprite.anim_raw(raw).is_some() {
        return;
    }
    let slot = sprite.anims.len() as u16;
    sprite.by_name.insert(name.into(), slot);
    sprite.by_raw.insert(raw, slot);
    sprite.anims.push(Anim {
        name: name.into(),
        raw,
        looped: raw == 2,
        dirs,
        canon_raw: raw,
    });
}

impl Sprite {
    /// The fallback sparring partner has a reaction but no hurt animation.
    /// Keep raw 10 absent: installing it changes the hit state's RNG timing.
    pub(crate) fn guided_sparring_reaction(&self) -> Option<&Anim> {
        if self.index == 157 && self.anim_raw(10).is_none() {
            self.anim_raw(13)
        } else {
            None
        }
    }
}

fn adapt(src: &Sprite) -> Result<Sprite, String> {
    let mut sp = src.clone();
    let idle = src.anim_raw(1).ok_or("Missing fallback idle")?;
    // Soldier uses its weapon motion, the stationary robot its reaction.
    // Android 18, Bubbles and Gregory have only their stride or wingbeat.
    let motion = src
        .anim_raw(20)
        .or_else(|| src.anim_raw(13))
        .or_else(|| src.anim_raw(2))
        .ok_or_else(|| format!("No fallback motion for {}", src.id))?;
    let mut attacks: [Vec<AnimStep>; 4] = Default::default();
    for (i, attack) in attacks.iter_mut().enumerate() {
        let rest = idle.steps(i as u8).first().ok_or("Empty fallback idle")?;
        let steps = motion.steps(i as u8);
        let contact = steps
            .iter()
            .find(|s| s.frame != rest.frame)
            .ok_or_else(|| format!("No distinct strike for {} facing {i}", src.id))?;
        let last = steps.last().unwrap();
        let raised = &steps[steps.len() / 2];
        for cel in [contact, raised, last, rest] {
            let mut step = cel.clone();
            step.dur = 4;
            attack.push(step);
        }
        // The red robot has a single view and only that view's hit box.
        // It keeps the same silhouette as it turns toward the player.
        let [x0, y0, x1, y1] = src.body[i];
        if x0 >= x1 || y0 >= y1 {
            sp.body[i] = src
                .body
                .iter()
                .copied()
                .find(|b| b[0] < b[2] && b[1] < b[3])
                .ok_or_else(|| format!("No fallback hit box for {}", src.id))?;
        }
    }
    let pose = |frames: &[usize]| -> [Vec<AnimStep>; 4] {
        std::array::from_fn(|dir| frames.iter().map(|&j| attacks[dir][j].clone()).collect())
    };
    track(&mut sp, 2, "walk", pose(&[3, 0, 3, 0]));
    track(&mut sp, 8, "guard", pose(&[1]));
    track(&mut sp, 10, "hurt", pose(&[3, 0, 3]));
    track(&mut sp, 5, "attack1", attacks);
    Ok(sp)
}

pub(super) fn fighter(data: &mut GameData, sheet: i32) -> Result<i32, String> {
    let src = data
        .sprite(sheet)
        .ok_or_else(|| format!("Missing fallback fighter {sheet}"))?;
    if src.anim_raw(5).is_some() {
        return Ok(sheet);
    }
    // Only the simulation lookup key differs. The renderer still sees
    // the stock sheet ID and index, even for a stock NPC in a III revisit.
    let key = 2000 + sheet;
    if data.sprite(key).is_some() {
        return Err(format!("Occupied fallback fighter key {key}"));
    }
    let fighter = adapt(src)?;
    data.sprites.insert(key, fighter);
    Ok(key)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn actor(raw: i32) -> Sprite {
        let mut sp = Sprite {
            index: 24,
            id: "test".into(),
            anims: vec![],
            by_raw: Default::default(),
            by_name: Default::default(),
            body: [[0; 4]; 4],
            foot: (16, 8),
            shadow: None,
            tile_bytes: 0,
            shadow_key: (0, 0),
            shadow_off: (0, 0),
            halo: false,
            def_addr: 0,
        };
        sp.body[0] = [0, -18, 16, 8];
        let cel = |frame| AnimStep {
            frame,
            dur: 9,
            rom: 0,
            flip: false,
            attach: None,
            fbox: None,
            dec: 0,
        };
        track(&mut sp, 1, "idle", std::array::from_fn(|_| vec![cel(0)]));
        track(
            &mut sp,
            raw,
            "motion",
            std::array::from_fn(|dir| vec![cel(dir as u16 + 1), cel(0)]),
        );
        sp
    }

    #[test]
    fn fallback_keeps_the_sheet_and_returns_to_idle_in_all_facings() {
        for raw in [2, 13, 20] {
            let original = actor(raw);
            let fighter = adapt(&original).unwrap();
            assert_eq!(fighter.index, original.index);
            assert_eq!(fighter.id, original.id);
            assert!(original.anim_raw(5).is_none());
            assert_eq!(original.body[3], [0; 4]);
            for dir in 0..4 {
                let attack = fighter.anim_raw(5).unwrap();
                assert_eq!(fighter.body[dir as usize], original.body[0]);
                assert_eq!(attack.length(dir), 16);
                assert_eq!(attack.steps(dir)[0].frame, dir as u16 + 1);
                assert_eq!(attack.steps(dir)[3].frame, 0);
                assert!(!attack.looped);
                assert!(fighter.anim_raw(2).is_some());
            }
        }
    }

    #[test]
    fn sparring_reaction_is_private_and_preserves_the_punch() {
        let mut src = actor(5);
        track(&mut src, 13, "react", actor(13).anim_raw(13).unwrap().dirs.clone());
        assert!(src.guided_sparring_reaction().is_none());
        src.index = 157;
        assert_eq!(src.guided_sparring_reaction().unwrap().raw, 13);
        assert!(src.anim_raw(10).is_none());
        assert_eq!(src.anim_raw(5).unwrap().length(0), 18);
        track(&mut src, 10, "hurt", actor(10).anim_raw(10).unwrap().dirs.clone());
        assert!(src.guided_sparring_reaction().is_none());
    }

    #[test]
    fn missing_motion_or_contact_fails_closed() {
        let mut sp = actor(2);
        sp.body = [[0; 4]; 4];
        assert!(adapt(&sp).is_err());
        assert!(adapt(&actor(17)).is_err());
    }
}
