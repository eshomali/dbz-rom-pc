# R5 field encounters

With revision 5 of the optional era art installed, the Windows campaign binds 200 original field slots from Legacy I and 636 from Legacy II. The [cartridge census](R5_SOURCES.md) counts another 8 and 30 placements respectively that are handled by the guided encounters. This split prevents duplicate bosses. The [field controller](../engine/crates/wf-core/src/legacy/roaming.rs) keeps the map and slot separate from the sheet so a shared sprite can have different health, attack, XP and drop settings in different regions.

## On foot

Walk toward a patrol on an exploration visit. The ordinary detection band is 24–56 pixels. The two existing [Temple Path and West Highway patrols](R5_GERO.md) retain their 88-pixel outer range. The enemy needs room for its feet and a clear line through the walk and shot layers. A save pad has a 28-pixel safe margin. The new patrols wait while the room contains the active guided objective.

Hold **A** on the keyboard or the **left shoulder** on a controller while moving to pass quietly before contact. Release it to engage. Quiet movement neither removes an active opponent nor grants a quest receipt. Use **X** to interact. While a patrol is active, **X** punches even on a switch. Use **S + X**, or right shoulder plus action, to operate a switch or take a crossing during the fight. The gate on South Island still requires combat.

There is one active field encounter at a time. Defeat awards the current fighter XP. Ordinary opponents can drop collectible Z through the Buu's Fury drop script. The two harmless Legacy I wildlife sheets and II slots 109.0, 119.2 and 322.0 have no random drop. A defeated ordinary placement stays gone until a new visit. A scripted defeat can persist through a pad save and Continue.

### Legacy II conditions

| Original room | Campaign rule |
| --- | --- |
| 38, 39, 40 | Defeat four guards during one visit to enable the fifth placement on the next visit. Leaving after a partial clear resets the group. |
| 49 | Fly south from the entrance strip to reach the patrol bank. The northbound crossing requires three defeats. Each defeat persists. |
| 51, 117 | The Hercule finale or the farewell retires the group. |
| 103, 104, 106 | Dinosaur quest completion retires the affected patrols. |
| 109 | One permanent defeat, including after a save and Continue. |
| 138 | Rescue the child at (192, 128) to retire the highway group on the next visit. The current patrol stays active. |
| 186 | Each of seven patrols counts once. At the north crossing, the prompt shows how many remain. Old saves already beyond this segment retain passage after the virus milestone. |
| 204 | The area's golden capsule retires this group. |
| 209, 249, 250 | The imperfect Cell milestone swaps or activates these groups. |
| 215, 229, 242 | Each of Gero's three pursuit victories enables the corresponding return encounters. |
| 322 | Defeat the first guard and collect the capsule at (144, 184) for five allocatable points. Its replacement appears on the next visit after collection. |

The Windows version intentionally requires all seven defeats at 186. The source callback for the last guard can overlook a surviving guard. See the [original-game reproduction](R5_SOURCES.md). The gate is on the path north to 187, so the reverse trip cannot strand the player. In 49 the original barrier opens in narrow lanes. The Windows map uses a marked crossing over the same strip to accommodate the larger player footprint. Flight remains available if the party needs to retreat.

Ordinary Legacy I enemies start at 24 HP, 2 strength and 10 XP. Every twelve map IDs raise those values by 10 HP, 1 strength and 5 XP. Legacy II starts at 44 HP, 4 strength and 20 XP with the same increases every 80 map IDs. These are campaign tuning values. The original two Windows patrols retain 38 HP, 4 strength and 20 XP. Passive wildlife has 1 HP and pays 5 XP.

## Replay checks

The Windows observer with SHA-256 `F9CDD87429C3FB5785063541032716A842BC3BE00EB6C0B18E0E9DE72722295E` passed the strict placement check. All **836** field types appeared in the live enemy list. The 44 types seen during save-based button replays overlap the independent approach probes. The four seen only during button replays were the replacement guards in II slots 38.4, 39.4, 40.4 and 322.1.

| Game | Rooms | Exact anchors | Moved | Independent probes | Earned save replays | Unique activations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| I | 13 | 192 | 8 | 200 | 1 | 200 / 200 |
| II | 150 | 618 | 18 | 632 | 43 | 636 / 636 |

The [first-visit audit](../tools/audit/r2_visits.py) confirmed 310 Windows room identities on each route, including 60 guided rooms and 250 connectors. The main route logged 250 field branches and the full route logged 251. On each route four independent visits crossed the room 186 gate after seven actual defeats. The controller pilot runs the normal story scripts for these fights, including level-up prompts.

[Field branches](../tests/r5_fields.py) start from earned route prefixes, save in the game, then use movement, attacks, interactions, Flight and Continue. [Patrol checks](../tests/r5_patrols.py) separately cover ranged damage, coin collection, ordinary respawn, blocked sight and operation without the optional art.

| Route | Windows observation |
| --- | --- |
| 22, 23 | Engaged all three positions that previously failed the shot mask. |
| 38, 39, 40 | Left after three defeats worth 60 XP in each cave. All four returned on the second visit, paying 80 XP. The replacement waited until the third visit and paid 20 XP. In room 39, Goku punched at (149, 112) over the switch and defeated the replacement. Each pad save retained the four guard receipts. |
| 49 | The northbound crossing refused passage at zero and two defeats, then opened after three with 60 XP earned. Continue retained all receipts and allowed another crossing. |
| 103, 104, 106 | Before the dinosaur battle, started in 99 and used the middle exit from 100 to 102. Fights in the three rooms paid 25, 50 and 25 XP respectively. After the battle, returned through the newly opened door in 105 and checked the same positions in reverse order. All were clear. |
| 109 | Earned 25 XP. No respawn on Continue. |
| 138 | Defeated two guards and rescued the child. The third still engaged after the rescue, bringing the total to 75 XP. All stayed gone on Continue. |
| 186 | Defeated slots 0, 4, 2, 3, 5, 6, 1 in one branch and 1, 0, 2, 3, 4, 5, 6 in another. Both were denied at six with 180 XP earned and admitted at seven with 210 XP earned. Both reached 187 and saved. On Continue all seven stayed down, the crossing reopened and XP was retained. |
| 322 | Earned 40 XP. A second interaction still left the saved fighter with exactly five extra points. Reapproaching on foot before leaving produced no replacement. The replacement appeared on Continue. |

### Reproduce locally

Use verified local campaign maps and revision 5 of the optional artwork. Keep generated assets, census records, saves and replay logs under the project's private paths. The [site checker](../tests/r5_field_sites.py) accepts the census generated by the [source audit](../tools/audit/r5_sources.py). The Legacy II run supplies the earned controller histories and step log. The Legacy III postgame observer emits the placement inventory and traverses the field links. Keep both switches enabled.

```powershell
$env:WF_R5_FIELD_AUDIT = '1'
try {
    .\Build-Windows.ps1 -TestLegacyTwo -TestLegacyThree *> checks\r5-fields.log
} finally {
    Remove-Item Env:WF_R5_FIELD_AUDIT
}
$run = (Select-String 'Legacy II: .*legacy-run-(\d+)' checks\r5-fields.log | Select-Object -First 1).Matches.Groups[1].Value
$fields = python tests/r5_fields.py "checks/legacy-run-$run" --log checks/r5-fields.log
$patrols = python tests/r5_patrols.py "checks/legacy-run-$run" --log checks/r5-fields.log
$fields
$patrols
```

Pass both printed replay directories to the site checker. Use a new output filename for each run. Supply `--logs` for additional observer logs from the same build if needed.

```powershell
python tests/r5_field_sites.py checks/r5-fields.log checks/r5/sources/census.json --out checks/r5/verified-sites.json --traces $fields[0] $patrols[0] --require-live
```

The site report joins each runtime type to its cartridge room, slot, original condition, position, sheet and class. It checks the fitted footprint, a clear approach ray, XP, health, attack and drop eligibility. Of 836 placements, 810 kept their exact anchors. Twenty-three moved at most 16 pixels to fit the approach or sight line. Three passive actors on inaccessible shelves in Legacy I room 9 moved to the near rim.

Each `probe` record means an independent branch walked from a tested arrival and activated the specified enemy type. A `replay` record means the enemy appeared in a controller trace from an earned save. Geometry alone never counts as an activation. The report counts each placement once even when both methods reached it.

The Windows adaptation uses region-based combat values and the native reward system. It does not reproduce every original AI routine, item probability or simultaneous group attack. The controller branches above exercise selected locations. A live activation does not establish a kill, reward, save or retry at that location.

Revision 5 adds 56 privately converted field sheets. Revision 4 and older optional packs keep their earlier behavior, and the campaign can still run without the art. Existing story fingerprints are computed before binding field metadata.
