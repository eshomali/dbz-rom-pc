"""Export private route and fight measurements from a complete Windows test log."""

import argparse
import csv
import json
from pathlib import Path
import re
import tempfile

from tools.inventory.rom import require
from .route import read_routes
from .third import FIGHTERS as NATIVE

ROOT = Path(__file__).resolve().parents[2]
FIGHTERS = {0: "Goku", 1: "Gohan", 4: "Vegeta", 9: "Future Trunks", 10: "Piccolo"}
ROUND = re.compile(
    r"Combat (\S+) stage (\d+)/(\d+) leader (\d+) type \d+ ticks (\d+) hp (\d+) lost (\d+) "
    r"ep (\d+) xp \+(\d+) tries (\d+) probe swing=\w+ shot=\w+"
)


def route_lines(lines):
    """Exclude only the two complete R5 Gero replays, never a live objective."""
    pending = []
    expected = [(first, key) for first, last in (("ii.cliff", "ii.trail"), ("ii.trail", "ii.cliff"))
                for key in ("ii.track", first, last)]
    forks = 0
    active = False
    for line in lines:
        if line.startswith("Progress "):
            active = line.split()[2] == "in"
        if not active and line.startswith(("Level ii.track ", "Level ii.cliff ", "Level ii.trail ")):
            require(not pending and forks < len(expected), "unexpected Gero fight")
            pending.append(line)
        elif pending and line.startswith("Combat "):
            pending.append(line)
        elif line.startswith("R5 Gero "):
            require(len(pending) == 2 and forks < len(expected), "missing Gero replay")
            first, key = expected[forks]
            match = ROUND.fullmatch(pending[1])
            require(line.startswith(f"R5 Gero {first} won {key} leader ") and match
                    and pending[0].split()[1:4] == [key, "0", match[4]]
                    and match.groups()[:3] == (key, "1", "1"), "wrong Gero replay")
            pending.clear()
            forks += 1
        else:
            require(not pending or not line.startswith(("Party ", "Progress ", "Level ", "test result:")),
                    "unfinished Gero replay")
            yield line
    require(not pending and forks in (0, len(expected)), "incomplete Gero replays")


def measurements(lines):
    """Match a live spawn to the last neutral frame, before the fight button."""
    chapters = []
    steps, fights = [], []
    party = before = spawn = None
    for line in route_lines(lines):
        if line.startswith("Party "):
            _, goal, choices = line.split()
            party = FIGHTERS[int(choices)] if choices.isdecimal() else choices
        elif line.startswith("Progress "):
            _, key, when, who, cash, values = line.split(maxsplit=5)
            require(party and goal == key, "missing party record")
            xp = json.loads(values)
            require(len(xp) == len(FIGHTERS), "invalid roster size")
            if when == "in":
                require(before is None, "unfinished objective")
                before = dict(Objective=key, Leader=FIGHTERS[int(who)], Available=party,
                              **{"Z before": int(cash)}, **{f"{name} XP before": v for name, v in zip(FIGHTERS.values(), xp)})
                earned = dict(zip(FIGHTERS, xp))
            else:
                require(when == "out" and before and before["Objective"] == key and spawn is None,
                        "missing objective or round")
                if key == "ii.depart":
                    require(xp == list(earned.values()), "XP changed during the handoff")
                steps.append({**before, "Z after": int(cash),
                              **{f"{name} XP after": amount for name, amount in zip(FIGHTERS.values(), xp)}})
                party = before = None
        elif line.startswith("Level "):
            _, key, index, slot, target, actual, xp = line.split()
            require(before and before["Objective"] == key and spawn is None, "unexpected fight")
            require(earned[int(slot)] == int(xp), f"{key} changed XP on entry")
            require(int(actual) >= int(target), f"{key} below recommended level")
            spawn = key, int(index) + 1, int(slot), int(target), int(actual), int(xp)
        elif line.startswith("Combat "):
            match = ROUND.fullmatch(line)
            require(match and spawn, "missing or invalid round")
            n, count, slot, ticks, hp, damage, ep, gain, tries = map(int, match.groups()[1:])
            require(spawn[:3] == (match[1], n, slot), "wrong fighter or round")
            fights.append(dict(Objective=match[1], Round=n, Rounds=count, Fighter=FIGHTERS[slot],
                               Target=spawn[3], Level=spawn[4], XP=spawn[5], **{"Kill XP": gain},
                               Ticks=ticks, HP=hp, Damage=damage, **{"EP spent": ep}, Attempts=tries))
            earned[slot] += gain
            spawn = None
        elif line.startswith("test result: ok. 1 passed;") and steps:
            require(before is None and party is None, "incomplete trace")
            chapters.append((steps, fights))
            steps, fights = [], []

    require([len(f) for _, f in chapters] == [23, 64, 64] and not steps and before is None,
            "use a passing Windows run with all three Legacy tests")
    expected = {s["id"] for group in read_routes().values() for s in group}
    output = {"progress": [], "combat": []}
    for (objectives, rounds), label in zip(chapters[1:], ["Full", "Main"]):
        require(len(objectives) == len(expected) and {s["Objective"] for s in objectives} == expected,
                "expected one visit per objective")
        ids = {s["Objective"]: n for n, s in enumerate(objectives, 1)}
        split = ids["ii.depart"]
        require(split == (166 if label == "Full" else 141), "unexpected departure")
        for category, rows in zip(output, [objectives, rounds]):
            for row in rows:
                index = ids[row["Objective"]]
                output[category].append(dict(Route=label if index <= split else "Postgame", Step=index,
                                             **{k: "" if v == -1 else v for k, v in row.items()}))
    return output


def gates(lines):
    """Separate measured route arrivals from staged native gate thresholds."""
    rows = []
    route = "Full"
    native = set()
    for line in lines:
        if line.startswith("Legacy II:"):
            route = "Main"
        elif line.startswith("Gate "):
            match = re.fullmatch(r"Gate (\d+->\d+) (\S+) (\[.*\]) (\w+) (\d+)/(\d+)", line)
            require(match, "invalid field gate trace")
            door, goal, party, lead, actual, threshold = match.groups()
            rows.append(["II", door, route, goal, ", ".join(json.loads(party)), lead, threshold, actual, "", ""])
        elif line.startswith("Reserve gate "):
            _, _, door, lead, values = line.split()
            actual, threshold = values.split("/")
            rows.append(["II", door, "Postgame", "Revisit", "Reserve", lead, threshold, actual, "", ""])
        elif line.startswith("Native gate "):
            match = re.fullmatch(r"Native gate (\S+) fighter (\d+) level (\d+) flags (\[.*\]) open (\d+)", line)
            require(match, "invalid native gate trace")
            door, slot, threshold, flags, opened = match.groups()
            native.add(door)
            rows.append(["III", door, "Staged", "", "", NATIVE[int(slot)], threshold, "", flags, opened])
    require(len(native) == 26 and len({r[1] for r in rows if r[0] == "II"}) == 5,
            "missing gate observations, check installation of Legacy II field links")
    header = ["Era", "Passage or trigger", "Route", "Objective", "Available", "Required fighter",
              "Minimum", "Observed level", "Staged flags", "Opening flag"]
    return [dict(zip(header, r)) for r in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    path = parser.parse_args().log
    lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    report = measurements(lines)
    report["gates"] = gates(lines)
    dest = Path(tempfile.mkdtemp(prefix="balance-", dir=ROOT / "checks"))
    for category, rows in report.items():
        with (dest / f"{category}.csv").open("w", encoding="utf-8-sig", newline="") as f:
            table = csv.DictWriter(f, fieldnames=list(rows[0]))
            table.writeheader()
            table.writerows(rows)
    print(f"Checked 332 objective visits and 128 rounds, 5 field gates and 26 native checks. Open checks/{dest.name}")


if __name__ == "__main__":
    main()
