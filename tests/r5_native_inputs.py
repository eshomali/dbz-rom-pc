"""Exercise controller responses from the same earned pre-fight state at each R5 marker."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby, islice, repeat
import json
import os
from pathlib import Path
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r5_native import CHAIN, CASES, SLOT, check, commands, digest, load, private, Trace

PLANS = {
    "guard": ["N2", "r10", "r120"],
    "shield": ["N2", "r36", "rB28"] + ["rB64"] * 336,
    "pulse": ["r6"] + ["r3,rB48"] * 446,
    "melee": ["N2"] + ["A2,N5"] * 30,
    "skill": ["N2"] + ["B2,N4", "N12"] * 16,
    "holdskill": ["N2", "B16", "B64", "N40", "N100"],
    **{f"cycle{i}": ["N2", "l1,N4," * i + "B5", "B18", "N13", "B8", "N4", "B3"]
       for i in range(1, 4)},
    **{d: [d + "16"] * 36 for d in "RLUD"},
    **{f"rush{delay}": [str(delay)] * 180 for delay in (0, 4, 8, 12)},
}


# Each retreat crosses the actual exit and walks back through it. Sparring
# additionally requires talking to the partner again.
RETREAT = {
    30: ([14, 23], ["D48", "N55", "U48", "N65", "A1,N4," * 20 + "N1"]),
    37: ([6, 6], ["U80", "N55", "D56", "N65", "D12,N2", "A1,N5," * 11 + "A1,N5"]),
    54: ([20, 3], ["L56", "N55", "R64", "N65"]),
}


def plans(index):
    extra = {}
    if index in RETREAT:
        extra["retreat"] = RETREAT[index][1]
    if index == 37:
        # Straight lines lead out of this room. Turn toward the door frame.
        extra["corner"] = ["U30", "L4", "L4", "L4"]
    return {**PLANS, **extra}


def observe(t):
    return {k: t.state[k] for k in ("frame", "state", "area", "player", "enemies",
            "current", "party", "story_flags", "nodes", "collision", "held", "menu", "running")}


def controls(name, token, step, prev):
    if not name.startswith("rush"):
        return token
    p = prev["player"]
    enemies = prev["enemies"]
    delay = int(token)
    if not enemies or step < delay:
        return "N1"
    e = min(enemies, key=lambda e: abs(e[2]-p[0]) + abs(e[3]-p[1]))
    dx, dy = e[2]-p[0], e[3]-p[1]
    direction = ("R" if dx > 0 else "L") if abs(dx) > abs(dy) else ("D" if dy > 0 else "U")
    swing = (step - delay) % 16 == 0
    return direction + ("A" if swing else "") + "1"


def stop(name, state):
    if name == "retreat":
        return False
    p = state["player"]
    return (not p or p[2] <= 0 or state["running"]
            or (name in ("pulse", "shield") and p[3] <= 1))


def branch(t, index):
    initial = observe(t)
    t.send("mark fight")
    result = {}
    for name, plan in plans(index).items():
        t.send("back fight")
        rows = []
        for j, step in enumerate(plan):
            t.play(controls(name, step, j, t.state))
            rows.append(observe(t))
            if stop(name, t.state):
                break
        result[name] = rows
    t.send("back fight")
    check(observe(t) == initial, "Changed bookmarked combat state")
    return dict(initial=initial, results=result)


def replay(root, out, binary, run):
    source = root / "verified" / f"run{run:03}"
    keys = commands((source / "buttons.txt").read_text(encoding="ascii").strip())
    buttons = (key for k, count in keys for key in repeat(k, count))
    with Trace(out, source / "start.sav", binary) as t:
        todo = [i for i, case in enumerate(CASES) if case[0] == run]
        for i in sorted(todo, key=lambda i: CASES[i][2]):
            count = CASES[i][2] - t.state["frame"]
            t.send(" ".join(f"{k},{len(list(v))}" for k, v in groupby(islice(buttons, count))))
            before = digest(out / SLOT)
            data = branch(t, i)
            check(digest(out / SLOT) == before, "Input branch wrote a save")
            (out / f"{i:02}.json").write_text(json.dumps(data), encoding="ascii")


def measure(marker, sample, index):
    first, result = sample["initial"], sample["results"]
    check(all(first[k] == marker["opening"][k] for k in ("player", "current", "party", "area", "story_flags"))
          and first["enemies"] == marker["enemies"] and first["frame"] == CASES[index][2],
          f"Different branch point {index}")
    expected = plans(index)
    check(result.keys() == expected.keys(), "Missing input branch")
    for name, records in result.items():
        frame = first["frame"]
        check(0 < len(records) <= len(expected[name]), "Empty or overlong input branch")
        check(len(records) == len(expected[name]) or stop(name, records[-1]),
              f"Truncated branch {name}")
        prev = first
        for j, (token, row) in enumerate(zip(expected[name], records)):
            keys = list(commands(controls(name, token, j, prev)))
            prev = row
            frame += sum(n for _, n in keys)
            check(row["held"] == keys[-1][0] and row["frame"] == frame, "Wrong control endpoint")
    if index in RETREAT:
        retreat = result["retreat"]
        returned = retreat[-1]
        check(retreat[1]["area"][:2] == RETREAT[index][0]
              and returned["area"] == first["area"] and not returned["running"]
              and returned["party"] == first["party"]
              and returned["story_flags"] == first["story_flags"]
              and returned["player"][2] > 0
              and sorted(e[1] for e in returned["enemies"]) == sorted(e[1] for e in first["enemies"]),
              f"Failed retreat at {index}")

    def active(row):
        return (row["area"] == first["area"] and row["player"] and row["player"][2] > 0
                and any(e[1] == CASES[index][1] for e in row["enemies"]))

    def state(names, expected):
        return any(active(row) and row["state"] == expected for k in names for row in result[k])

    wall = False
    directions = list(enumerate("URDL", 1))
    if "corner" in result:
        directions.append((4, "corner"))
    for cell, key in directions:
        for a, b in zip(result[key], result[key][1:]):
            if active(a) and active(b) and b["collision"] and b["collision"][cell] == 0:
                wall |= a["player"][:2] == b["player"][:2] and b["state"] in ("Idle", "Walk")

    def separation(row):
        distances = [max(abs(e[axis+2]-row["player"][axis]) for axis in range(2))
                     for e in row["enemies"] if e[1] == CASES[index][1]]
        return min(distances)

    # During four charge timings, sample both HP values every tick.
    # These are observed overlaps, not a count inferred from attack poses.
    trade = False
    for name in result:
        if name.startswith("rush"):
            prev = first
            for row in result[name]:
                if active(row) and active(prev) and row["player"][2] < prev["player"][2]:
                    old = {e[0]: e[4] for e in prev["enemies"] if e[1] == CASES[index][1]}
                    trade |= any(e[1] == CASES[index][1] and e[4] < old.get(e[0], e[4])
                                 for e in row["enemies"])
                prev = row

    skills = ["skill", "holdskill", "cycle1", "cycle2", "cycle3"]
    return dict(punch=state(["melee"], "Punch"), skill=state(skills, "Skill"),
                block=state(["guard", "shield"], "Block"), wall=wall, trade=trade,
                spaced=any(active(r) and separation(r) >= 64 for d in "URDL" for r in result[d]),
                low=any(active(v) and v["player"][3] <= 1 for key in ("pulse", "shield")
                        for v in result[key]))


def motion(root, marker, index):
    """Read consecutive live frames. A disappearing enemy is not a measured hit."""
    run, ty, start, end, leader, _ = CASES[index]
    file = root / "verified" / f"run{run:03}" / "trace.jsonl"
    prev = dict(marker["opening"], enemies=marker["enemies"])
    hits, losses, trades, shifts = [], [], [], 0
    with file.open("rb") as stream:
        stream.seek(marker["prefix"][0])
        for f in range(start + 1, end + 1):
            row = json.loads(stream.readline())
            check(row["frame"] == f and row["current"] == leader, "Different phase playback")
            old = {(e[0], e[1]): e for e in prev["enemies"] if e[1] == ty}
            victim = row["player"]
            if victim and prev["player"]:
                lost = victim[2] < prev["player"][2]
                if lost:
                    losses.append(f)
                for enemy in row["enemies"]:
                    prior = old.get((enemy[0], enemy[1]))
                    if not prior:
                        continue
                    if prior[2:4] != enemy[2:4]:
                        shifts += 1
                    if prior[-1] > enemy[-1]:
                        hits.append(f)
                        if lost:
                            trades.append(f)
            prev = row
    return dict(player_drops=len(losses), enemy_drops=len(hits),
                same_frame=trades, moved=shifts > 0)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--exe", type=Path, required=True)
    p.add_argument("--review", action="store_true")
    p.add_argument("--jobs", type=int, choices=range(1, 5), default=3)
    args = p.parse_args()
    root = private(args.root)
    binary = args.exe.resolve(strict=True)
    reference = load(root / "native.json")
    check(reference["chain"] == CHAIN and reference["observer"] == digest(binary), "Replay the baseline first")
    # Input-only snapshots are confined to the response tests. The main
    # victory and knockout checks use uninterrupted processes.
    os.environ["WF_MUSEUM_PILOT"] = "1"
    rows, counts, events = {}, Counter(), {}
    runs = sorted({case[0] for case in CASES})
    if not args.review:
        (root / "matrix").mkdir()

        def worker(run):
            replay(root, root / "matrix" / f"run{run:03}", binary, run)
            print("Input route", run, flush=True)

        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            list(pool.map(worker, runs))
    for run in runs:
        out = root / "matrix" / f"run{run:03}"
        for i, case in enumerate(CASES):
            if case[0] == run:
                rows[i] = measure(reference["cases"][str(i)], load(out / f"{i:02}.json"), i)
                counts.update(rows[i])
                events[i] = motion(root, reference["cases"][str(i)], i)
    check(len(rows) == len(CASES), "Missing branch")
    (root / "responses.json").write_text(json.dumps(dict(counts=counts, rows=rows, events=events), indent=2))
    print(len(rows), "branches", counts)
    for action in ("punch", "skill", "block", "spaced", "wall"):
        check(counts[action] == len(rows), f"Missing {action} response")


if __name__ == "__main__":
    main()
