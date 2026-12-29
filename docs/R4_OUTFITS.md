# Guided outfit actions

[The outfit regression](../tests/r4_outfits.py) replays four private controller fixtures with era artwork enabled. It checks Gohan and Future Trunks in Legacy II and the mallet and exchanged bodies in Legacy I. A motion means one atlas and presented raw action. Two actions can use the same frame. The observer records both the controller request and the chosen action, then requires pixels that survive compositing. A marker, a menu pose or a similar-looking frame cannot satisfy a player check.

The Windows run repeated 47 branches plus the four base sequences, 208,530 frames per pass. All base endpoints matched their existing traces. The repeats matched input plans, draw logs, endpoints and sampled images. This verified 172 of 302 distinct pairs. Controller rules exclude the other 130 from these roles. The earlier frame-sharing review had 154 outstanding pairs here. Of those, 68 were shown during play and 86 were excluded. These counts cover action selection. They do not assert that every animation step or facing looks correct.

| Atlas | Verified actions | Raw actions displayed |
| --- | ---: | --- |
| 900 | 14 | 1–11, 13, 18, 19 |
| 901, 902, 903 | 12 each | 1–10, 13, 18 |
| 904 | 13 | 1–8, 10, 12, 13, 18, 19 |
| 905 | 12 | 1–8, 10, 12, 13, 19 |
| 912, 913, 915 | 13 each | 1–11, 13, 18 |
| 914, 916, 917 | 11 each | 1–8, 10, 12, 13 |
| 918 | 12 | 1–10, 13, 18 |
| 1046 | 8 | Player and opponent 1, 2, 5, 8, 10. Opponent only 23–25. |
| 1053 | 5 | 1, 2, 5, 8, 10 |

The report retains independent evidence for each of the five overlapping player and enemy actions on 1046. Count the atlas-action pair once when combining this result with the opponent review.

## Reproducing the evidence

Use a release test binary with the branch observer and the same local packs and earned controls used by the pixel review. The four directories under the fixture root are `one`, `two`, `perfectProof` and `chamberProof`. The last two start from [pad saves earned by ordinary play](../tests/r4_transform.py). The run command needs a fresh output folder. The audit command rechecks the resulting private evidence.

```powershell
python -B -m unittest discover -s tests -p test_r4_outfits.py
python -B tests/r4_outfits.py run --fixtures checks/r4close/resolved --root checks/r4next/outfits --exe checks/r4next/actions2.exe
python -B tests/r4_outfits.py audit --root checks/r4next/outfits --exe checks/r4next/actions2.exe
```

The private report identifies each witness by run, branch label and absolute tick. Inputs branch from an earned gameplay prefix. The driver observes normal combat, never writes inventory, XP, forms or quest state, and never injects hits. To obtain both level-up poses at Perfect Cell it switches to Trunks before two additional fights worth 127 XP each. One journal sparring round adds 500 XP. This puts him at 11,140 XP before the battle. The final 145 XP reaches level 48 at 11,285 XP. Separate branches keep him in base form or use the transformation skill. The level-up scene displayed raw 13 on 913 at tick 36,670 and on 914 at tick 36,242. Both branches started at frame 24,468 of the second fixture.

## Why the other actions are excluded

* [The outfit resolver](../engine/crates/wf-core/src/legacy/art.rs) changes the rendered body while retaining the underlying player controller. On 1046 and 1053 it folds a dash into walk, attack contacts into raw 5 and several reactions into idle or flinch. The enemy attack cues in [guided tactics](../engine/crates/wf-core/src/legacy/combat/tactics.rs) can appear only on the 1046 opponent. The mallet never has that role.
* [The player controller](../engine/crates/wf-core/src/player.rs) checks the native sprite before using idle variation 9. The powered forms lack that track on their native controller sheets. Raw 11 powers up and 12 reverts. [The handoff](../engine/crates/wf-core/src/eras.rs) and [quest rewards](../engine/crates/wf-core/src/legacy/journey.rs) keep those choices gated. Trunks gets skill 20 after his loss. Gohan gets it after mastery, when his earlier outfits have ended.
* A KO selects raw 18. It clears a powered form first if flag 0x40 is set. Forms 16 and 56 have the flag, while form 17 keeps atlas 904 for the KO. [Future Trunks uses copies of forms 21 and 22](../engine/crates/wf-core/src/legacy/third.rs). The raw 16 and 17 slots are used by the [3D flight controller](../engine/crates/wf-core/src/fieldworld.rs). Guided Flight uses room transitions instead.
* Skills 7 and 4 use raw 4. Gohan's skill 17 uses raw 13. The later skills 15 and 6 use raw 19. No standard loadout for these fighters selects raw 20. Neither guided objectives nor these enemies request raw 14, 15, 21 or 22 through a scene, grab or petrification. The level-up scene uses raw 13. These exclusions apply only to the reviewed guided campaign and standard moves. Recheck them if mods, combat trees, story scenes, training rewards or form data change.
