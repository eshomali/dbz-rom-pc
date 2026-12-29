# R4 visual inventory

Generate the private review from the same mounted pack as the Windows runs. Set `$one` and `$two` to the two supported standalone US Legacy files. The third game's tables and scripts come from the mounted base pack. The inventory does not open or modify saves.

```powershell
python -B -m tools.audit.r4 $one $two
python -B -m tools.audit.r4 $one $two --log checks/r4/final.log --fallback-log checks/r4/fallback.log --require-routes
python -B -m unittest discover -s tests -p 'test_r4*.py'
```

The first command produces a structural review without Windows observations. The second attaches logs from the native tests that print `R4 draw` records. Repeat either log option for additional completed tests. Use `--content` to select a different content directory. Regenerate after changing packs, images or overrides. The tool checks the input identities, mounted layer, sheet and cel references, and bindings, but logs do not fingerprint every PNG. Keep each revision's tests and inventory together.

Open `checks/r4/inventory/index.html` locally. Use `--out` under `checks` to keep an earlier run. The page reads existing PNGs directly, so preserve the directory layout. The JSON companion `shots.json` holds the same records and no image bytes. Both files contain private derived data. Keep them, the logs, and any screenshots out of Git.

## Reading the inventory

- **Source references** include 109 Legacy I actors with 283 placements and 154 Legacy II actors with 1,108 placements. The audit checks their mounted actor data against the two local inputs. It retains I conversation and scene dependencies, II event references, six fighter records and 22 source forms. The original actor at an objective's location can differ from the actor the guided story needs there.
- **Buu's Fury** includes 297 mounted sheets, 54 form records, 155 portrait PNGs, 1,891 direct actor placements, seven character-dependent placements and 28 separate map props. The script pass links literal sprite and form calls, including 59 character references resolved from the current form at runtime. The [dynamic dispatch audit](R4_SCRIPTS.md) resolves the 17 variable expressions separately. These are source references and can include conditional or unreachable scenes. A script reference alone never counts as a draw.
- **Expected bindings** cover 166 guided objectives and eight additional fight stages. Of the 77 actor or enemy anchors, revision 3 uses the same actor at 67, a native substitute at seven and a different Legacy actor at three. The latter are `i.refuge`, `i.frieza.second` and `i.frieza.third`. All 77 have a marker. Each row retains the anchor and both expected sheets. Approach and task locations have no implied actor.
- **Source only** means there is no dedicated mounted Legacy sheet for that source actor. Revision 3 leaves 61 such references in I and 120 in II. The [I](R4_ONE.md) and [II](R4_TWO.md) tools generate separate private references for them. These counts include actors represented through a Buu's Fury sheet and actors outside the guided route. They cannot be counted as missing gameplay graphics or approved substitutions.
- **Actual draws** join by goal, stage and role. `--require-routes` requires a gameplay body at each of 166 objectives, 115 visible first-stage markers and 64 opponents per mode. Repeated observations stay in the detailed records. Probes cannot fill gaps in campaign coverage. Both modes refer to the guided game. Fallback disables era art while retaining the two Legacy packs.
- **Probes** have a separate count. These include isolated forms and battle fixtures, script checkpoints and menu views generated from route state. The status view uses a portrait ID. The switch and save lists use sheets and cels. A save list built from an in-memory slot tests appearance only. It does not prove a save reached disk. Journal observations pair guest form 47 with body 129 and portrait 68. Form 45 has no fixed body or face. The Dojo draw rows supply its selected bodies independently.
- **Unseen** means absent from every submitted draw record, including probes. Check the role, probe flag and era flag on each observation before drawing conclusions about normal gameplay.

## Structural baselines

| Mounted era revision | Era sheets | Era portraits | Era tracks | Era steps | All sheets | All portraits | All cels | All tracks | All steps |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 71 | 10 | 2,304 | 8,284 | 419 | 165 | 22,989 | 10,208 | 34,208 |
| 2 | 72 | 13 | 3,032 | 10,232 | 420 | 168 | 24,989 | 10,936 | 36,156 |
| 3 | 84 | 13 | 3,080 | 10,280 | 432 | 168 | 25,037 | 10,984 | 36,204 |

These totals include the 32 I and 19 II fallback atlases. The expanded pack adds mentor sheet 1254 from II actor 54 for `ii.training` and `ii.spar`. Revision 1 uses sheet 98 there. The expanded face table adds portraits 53, 90 and 95. Pixel comparisons use decoded dimensions and RGBA data, so 913 and 915 match, as do 914 and 916. The 13 era player entries have 11 distinct looks. Sheet 901 is selected after the dream through training.

## Framebuffer evidence

The [follow-up](R4_CLOSEOUT.md) describes the private inputs. Pass paired `--pixels` and `--atlas` arguments to attach native renders. The viewer shows a screenshot for the selected motion when a visible cel, reflection and direction match. A shared cel can occur in several motions. The screenshot establishes the appearance of that cel, without certifying an entire action or every frame of its timing. Identical shots can be reused for motions with common frames. The readiness breakdown links source records, aliases, combat stages and mounted art separately. It preserves the original register and the review marks.

Select **Unsampled motions** to list actions without matching footage. **No gameplay sample** includes sheets without a directional match and portraits without a dialog comparison. **Unseen** refers only to the guided draw log. A numeric query selects the exact sheet ID first. Expand the room matches for a link to each role's captured frame.

## Visual review

The revision 2 viewer offers 2,902 individual reviews. Choose a sheet and action, check all directions and use **Approve** or **Needs work**. Add an optional note with the affected direction, frame and reference. A portrait has one mark. **All cels** is a browsing aid on sheets with individual actions. Source-only entries and missing images cannot receive approvals.

Use **Save review file** before closing the tab. Keep that JSON private. After changing the mounted art, regenerate the page before using **Resume review**. The viewer accepts matching image and record versions and skips changed entries and existing marks. Repeating a recorded draw alone does not invalidate a mark. A review file records human decisions separately from the generated inventory. Automated tests never grant visual approval.

Search by goal, form, room or sheet. Select a track, step a tick or cel, or compare the four directions at 1×, 2× and 3×. The horizontal line marks the anchor height. Use **All cels** to examine every frame, including holds and transitions. This mode displays each cel for eight preview ticks. Track playback uses per-direction durations and repeats for inspection. It does not emulate combat timing, collision, scene layering, interrupts or hit effects.

The frame panel distinguishes original source rows, borrowed actions, adaptation labels and any unused or transparent cels. Revision 2 has 46 actor sets using source strikes, 13 using gestures and 13 player sets. The three fully transparent native cels are 141/0, 142/0 and 192/55. Use the hand strike and hide/reveal probes for context. The hidden strike hand's idle placeholder is not evidence of a gameplay appearance. Distinguish identical PNGs from identical roles and treat any changed layer as requiring review. Structural checks and observed draws leave every visual approval pending.
