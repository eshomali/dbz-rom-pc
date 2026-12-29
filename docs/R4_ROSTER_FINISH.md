# Additional R4 campaign roster checks

Of the 41 original open Roster pairs, these 15 repeated campaign runs show 18 and the selector analysis excludes two. The [final review](R4_FINISH.md) accounts for the other 21 through additional campaign, battle and museum checks.

Run `python -B tests/r4_roster_finish.py --replay --out checks/r4finish/roster-rerun` with the private inventory, stable earned prefixes, three ledge controller recordings and matching observer in place. The default command without `--replay` rechecks the recorded runs. Use `--routes` for another copy of the three button files and `--review` for a preserved copy of the original motion review. Each branch starts from the earned route's unmodified slot and replays the prefix before applying any alternative input. The private recordings supply only buttons. All evidence stays under ignored checks folders.

A positive requires the player's form, exact controller and presented action, a frame belonging to that action, pixels changed when the actor is omitted, and a matching image on the second run. The checks also compare the plan, button source, start slot, observer, inventory, samples and branch results. The count is by sheet and action. It does not certify every direction, frame or transition.

## Observations

- Leaving Hercule City early in the first costume outing preserves Great Saiyaman during takeoff and banking. The later story change has already removed the costume by the ordinary departure.
- Gohan and Vegeta can bank in their normal forms. Powering up first also tests the automatic change back during departure. A separate SS Gohan glide comes from the ship platform in 8-16.
- SS Goten, SS3 Goku and halo SS Vegeta earn level reactions in 8-6, 20-3 and 18-2. Leaving the boss alive until a knockout covers Gogeta, SS Gotenks and Vegito. The SS Gotenks encounter uses form 37, whose knockout keeps the form.
- Halo SS3 Goku starts both transformations in 1-5 on return from HFIL. He stays in that form during s059 and jumps in s067 on 19-3.
- The ledge in 11-13 leads into a scripted glide in 11-17. The route leaves the world map for 11-1 and approaches the upper part of 11-13 via 11-11, 11-15 and 11-14. The three private ledge recordings start in runs 012, 018 and 019. Run 031 starts by the save point in 11-13. The Trunks branch switches on that pad. SS Goten and halo SS Vegeta show the launch pose. SS Goten, SS Trunks and both tested Goku forms show the straight flight action. The first glide frames at the screen edge can be partly clipped. The pixel test counts only the part actually visible.

## Bound on banking

Player SetAnim and SetPose use the table in `player.rs` that skips raw 17. The world-map turn in `fieldworld.rs` explicitly selects it. The mounted scripts have six direct entrances to 0-50. The regular s515 and s134 takeoffs play the revert state before departure. The exception begins with Vegeta form 30 in s341 and ends in s344 before his halo form is available. The other departures are the children during the 128-before-129 window at 6-5, Gotenks from s218, and Goku from the s478 / s456 / s479 sequence and s463. Gohan form 18 and Vegeta form 29 cannot bank in those story windows. The report checks these selectors and event assignments before applying either exclusion. This determination is specific to the mounted campaign. A new entrance, alternate form mapping or different skills require another review.
