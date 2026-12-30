//! Legacy maps use the installed Buu field cues. Match shared landmarks to
//! their native areas and use similar terrain elsewhere. Ordinary field loads
//! handle playback, including keeping a cue through adjacent rooms.
use super::{second, NAMES};
use crate::fieldcontent::Song;

pub(super) fn guided(room: usize) -> Song {
    // Legacy I rooms use the route index. The bridge into II occupies the
    // last slot before the guided II rooms, which are in story order.
    if room >= NAMES.len() {
        return legacy_ii(second::AREAS[room - NAMES.len()].0);
    }
    Song::Id(match room {
        0..=1 => 38,                 // Roshi's Island and Kame House
        2 => 28,                     // landing site
        3 | 10..=11 | 15 => 15,      // Snake Way and check-in
        4 | 22 => 47,                // mountain pass and battle road
        5..=8 | 18..=19 | 21 => 9,   // river village and homes
        9 => 42,                     // crater
        12 => 18,                    // HFIL
        13..=14 => 26,               // King Kai
        16 => 19,                    // snow pass
        17 => 6,                     // West City
        20 => 4,                     // Capsule lab
        23 | 30..=31 => 27,          // plateau, camp and ruins
        24..=27 | 32..=33 | 35 | 40 => 35, // Namek settlements and shore
        28..=29 => 30,               // temple
        34 | 36..=39 => 12,          // ship
        41 => 1,                     // dying Namek
        42 => return legacy_ii(0),    // future training
        _ => return Song::None,
    })
}

// The cartridge map ID is stable across guided rooms, walking routes and
// journal visits. A room or objective number would select different music
// on a return visit to the same place.
pub(super) fn legacy_ii(map: usize) -> Song {
    Song::Id(match map {
        0..=6 | 49..=62 => 27,      // future ruins and wastelands
        19 => 9,                     // Gohan's house
        7..=18 | 20..=48 => 28,      // East District and forest
        63..=90 | 141..=144 | 287..=292 => 6, // cities
        91..=95 => 17,               // shops
        96..=121 | 268..=286 => 24,  // jungle and wooded outskirts
        122..=140 | 191..=206 | 242..=253 | 313..=319 => 47, // rocky roads and ridges
        145..=168 => 4,              // Capsule Corporation
        169..=171 => 12,             // spaceship
        172..=174 => 35,             // New Namek
        175 | 323..=326 => 44,       // sparring ring and Cell Games
        177..=190 | 293..=312 => 38, // islands and Kame House
        207..=241 | 320..=322 => 19, // northern wilderness
        254..=260 => 1,              // Gero's lab
        261..=267 => 21,             // Lookout and Time Chamber
        _ => return Song::None,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::menu::title::TITLE_SONG;

    #[test]
    fn legacy_fields_never_use_the_title_or_silence() {
        let field = |song: Song| matches!(song, Song::Id(id) if id > 0 && id != TITLE_SONG);
        for room in 0..NAMES.len() + second::AREAS.len() {
            assert!(field(guided(room)), "guided room {room}");
        }
        // II map 176 has no playable field.
        for map in (0..=326).filter(|&map| map != 176) {
            assert!(field(legacy_ii(map)), "Legacy II map {map}");
        }
    }

    #[test]
    fn shared_landmarks_keep_their_buu_cue_on_revisits() {
        for (first, map, cue) in [(0, 298, 38), (1, 294, 38), (17, 64, 6), (20, 145, 4)] {
            assert_eq!(guided(first), Song::Id(cue));
            assert_eq!(guided(second::room(map)), guided(first));
            assert_eq!(legacy_ii(map), guided(first));
        }
        assert_eq!(guided(2), Song::Id(28));
        assert_eq!(guided(11), Song::Id(15));
        assert_eq!(guided(second::room(0)), Song::Id(27));
        assert_eq!(guided(second::room(266)), Song::Id(21));
    }
}
