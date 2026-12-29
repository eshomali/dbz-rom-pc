"""Check paired Windows controller trials against the actual campaign rounds."""

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import statistics
import tempfile

from tools.inventory.rom import require
from .balance import ROOT, ROUND

TIMINGS = {0: 75, 5: 26, 12: 0, 21: 180, 35: 230}
BUILDS = ("bank", "str", "pow", "end", "mix")


def round_stats(rows):
    base = next((r for r in rows if r["build"] == "bank"), None)
    require(base, "missing unspent control")
    strength, power, endurance, left = base["stats"]
    n = min(left // 3, 4)
    increments = [(0, 0, 0), (3*n, 0, 0), (0, 3*n, 0), (0, 0, 3*n), (n, n, n)]
    builds = dict(zip(BUILDS, increments if n else increments[:1]))
    wanted = {(build, delay, guard) for build in builds for delay in TIMINGS for guard in (True, False)}
    for r in rows:
        key = r["build"], r["delay"], r["guard"]
        require(key in wanted and r["range"] == TIMINGS[r["delay"]], "unexpected or duplicate trial")
        wanted.remove(key)
        ds, dp, de = builds[r["build"]]
        require(r["stats"] == [strength + ds, power + dp, endurance + de, left - ds - dp - de],
                "incorrect allocation")
        require(all(r[k] == base[k] for k in ("level", "hp", "ep", "gear", "gap")), "different openings")
        require(0 < r["ticks"] <= 7200 + r["delay"] and 0 <= r["left"] <= r["hp"]
                and r["win"] == (r["left"] > 0) and r["left"] + r["damage"] == r["hp"],
                "timeout or inconsistent damage")
        require(r["guard"] or r["blocking"] == 0, "unrequested guard")
    require(not wanted, "missing timing or guard trial")
    for build in builds:
        trials = [r for r in rows if r["build"] == build]
        wins = [r for r in trials if r["win"]]
        yield dict(build=build, wins=len(wins), guarded=sum(r["guard"] for r in wins),
                   clean=sum(r["damage"] == 0 for r in wins),
                   close=sum(r["left"] <= 5 for r in wins),
                   no_attack=sum(r["attack"] is None for r in trials),
                   no_melee_range=sum(r["near"] == 0 for r in trials),
                   hp=base["hp"], low=min((r["left"] for r in wins), default=""),
                   median_ticks=statistics.median(r["ticks"] for r in trials),
                   median_damage=statistics.median(r["damage"] for r in trials),
                   median_ep=statistics.median(r["cost"] for r in trials),
                   longest_stun=max(r["stun"] for r in trials),
                   longest_quiet=max(r["idle"] for r in trials))


def audit(path, route):
    rounds = {}
    trials = defaultdict(list)
    passed = False
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        if line.startswith("R6 fight "):
            r = json.loads(line[9:])
            trials[r["goal"], r["phase"]].append(r)
        if match := ROUND.fullmatch(line):
            key = match[1], int(match[2])
            require(key not in rounds, "unexpected replay, run fights separately from retry and Gero probes")
            rounds[key] = int(match[3])
        if line.startswith("test result:"):
            require(not passed and line.startswith("test result: ok. 1 passed;"), "expected one passing pilot")
            passed = True
    require(passed and len(rounds) == 64 and rounds.keys() == trials.keys(), "incomplete route")
    stats = {}
    for (goal, phase), count in rounds.items():
        require(all((goal, j) in rounds and rounds[goal, j] == count for j in range(1, count + 1)),
                "missing boss phase")
        for summary in round_stats(trials[goal, phase]):
            stats[goal, phase, summary["build"]] = dict(route=route, goal=goal, phase=phase, **summary)
    return trials, stats


def check_coverage(trials, stats):
    """Require multiple successful timings even without a reactive guard."""
    for (goal, phase), rows in trials.items():
        require(any(r["attack"] is not None for r in rows), f"no attack observed at {goal}/{phase}")
    for (goal, phase, build), summary in stats.items():
        require(summary["wins"] - summary["guarded"] >= 2,
                f"fewer than two unguarded wins at {goal}/{phase} with {build}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("full", type=Path)
    parser.add_argument("direct", type=Path)
    args = parser.parse_args()
    a, full = audit(args.full, "Full")
    b, direct = audit(args.direct, "Direct and deferred")
    require(full.keys() == direct.keys(), "different rounds or build coverage")
    for r, s in zip(a["ii.victory", 1], b["ii.victory", 1], strict=True):
        require(all(r[k] == s[k] for k in ("stats", "gear", "level", "gap", "hp", "ep", "delay", "guard")),
                "unmatched final Cell controls")
    dest = Path(tempfile.mkdtemp(prefix="r6-", dir=ROOT / "checks"))
    with (dest / "fights.csv").open("w", newline="", encoding="utf-8-sig") as out:
        writer = csv.DictWriter(out, fieldnames=list(next(iter(full.values()))))
        writer.writeheader()
        for label, table in (("Full", full), ("Direct + deferred", direct)):
            writer.writerows(table.values())
            rows = list(table.values())
            print(label, sum(r["wins"] for r in rows), "wins in", 10 * len(rows), "trials,",
                  sum(r["wins"] == 0 for r in rows), "winless groups")
    print(f"Open checks/{dest.name}/fights.csv")
    check_coverage(a, full)
    check_coverage(b, direct)


if __name__ == "__main__":
    main()
