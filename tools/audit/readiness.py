"""Compare the historical 8A inventory with the current Trilogy layers and route."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
from pathlib import Path
import tempfile

from tools.inventory.rom import Invalid, read_image, require
from . import balance, optional, readiness_art, readiness_cases, readiness_layers, route, story, story_review
from .__main__ import ROOT, audit
from .readiness_view import render


def validate(baseline, active):
    keys = {(r[0], r[1], r[2]) for r in baseline}
    require(len(keys) == len(baseline) == len(active), "missing or duplicate inventory key")
    for row in active:
        key = (row["game"], row["category"], row["id"])
        require(key in keys, "duplicate or unexpected active record")
        keys.remove(key)
        require(row["status"] in readiness_cases.STATES and all(
            row[k] for k in ("evidence", "trace", "owner", "variant", "state")), "incomplete active case")
    require(not keys, "unclassified records")


def visits(path, active, context):
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    require(all(f"Journal: 52 claims, 8 drills, postgame {flag}" in lines for flag in ("false", "true")),
            "missing both Journal runs")
    data = balance.measurements(lines)
    data["gates"] = balance.gates(lines)
    data["journal"] = ["II", "Postgame"]
    for row in active:
        key = row["id"]
        if row["category"] in ("objective", "fight_art"):
            group = "progress" if row["category"] == "objective" else "combat"
            row["visits"] = [v for v in data[group] if v["Objective"] == key]
            require(len(row["visits"]) == 2 * len(row.get("rounds", [1])), "missing objective or round")
        if row["category"] == "gate":
            if row["game"] == "buu":
                site = key.split(".")[0] + "." + key.split(".")[-1]
            elif key in context.doors:
                door = context.doors[key]
                site = f"{door['from']}->{door['to']}"
            else:
                continue
            row["visits"] = [v for v in data["gates"] if v["Passage or trigger"] == site]
            require(row["visits"], "observed gate no longer matches installation")
    return data


def tournament_case(active, report):
    """Attach the R1 input runs to the one exact source gate they exercise."""
    targets = [r for r in active if (r["game"], r["category"], r["id"]) == ("buu", "gate", "1-15.0.2")]
    require(len(targets) == 1 and "level=65" in targets[0]["source"], "missing tournament gate")
    require(report["adaptive"] == report["fixed"], "cold outcomes differ")
    for key in ("party", "flags", "player", "years"):
        require(report["pad"][key] == report["fixed"][key], "pad outcome differs")
    visits = []
    for name in ("adaptive", "fixed", "pad", "classic"):
        row = report[name]
        classic = name == "classic"
        xp = 7325 if classic else 22829
        require(row["gate"][1:] == [[1, 15, 1], 0, 65, xp] and 157 in row["flags"],
                "unexpected door or leader in tournament trace")
        times = [row["events"][i] for i in ("517", "99", "101", "102", "103")]
        require(0 < times[0] <= row["gate"][0] < times[1] < times[2] < times[3] < times[4] < row["frames"],
                "incomplete tournament sequence")
        require(row["areas"][-1] == [2, 1, 1] and 13 in row["flags"] and row["years"] is (not classic)
                and row["party"][0][3:] == [65, xp + 450] and row["player"][:2] == [150, 112],
                "unexpected tournament outcome")
        visits.append(dict(route=name, frame=row["gate"][0], level=65, xp=xp, finish=row["frames"]))
    gate = targets[0]
    gate["tournament"] = visits
    gate["evidence"] += (" R1 input runs walked through the gate at 22,829 XP in Trilogy and 7,325 in Classic. "
                         "Both cold routes and a mansion Continue reached playable Gohan.")
    gate["state"] += " / after the duel, before the cave"


def fields(active, content, run, custom, first_story=None):
    """Join one complete R2 Windows log. Never promote untested edges."""
    from . import r2_first, r2_second, r2_native
    require(run is not None, "--r2 requires a Windows run")
    lines = run.read_text(encoding="utf-8-sig").splitlines()
    first = r2_first.integrate(active, content, lines, first_story)
    second = r2_second.integrate(active, lines, any(
        v in custom for v in ("legacy-two-overrides", "legacy-travel-overrides")))
    second.update(r2_second.exploration(lines))
    native, cases = r2_native.inventory(content)
    r2_native.observations(native, cases, run)
    from . import r2_branches
    r2_branches.join(content, native, cases, lines, strict=True)
    r2_native.gate_budget(native, run, require_pads=True)
    from . import r2_breaks, r2_fields, r2_triggers
    native["summary"]["mounted"] = r2_fields.integrate(active, content, lines, native)
    native["summary"]["breakables"] = r2_breaks.integrate(active, content, lines)
    native["summary"]["triggers"] = r2_triggers.integrate(active, content, lines, native)
    for row in active:
        if row["game"] == "buu" and row["category"] == "gate":
            row["stages"] = [v for v in native["gate_reference"] if v["id"] == row["register"]]
            require(row["stages"], "unmatched R2 wall")
            row["evidence"] += " R2 staged leader, level boundary, flags, collision and return."
    return dict(first=first, second=second, third=native["summary"])


def recovery_case(active, report):
    """Match an input-only recovery to the same direct run as the R1 gate."""
    targets = [r for r in active if r.get("register") == "III01" and r.get("tournament")]
    require(len(targets) == 1, "recovery requires the tournament replay")
    gate = targets[0]
    base, retry, times = report["baseline"], report["missed"], report["frames"]
    normal = next(r for r in gate["tournament"] if r["route"] == "adaptive")
    require(normal["frame"] == base["opened"] and base["attempts"] == [
        [base["attempts"][0][0], normal["level"], normal["xp"]]], "recovery baseline mismatch")
    require([v[1:] for v in retry["attempts"]] == [[64, 22304], [65, 22829]] and
            [v[1:] for v in retry["awards"][-2:]] == [[15, 64, 22304], [14, 65, 22829]],
            "missing refusal or training award")
    missed, ready = [v[0] for v in retry["attempts"]]
    award = retry["awards"][-1][0]
    first, second = retry["survivors"]
    require(len(first) == 1 and len(set(second)) == 3 and first[0] in second and
            retry["awards"][-2][0] < missed < award < ready < retry["opened"] <
            retry["crossed"] <= retry["control"], "missing repeat opponent or successful return")
    require(times == dict(extra_to_open=retry["opened"]-base["opened"], attempt_to_award=award-missed,
                          attempt_to_open=retry["opened"]-missed, attempt_to_cross=retry["crossed"]-missed,
                          identical_repeat=retry["control"]), "inconsistent recovery timing")
    gate["recovery"] = report
    gate["evidence"] += (f" One missed trainee left Goku at 22,304 XP. A respawn awarded 525 XP. "
                         f"The gate opened {times['attempt_to_open']:,} input frames after refusal.")


def earned_replay(path, binary):
    """Only an isolated native replay can supply earned wall evidence."""
    import sys
    sys.path.insert(0, str(ROOT / "tests"))
    try:
        from earned_walls import repeat, test_binary
        return repeat(path, binary or test_binary())
    except RuntimeError as exc:
        raise Invalid("earned wall proof failed to replay with the selected observer") from exc
    finally:
        del sys.path[0]


def earned_visit(row, wall, proof):
    """Match by trigger, fighter, threshold and flag. Refusals and returns never count as arrivals."""
    key = wall["id"]
    sample = proof["verified"].get(key)
    groups = {name: proof[name].get(key, []) for name in ("denials", "returns", "alternatives", "incomplete")}
    stages = row["stages"]
    if not sample and not any(groups.values()):
        return False
    require(key != "III01" and (sample or not groups["alternatives"]), "missing primary earned crossing")
    for kind, values in {**groups, "verified": [sample] if sample else []}.items():
        for visit in values:
            run = proof["runs"].get(visit["run"])
            require(run and visit["id"] == key and visit["gate"] == wall["location"]
                    and all(v["opened"] == visit["flag"] and v["level"] == visit["required"]
                            and v["target_xp"] == visit["xp_floor"] for v in stages)
                    and 0 < visit["arrival"]["frame"] < visit["trigger"] < visit["resolved"] <= run["frames"],
                    f"wrong wall or replay for {key}")
            if kind == "incomplete":
                continue
            qualified = (all(v["slot"] == visit["fighter"] for v in stages)
                         and visit["level"] >= wall["level"] and visit["xp"] >= wall["target_xp"])
            denied = kind == "denials"
            end = visit["push_frame" if denied else "crossing"]
            require(visit["blocked"] and visit["open"] != denied and qualified != denied
                    and visit["side"] == ("north" if kind == "returns" else "south")
                    and visit["resolved"] < end <= run["frames"], f"wrong earned outcome for {key}")
    row["earned"] = dict(crossing=sample, **groups)
    if sample:
        row["evidence"] += (f" Cold replay crossed north with {wall['fighter']} at level {sample['level']} "
                            f"and {sample['xp']:,} XP on frame {sample['crossing']:,}.")
    if groups["denials"]:
        row["evidence"] += f" Observed {len(groups['denials'])} blocked approach(es) after refusal."
    if groups["returns"]:
        row["evidence"] += f" Observed {len(groups['returns'])} southbound return(s)."
    return bool(sample)


def gate_progress(active, windows, training, earned=None):
    """Keep XP earned in a campaign distinct from levels assigned by a wall test."""
    signs = {r["key"]: r for r in windows["gates"]}
    walls = {r["id"]: r for r in training["stages"]}
    require(len(signs) == len(windows["gates"]) and len(walls) == len(training["stages"]),
            "duplicate gate progress record")
    if earned is not None:
        expected = set(walls) - {"III01"}
        for name in ("verified", "denials", "returns", "alternatives", "incomplete"):
            require(set(earned[name]) <= expected, "unmatched earned gate")
        require(earned["pending"] == sorted(expected - set(earned["verified"])), "incorrect pending walls")
    exceptions = {"II04": "shared opening available in 288", "II20": "guest circuit",
                  "Label2": "same threshold"}
    replayed, staged = [], []
    for row in active:
        if row["category"] != "gate":
            continue
        key = row["register"]
        if row["game"] == "legacy2":
            require(key in signs and signs[key]["id"] == row["id"], "mismatched II level window")
            sign = signs.pop(key)
            for route in ("Full", "Main"):
                expected = exceptions.get(key, "earned")
                if key == "II07" and route == "Main":
                    expected = "deferred to postgame"
                measured = sign[route]
                require(measured["status"] == expected, f"review {key} on {route}")
                if expected == "earned":
                    require(measured["qualified"]["xp"] >= measured["xp_goal"],
                            f"missing XP on {key} ({route})")
            row["roster_windows"] = {name: sign[name] for name in ("Full", "Main")}
            continue
        require(row["game"] == "buu" and key in walls, "missing native training record")
        wall = walls.pop(key)
        require(wall["candidates"] and all(v["gate"] == wall["location"] for v in row["stages"]),
                f"review training candidates for {key}")
        row["training_projection"] = {k: wall[k] for k in ("base_xp", "target_xp", "last_level_xp")}
        row["training_projection"]["nearest"] = {
            tier: [wall["candidates"][tier][i] for i in indices.values()]
            for tier, indices in wall["nearest_index"].items()}
        if row.get("tournament"):
            require(key == "III01", "unexpected tournament gate")
            replayed.append(key)
        elif earned is not None and earned_visit(row, wall, earned):
            replayed.append(key)
        else:
            staged.append(key)
    require(not signs and not walls, "unmatched gate progress evidence")
    return dict(native_input_replay=sorted(replayed), native_staged_only=sorted(staged),
                training_estimates=training["summary"], roster_scope=windows["scope"])


def reconcile(paths, content, run=None, tournament=None, r2=False, recovery=None, earned=None, observer=None):
    require(not observer or earned, "--observer needs --earned")
    require(not earned or (r2 and content.resolve() == (ROOT / "userdata/content").resolve()),
            "--earned needs --r2 and the mounted native content directory")
    paths = list(paths)
    reference = audit(paths, content)
    original = reference["records"]
    require(len(original) == 14403, "review inventory size before comparing a new revision")
    layers = readiness_layers.Layers(content)
    second = next(image for game, _, image in map(read_image, paths) if game == "legacy2")
    extras = optional.inspect(second)
    extras["guided"] = optional._guided(extras)
    narrative = story.audit(paths)
    prompts = story_review.reconcile(narrative, extras)
    travel = readiness_layers.travel(layers, extras)
    art = readiness_art.audit(layers, route.read_routes())
    custom = {layer for layer, _ in layers.edits}
    cases = readiness_cases.Cases(original, travel, art, extras, narrative, prompts, custom)
    active = [cases.classify(row) for row in original]
    validate(original, active)
    require(len(prompts["rows"]) == 91, "story prompt coverage changed")
    require({r["register"] for r in active if "register" in r} ==
            {v["Key"] for v in cases.gates.values()}, "unmatched gate register")
    require(sum(r["category"] == "pickup" and r["game"] == "legacy2" and r["owner"] == "R7"
                for r in active) == len(cases.items), "unmatched field receipt")
    measured = None
    if run:
        measured = visits(run, active, cases)
        prompts = story_review.reconcile(narrative, extras, measured)
    if tournament:
        tournament_case(active, json.loads(tournament.read_bytes()))
    if recovery:
        recovery_case(active, json.loads(recovery.read_bytes()))
    field_checks = {}
    if r2:
        field_checks = fields(active, content, run, custom, narrative["legacy1"])
        from . import r2_variants, r2_levels, r2_training
        field_checks["variants"] = r2_variants.integrate(
            second, content, run, active, field_checks["second"], custom, travel)
        training = r2_training.audit(content)
        r2_training.compare(training, run)
        windows = r2_levels.audit(second, run.read_text(encoding="utf-8-sig").splitlines())
        proof = earned_replay(earned, observer) if earned else None
        field_checks["progression"] = gate_progress(active, windows, training, proof)
        if proof:
            field_checks["earned"] = {key: proof[key] for key in ("observer", "root", "runs", "pending")}
            field_checks["earned"]["frames"] = sum(r["frames"] for r in proof["runs"].values())
        validate(original, active)
    for row in prompts["rows"]:
        row["owner"] = "R7" if row["kind"] == "Journal" else "R3"
    counts = defaultdict(Counter)
    for row in active:
        counts[row["game"]][row["status"]] += 1
    gate_counts = Counter((r["game"], r["status"]) for r in active if r["category"] == "gate")
    summary = dict(total=len(active), by_status=dict(Counter(r["status"] for r in active)),
                   gates={g: {status: n for (game, status), n in gate_counts.items() if game == g}
                          for g in ("legacy2", "buu")},
                   by_game=dict(counts), unresolved_by_owner=dict(Counter(
                       r["owner"] for r in active if r["status"] == readiness_cases.OPEN)),
                   story=prompts["summary"], art=art["totals"], travel=travel["counts"],
                   custom_files=len(layers.edits), measured=bool(run), tournament=bool(tournament))
    if r2:
        scoped = [r for r in active if r["owner"] == "R2"]
        summary["r2"] = dict(records=len(scoped),
                             pending=sum(r["status"] == readiness_cases.OPEN for r in scoped),
                             native_gates_awaiting_earned_run=len(field_checks["progression"]["native_staged_only"]),
                             by_status=dict(Counter(r["status"] for r in scoped)))
    return dict(schema=1, summary=summary, historical=reference, active=active, fields=field_checks,
                scope=("Launcher stack compared with the historical inventory. Playable applies only to the "
                       "interaction described in each record, including staged R2 dispatcher, contact and travel "
                       "tests when supplied. Alternate scenes may have load-only evidence. A successful callback "
                       "dispatch does not establish its story consequences. Chronological access, rewards and "
                       "visual approval require separate traces. "
                       "The historical inventory ignores overrides. Edited layers need independent verification."),
                layers=layers.packs, edits=layers.edits, art=art, travel=travel, optional=extras,
                story=prompts, measurements=measured)


def require_earned(fields):
    """The final R2 check also needs controller evidence at each registered wall."""
    progress = fields["progression"]
    expected = [f"III{i:02}" for i in range(1, 27)]
    require(progress["native_input_replay"] == expected and not progress["native_staged_only"],
            "all 26 Buu's Fury wall stages need earned crossings")
    visits = fields["second"]["first_visits"]
    require(set(visits) == {"Full", "Main"}, "need both Legacy II routes")
    for route, visit in visits.items():
        maps = visit["maps"]
        require(visit["signs"] == 22 and maps["distinct_areas"] == 309 and maps["windows_rooms"] == 310,
                f"missing Legacy II first visits on {route}")


def export(report, checks):
    checks.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    with tempfile.TemporaryDirectory(dir=checks, prefix="writing-") as tmp:
        path = Path(tmp)
        current = {k: v for k, v in report.items() if k != "historical"}
        for file, data in [("historical", report["historical"]), ("readiness", current)]:
            (path / f"{file}.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                                               encoding="utf8", newline="\n")
        (path / "index.html").write_text(render(current), encoding="utf8", newline="\n")
        dest = checks / ("readiness-" + stamp + "-" + path.name.removeprefix("writing-"))
        path.rename(dest)
    return dest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", nargs=3, type=Path, metavar="IMAGE")
    parser.add_argument("--content", type=Path, default=ROOT / "userdata/content")
    parser.add_argument("--tournament", type=Path, help="private results.json from tests/tournament.py")
    parser.add_argument("--recovery", type=Path, help="private results.json from tests/tournament_recovery.py")
    parser.add_argument("--earned", type=Path, help="replay a private earned.json from tests/earned_walls.py")
    parser.add_argument("--observer", "--exe", type=Path, help="test binary that produced the earned proof")
    parser.add_argument("--r2", action="store_true", help="require field probes in the Windows log")
    parser.add_argument("--require-earned", action="store_true",
                        help="require both Legacy II first-visit routes and every earned native crossing")
    parser.add_argument("--run", "--measurements", type=Path,
                        help="reference Windows log containing both routes, Journal and gate probes")
    args = parser.parse_args(argv)
    if args.require_earned and not (args.r2 and args.tournament and args.earned):
        parser.error("--require-earned needs --r2, --tournament and --earned")
    try:
        report = reconcile(args.images, args.content, args.run, args.tournament, args.r2, args.recovery,
                           args.earned, args.observer)
        if args.require_earned:
            require_earned(report["fields"])
        dest = export(report, ROOT / "checks")
    except Invalid as exc:
        parser.error(str(exc))
    except ImportError:
        parser.error("install Pillow to inspect the mounted era atlases")
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError, StopIteration,
            UnboundLocalError):
        parser.error("unreadable installation, evidence, route or output folder")
    print(json.dumps(report["summary"], sort_keys=True))
    print(f"Open checks/{dest.name}/index.html")
    if args.r2 and report["summary"]["r2"]["pending"]:
        parser.error("unresolved R2 records remain in the exported field report")


if __name__ == "__main__":
    main()
