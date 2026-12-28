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


def fields(active, content, run, custom):
    """Join one complete R2 Windows log. Never promote untested edges."""
    from . import r2_first, r2_second, r2_native
    require(run is not None, "--r2 requires a Windows run")
    lines = run.read_text(encoding="utf-8-sig").splitlines()
    first = r2_first.integrate(active, content, lines)
    second = r2_second.integrate(active, lines, any(
        v in custom for v in ("legacy-two-overrides", "legacy-travel-overrides")))
    second.update(r2_second.exploration(lines))
    native, cases = r2_native.inventory(content)
    r2_native.observations(native, cases, run)
    r2_native.gate_budget(native, run)
    for row in active:
        if row["game"] == "buu" and row["category"] == "gate":
            row["stages"] = [v for v in native["gate_reference"] if v["id"] == row["register"]]
            require(row["stages"], "unmatched R2 wall")
            row["evidence"] += (" R2 staged leader, level boundary, flags, collision and return. "
                                "Ordinary access and training time require chronological play.")
    return dict(first=first, second=second, third=native["summary"])


def reconcile(paths, content, run=None, tournament=None, r2=False):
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
    field_checks = {}
    if r2:
        field_checks = fields(active, content, run, custom)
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
    return dict(schema=1, summary=summary, historical=reference, active=active, fields=field_checks,
                scope=("Static reconciliation of the launcher stack. Playable means the specified interaction "
                       "was exercised in the documented 8C–8G tests. Adaptations cover only the cited guided "
                       "outcome. Map access, original behavior and visual approval require the listed traces. "
                       "Optional Windows measurements describe a supplied reference run, not a replay of these files. "
                       "The historical inventory ignores overrides. Edited layers need independent verification."),
                layers=layers.packs, edits=layers.edits, art=art, travel=travel, optional=extras,
                story=prompts, measurements=measured)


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
    parser.add_argument("--r2", action="store_true", help="require field probes in the Windows log")
    parser.add_argument("--run", "--measurements", type=Path,
                        help="reference Windows log containing both routes, Journal and gate probes")
    args = parser.parse_args(argv)
    try:
        report = reconcile(args.images, args.content, args.run, args.tournament, args.r2)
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


if __name__ == "__main__":
    main()
