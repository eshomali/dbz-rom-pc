"""Join the final 78 decisions and four blank slots with their repeated Windows evidence."""
import argparse
from collections import Counter
import json
from pathlib import Path

from tests import r4_dojo, r4_matches, r4_fusion_level, r4_museum, r4_sentinels, r4_retakes
from tests.r4_branches import ROOT, INVENTORY, private
from tests.r4_confirm import GROUPS, paths, verify
from .r4_followup import read, lines, key, page, verify_run, check_draw, digest, require
from .r4_transparency import review

PREVIOUS = ROOT/"checks/r4next/review/motions.json"
FROZEN = "f63db882bbde4c6f2fac6db4a0189a555221c4c7075a6b35d8d0a98c2b0967d3"
# Same archived runs, regenerated after removing the record-only KO exclusion.
RECHECKED = "e3298e1a0bf5bb2190def5ba3d17ed4c4b909b15291da5045a1307c6324a5653"
KOS = {pair for _, _, _, pair in r4_matches.knockdowns()}
STABLE = ROOT/"checks/r4close/stable"
ORIGIN = {"elite": 18, "majin": 23, "trunks": 23, "volcano": 11, "castle": 14}
LEGEND = ("Story uses earned campaign saves. "
          "Launcher and Command are separate native battles. Dojo is a local two-pad match. "
          "Fixture uses a test bag of exhibits. "
          "Excluded means no campaign selector was found after reviewing the scripts and controllers. "
          "Hidden means a selected blank frame changed zero pixels. Inactive means the blank action "
          "has no selector. Links on those rows include nearby visible attacks.")


def checked(folder, inventory, tracks, shots, fixture=None, expected=None, battle=None):
    plan = read(folder/"plan.json")
    require(plan.get("battle") == battle, "Unexpected match configuration")
    proof = read(folder/"proof.json")
    if "watch" in plan:
        require(all(digest(private(p/"transitions.jsonl")) == proof["transitions"]
                    for p in (folder, folder/"repeat")), "Changed transitions")
    require(set(map(tuple, plan["targets"])) <= tracks.keys(), "Unknown animation")
    result = verify_run(folder, inventory, tracks, shots, fixture, expected)
    if battle:
        require(proof["slot"] is None and "battle" in next(lines(folder/"results.jsonl"))["end"],
                "Invalid match origin")
    return result


def story(root, inventory, tracks, shots, runs):
    by_inputs = {}
    for path in STABLE.glob("run???"):
        anchor = read(path/"verified.json")
        require(anchor["verified"], "Unverified campaign source")
        by_inputs[anchor["buttons"]] = path
    decisions = {}
    for group in GROUPS:
        report = read(root/group/"report.json")
        local = {}
        for f in report["runs"]:
            folder = private(ROOT/f)
            require(folder.is_relative_to(root/group), "Invalid run location")
            proof = read(folder/"proof.json")
            if group == "cast_a" and folder.name in ORIGIN:
                fixture = root/group/"inputs"/folder.name
                anchor = STABLE/f"run{ORIGIN[folder.name]:03}"
                require(proof["slot"] == digest(private(anchor/"start.sav")), "Changed campaign save")
            else:
                fixture = by_inputs[proof["buttons"]]
            runs.append(checked(folder, inventory, tracks, local, fixture))
        for x in report["rows"]:
            k = key(x)
            if group == "gotenks":
                require(k in {(120, 15), (120, 16), (121, 15)} and decisions[k]["status"] == "open",
                        "Unexpected override")
            else:
                require(k not in decisions, "Duplicate decision")
            require(x["status"] in ("visible", "excluded", "open") and x["reason"], "Bad classification")
            if x["status"] == "visible":
                require(k in local, "Missing campaign draw")
            decisions[k] = x
        for pair, image in local.items():
            if pair not in shots or shots[pair]["pixels"] < image["pixels"]:
                shots[pair] = image
    runs.append(checked(root/"level", inventory, tracks, shots, r4_fusion_level.SOURCE, r4_fusion_level.plan()))
    require((93, 13) in shots, "Missing fusion level-up")
    return decisions


def combatant(pair, config, shot, history):
    if pair[0] in (30, 134, 136, 264):
        return shot["kind"] == "enemy" and shot["ty"] == int(config["enemy"][1:])
    if shot["kind"] != "player":
        return False
    if shot["ty"] == config["form"]:
        return True
    # after_hp_change reverts the record immediately. The actor keeps its
    # atlas for the knockdown. Require both sides of the same KO transition.
    return (pair[1] == 18 and (config["form"], shot["ty"]) in
            {(3, 0), (4, 2), (20, 19), (22, 21), (28, 26), (29, 27), (40, 39)}
            and any(before["id"] == after["id"] and before["ty"] == config["form"]
                    and after["ty"] == shot["ty"] and before["hp1024"] > 0 == after["hp1024"]
                    and before["sheet"] == after["sheet"] == pair[0] and after["raw"] == 18
                    and before["tick"] < after["tick"] == shot["tick"]
                    and after["label"] == shot["label"] and after["frame"] == shot["frame"]
                    for before, after in zip(history, history[1:])))


def matches(root, inventory, tracks, runs, extra=False):
    result = {}
    prefix = root/("knockdowns" if extra else "matches")
    for name, config, controls, pair in (r4_matches.knockdowns() if extra else r4_matches.plans()):
        source, folder = prefix/"inputs"/name, prefix/name
        require(private(source/"buttons.txt").read_text(encoding="ascii") == controls, "Battle input drift")
        shots = {}
        runs.append(checked(folder, inventory, tracks, shots, source, [], config))
        if pair is None:
            r4_matches.check_corner(lines(folder/"transitions.jsonl"))
            continue
        v = shots[pair]
        if pair[1] == 18 and v["ty"] != config["form"]:
            # verify_run retains the largest draw by default. Here we need
            # the first visible cel on the exact tick the record changed.
            first = next(x for x in lines(folder/"pixels.jsonl") if key(x) == pair and x["file"])
            v = dict(first, file=(folder/first["file"]).relative_to(ROOT).as_posix())
        history = [x for x in lines(folder/"transitions.jsonl") if x["kind"] == "player"]
        require(v["area"] is None and combatant(pair, config, v, history)
                and v["controller"] == pair[1], f"Wrong combatant or action for {pair}")
        result[pair] = (config, v)
    return result


def museum(root, inventory, tracks, runs):
    folder = root/"museum"
    source = folder/"input"
    require(digest(private(source/"buttons.txt")) ==
            "9d1fff20d24cb66fced78b2e1264075f7f1f3290d28f1baffe3cf84f722a7d94",
            "Museum route changed")
    for sub in ("input", "repeat_input"):
        d = folder/sub
        require(digest(private(d/"earned.sav")) == digest(r4_museum.SOURCE)
                and digest(private(d/"start.sav")) == digest(source/"start.sav") != digest(r4_museum.SOURCE)
                and "1 passed" in private(d/"fixture.log").read_text(), "Incorrect inventory fixture")
    shots = {}
    runs.append(checked(folder/"travel", inventory, tracks, shots, source, []))
    state = next(lines(folder/"travel/results.jsonl"))["end"]
    require(set(range(216, 258)) <= set(state["story_flags"]) and state["player"][4] == 41
            and state["area"][:2] == [0, 50], "Incomplete gallery route")
    for raw, area in ((15, [4, 1]), (17, [0, 50])):
        shot = shots[93, raw]
        require(shot["kind"] == "player" and shot["ty"] == 41 and shot["area"][:2] == area,
                "Wrong fusion or flight")
    return {k: shots[k] for k in ((93, 15), (93, 17))}


def dojo(folder, binary, tracks):
    observer = digest(binary)
    require(private(folder/"observer.txt").read_text(encoding="ascii") == observer, "Unverified Dojo observer")
    source = folder/"first"

    def same(name):
        path = private(source/name)
        require(all(digest(private(folder/d/name)) == digest(path) for d in ("repeat", "confirm")),
                f"Changed Dojo evidence {name}")
        return path

    pads = read(same("pads.json"))
    require(pads == r4_dojo.pads(), "Changed Dojo buttons")
    result = read(same("result.json"))
    frames = sum(n for _, _, n in pads)
    require(result["ticks"] == frames and result["wins"] == [1, 0] and result["winner"] == {"Win": 0}
            and 0 < result["end"] < frames - 64 and [264, 14] not in result["actions"],
            "Dojo result or victory selector changed")
    history = list(lines(same("positions.jsonl")))
    require([x["tick"] for x in history] == list(range(1, frames + 1, 60))
            and history[-1]["players"][1][2] == 0 and history[-1]["players"][0][2] > 0,
            "Incomplete Dojo knockout")
    shots = {}
    stream = same("draws.jsonl")
    for image in lines(stream):
        pair = key(image)
        require(image["sheet"] == 264 and image["ty"] == 45 and image["kind"] == "player"
                and image["controller"] == image["raw"] and image["file"] == f"{image['tick']}.png",
                "Wrong Dojo fighter or frame")
        path = same(image["file"])
        if pair in ((264, 3), (264, 4)):
            check_draw(image, tracks[pair], result["end"])
            shots[pair] = dict(image, file=path.relative_to(ROOT).as_posix())
    require(len(shots) == 2, "Missing Dojo draw")
    run = dict(folder=folder.relative_to(ROOT).as_posix(), frames=frames, branches=0, observer=observer,
               plan=digest(source/"pads.json"), samples=digest(stream), matched=len(shots), end=result["end"])
    return shots, run


def clearer_frames(root, inventory, tracks, observer, runs, campaign, battle):
    old = {}
    for name, pair, original, buttons, branches, config in r4_retakes.cases(root):
        folder = root/"visibility"/name
        source = folder.parent/"inputs"/name
        require(private(source/"buttons.txt").read_text(encoding="ascii") == buttons, "Retake input drift")
        shots = {}
        run = checked(folder, inventory, tracks, shots, source, branches, config)
        require(run["observer"] == observer, "Unexpected retake binary")
        verify(folder, folder/"confirm")
        runs.append(run)
        # In the train scene the title strip can cover the incoming
        # fighter. At KO the opponent can stand over a fallen player.
        candidates = [x for x in lines(folder/"pixels.jsonl") if key(x) == pair and x["file"]
                      and (not original or x["label"] == "glide84")]
        selected = min(candidates, key=lambda x: x["tick"]) if pair == (104, 18) else max(
            candidates, key=lambda x: x["pixels"])
        v = dict(selected, file=(folder/selected["file"]).relative_to(ROOT).as_posix())
        left, top, right, bottom = v["bounds"]
        require(v["pixels"] > 200 and v["controller"] == pair[1]
                and 0 < left < right < 240 and 0 < top < bottom < 160, "Incomplete retake")
        if original:
            prior = campaign[pair]
            require(prior["ty"] == v["ty"] and v["kind"] == "player" and v["area"][:2] == [11, 17]
                    and digest(private(original/"start.sav")) == digest(private(source/"start.sav")),
                    "Changed ledge start or player")
            campaign[pair] = v
            old[pair] = [("Entry", prior)]
        else:
            require(combatant(pair, config, v, []) and v["area"] is None, "Wrong arena retake")
            old[pair] = [("Forest", battle[pair][1])]
            battle[pair] = (config, v)
    require(len(old) == 9, "Incomplete unobstructed captures")
    return old


def decide(k, decisions, campaign, battle, staged, versus=None):
    row = decisions[k]
    if k in campaign:
        require(row["status"] != "excluded", "A campaign draw contradicts an exclusion")
        shot = campaign[k]
        return "story", f"Campaign {shot['label']} in {shot['area'][0]}-{shot['area'][1]}", shot
    if k in battle:
        config, shot = battle[k]
        mode = "launcher" if config["launcher"] else "command"
        detail = (f"Native match in {config['arena']}, {config['fighter']} form {config['form']} "
                  f"vs {config['enemy']} at level {config['level']}")
        return mode, detail, shot
    if k in staged:
        return "fixture", "Test inventory, both curator events, successful dance and world flight", staged[k]
    if versus and k in versus:
        return "dojo", "Balanced Dojo, player one. The ending uses a scripted actor", versus[k]
    if row["status"] == "excluded":
        return "excluded", row["reason"], None
    return "open", row["reason"], None


def collect(root, binary, dojo_binary):
    root = private(root)
    baseline = digest(PREVIOUS)
    require(baseline in (FROZEN, RECHECKED), "Review changed. Reconcile scope before running.")
    prior = read(PREVIOUS)
    inventory = digest(INVENTORY)
    require(prior["inventory"] == inventory, "Inventory changed")
    sheets = read(INVENTORY)["sheets"]
    tracks = {(s["sheet"], a["raw_index"]): a for s in sheets.values() for a in s["animations"].values()}
    base = {key(r): r for r in prior["rows"]}
    pairs = {k for k, v in base.items() if v["status"] == "open"} - KOS
    require(len(base) == len(prior["rows"]) == 1052 and len(pairs) == 78
            and {k for k, v in base.items() if v["status"] == "transparent"} == r4_sentinels.BLANK.keys(),
            "Scope changed")
    runs, campaign, controls = [], {}, {}
    decisions = story(root, inventory, tracks, campaign, runs)
    require(decisions.keys() == pairs, "Missing or extraneous decision")
    battle = matches(root, inventory, tracks, runs)
    staged = museum(root, inventory, tracks, runs)
    blanks, checks = review(root/"controls", inventory, sheets, tracks, controls)
    runs.extend(checks)
    expected = set(paths(root))
    require(len(expected) == len(runs) == 57 and expected == {private(ROOT/r["folder"]) for r in runs},
            "Changed run set")
    observer = digest(binary)
    require(private(root/"confirm/observer.txt").read_text(encoding="ascii") == observer,
            "Missing current observer confirmation")
    for folder in expected:
        verify(folder, root/"confirm"/folder.relative_to(root))
    versus, match = dojo(root/"dojo", dojo_binary, tracks)
    runs.append(match)
    alternate = clearer_frames(root, inventory, tracks, observer, runs, campaign, battle)
    controls_by_sheet = {
        141: [("Left", controls[141, 19]), ("Right", controls[141, 20])],
        142: [("Strike", controls[142, 19])],
        192: [("Walk", controls[192, 2]), ("Throw", controls[192, 20])],
    }
    rows = []
    for k in sorted(pairs | blanks.keys()):
        r = base[k].copy()
        if k in blanks:
            change = blanks[k]
            r.update(change)
            r["controls"] = ([("Hidden", change["zero"])] if change["zero"] else []) + controls_by_sheet[k[0]]
        else:
            status, reason, shot = decide(k, decisions, campaign, battle, staged, versus)
            if k == (264, 14):
                reason += f" The Dojo win at tick {match['end']} did not request this pose either."
            if shot:
                reason += f". Frame {shot['tick']} changed {shot['pixels']} pixels."
            r.update(status=status, reason=reason, shot=shot)
            if k in alternate:
                r["controls"] = alternate[k]
        rows.append(r)
    stats = dict(status=Counter(r["status"] for r in rows), runs=len(runs),
                 branches=sum(r["branches"] for r in runs), frames=sum(r["frames"] for r in runs))
    return dict(schema=1, inventory=inventory, previous=baseline, observer=observer,
                legend="Results for 78 actions and four transparent slots. " + LEGEND,
                summary=stats, runs=runs, rows=rows)


def corrections(root, binary):
    root = private(root)
    inventory = digest(INVENTORY)
    tracks = {(s["sheet"], a["raw_index"]): a for s in read(INVENTORY)["sheets"].values()
              for a in s["animations"].values()}
    base = {key(r): r for r in read(PREVIOUS)["rows"]}
    runs, rows = [], []
    result = matches(root, inventory, tracks, runs, True)
    target = root/"confirm/knockdowns"
    require(private(target/"observer.txt").read_text(encoding="ascii") == digest(binary), "Missing KO check")
    for run in runs:
        folder = private(ROOT/run["folder"])
        verify(folder, target/folder.name)
    require(len(runs) == len(KOS) == 6 and result.keys() == KOS, "Incomplete KO correction")
    for k, (config, v) in sorted(result.items()):
        require(base[k]["status"] in ("unused", "open"), "Changed historical decision")
        detail = (f"Record {config['form']} reverted to {v['ty']} on KO. "
                  f"Sheet {k[0]} stayed visible with {v['pixels']} changed pixels.")
        rows.append(dict(base[k], status="launcher", reason=detail, shot=v))
    return dict(schema=1, inventory=inventory, observer=digest(binary), rows=rows, runs=runs,
                legend="Six corrections to the earlier exclusions. A record change can precede the sprite change.",
                summary=dict(status=Counter(r["status"] for r in rows), runs=len(runs),
                             frames=sum(r["frames"] for r in runs)))


def combined(prior, report, corrected):
    require(prior["inventory"] == report["inventory"] == corrected["inventory"]
            and report["observer"] == corrected["observer"], "Different inputs")
    changes = report["rows"] + corrected["rows"]
    updates = {key(r): r for r in changes}
    rows = [updates.get(key(row), row) for row in prior["rows"]]
    require(len(updates) == len(changes) == 88 and len({key(row) for row in rows}) == len(rows) == 1052
            and updates.keys() <= {key(r) for r in rows}, "Incomplete reconciliation")
    counts = Counter(r["status"] for r in rows)
    require(not counts["open"] and not counts["transparent"], "Outstanding actions remain")
    legend = ("All 1,052 motion checks. Visible means a repeated draw from the earlier review. "
              "Unbound means no campaign assignment for this sheet. Unused means the campaign does "
              "not select this action on an assigned sheet. " + LEGEND)
    return dict(schema=1, inventory=report["inventory"], previous=report["previous"],
                observer=report["observer"], rows=rows, legend=legend,
                summary=dict(status=counts, unbound_sheets=prior["summary"]["unbound_sheets"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT/"checks/r4finish")
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--dojo-exe", type=Path, required=True)
    args = parser.parse_args()
    report = collect(args.root, args.exe, args.dojo_exe)
    corrected = corrections(args.root, args.exe)
    require(digest(PREVIOUS) == report["previous"], "Baseline changed during review")
    all_rows = combined(read(PREVIOUS), report, corrected)
    out = private(args.root/"review")
    out.mkdir(exist_ok=True)
    (out/"final.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    (out/"index.html").write_text(page(report, out), encoding="utf8")
    (out/"corrections.json").write_text(json.dumps(corrected, indent=2), encoding="utf8")
    (out/"corrections.html").write_text(page(corrected, out), encoding="utf8")
    (out/"all.json").write_text(json.dumps(all_rows, indent=2), encoding="utf8")
    (out/"all.html").write_text(page(all_rows, out), encoding="utf8")
    print(report["summary"])
    print(corrected["summary"])
    print(all_rows["summary"]["status"])
