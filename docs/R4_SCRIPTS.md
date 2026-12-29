# R4 dynamic script references

The mounted III pack has 17 sprite and form calls with computed arguments across 11 events. The inventory keeps these under `native.resolved_scripts` separately from literal references. Each entry gives the source event, physical file line, filtered audit line, callers, selection rule, possible sheets and independent controller and probe records. The inventory checks the normalized event code and caller set before applying these rules. A changed branch needs a new review.

## Selection rules

The native host resolves selectors 1 through 8 through the character's current form. A live fighter takes precedence over their stored form. Other graphic IDs in these calls map to sheet ID minus nine. The form setter searches the character and graphic together and takes the first matching form. A sheet can have multiple form records.

| Mounted event and physical lines | How the selector works |
| --- | --- |
| s013, 32 | The field fusion skill receives the initiator from the player controller. The pairs are Goku and Vegeta, or Goten and Trunks. The partner graphic converts 120 to 115 or 121 to 117. |
| s435, 32 and s437, 31 | At 15-32 and 15-33 a Goten lead selects 269. Otherwise these calls select 123. |
| s439, 31 | The later 15-33 visit selects the other child by character slot, so an alternate form can change the sheet. |
| s467, 35 and 36 | On the 20-2 arrival, Gohan brings 123 and 269, Goten brings 110 and 269, and Trunks brings 110 and 123. The two spawns are distinguished by position. |
| s501, 37 and 149 | Spawn the partner only if missing. The dance maps Gotenks to forms 31, 32 or 33 and Gogeta to 41, 43 or 42 in success and two failure branches. The s216 rehearsal sets flag 280 and exits before the form write. |
| s502, 16, 98, 123 and 126 | Spawn the second actor only if absent. The known callers s218, s469 and s485 all request graphic 126. Success queues 126 on the first actor. Failed attempts queue 127 or 128. The unused 102 branch has no caller here. |
| s503, 60 | The split restores the second participant. The timer in the field runs s014, which also handles the two normalized Goku graphics. The cutscene callers supply the partner selector directly. |
| s504, 27 and 28 | s219 restores actors 123 and 269. s469 uses selectors 3 and 4, resolved through the two child forms. |
| s512, 29 | Six Other World travel triggers in 0-51 run this script. On arrival it can restore Gogeta or Goku as a companion. A leader who needs no escort skips the call. |
| s514, 13 | The graphic belongs to the outgoing leader before the swap. The four changes in 19-3 use Goku and Vegeta. The source rule retains all playable slots as the conservative domain of the current-character expression. |

## Evidence and limits

The 35 earned input replays exercise 12 distinct calls. Two controller branches exercise three more. The retry branch starts with the same 108,007 frames as run017, intentionally misses five dances in s469, reaches both failed results and succeeds on the sixth. It returns control in 20-5 with flag 136 after 113,960 total frames. The travel branch starts from run020, switches to Gohan, flies to the Lookout, walks through 6-2 to 6-14 and returns through the Other World menu. Goku reappears beside Gohan. It finishes in 2,042 frames. Both branches use copies of earned slots and ordinary inputs.

The two conditional partner spawns normally see the partner already present. A separate s218 checkpoint deliberately removes each NPC before its corresponding guard. It checks that the script restores that NPC with a new entity ID and reloads the original snapshot before the normal Classic and Trilogy comparison. This is fault injection. It supplies no evidence that a player can make the partner disappear on an ordinary route.

The test-only observer records event, world frame, room, evaluated arguments, selector state and resolved target. For a spawn the target is the created entity. For a sprite change it is the receiving actor at queue time. For a form write it is the chosen form. Missing targets and inconsistent selectors fail the join. A dispatch establishes neither visible pixels nor every alternative in the source domain. The frame counter is local to the simulated world and can stop or reset during menus or loads.

## Reproduce privately

Use the current installed packs and Windows test executable. Keep outputs under the ignored `checks` folder. Supply a completed earned-wall report with its sibling input folders. Each replay output folder must be new.

```powershell
python -B -m unittest tests.test_r4_scripts tests.test_r4_inventory
python -B tests/r4_replay.py --earned $earned --exe $exe --out checks/r4-script-routes
python -B tests/r4_script_variants.py --earned $earned --exe $exe --out checks/r4-script-branches
$env:WF_R4_SCRIPTS = 'probes'
& $exe --ignored --exact third_test::play_third --nocapture *> checks/r4-script-probes.log
Remove-Item Env:WF_R4_SCRIPTS
python -B -m tools.audit.r4 $one $two --script-log checks/r4-script-routes --script-log checks/r4-script-branches --script-log checks/r4-script-probes.log
```

Check the test result before importing the log. The same script arguments work alongside the normal installed and fallback draw logs. In the private report `native.script_summary.routes` counts distinct calls observed via controls. `probes` may overlap it. `seen` counts the union and `unseen` lists any missing sites. Without logs the static pass records zero observed calls.
