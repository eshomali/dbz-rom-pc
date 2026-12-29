"""Repeat the remaining III castle, forest, afterlife and volcano cast checks privately."""
import argparse
import json
import re
from pathlib import Path
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import r4_branches as branch
from r4_replay import ROOT, private, check, digest

BASE = ROOT / "userdata/content/base"
OUT = ROOT / "checks/r4finish/cast_a"
SOURCE = ROOT / "checks/r4close/stable"
SHEETS = {
    8: (5,), 29: (21,), 30: (10,), 77: (10,), 134: (18,), 136: (10,), 143: (19,),
    144: (10,), 159: (18, 19), 163: (10,), 166: (10,), 169: (2, 20), 182: (8, 10),
    211: (10,), 220: (10,), 222: (21,),
}


def trial(at, label, steps):
    return dict(at=at, label=label, steps=steps)


def plans():
    cycle = [[512, 2], [0, 3]] * 3
    return {
        "run013": [
            trial(27688, "poltergeist", cycle + [[64, 2], [0, 2], [2, 6], [0, 90]]),
            trial(96096, "lich", [[32, 4], [0, 1]] + [[1, 2], [0, 5]] * 42 + [[0, 380]]),
            trial(302504, "minis", cycle + [[0, 795], [16, 3], [0, 2], [2, 7], [0, 60]]),
        ],
        "run011": [
            trial(970, "phantom", [[0, 31], [16, 3], [0, 2], [2, 4], [0, 72]]),
            trial(65255, "rocks", [[128, 20], [32, 32], [16, 3], [0, 4]] +
                  [[1, 2], [0, 6]] * 135),
        ],
        "volcano": [trial(34741, "bruiser", [[0, 2], [32, 2], [0, 3]] +
                          [[512, 2], [0, 4]] * 2 + [[2, 3], [0, 150]])],
        "castle": [trial(4313, "cannon", [[0, 33], [64, 2], [0, 3], [512, 2],
                                          [0, 4], [2, 3], [0, 150]])],
        "run002": [trial(25548, "majin", [[32, 3], [0, 2], [2, 4], [0, 72]])],
        "run019": [trial(2532, "transform", [[0, 3], [256, 1260]])],
        "elite": [
            trial(5570, "annihilator", [[64, 75], [16, 16], [64, 15], [256, 260]]),
            trial(5625, "soldier", [[64, 2], [0, 3]] + cycle +
                  [[64, 2], [0, 2], [2, 10], [0, 100]]),
        ],
        "majin": [trial(8785, "raised", [[0, 5], [0, 380]])],
        "trunks": [trial(7121, name, [[0, 1]] + [[512, 2], [0, 4]] * count +
                         [[64, 3], [0, 3], [2, 105], [0, 170]])
                   for count, name in ((1, "guard"), (3, "burn"))],
    }


ORIGIN = {"elite": "run018", "majin": "run023", "trunks": "run023",
          "volcano": "run011", "castle": "run014"}
RULES = {
    (77, 10): "Campaign type 23 uses aux 493 on sheet 77. It counts melee hits and goes to 486. "
              "Only RaiseShield reaches the 492 damage branch on 163. Breaking the shield selects 76.",
    (134, 18): "Campaign type 49 has Idle defeat. Field KO preserves its pose. "
               "s217 and s289 use ID 12 (raw 13). Battle has a separate knockdown fallback.",
    (143, 19): "Type 55 is a Janemba part. PartMirrorAnim supplies idle, JanembaPartFlash hurt. "
               "janemba_arm selects only types 52 and 53 for raw 19. Type 56 uses sheet 144.",
}


def children(node):
    if node:
        yield node
        for child in node.get("children", []):
            yield from children(child)


def behavior(base, start):
    """Follow ordinary and on-hit branches, including reaction-only states."""
    todo, seen = {start}, {}
    while todo:
        state = todo.pop()
        if state in seen:
            continue
        raw = json.loads((base / f"ai/state_{state:03x}.json").read_bytes())
        check(raw["state"] == state, "State mismatch")
        seen[state] = {}
        for tag in ("tree", "reaction", "aux"):
            calls = []
            for item in children(raw.get(tag)):
                params = item.get("params", {})
                target = params.get("state", {}).get("raw")
                if target is not None:
                    todo.add(target)
                calls.append((item["name"], target))
            seen[state][tag] = calls
    return seen


def verify_selectors(base):
    actors = {r["type"]: r for f in (base / "enemies").glob("*.json")
              if "type" in (r := json.loads(f.read_bytes()))}
    shield = behavior(base, actors[23]["ai_state"])
    check(actors[23]["gfx_ids"] == [86] and actors[23]["death"]["name"] == "SelfDestruct",
          "Shield identity changed")
    check(shield[140]["tree"] == [("GotoState", 479)]
          and shield[479]["aux"] == [("Sequence", None), ("GotoState", 480), ("SubState", 493)],
          "Shield activation changed")
    check(shield[493]["aux"] == [("Sequence", None), ("IfAttack", None), ("IncCounter", None),
                                 ("GotoState", 486)] and shield[492]["aux"] == [("SubState", 0)],
          "Shield response changed")
    check(all(("SubState", 493) in shield[i]["aux"] for i in (479, *range(486, 492), 494)),
          "Lowered response changed")
    check(shield[495]["tree"] == [("Sequence", None), ("RaiseShield", None), ("GotoState", 480)]
          and shield[496]["tree"] == [("Sequence", None), ("ShieldBreak", None), ("GotoState", 339)],
          "Shield swap changed")
    # A new edge to a damage state in the lowered phase would invalidate the exclusion.
    for state in (140, 479, *range(486, 492), 493, 494):
        for calls in shield[state].values():
            for action, target in calls:
                check(action not in {"ApplyDamage", "KnockbackSlide", "StunHold"}, "New shield reaction")
                if target is not None:
                    check(target in {479, *range(486, 492), 493, 495, 496}
                          or (state == 479 and target == 480), "New shield transition")
    check(actors[49]["gfx_ids"] == [143] and actors[49]["death"]["name"] == "Idle",
          "Idasa defeat changed")
    idasa = behavior(base, actors[49]["ai_state"])
    check(set(idasa) == {0, 1, 2, 3, 4, 16, 17, *range(203, 211), 250},
          "Idasa AI changed")
    actions = {action for state in idasa.values() for calls in state.values() for action, _ in calls}
    check(actions <= set(("ApplyDamage Block Chance ChasePlayer FacePlayer GotoState Idle IfAttack "
                          "IfPlayerAttackingMe IfPlayerFarther IfPlayerInMeleeRange IfPlayerWithin "
                          "IfPlayerWithin2 IfTimeInState KnockbackSlide MeleeAttack ParallelAll "
                          "PopState PushState RunMotionController Selector Sequence StandStill "
                          "StepAwayFromPlayer StepTowardPlayer StunHold SubState Succeed "
                          "VolleyballLaunch VolleyballRestore VolleyballTransform Wait").split()),
          "New Idasa selector")
    part = behavior(base, actors[55]["ai_state"])
    check(set(part) == {269} and part[269]["tree"] == [("PartMirrorAnim", None)]
          and part[269]["aux"] == [("JanembaPartFlash", None)], "Janemba part changed")
    commands = set()
    for script in (base / "scripts").rglob("*.rhai"):
        for tag, action in re.findall(
                r"\b(?:play_anim(?:_frames)?|set_anim|set_pose)\((86|143|152),\s*([^,)]+)",
                script.read_text(encoding="utf8")):
            commands.add((script.stem, tag, action))
    check(commands == {("s217", "143", "12"), ("s289", "143", "12")}, "Review new scene commands")


def classify(samples):
    output = []
    for sheet, raws in SHEETS.items():
        for raw in raws:
            key = sheet, raw
            if key in samples:
                shot = samples[key]
                check(shot["kind"] == "enemy" and shot["pixels"] > 0 and
                      (shot["sheet"], shot["raw"]) == key, "Wrong visible event")
                status = "visible"
                reason = f"{shot['label']} at {shot['tick']}, {shot['pixels']} visible pixels"
            elif key in RULES:
                status, reason = "excluded", RULES[key]
            else:
                status, reason = "open", "Missing repeated controller evidence"
            output.append(dict(sheet=sheet, raw=raw, status=status, reason=reason))
    return output


def matches_event(row, event):
    return (all(row[k] == event[k] for k in ("label", "tick", "sheet", "raw", "kind", "ty"))
            and type(event["state"]) is int)


def audit_run(folder, source, actions, binary):
    meta = json.loads((folder / "proof.json").read_bytes())
    plan = json.loads((folder / "plan.json").read_bytes())
    check(meta["repeated"] and meta["observer"] == digest(binary)
          and meta["inventory"] == digest(branch.INVENTORY)
          and meta["buttons"] == digest(source / "buttons.txt")
          and meta["slot"] == digest(source / "start.sav") == digest(folder / "start.sav"),
          "Stale evidence")
    check(plan["branches"] == actions and plan["watch"] == sorted(SHEETS)
          and not plan.get("battle") and meta["base"] == actions[-1]["at"], "Wrong plan")
    for filename, key in (("pixels.jsonl", "samples"), ("results.jsonl", "results"),
                          ("transitions.jsonl", "transitions"), ("plan.json", "plan")):
        check(digest(folder / filename) == meta[key] == digest(folder / "repeat" / filename),
              "Replay changed")
    prefix = []
    left = meta["base"]
    for mask, duration in branch.commands((source / "buttons.txt").read_text(encoding="ascii").strip()):
        n = min(duration, left)
        prefix.append([mask, n])
        left -= n
        if not left:
            break
    check(not left and prefix == plan["base"], "Controller prefix mismatch")
    transitions = {}
    for line in (folder / "transitions.jsonl").read_bytes().splitlines():
        event = json.loads(line)
        transitions.setdefault((event["label"], event["tick"]), []).append(event)
    seen = set()
    for line in (folder / "pixels.jsonl").read_bytes().splitlines():
        row = json.loads(line)
        if row["sheet"] in SHEETS and row["raw"] in SHEETS[row["sheet"]]:
            if row["file"]:
                check(digest(private(folder / row["file"])) ==
                      digest(private(folder / "repeat" / row["file"])), "Changed framebuffer")
            key = row["sheet"], row["raw"]
            if key in seen:
                continue
            seen.add(key)
            check(any(matches_event(row, event) for event in
                      transitions.get((row["label"], row["tick"]), [])), "Missing selector transition")
            yield row


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--exe", type=Path, default=ROOT / "checks/r4next/actions6.exe")
    cli.add_argument("--out", type=Path, default=OUT)
    cli.add_argument("--inputs", type=Path, default=OUT / "inputs")
    cli.add_argument("--stable", type=Path, default=SOURCE)
    cli.add_argument("--audit-only", action="store_true")
    args = cli.parse_args()
    verify_selectors(BASE)
    out, runs, samples = private(args.out), [], {}
    for key, actions in plans().items():
        src = private((args.inputs if key in ORIGIN else args.stable) / key)
        check(digest(src / "start.sav") == digest(private(args.stable / ORIGIN.get(key, key) / "start.sav")),
              "Wrong source slot")
        folder = private(out / "final" / key)
        if not args.audit_only:
            branch.run(src, actions, folder, args.exe, stop=actions[-1]["at"], watch=SHEETS)
        for row in audit_run(folder, src, actions, args.exe):
            samples.setdefault((row["sheet"], row["raw"]), row)
        runs.append(folder.relative_to(ROOT).as_posix())
    rows = classify(samples)
    (out / "report.json").write_text(json.dumps(dict(rows=rows, runs=runs), indent=2), encoding="utf8")
    print({key: sum(row["status"] == key for row in rows) for key in ("visible", "excluded", "open")})
    check(all(row["status"] != "open" for row in rows),
          "A previously confirmed action was lost")


if __name__ == "__main__":
    main()
