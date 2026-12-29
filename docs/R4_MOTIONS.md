# R4 motion follow-up

**Historical baseline.** See the [final review](R4_FINISH.md) for the remaining actions, transparent frames and six corrected knockdowns. The original counts below are preserved for comparison. Regenerating this baseline with the corrected KO rule leaves 84 open and 321 unused. The final audit checks both versions.

**R5 remains on hold.** This review starts with the 1,052 actions without a gameplay match in the [original inventory](R4_CLOSEOUT.md). The denominator is a unique sheet and raw action pair, counted once even when several characters, variants or roles share the art.

| Campaign scope | Visible in play | No sheet assignment | Action excluded | Transparent | Open | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Legacy I and II art | 75 | 117 | 213 | 0 | 0 | 405 |
| Native sheets with party forms | 138 | 0 | 42 | 0 | 41 | 221 |
| Other native sheets | 144 | 169 | 72 | 4 | 37 | 426 |
| Total | 357 | 286 | 327 | 4 | 78 | 1,052 |

The 150 paired controller runs include 4,115 alternative sequences and 13,548,963 input ticks per pass. Shared prefixes count again when replayed. These totals describe test work. They do not measure unique playtime or a continuous completion. During spot checks we saw both failed Gotenks fusions take a hit, both failed Gogeta forms in the Janemba scene, Vegito being hit after transforming, the charged ghost's appearance and pursuit, four flight patrols, Dabura's counter and Super Buu's absorption stance.

## How to interpret a row

* **Visible** requires the selected track, direction, cel and reflection to agree with the presented sprite, a positive pixel difference on the native framebuffer when just that sprite is removed, and a repeated capture. Field actors use the frame before the presenter delay. World map patrols and the Scouter use the current view. Ghosts have a projectile controller. The [observer](../engine/crates/wf-native/src/replay_test/branches.rs) records the original image, including occlusion. A single match establishes selection and some visible pixels. Timing, every cel, every facing and artistic approval remain separate.
* **Unbound** covers 44 sheets without a campaign assignment in the reviewed content. The 26 native sheets are 15, 41, 44, 50, 55, 59, 74, 83, 86, 88, 90, 94, 153, 165, 174, 187, 191, 198, 201, 203, 205, 207, 216, 266, 268 and 272. The 18 guided or fallback sheets are 404, 410, 414, 415, 454, 478, 772, 803, 837, 1014, 1015, 1071, 1078, 1253, 1272, 1303, 1328, 1337.
* **Unused** in the local report means that the sheet has a role, but the reviewed campaign selectors exclude this action. For example, a fixed marker cannot perform a fighting move, and the volleyball replacement explicitly holds the first step of raw 1. For these 327 rows and the 286 unbound rows the conclusion comes from source inspection. Recheck after any roster, script, route, skill, graphics substitution or AI change. Neither category licenses deleting art. Versus modes and mods are outside the scope.
* **Transparent** covers sheet 141 raw 1, sheet 142 raws 1 and 2 and sheet 192 raw 19. Every referenced cel is blank. These cannot earn visible actor evidence. Check each object's effect or timing role before considering replacement art. No gameplay defect was established from transparency alone.
* **Open** means the reviewed evidence is insufficient. Positive observations take priority over a static exclusion. A shared cel or an isolated render never closes an action.

The [opponent](R4_OPPONENTS.md), [outfit](R4_OUTFITS.md) and [native cast](R4_NATIVE_CAST.md) checks have overlapping scopes. Their totals should not be added. The merged review uses only the original gaps and checks all roles before applying a guided exclusion. It includes separate boss input branches, roster tests and selector reviews. For example, s474 through s476 use scene ID 21, which selects raw 23. A literal search for an animation number misses that conversion. The normal animation table skips 17, while the world flight controller explicitly uses it when turning.

## Repairs and controls

The fallback sparring partner now shows his own hit reaction when the stock sheet lacks hurt 10. Keeping the missing-animation hold in the controller preserved the original 68,150-tick route and save bytes. A first attempt that changed the fight timing was rejected.

Trilogy rewind snapshots now preserve an active journey panel and transient field flags in an optional trailer. Existing plain TL3 and health-contact snapshots remain readable. A repeated branch from tick 16,232 of the Legacy I route now restores its exact prefix hash. This concerns in-memory snapshots and rollback. The repair leaves ordinary save-slot layout unchanged.

## Remaining work before R5

1. **Finish the 41 roster cases.** Earn both exhibit collections, unlock adult field fusion, fail each dance and take a hit during the timer. The scripted Janemba retries prove only the two idle poses. For flight, compare the selected form at takeoff and on entry into 0-50, then try straight flight and a sustained bank. Inspect skill availability, form reversion, transformation, level-up, petrification and defeat at the remaining encounter windows.
2. **Resolve 37 other cast cases.** For Broly, test a second jump landing that breaks a previously damaged boulder. For the shield, bat, machine and summoned variants, record the exact combat body before and after contact. Test rare defense and reaction branches with enough HP left to survive the opening hit. A hit or an AI node firing alone cannot certify that its target sheet was displayed.
3. **Review the four blank actions** with their effect layers and approve or fix transitions in the private viewer. Keep R4 open until unresolved action selectors have evidence and the remaining visual judgments are complete.

## Repeat the review

Use a fresh private output tree for new captures. The [controller runner](../tests/r4_branches.py) accepts only button masks, durations and prefix lengths. A branch starts at cold boot or an earned slot, advances using recorded inputs, snapshots the resulting state in memory and checks its hash after restoration. The paired pass checks plans, end hashes, draw logs and captures. The local report records each test executable digest. Earlier paired passes used the same controller interface before the flight and summon observers were added. The corrected fallback and restored mallet checks used the repaired engine.

Prepare the existing private fixtures described in [R4 closeout](R4_CLOSEOUT.md#repeat-on-private-data). Run the three linked checks above, using the same current release test executable for the regular and special observer options when starting fresh. The default layout is checks/r4next. The locally piloted input plans, source inventory, frame captures and saves are deliberately excluded from version control.

~~~powershell
python -B tests/r4_fighters.py --exe $observer --baseline
python -B -m tools.audit.r4_followup
python -B -m unittest discover -s tests -p 'test_*.py'
~~~

Open checks/r4next/review/index.html locally. The status menu filters by evidence and the search box accepts a sheet, actor, label or move. Each visible row links to its verified image. The adjacent motions.json contains the action keys, evidence, capture paths, test versions and run totals. Use the optional `--require-closed` switch for a failing check while open actions remain. The normal audit succeeds when the accounting is valid, even with outstanding actions.
