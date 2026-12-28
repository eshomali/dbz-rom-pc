//! The timeline is a sequence of explicit arrivals. Room numbers in this
//! file are local cartridge indices, independent of the save's room IDs.
use super::{
    route::{step, Anchor, Path},
    Step, NAMES,
};

pub const JOURNEY: &str = "ii.journey";
pub const EXIT: &str = "ii.depart";
// The original 53 entries are part of the Phase 7 save fingerprint.
pub const ORIGINAL_AREAS: usize = 53;
pub const AREAS: &[(usize, &str)] = &[
    (1, "Pepper Town"),
    (4, "The ruins"),
    (7, "Time machine"),
    (14, "East District"),
    (19, "Gohan's house"),
    (46, "Forest road"),
    (50, "Wastelands"),
    (54, "Landing site"),
    (64, "West City"),
    (77, "TV studio"),
    (90, "City Hall"),
    (91, "Circuit Shack"),
    (92, "Big Mouth"),
    (93, "Antiques"),
    (95, "Vinyl shop"),
    (99, "Jungle"),
    (105, "Dino valley"),
    (108, "Cavern"),
    (112, "Warlord camp"),
    (134, "West Highway"),
    (141, "Amenbo"),
    (145, "Capsule lobby"),
    (155, "Lab basement"),
    (169, "Spaceship"),
    (172, "New Namek"),
    (175, "Sparring ring"),
    (179, "South island"),
    (191, "South ridge"),
    (195, "Rocky cliffs"),
    (215, "North pass"),
    (229, "Ice shelf"),
    (242, "Mountain trail"),
    (251, "Mountain road"),
    (254, "Gero's lab"),
    (255, "Stasis room"),
    (256, "Basement"),
    (262, "Lookout"),
    (263, "Sky platform"),
    (265, "Korin Tower"),
    (266, "Time chamber"),
    (267, "Inner chamber"),
    (274, "Outskirts"),
    (287, "Gingertown"),
    (294, "Kame House"),
    (298, "Kame Island"),
    (302, "Tropics"),
    (304, "Island ridge"),
    (315, "Highlands"),
    (320, "Snow pass"),
    (323, "Games gate"),
    (324, "Cell Games"),
    (325, "The arena"),
    (326, "Aftermath"),
    (61, "Wasteland cave"),
    (113, "Jungle trail"),
    (227, "Northern heights"),
    (278, "Outer district"),
    (306, "Island coast"),
    (296, "Island shore"),
];

// Source object centers for the six pickups. The fourth ball is held by Tao.
pub(super) fn pickup(id: &str) -> Option<(i32, i32)> {
    Some(match id {
        "ii.ball.1" => (136, 152),
        "ii.ball.2" => (568, 568),
        "ii.ball.3" => (224, 416),
        "ii.ball.5" | "ii.ball.6" => (192, 136),
        "ii.ball.7" => (312, 248),
        _ => return None,
    })
}

pub fn rooms() -> impl Iterator<Item = crate::lab::Room> {
    AREAS.iter().map(|&(id, name)| crate::lab::Room {
        id: format!("ii.area.{id:03}"),
        name: name.into(),
        map: format!("l2_{id:03}"),
        spawn: (0, 0),
    })
}
pub(super) const fn room(index: usize) -> usize {
    if index == 0 {
        return NAMES.len() - 1;
    }
    let mut i = 0;
    while i < AREAS.len() {
        if AREAS[i].0 == index {
            return NAMES.len() + i;
        }
        i += 1;
    }
    panic!("Missing Legacy II room")
}
const fn beat(id: &'static str, index: usize, icon: i32, label: &'static str, line: &'static str) -> Step {
    step(id, room(index), Anchor::Approach, icon, label, line)
}
impl Step {
    const fn enemy(mut self, class: usize) -> Self {
        self.anchor = Anchor::Enemy(class);
        self
    }
}

pub const MAIN: &[Step] = &[
    beat(
        "ii.spar",
        0,
        98,
        "Spar with Gohan",
        "Watch my feet, Trunks. When I\nturn, slip past my guard.",
    )
    .fight(30),
    beat(
        "ii.pepper",
        1,
        709,
        "Protect Pepper Town",
        "Get between the Android and\nthe last bus out of town.",
    )
    .fight(30),
    beat(
        "ii.loss",
        4,
        0,
        "Find Gohan's gi",
        "One sleeve hangs in the rain.\nTrunks turns Super Saiyan.",
    ),
    beat(
        "ii.depart.future",
        7,
        32,
        "Take the medicine",
        "One trip. Give Goku this vial\nbefore his heart gives out.",
    ),
    beat(
        "ii.scout",
        50,
        168,
        "Clear the landing",
        "An old enemy has a new body.\nGet past his scouts.",
    )
    .fight(31),
    beat(
        "ii.frieza",
        54,
        748,
        "Stop Mecha Frieza",
        "Hold the line until Goku's\nship gets here.",
    )
    .fight(32),
    beat(
        "ii.return",
        54,
        106,
        "Give Goku the vial",
        "Two Androids. Three years.\nOne chance to change things.",
    ),
    beat(
        "ii.home",
        19,
        57,
        "Go home to Gohan",
        "The boy has been training in\nsecret. Take him outside.",
    ),
    beat(
        "ii.dream",
        14,
        748,
        "Gohan's nightmare",
        "You know how this ends. This\ntime you can fight back.",
    )
    .enemy(41)
    .fight(32),
    beat(
        "ii.road",
        46,
        0,
        "Follow the forest road",
        "Follow the road to West City.\nBulma is waiting for you.",
    ),
    beat(
        "ii.city",
        64,
        32,
        "Meet Bulma",
        "Use Flight to switch fighters,\nshop or take side trips.",
    ),
    beat(
        "ii.mayor",
        90,
        60,
        "Find the convoy",
        "A truck went missing west of\ntown. Look for tire tracks.",
    ),
    beat(
        "ii.highway",
        134,
        123,
        "Free the convoy",
        "Cut the power to the last\npatrol drone.",
    )
    .fight(33),
    beat(
        "ii.camp",
        112,
        128,
        "Recover the cargo",
        "The crates carry a Capsule\nCorp seal. Take them back.",
    )
    .fight(34),
    beat(
        "ii.cargo",
        145,
        32,
        "Return the crates",
        "Vegeta needs a gravity drive.\nOne part is still missing.",
    ),
    beat(
        "ii.parts",
        91,
        230,
        "Pick up a regulator",
        "Fit it under the console.\nKeep clear of the generator.",
    ),
    beat(
        "ii.gravity",
        155,
        846,
        "Stop the spy robot",
        "A spy is after the drive!\nVegeta, take out that robot.",
    )
    .enemy(74)
    .fight(35),
    beat(
        "ii.training.end",
        175,
        157,
        "Finish training",
        "Three years fly by. One last\nround before we head south.",
    )
    .enemy(64)
    .fight(36),
    beat(
        "ii.south",
        179,
        157,
        "Search the island",
        "Trunks is back. A distress\ncall just came from town.",
    ),
    beat(
        "ii.evacuate",
        141,
        60,
        "Clear the streets",
        "Draw the Androids away from\nthe crowd. Goku goes first.",
    ),
    beat(
        "ii.virus",
        191,
        712,
        "Hold off No. 19",
        "Dad can't breathe! Keep 19\naway until Vegeta arrives.",
    )
    .enemy(5)
    .fight(37),
    beat(
        "ii.nineteen",
        191,
        712,
        "Vegeta takes over",
        "Goku is out. Beat No. 19\nbefore he drains your ki.",
    )
    .enemy(5)
    .fight(38),
    beat(
        "ii.gero",
        195,
        714,
        "Unmask Dr. Gero",
        "Piccolo can sense the energy\nGero stole. Follow it.",
    )
    .enemy(6)
    .fight(38),
    beat(
        "ii.track",
        215,
        714,
        "Follow Gero north",
        "Keep him away from his lab.\nWatch the mountain pass.",
    )
    .enemy(7)
    .fight(39),
    beat(
        "ii.cliff",
        229,
        714,
        "Cut off Dr. Gero",
        "He doubled back on the ice!\nKeep him away from the lab.",
    )
    .enemy(7)
    .fight(39),
    beat(
        "ii.trail",
        242,
        714,
        "Catch the doctor",
        "The door is opening. Get his\nremote before he escapes.",
    )
    .enemy(7)
    .fight(39),
    beat(
        "ii.wake",
        254,
        709,
        "Break the remote",
        "No. 17 breaks the controller.\nA third pod opens behind him.",
    ),
    beat(
        "ii.pod",
        255,
        7,
        "Examine the pods",
        "No. 16 has one target. Move\nGoku to Kame House.",
    ),
    beat(
        "ii.eighteen",
        251,
        7,
        "Intercept No. 18",
        "Vegeta buys time while the\nothers move Goku.",
    )
    .enemy(4)
    .fight(40),
    beat(
        "ii.shelter",
        294,
        177,
        "Hide Goku",
        "Someone emptied an entire\ntown. Find Kami.",
    ),
    beat(
        "ii.union",
        262,
        213,
        "Reunite with Kami",
        "Two minds, one Namekian.\nPiccolo learns a new attack.",
    ),
    beat(
        "ii.shell",
        274,
        0,
        "Inspect the shell",
        "A second time machine. Its\npassenger left a skin here.",
    ),
    beat(
        "ii.imperfect",
        287,
        728,
        "Face Imperfect Cell",
        "Keep his tail away. Find out\nwhy he wants the Androids.",
    )
    .enemy(60)
    .fight(41),
    beat(
        "ii.blueprints",
        256,
        32,
        "Take Gero's plans",
        "Trunks destroys the embryo.\nBulma gets the schematics.",
    ),
    beat(
        "ii.cure",
        265,
        156,
        "Wake Goku",
        "The medicine worked. Goku\nwill train with Gohan next.",
    ),
    beat(
        "ii.first.chamber",
        266,
        270,
        "Train with Vegeta",
        "For every day outside, you\nhave a year to get stronger.",
    )
    .fight(42),
    beat(
        "ii.seventeen",
        296,
        709,
        "Duel No. 17",
        "Start at the shore. Keep up\nwhen he moves inland!",
    )
    .enemy(3)
    .fight(43),
    beat(
        "ii.absorb17",
        298,
        728,
        "Shield No. 18",
        "Too late for No. 17. Take No.\n18 and find another island.",
    ),
    beat(
        "ii.second.form",
        302,
        729,
        "Fight Cell's new form",
        "Vegeta has a clean shot.\nDon't let Cell stall.",
    )
    .enemy(76)
    .fight(44),
    beat(
        "ii.absorb18",
        302,
        7,
        "Get to No. 18",
        "Vegeta lets Cell through.\nBoth Androids are gone.",
    ),
    beat(
        "ii.perfect",
        304,
        730,
        "Test Perfect Cell",
        "Trunks trades speed for raw\npower. Force Cell back.",
    )
    .enemy(78)
    .fight(45),
    beat(
        "ii.broadcast",
        77,
        730,
        "Watch the broadcast",
        "Ten days to the Cell Games.\nGoku has a plan for Gohan.",
    ),
    beat(
        "ii.second.chamber",
        267,
        106,
        "Train with Dad",
        "Stay calm. Hold the form\nuntil it feels natural.",
    )
    .fight(46),
    beat(
        "ii.mastery",
        263,
        109,
        "Master Super Saiyan",
        "Stay in this form, Gohan.\nI need to speak with Dende.",
    ),
    beat(
        "ii.dende",
        263,
        0,
        "Speak with Dende",
        "I can restore the Dragon Balls.\nUse the radar to find all seven.",
    ),
    beat(
        "ii.ball.1",
        61,
        0,
        "Find the one-star ball",
        "One star. The next signal is\ncoming from the jungle.",
    ),
    beat(
        "ii.ball.2",
        113,
        0,
        "Find the two-star ball",
        "Two down. Another signal is\ncoming from the north.",
    ),
    beat(
        "ii.ball.3",
        227,
        0,
        "Find the three-star ball",
        "Three down. The fourth ball\nis moving along the forest road.",
    ),
    beat(
        "ii.ball.4",
        46,
        750,
        "Recover the fourth ball",
        "Tao has Grandpa's Dragon Ball!\nGet it back before he escapes.",
    )
    .enemy(44)
    .fight(48),
    beat(
        "ii.ball.5",
        320,
        0,
        "Find the five-star ball",
        "Five down. The next signal\nis near Gingertown.",
    ),
    beat(
        "ii.ball.6",
        278,
        0,
        "Find the six-star ball",
        "Just one more. The last signal\nis coming from the islands.",
    ),
    beat(
        "ii.ball.7",
        306,
        0,
        "Find the seven-star ball",
        "That's all seven. Take them\nback to Dende at the Lookout.",
    ),
    beat(
        "ii.wishes",
        263,
        0,
        "Return to Dende",
        "I'll keep them safe until the\nGames are over. Go, Goku!",
    ),
    beat(
        "ii.games",
        323,
        129,
        "Enter the Cell Games",
        "The cameras are rolling.\nGoku steps into the ring.",
    ),
    beat(
        "ii.duel",
        324,
        730,
        "Goku opens the Games",
        "Draw out Cell's full power.\nStudy how he moves.",
    )
    .enemy(21)
    .fight(48),
    beat(
        "ii.pass",
        325,
        106,
        "Pass the fight on",
        "Your turn, Gohan. You saw\nmore than I did out there.",
    ),
    beat(
        "ii.juniors",
        325,
        730,
        "Protect your friends",
        "Face Cell. Piccolo, Vegeta and\nTrunks take the Juniors.",
    )
    .enemy(23)
    .fight(49),
    beat(
        "ii.awaken",
        325,
        0,
        "Hear No. 16",
        "Gohan lets go. His power\nrises to a second stage.",
    ),
    beat(
        "ii.fall",
        325,
        730,
        "Drive out No. 18",
        "Force Cell to release No. 18\nbefore he can regenerate.",
    )
    .enemy(24)
    .fight(51),
    beat(
        "ii.sacrifice",
        325,
        106,
        "Say goodbye",
        "Goku takes Cell away as he\nexplodes. The ring goes quiet.",
    ),
    beat(
        "ii.victory",
        325,
        730,
        "Father and son",
        "Cell is back! Trunks is down.\nGohan, give it everything!",
    )
    .enemy(25)
    .fight(53),
    beat(
        "ii.farewell",
        326,
        260,
        "Send Trunks home",
        "Shenron brought Trunks back.\nDad chose to stay behind.",
    ),
    beat(
        "ii.future.18",
        1,
        7,
        "Defend Pepper Town",
        "Back in your own time. No.\n18 still rules these streets.",
    )
    .fight(52),
    beat(
        "ii.future.17",
        4,
        709,
        "Avenge your mentor",
        "Face No. 17 where you once\nfound Gohan's gi.",
    )
    .fight(53),
    beat(
        "ii.future.cell",
        7,
        728,
        "Guard the time machine",
        "Cell wants a ride to the\npast. End the cycle here.",
    )
    .fight(54),
    beat(
        "ii.report",
        7,
        32,
        "Tell Bulma it's over",
        "The city can rebuild. Tell our\nfriends the future is safe.",
    ),
    beat(
        EXIT,
        263,
        152,
        "Leave for Other World",
        "Finish any side trips first.\nX takes you to Snake Way.",
    ),
];

pub const SIDES: &[Path] = &[
    Path {
        name: "Missing record",
        after: "ii.city",
        steps: &[
            beat(
                "ii.record",
                95,
                196,
                "Find the lost record",
                "The last box went to the\nantiques shop by mistake.",
            ),
            beat(
                "ii.sleeve",
                93,
                0,
                "Collect the record",
                "A rare single in a cracked\nsleeve. Take it back.",
            ),
            beat(
                "ii.music",
                95,
                196,
                "Return the single",
                "The shop has music again.\nTake a meal for the road.",
            ),
        ],
    },
    Path {
        name: "Jungle rescue",
        after: "ii.cargo",
        steps: &[
            beat(
                "ii.jungle",
                99,
                0,
                "Follow the tracks",
                "Fresh tracks lead to a cave.\nLook for the missing egg.",
            ),
            beat(
                "ii.egg",
                108,
                0,
                "Collect the egg",
                "Keep it warm. Its mother is\nwaiting in the valley.",
            ),
            beat(
                "ii.dino",
                105,
                827,
                "Protect the nest",
                "Hold off the charging bull\nuntil the hatchling is safe.",
            )
            .enemy(101)
            .fight(35),
            beat(
                "ii.meal",
                92,
                196,
                "Collect your reward",
                "The valley is safe. Take two\nhot meals on the house.",
            ),
        ],
    },
    Path {
        name: "Ring challenge",
        after: "ii.gravity",
        steps: &[
            beat(
                "ii.yamcha",
                175,
                856,
                "Challenge Yamcha",
                "Two rounds. Dodge the first\nrush and save some ki.",
            )
            .enemy(106)
            .fight(36),
            beat(
                "ii.tien",
                175,
                821,
                "Challenge Tien",
                "Take the title. Vegeta gets\na point to spend.",
            )
            .enemy(98)
            .fight(37),
        ],
    },
    Path {
        name: "Lost plans",
        after: "ii.blueprints",
        steps: &[
            beat(
                "ii.chip",
                255,
                0,
                "Collect a data chip",
                "One piece of the plans is\nstill in the control panel.",
            ),
            beat(
                "ii.repair",
                145,
                32,
                "Repair the controller",
                "The chip survived! Trunks\ngets a point to spend.",
            ),
        ],
    },
    Path {
        name: "New Namek",
        after: "ii.perfect",
        steps: &[
            beat(
                "ii.ship",
                169,
                68,
                "Follow Dende",
                "New Namek needs a hand.\nCooler found the village.",
            ),
            beat(
                "ii.cooler",
                172,
                734,
                "Defeat Cooler",
                "Free the village. Piccolo\nearns two training points.",
            )
            .enemy(29)
            .fight(48),
        ],
    },
    Path {
        name: "Snow rescue",
        after: "ii.mastery",
        steps: &[
            beat(
                "ii.tracks",
                315,
                146,
                "Follow the wolf",
                "It keeps looking back. There's\nsomething up on the pass.",
            ),
            beat(
                "ii.rescue",
                320,
                0,
                "Find the signal flare",
                "Send up the flare. Gohan\nearns two training points.",
            ),
        ],
    },
];
