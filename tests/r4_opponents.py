"""Plan controller branches and audit exact visible guided Legacy I and II opponent actions."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from tools.audit import route, r4_sources
from tools.inventory.rom import require

PRIVATE = ROOT / "checks"
MODES = {"installed": "resolved", "fallback": "noart"}
ROUTES = ("one", "two")
CAST = {"Skirmish", "Volley", "Duel", "Pressure", "EarlyPressure", "Final", "Frieza"}
BLOCK = {"Counter", "Duel", "Final", "Frieza"}
STYLES = CAST | BLOCK | {"Spar", "Rush", "Heavy"}


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def private(path):
    path = path.resolve()
    require(path.is_relative_to(PRIVATE.resolve()) and path != PRIVATE.resolve(), "Use a private checks directory")
    return path


def styles(source):
    """Decode the Rust tuple arms. Reject omissions or an ambiguous phase."""
    table = source.split("match (id, phase) {", 1)[1].split("_ => panic!", 1)[0]
    entries = {}
    for arm in re.findall(r"\(([^()]+)\)\s*(?:\||=>)", table):
        require(re.fullmatch(r'\s*"i{1,2}\.[\w.]+"(?:\s*\|\s*"i{1,2}\.[\w.]+")*\s*,\s*(?:\d+|_)\s*,?\s*', arm),
                "Unknown tactics key")
    while table.strip():
        match = re.match(r"\s*((?:\([^\)]+\)\s*\|?\s*)+)=>\s*\{?\s*(\w+)\s*\}?,?", table)
        require(match and match[2] in STYLES, "Review the tactics style table")
        for term in re.findall(r"\(([^()]+)\)", match[1]):
            values, stage = term.strip().rstrip(",").split(",")
            for key in re.findall(r'"([^"]+)"', values):
                pair = key, stage.strip()
                require(pair not in entries, "Duplicate opponent style")
                entries[pair] = match[2]
        table = table[match.end():]
    return entries


def opponents():
    # The training handoff belongs to II's source, but is still an I STORY
    # entry before I's side paths. Read the same order as all_steps().
    goals = []
    for filename, main in (("route.rs", "STORY"), ("second.rs", "MAIN")):
        source = (route.SOURCE / filename).read_text(encoding="utf8")
        for table in (main, "SIDES"):
            goals.extend(m["id"].strip('"') for m in route.STEP.finditer(route.table(source, table)))
    goals[goals.index("EXIT")] = "ii.depart"
    rows = r4_sources.routes(True, cameos=True)
    require(len(goals) == len(set(goals)) == 166 and set(goals) == {r["goal"] for r in rows}, "Unknown quest ordering")
    src = (route.SOURCE / "combat/tactics.rs").read_text(encoding="utf8")
    tactics = styles(src)
    by_id = {}
    for row in rows:
        if not row["combat"]:
            continue
        goal, phase = row["goal"], row["stage"] - 1
        ty = 500 + goals.index(goal) + phase * 200
        matches = [v for (key, n), v in tactics.items() if key == goal and n in ("_", str(phase))]
        require(len(matches) == 1 and ty not in by_id, f"Unknown combat profile {ty}")
        by_id[ty] = dict(goal=goal, stage=phase+1, style=matches[0],
                         installed=row["installed"], fallback=row["fallback"])
    require(len(by_id) == 64 and {r["style"] for r in by_id.values()} == STYLES, "Incomplete combat roster")
    return by_id


def starts(fixture):
    proof = read(fixture / "verified.json")
    stream = fixture / "trace.jsonl"
    require(proof["verified"] and digest(stream) == proof["trace"]
            and digest(fixture / "buttons.txt") == proof["buttons"], "Stale baseline")
    first = {}
    with stream.open("rb") as f:
        for line in f:
            if b'"enemies":[[' not in line:
                continue
            frame = json.loads(line)
            if frame["area"][0] != 99:
                continue
            for _, ty, *_ in frame["enemies"]:
                if ty >= 500:
                    first.setdefault(ty, frame["frame"])
    return first


def branches(first, roster, mode):
    """Play the opening from the original fade, with no state or location writes."""
    plan = []
    for ty, start in first.items():
        q = roster[ty]
        style = q["style"]
        sheet = q[mode]

        def add(name, steps):
            plan.append(dict(at=start, label=f"e{ty}-{name}", steps=[list(x) for x in steps]))

        # Let the foe finish a melee / heavy cycle without being interrupted.
        add("wait", [(0, 750 if sheet in (98, 106) else 380)])
        if style in CAST:
            # Evade the ranged opening, then move into melee.
            add("close", [(0, 65), (64, 13), (16, 24), (128, 14), (0, 240)])
        if style == "Counter":
            add("blast", [(0, 66)] + [(18, 3), (0, 34)] * 5 + [(0, 55)])
        if style in ("Duel", "Final", "Frieza"):
            # Attack perpendicular to the approach so defence can trigger
            # before a hit interrupts the opponent's own attack.
            add("feint", [(0, 65), (16, 24)] + [(65, 2), (16, 9)] * 10 + [(0, 40)])
            if q["goal"] in ("ii.imperfect", "ii.duel", "ii.juniors"):
                # Wait for the heavier fighters to enter reach themselves.
                add("intercept", [(0, 100), (65, 2), (0, 34)])
    return sorted(plan, key=lambda branch: branch["at"])


def make_plans(args, roster=None):
    folder = private(args.root)
    folder.mkdir(parents=True, exist_ok=True)
    synthetic = roster is not None
    roster = roster or opponents()
    for mode, base in MODES.items():
        if synthetic and mode != "fallback":
            continue
        complete = set()
        for part in ROUTES:
            first = {t: n for t, n in starts(private(args.fixtures / base / part)).items() if t in roster}
            require(not complete.intersection(first), "Overlapping routes")
            complete.update(first)
            plan = branches(first, roster, mode)
            path = folder / f"{mode}-{part}.json"
            path.write_text(json.dumps(plan, indent=2), encoding="utf8")
            print(mode, part, len(first), "encounters,", len(plan), "branches,",
                  sum(n for r in plan for _, n in r["steps"]), "additional frames")
        require(complete == set(roster), "Missing campaign encounter")


def check_selectors():
    """Fail closed when the reviewed tactical choices or special pose gates change."""
    files = {
        "combat/tactics.rs": [
            "matches!(s, Counter | Duel | Final | Frieza)",
            "matches!(s, Skirmish | Volley | Duel | Pressure | EarlyPressure | Final | Frieza)",
            "if s == Heavy", "attack.push(action(HeavyStrike))",
            "vec![action(Block), wait(20)]", "wait(windup), action(MeleeAttack)",
            "(K::KiBlast, 8) => Some((24,", "(K::KiBlast, 5) => Some((25, pose.frame))",
            "(K::HeavyStrike, 5) if tick < 60 => Some((23,", "(K::StandStill, 1) => Some((23, 0))",
            "let hit = data.aux.get(&12)",
        ],
        "combat.rs": ["500 + i as i32 + 200 * stage as i32"],
        "install/fallback.rs": ["self.index == 157 && self.anim_raw(10).is_none()", "self.anim_raw(13)"],
        "install.rs": ["if stage == 0 && icon(goal) != 0", "ObjKind::Npc { x, y, sprite, talk: None, behaviour: vec![]",
                       "foe.anim_as = Some(base.ty)", "foe.ai = combat::ai(goal, stage)"],
        "../scene.rs": ["anim: ActAnim::idle()", "speed: 0,"],
        "../nodes.rs": ["K::Block => { w.en(i).a.blocking = true; set_anim(w, i, &[an(7)]",
                        "let k = 4 + w.rng.rand(n);", "hold_pose(w, i, 8, 0);", "en::heavy_strike(w, i); set_anim(w, i, &[an(4)]",
                        "K::StunHold => { w.en(i).stunned = true; set_anim(w, i, &[an(9)]"],
        "../view.rs": ["raw == 1 && n.ea.rule == w.data.anim.hold", "sp.guided_sparring_reaction()",
                       "if sp.index >= 1000 && crate::legacy::combat::casting(w, i)",
                       "if sp.anim_raw(cue).is_some()", "return pick(sp, cue, step, n.a.facing)"],
    }
    for path, terms in files.items():
        code = " ".join((route.SOURCE / path).read_text(encoding="utf8").split())
        require(all(term in code for term in terms), f"Review selection rules in {path}")
    # State 12 supplies the auxiliary hit tree, not its ordinary AI.
    expected = {
        12: "Sequence IfAttack Sequence PushState16 Succeed ApplyDamage IfAttack Sequence PushState13 PushState15 Succeed PushState14",
        13: "Sequence ApplyDamage IfAttack Sequence GotoState13 PushState15 Succeed GotoState14 Sequence StunHold Wait PopState",
        14: "Sequence ApplyDamage GotoState14 Sequence KnockbackSlide PopState",
        15: "Sequence ApplyDamage GotoState15 Sequence KnockbackSlide PopState",
        16: "IfAttack GotoState17 Sequence VolleyballTransform Wait VolleyballRestore PopState",
        17: "Idle Sequence VolleyballLaunch VolleyballRestore PopState",
    }

    def names(node):
        yield node["name"] + str(node.get("params", {}).get("state", {}).get("raw", ""))
        for child in node.get("children", []):
            yield from names(child)

    for n, signature in expected.items():
        tree = read(ROOT/f"userdata/content/base/ai/state_{n:03x}.json")
        keys = ["aux"] if n == 12 else ["aux", "reaction"]
        require(tree["state"] == n and " ".join(k for key in keys for k in names(tree[key])) == signature,
                f"Review hit tree {n}")


def selected(style, sheet, raw):
    """Raw *display* actions a guided combat role can request on this atlas."""
    require(style in STYLES, "Unknown controller")
    choices = {1, 2, 5, 10}
    if sheet == 157 and 10 not in raw:
        choices.add(13)
    if style != "Heavy":
        choices.update({6, 7})
    if style in BLOCK:
        choices.add(8)
    if style in CAST:
        # A brace uses the guard raw in the original controller. Only a
        # mounted cue replaces its displayed action with the charge track.
        choices.add(24 if sheet >= 1000 and 24 in raw else 8)
        if sheet >= 1000:
            choices.add(25)
    if sheet >= 1000:
        choices.add(23)
    return choices.intersection(raw)


def scope(sheets, mode, roster):
    enemies = {q[mode] for q in roster.values()}
    for index, s in sheets.items():
        if s["pack"] == "base" and index in enemies:
            yield index
        elif mode == "installed" and s["pack"] == "legacy-art" and index >= 1000 and index != 1053:
            yield index
        elif mode == "fallback" and s["pack"] in ("legacy-one", "legacy-two") and index not in (753, 828):
            yield index


def explain(raw, roles, styles):
    if not roles:
        return "No guided marker or opponent uses this sheet"
    if not styles:
        return "Stationary objective only, with no behaviour or movement"
    if raw == 8:
        return "No Block transition. Mounted projectile windups display raw 24 when casting."
    if raw in (6, 7) and set(styles) == {"Heavy"}:
        return "HeavyStrike selects only the first punch"
    if raw in (24, 25):
        return "No KiBlast transition for this set of styles"
    return "Outside the guided melee, projectile, block and hit trees"


def check_run(folder, fixture, roster, mode, inventory, binary):
    """Require replicated draws, an earned prefix and the same base endpoint."""
    from r4_branches import commands, targets
    plan, proof = read(folder/"plan.json"), read(folder/"proof.json")
    first = {t: n for t, n in starts(fixture).items() if t in roster}
    prefix = [list(s) for s in commands((fixture/"buttons.txt").read_text(encoding="ascii").strip())]
    require(plan["base"] == prefix and plan["branches"] == branches(first, roster, mode), "Unexpected inputs")
    require(plan["frames"] and set(map(tuple, plan["targets"])) == set(targets(read(inventory), True)),
            "Incomplete capture options")
    require(proof["schema"] == 1 and proof["repeated"] is True and proof["observer"] == digest(binary)
            and proof["buttons"] == digest(fixture/"buttons.txt") and proof["inventory"] == digest(inventory),
            "Unverified branch observer")
    slot = fixture/"start.sav"
    expected = digest(slot) if slot.is_file() else None
    require(expected == proof["slot"], "Wrong starting profile")
    for key, name in (("plan", "plan.json"), ("samples", "pixels.jsonl"), ("results", "results.jsonl")):
        require(digest(folder/name) == digest(folder/"repeat"/name) == proof[key], f"Changed {name}")
    for run in (folder, folder/"repeat"):
        load = run/"start.sav"
        require((digest(load) if load.is_file() else None) == expected, "Changed save")
        logs = (run/"stderr.log").read_text(encoding="utf8", errors="replace").splitlines()
        packs = next((line for line in logs if line.startswith("content: ")), "")
        require("legacy-one (" in packs and "legacy-two (" in packs
                and ("legacy-art (" in packs) == (mode == "installed"), "Unexpected mounted packs")
    total = sum(n for _, n in prefix)
    windows = {b["label"]: (b["at"], b["at"]+sum(n for _, n in b["steps"])) for b in plan["branches"]}
    windows["base"] = (0, total)
    results = [json.loads(line) for line in (folder/"results.jsonl").read_bytes().splitlines()]
    require(len(results) == len(windows) and {r["label"]: r["tick"] for r in results}
            == {k: stop for k, (_, stop) in windows.items()}, "Incomplete replay")
    with (fixture/"trace.jsonl").open("rb") as stream:
        stream.seek(max(0, stream.seek(0, 2)-65536))
        last = json.loads(stream.readlines()[-1])
    require(results[-1]["label"] == "base" and results[-1]["end"] == last, "Changed base endpoint")
    shots = [json.loads(line) for line in (folder/"pixels.jsonl").read_bytes().splitlines()]
    frames = sum(stop-start for start, stop in windows.values())
    require(len(shots) == proof["records"] and frames == proof["frames"] and proof["base"] == total,
            "Incomplete samples")
    for sample in shots:
        label, tick = sample["label"], sample["tick"]
        start, end = windows[label]
        require(start < tick <= end and sample["file"] == f"pixels/{label}/{tick}.png", "Unbound capture")
    return (dict(run=folder.name, trace=digest(fixture/"trace.jsonl"), frames=frames, mode=mode,
                 observer=proof["observer"], plan=proof["plan"], branches=len(windows)-1, samples=proof["samples"]),
            shots)


def match(sample, sheet):
    """The presented action, direction, cel, mirror and source controller must agree."""
    from tools.audit.r4_pixels import check_sample, DIRECTIONS
    interior = check_sample(sample, sample["tick"])
    raw = sample["raw"]
    tracks = [a for a in sheet["animations"].values() if a["raw_index"] == raw]
    require(len(tracks) == 1 and 0 <= sample["dir"] < len(DIRECTIONS), "Unknown motion")
    steps = tracks[0]["directions"][DIRECTIONS[sample["dir"]]]
    require(any(s["frame"] == sample["frame"] and s.get("flip", False) == sample["flip"] for s in steps),
            "Visible frame not on the selected track")
    if sample["kind"] == "enemy":
        source = {23: {1, 5}, 24: {8}, 25: {5}}.get(raw, {raw})
        if sheet["sheet"] == 157 and raw == 13:
            source = {1}
        require(sample["controller"] in source, "Unexpected enemy controller")
    return interior, sample["pixels"]


def audit_mode(sheets, mode, roster, runs):
    scoped = set(scope(sheets, mode, roster))
    actors = {q[mode] for q in r4_sources.routes(True, cameos=True) if q["stage"] == 1 and q[mode]}
    tracks = {i: {a["raw_index"] for a in sheets[i]["animations"].values()} for i in scoped}
    expected = {ty: selected(row["style"], row[mode], tracks[row[mode]]) for ty, row in roster.items()}
    candidates, seen = defaultdict(list), defaultdict(set)
    for folder, shots in runs:
        for shot in shots:
            i, raw, kind = shot["sheet"], shot["raw"], shot["kind"]
            if not shot["area"] or shot["area"][0] != 99 or i not in scoped or kind not in ("actor", "enemy"):
                continue
            if kind == "enemy":
                ty = shot["ty"]
                require(ty in roster and roster[ty][mode] == i and raw in expected[ty],
                        f"Unreviewed opponent action {mode} {ty}/{i}/{raw}")
                seen[ty].add(raw)
            else:
                require(i in actors and raw == 1, f"Unexpected stationary actor {i}/{raw}")
            quality = match(shot, sheets[i])
            candidates[i, raw].append((quality, folder, shot))
    rows = []
    for i in sorted(scoped):
        assignments = [ty for ty, row in roster.items() if row[mode] == i]
        rules = sorted({roster[ty]["style"] for ty in assignments})
        roles = (["marker"] if i in actors else []) + (["opponent"] if assignments else [])
        for name, a in sheets[i]["animations"].items():
            raw = a["raw_index"]
            applicable = [ty for ty in assignments if raw in expected[ty]]
            missing = [ty for ty in applicable if raw not in seen[ty]]
            evidence = candidates[i, raw]
            proof = None
            if evidence:
                _, folder, shot = max(evidence, key=lambda entry: (entry[2]["kind"] == "enemy", entry[0]))
                path = private(folder/shot["file"])
                require(path.is_relative_to(folder) and digest(path) == digest(folder/"repeat"/shot["file"]),
                        "Changed witness image")
                proof = dict(shot, run=folder.name)
                reason = "Repeated controller replay with visible pixels"
                status = "verified"
            elif applicable or (raw == 1 and i in actors):
                status, reason = "open", "Selectable, no exact visible action"
            else:
                status, reason = "excluded", explain(raw, roles, rules)
            rows.append(dict(mode=mode, sheet=i, action=name, raw=raw, roles=roles, styles=rules, status=status,
                             reason=reason, shot=proof, eligible_types=applicable, missing_types=missing))
    by_type = [dict(mode=mode, ty=ty, goal=q["goal"], stage=q["stage"], style=q["style"], sheet=q[mode],
                    actions=sorted(expected[ty]), observed=sorted(seen[ty]), missing=sorted(expected[ty]-seen[ty]))
               for ty, q in sorted(roster.items())]
    return rows, by_type


def summarize(rows, bindings, runs):
    counts = Counter(r["status"] for r in rows)
    return dict(bindings=len(bindings), sheets=len({(r["mode"], r["sheet"]) for r in rows}),
                actions=len(rows), verified=counts["verified"], excluded=counts["excluded"], open=counts["open"],
                runs=len(runs), frames=sum(r["frames"] for r in runs), branches=sum(r["branches"] for r in runs),
                stage_actions=sum(len(r["actions"]) for r in bindings),
                stage_missing=sum(len(r["missing"]) for r in bindings))


def audit(args):
    check_selectors()
    root, inventory = private(args.root), private(args.inventory)
    sheets = {int(k): s for k, s in read(inventory)["sheets"].items()}
    roster = opponents()
    rows, bindings, runs = [], [], []
    for mode, base in MODES.items():
        samples = []
        for part in ROUTES:
            folder = private(root/f"{mode}-{part}")
            run, shots = check_run(folder, private(args.fixtures/base/part), roster, mode, inventory, args.exe)
            samples.append((folder, shots))
            runs.append(run)
        actions, stages = audit_mode(sheets, mode, roster, samples)
        rows.extend(actions)
        bindings.extend(stages)
    summary = summarize(rows, bindings, runs)
    result = dict(schema=1, summary=summary, rows=rows, bindings=bindings, runs=runs)
    private(args.report).write_text(json.dumps(result, indent=2), encoding="utf8")
    print(json.dumps(summary))
    require(not summary["open"] and not summary["stage_missing"], "Missing selectable actions, see private report")


def alias_tracks(sheet):
    """Reconstruct only the frame references added to a fallback battle copy."""
    tracks = {a["raw_index"]: a["directions"] for a in sheet["animations"].values()}
    if 5 in tracks:
        return {}
    donor = next(raw for raw in (20, 13, 2) if raw in tracks)
    poses = {5: [0, 1, 2, 3], 2: [3, 0, 3, 0], 8: [1], 10: [3, 0, 3]}
    extra = {k: {} for k in poses if k not in tracks}
    for direction, steps in tracks[donor].items():
        rest = tracks[1][direction][0]
        contact = next(step for step in steps if step["frame"] != rest["frame"])
        keys = [contact, steps[len(steps)//2], steps[-1], rest]
        for raw in extra:
            extra[raw][direction] = [keys[j] for j in poses[raw]]
    return extra


def synthetic(args):
    # These are simulation-only tracks. Keep the source inventory, the
    # private branch manifests and all summary counts strictly separate.
    from r4_branches import run
    source = read(private(args.inventory))
    roster = opponents()
    virtual = {}
    for index in sorted({q["fallback"] for q in roster.values()}):
        s = source["sheets"][str(index)]
        aliases = alias_tracks(s)
        if aliases:
            names = {2: "walk", 5: "attack1", 8: "guard", 10: "hurt"}
            animations = {names[k]: dict(raw_index=k, directions=steps) for k, steps in aliases.items()}
            virtual[index] = dict(sheet=index, pack="base", image=s["image"], animations=animations)
    require(set(virtual) == {7, 31, 123, 126, 168}, "Review fallback adapters")
    roster = {t: q for t, q in roster.items() if q["fallback"] in virtual}
    args.root = private(args.root.parent/"generated")
    inventory = args.root/"generated-targets.json"
    manifest = dict(pixels=dict(samples={}), sheets=virtual)
    if args.command == "generate":
        make_plans(args, roster)
        inventory.write_text(json.dumps(manifest), encoding="utf8")
    require(read(inventory) == json.loads(json.dumps(manifest)), "Changed generated targets")
    runs, observations = [], []
    for part in ROUTES:
        folder = args.root/f"fallback-{part}"
        fixture = args.fixtures/MODES["fallback"]/part
        if args.command == "generate":
            run(fixture, read(folder.with_suffix(".json")), folder, args.exe, args.fallback,
                frames=True, everything=True, inventory=inventory)
        proof, shots = check_run(folder, fixture, roster, "fallback", inventory, args.exe)
        observations.append((folder, shots))
        runs.append(proof)
    rows, stages = audit_mode(virtual, "fallback", roster, observations)
    summary = summarize(rows, stages, runs)
    report = dict(schema=1, generated=True, summary=summary, rows=rows, bindings=stages, runs=runs)
    (args.root/"report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(json.dumps(summary))
    require(not summary["open"] and not summary["stage_missing"], "Missing generated motion")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("plan", "run", "audit", "generate", "check-generated"))
    parser.add_argument("--fixtures", type=Path, default=PRIVATE/"r4close")
    parser.add_argument("--inventory", type=Path, default=PRIVATE/"r4/inventory/shots.json")
    parser.add_argument("--root", type=Path, default=PRIVATE/"r4next/enemies/after/final")
    parser.add_argument("--report", type=Path, default=PRIVATE/"r4next/enemies/report.json")
    parser.add_argument("--fallback", type=Path, default=PRIVATE/"r4/fallback")
    parser.add_argument("--exe", type=Path, default=PRIVATE/"r4next/actions4.exe")
    args = parser.parse_args()
    if args.command in ("generate", "check-generated"):
        return synthetic(args)
    if args.command != "audit":
        make_plans(args)
    if args.command == "run":
        from r4_branches import run
        for mode, name in MODES.items():
            for part in ROUTES:
                path = args.root/f"{mode}-{part}"
                run(args.fixtures/name/part, read(path.with_suffix(".json")), path, args.exe,
                    args.fallback if mode == "fallback" else None, frames=True, everything=True,
                    inventory=args.inventory)
    if args.command != "plan":
        audit(args)


if __name__ == "__main__":
    main()
