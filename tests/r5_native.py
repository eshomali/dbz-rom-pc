"""Replay the earned Buu's Fury route and branch on ordinary controller losses."""
import argparse
import hashlib
from itertools import repeat, zip_longest
from concurrent.futures import ThreadPoolExecutor
import os
import json
from pathlib import Path
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r4_replay import check, commands, digest, private
from replay_trace import Trace
from r4_script_variants import prefix

SLOT = "saves/legacy-one/slot1.sav"
CHAIN = "2b1e27297723c458b1d7315c53e545b5ce2d9db9be6058d07d524f52199775ba"
# Run, native enemy type, branch point, last frame before transition,
# active fighter and expected XP per owner. The two timer halves and split
# copies are independent targets, never additional boss kills.
CASES = (
    (0, 85, 11264, 11763, 0, 400),
    (0, 91, 20984, 21976, 0, 225),
    (0, 91, 22606, 23097, 0, 225),
    (0, 37, 127888, 128023, 1, 450),
    (0, 59, 200187, 202496, 3, 500),
    (0, 59, 202759, 204591, 3, 500),
    (0, 59, 205072, 206716, 3, 500),
    (0, 59, 207197, 209261, 3, 500),
    (0, 49, 210141, 213561, 3, 1100),
    (0, 59, 214315, 215441, 3, 500),
    (0, 59, 215704, 217186, 3, 500),
    (0, 59, 217672, 219516, 3, 500),
    (0, 59, 219779, 221441, 3, 500),
    (0, 37, 222404, 223989, 3, 450),
    (0, 37, 225156, 225263, 3, 450),
    (0, 109, 234478, 234801, 8, 0),
    (0, 110, 235248, 235802, 8, 0),
    (0, 111, 251386, 251596, 1, 450),
    (0, 148, 251700, 251821, 1, 400),
    (1, 96, 30391, 30443, 4, 3170),
    (1, 145, 43652, 44922, 0, 5300),
    (2, 18, 82765, 83188, 1, 7850),
    (2, 70, 94813, 95073, 0, 7850),
    (2, 70, 95540, 95683, 0, 7850),
    (2, 70, 97097, 97245, 0, 7850),
    (2, 70, 100270, 100462, 0, 7850),
    (2, 27, 115441, 118327, 4, 15350),
    (9, 63, 67921, 68676, 2, 25000),
    (10, 0, 501930, 502149, 2, 21275),
    (10, 80, 542463, 542670, 2, 20000),
    (10, 129, 578657, 578812, 2, 20000),
    (11, 10, 64982, 67402, 2, 30000),
    (12, 28, 21458, 22729, 0, 26725),
    (12, 28, 33346, 35509, 5, 26725),
    (13, 51, 302531, 302652, 0, 20500),
    (13, 122, 303180, 303738, 4, 20500),
    (13, 122, 305450, 305781, 7, 20500),
    (14, 130, 5265, 5431, 2, 11500),
    (14, 115, 9935, 11242, 5, 52900),
    (14, 116, 16629, 17058, 5, 52900),
    (14, 116, 18727, 19066, 5, 52900),
    (14, 116, 28496, 29156, 1, 52900),
    (17, 118, 110285, 110688, 1, 110960),
    (19, 119, 4408, 9441, 0, 118740),
    (19, 120, 12175, 12620, 6, 0),
    (19, 40, 37421, 37592, 0, 109300),
    (19, 35, 38682, 38863, 0, 109300),
    (19, 90, 39890, 40082, 0, 109300),
    (19, 121, 43179, 43612, 0, 139940),
    (19, 60, 59154, 59485, 0, 96175),
    (19, 60, 60190, 61855, 4, 96175),
    (19, 60, 64030, 64897, 0, 96175),
    (19, 60, 66514, 68424, 4, 0),
    (19, 61, 68425, 73929, 4, 0),
    (19, 100, 97717, 98267, 0, 472530),
    (19, 61, 80778, 84657, 4, 0),
)
# Flags that redirect a loss into a scripted training outcome.
TRAINING = {3: (281, 122), 33: (282, 21), 37: (283, 226)}


def load(path):
    return json.loads(private(path).read_bytes())


def line_state(row):
    return {k: row[k] for k in ("area", "current", "party", "story_flags", "years", "player")}


def validate_retry(checkpoint, restored):
    for field in ("area", "current", "party", "story_flags", "years"):
        check(checkpoint[field] == restored[field], f"Death changed saved {field}")
    check(restored["player"] and restored["player"][2] > 0 and restored["menu"] is None
          and restored["fade"] == "Normal", "Continue did not restore play")


def reward(index, before, after):
    _, _, _, _, leader, xp = CASES[index]
    owners = {5: (2, 3), 6: (0, 4), 7: (0, 4)}.get(leader, (leader,))
    check([p[0] for p in before] == [p[0] for p in after], "Party slots changed")
    changes = {p[0]: q[4] - p[4] for p, q in zip(before, after, strict=True)
               if p[4] != q[4] and p[0] not in (5, 6, 7)}
    check(changes == {i: xp for i in owners if xp}, f"Wrong XP recipient or amount at {index}")
    return changes


def timeline(folder, record, trace_hash):
    """Pin the complete frame stream, checking movement and rewards at each phase."""
    check(digest(folder / "start.sav") == record["start"]
          and digest(folder / "buttons.txt") == record["buttons"]
          and digest(folder / SLOT) == record["final"], "Different earned recording")
    cases = {i: c for i, c in enumerate(CASES) if c[0] == int(folder.name[-3:])}
    frames = {1, *record["saves"].values()}
    for index, (_, _, start, end, _, _) in cases.items():
        frames.update((start, end, end + 3, end + 250))
    data, hashes, sha = {}, {}, hashlib.sha256()
    cuts = {case[2] for case in cases.values()}
    with (folder / "trace.jsonl").open("rb", buffering=1024*1024) as f:
        for n, raw in enumerate(f, 1):
            sha.update(raw)
            if n in cuts:
                hashes[n] = (f.tell(), sha.hexdigest())
            if n in frames:
                data[n] = json.loads(raw)
                check(data[n]["frame"] == n, "Trace numbering changed")
    check(sha.hexdigest() == trace_hash, "Wrong reference trace")
    check(n == record["frames"] and data.keys() == frames, "Truncated combat trace")
    battles = {}
    for index, (_, ty, start, end, leader, _) in cases.items():
        a, b = data[start], data[end]
        check(a["current"] == leader and ty in [e[1] for e in a["enemies"]]
              and a["player"] and not a["running"], f"Wrong battle opener at {index}")
        # One Gotenks level-up distributes its second award after the level window.
        paid = data[end + (250 if index == 39 else 3)]
        battles[index] = dict(prefix=hashes[start], opening=line_state(a), last=line_state(b),
                              exit=line_state(paid), enemies=a["enemies"],
                              xp=reward(index, a["party"], paid["party"]),
                              callback=data[end + 3]["last"], follow=data[end + 250]["last"])
    return battles, {k: data[v] for k, v in record["saves"].items()}


def lose(t, index):
    """Stay in range, then advance the defeat dialogue and Continue from the title."""
    for i in range(120 if index in TRAINING else 750):
        s = t.state
        if s["menu"] == "Title":
            break
        if (s["last"] and s["last"][1] == "s000") or s["area"][:2] == [0, 2]:
            t.play("A1,N4," * 3 + "N1")
            continue
        p, foes = s["player"], s["enemies"]
        if not p or not foes or s["running"]:
            break
        e = min(foes, key=lambda e: abs(e[2]-p[0]) + abs(e[3]-p[1]))
        dx, dy = e[2]-p[0], e[3]-p[1]
        if i % 4 == 0 and abs(dx) + abs(dy) > 24:
            key = ("R" if dx > 0 else "L") if abs(dx) > abs(dy) else ("D" if dy > 0 else "U")
            t.play(key + str(min(30, max(abs(dx), abs(dy)) // 2)))
        else:
            t.play("N174")
    if t.state["menu"] == "Title":
        t.play("N12")
        for _ in range(30):
            t.play("A1,N5")
            if t.state["menu"] != "Title":
                break
        t.play("N75")
    else:
        for _ in range(4000):
            if t.state["player"] and t.state["fade"] == "Normal" and not t.state["running"]:
                break
            t.play("A1,N5")
        t.play("N20")


def loss_check(index, baseline, branch, slot, checkpoint, marker):
    _, ty, start, _, leader, _ = CASES[index]
    check(digest(branch / "start.sav") == digest(baseline / "start.sav")
          and digest(branch / SLOT) == slot, "A loss changed the pad slot")
    controls = (branch / "buttons.txt").read_text(encoding="ascii").strip()
    original = (baseline / "buttons.txt").read_text(encoding="ascii").strip()
    approach = prefix(original, start) + ","
    check(controls.startswith(approach), "Wrong approach")
    seen, title, zero = set(), None, None
    # Compare the entire prefix byte-for-byte. Validate all later held masks.
    with (branch / "trace.jsonl").open("rb", buffering=1024*1024) as f:
        size, stamp = marker["prefix"]
        sha = hashlib.sha256()
        while size:
            chunk = f.read(min(size, 1024 * 1024))
            check(chunk, "Short approach")
            sha.update(chunk)
            size -= len(chunk)
        check(sha.hexdigest() == stamp, "Different branch opening")
        initial = marker["opening"]
        masks = (mask for key, n in commands(controls[len(approach):])
                 for mask in repeat(key, n))
        for frame, (raw, held) in enumerate(zip_longest(f, masks), start + 1):
            check(raw and held is not None, "Truncated defeat recording")
            sha.update(raw)
            row = json.loads(raw)
            check(row["frame"] == frame and row["held"] == held, "Missing loss input")
            if row["player"] and row["player"][2] <= 0 and zero is None:
                zero = frame
            if row["menu"] == "Title" and not title:
                check(row["last"][1] == "s000", "Missing defeat handler")
                title = frame
            seen.update(n for n, _ in row["nodes"])
    check(zero and 0 in seen, "No knockout")
    if index in TRAINING:
        flag, event = TRAINING[index]
        # s226 sets the sparring result. The ensuing event s227 clears
        # flag 283 when play resumes outside the chamber.
        handled = (130 in row["story_flags"] and row["area"][:2] == [6, 7]) if index == 37 else (
            flag not in row["story_flags"])
        check(not title and flag in initial["story_flags"] and handled
              and event in seen and not row["running"] and row["player"] and row["player"][2] > 0,
              "Missing scripted training defeat")
        # Check the defeated fighter, and both owners in the fused fight.
        owners = (2, 3, 5) if leader == 5 else (leader,)
        check(all(initial["party"][p][-1] == row["party"][p][-1] for p in owners),
              "Training defeat paid victory XP")
    else:
        check(title and zero < title, "Missing game over")
        validate_retry(checkpoint, row)
    return dict(knockout=zero, title=title, restored=line_state(row), slot=slot,
                frames=frame, enemy=ty, trace=sha.hexdigest())


def replay(binary, folder, original, slot, index=None):
    with Trace(folder, original / "start.sav", binary) as t:
        controls = (original / "buttons.txt").read_text(encoding="ascii").strip()
        if index is None:
            t.play(controls)
        else:
            t.play(prefix(controls, CASES[index][2]))
            check(digest(folder / SLOT) == slot, "Unexpected last pad")
            lose(t, index)


def verify(earned, output, binary, review, jobs):
    chain = load(earned)
    stamp = hashlib.sha256()
    for trace, record in chain["runs"].items():
        for h in (record["start"], record["buttons"], trace, record["final"]):
            stamp.update(bytes.fromhex(h))
    check(stamp.hexdigest() == CHAIN and not chain["pending"], "Wrong earned controller tree")
    fights, saves, refs = {}, {}, {}
    if not review:
        for key in ("WF_MUSEUM_PILOT", "WF_MUSEUM", "WF_R4_PIXELS", "WF_CLASSIC", "WF_ROM"):
            os.environ.pop(key, None)
        (output / "verified").mkdir()
        (output / "retry").mkdir()

    def main_route(pair):
        run, (trace, record) = pair
        name = f"run{run:03}"
        check(name == record["directory"], "Unexpected run order")
        folder = output / "verified" / name
        if not review:
            replay(binary, folder, private(earned.parent / name), record["final"])
        rows, points = timeline(folder, record, trace)
        return run, record, rows, points

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for run, record, rows, points in pool.map(main_route, enumerate(chain["runs"].items())):
            refs[run] = record
            fights.update(rows)
            saves.update(points)
            print("route", run, record["frames"], flush=True)
    check(len(fights) == len(CASES), "Missing native segments")

    def branch_run(i):
        run, _, start, _, _, _ = CASES[i]
        record = refs[run]
        slots = {0: record["start"], **{f: h for h, f in record["saves"].items() if f < start}}
        saved = slots[max(slots)]
        branch = output / "retry" / f"{i:02}"
        baseline = output / "verified" / record["directory"]
        if not review:
            replay(binary, branch, baseline, saved, i)
        return loss_check(i, baseline, branch, saved, saves[saved], fights[i])

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for i, result in enumerate(pool.map(branch_run, range(len(CASES)))):
            fights[i]["loss"] = result
            print(i, result["enemy"], result["knockout"], result["title"], flush=True)
    return dict(chain=CHAIN, cases=fights, frames=sum(r["frames"] for r in refs.values()),
                retry_frames=sum(r["loss"]["frames"] for r in fights.values()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--earned", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--exe", type=Path, required=True)
    p.add_argument("--review", action="store_true", help="Recheck the local replay files")
    p.add_argument("--jobs", type=int, choices=range(1, 5), default=2)
    args = p.parse_args()
    out = private(args.out)
    observer = args.exe.resolve(strict=True)
    if not args.review:
        out.mkdir(parents=True)
    else:
        check(load(out / "native.json")["observer"] == digest(observer),
              "Recheck with the observer used for this recording")
    data = verify(private(args.earned), out, observer, args.review, args.jobs)
    data["observer"] = digest(observer)
    (out / "native.json").write_text(json.dumps(data, indent=2), encoding="ascii")
    print("Verified", len(data["cases"]), "native checks,", data["frames"], "campaign frames and",
          data["retry_frames"], "defeat-path frames")
