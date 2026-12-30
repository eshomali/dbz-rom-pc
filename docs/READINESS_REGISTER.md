# Reading the readiness register

See the [consolidated Windows review](READINESS.md) for the current results and the [pre-8H plan](PRE_8H_REPAIR_PLAN.md) for the next decision. The [R1 inventory](R1_INVENTORY.md) and its original 13,921 requests describe the state of evidence at the time of the initial audit. Keep those records intact to see the original question and source.

The [join](../tools/audit/consolidated.py) rebuilds the three source inventories and checks that the field report covers the same 14,403 keys, owners, layers, travel and artwork. It rejects custom edits. It matches by game, category and ID. For example, an enemy class and its placements are different records. The 91 story questions and 48 sign and wall results are overlapping views. Do not add either to 14,403.

The private `review.json` records the report hashes, both handoff IDs, the answers to the story questions, gate outcomes and one row per inventory entry. `rows.csv` provides a filterable view. Import the ID column as text to retain leading zeros. Use `initial` to find the original evidence status, then read `scope`, `evidence` and the document named in `guide` under `docs`.

## What each result establishes

| Scope | Evidence and limit |
| --- | --- |
| Field | The [R2 field review](R2.md) includes staged probes and alternate layouts. An alternate can have load evidence only. A tested dispatcher says nothing about later quest rewards. |
| Gate | The [48 results](PRE_8H_GATES.csv) distinguish two-route Legacy II signs and earned III walls. The two signs in area 250 share one threshold. |
| Guided | The full route and the direct route plus its deferred visits both observed the objective. |
| Story adaptation | Both timelines reached the objectives and applicable receipts linked to a Legacy II Journal topic. This tests the Windows outcome. The original cartridge's condition flags have separate evidence. |
| Guided opponent | The installed and fallback route logs and room captures cover the fight. A multi-phase encounter has one register entry. |
| Shared cel | A sheet associated with the record has a graphic seen in gameplay. This cannot identify the specific action, owner or direction by itself. |
| Art reference | The art report accounts for this record by binding, source reference, alias or prop. No individual gameplay cel is claimed here. |
| Patrol probe or replay | An approach activated the installed placement or it appeared in an earned branch. A replay takes priority where both exist. The same type may appear at many coordinates. |
| Campaign | A boss class appeared in one or more observed combat windows on the R6 route. The 13 release saves match the observer hashes. Both runs reached the same postgame island save. |
| Save probe | A live save point was exercised in the native test build. [Approaches from outside each room](R8_PADS.md) are a separate release test. |
| Earned | The museum log contains the individual pickup frame and a later donation. Both partners have visible flight samples. |
| Pickup probe | A Windows actor in Legacy I was reached from an observed pad or door. The checker compares all 234 walks, item variants, collision adjustments and any required cover strikes against the installed maps. The probes use separate approaches. |
| Map receipt or shared receipt | Both Legacy II map routes retained the same 43 receipts. These keys describe 26 primary pickups and four alternate locations. A shared receipt proves a common award. Use the [route test](../tests/r7_contacts.py) to verify which entrance was used. |
| Field receipt | The 26 fixed stat pickups and book appear among the new postgame rewards on foot. The release retained the observer's progress and character state after cold Continue. The other stat prizes have different triggers. |
| Excluded data | A historical Legacy II event candidate or child step belongs to an identified data structure. Its apparent operations are excluded from script execution claims. |
| Source | The source or binding audit accounts for this key. Read the linked package for grouped gameplay evidence and adaptations. The join makes no claim of an independent gameplay visit for every script instruction, placement, item definition, drop, skill or conditional branch. |

## Reproduce with local content

Use an unmodified installation and the supported local images in order I, II, III. Use new private output directories below `checks`. Generate the inputs with the specific gameplay checks before joining them. The join checks key coverage and consistency. It does not replace executing those checks.

- Use [the strict field command](READINESS_FIELDS.md) with tournament recovery and both first-visit routes. Supply its `readiness.json` as `$fields`. The [story collector](R3.md) supplies `$story` from the same observer, including the credited ending.
- Use the current [R4 compositor, input comparison and room checks](R4_CLOSEOUT.md) with `--require-routes --require-rooms --readiness`. Supply its `shots.json` as `$art`. The separate [museum test](R4_MUSEUM.md) supplies `review/museum.json` as `$museum`.
- Use the [R5 site check](R5_FIELDS.md) with both routes and trace directories. Supply the resulting array as `$sites`. Use the complete [R6 replay directory](R6_CAMPAIGN.md) containing `proof.json`, checkpoints and the return replay for `$campaign`. The [R8 native pad test](R8_PADS.md) supplies `pads.log` as `$pads`.
- Follow the [collection commands](READINESS_SAVES.md#repeat-on-a-private-installation) with release playback. Set `$forage` to the resulting `probe.log`, `$contacts` to the map run folder containing `main` and `alternate` and `$collection` to the stat run folder containing `post`. The [receipt check](../tools/audit/readiness_rewards.py) reads copies of the saved results from those runs.

~~~powershell
python -B -m tools.audit.consolidated $one $two $three `
    --fields $fields --story $story --art $art --museum $museum `
    --sites $sites --campaign $campaign --pads $pads `
    --forage $forage --contacts $contacts --collection $collection
python -B -m unittest discover -s tests -p 'test_consolidated.py'
~~~

R9 covers a Windows installation, processes, controls and devices. Those checks have their own [Windows report](R9.md). They do not add cartridge records. Keep all the local inputs, captures, reports and profiles private.
