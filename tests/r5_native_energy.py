"""Spend the active fighter's energy on native markers left open by the EP-only sweep."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby, islice, repeat
import json
import os
from pathlib import Path
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r5_native import CASES, CHAIN, SLOT, Trace, check, commands, digest, load, private
from r5_native_inputs import observe


def snapshot(t):
    return dict(observe(t), energy=t.state.get("energy"))


def active(row, initial, index):
    return bool(row["area"] == initial["area"] and row["current"] == initial["current"]
            and row["player"] and row["player"][2] > 0 and row["energy"] and not row["running"]
            and any(e[1] == CASES[index][1] for e in row["enemies"]))


def exhausted(row, first, index):
    return active(row, first, index) and row["energy"][1] <= 1


def try_gauge(t, index):
    first = snapshot(t)
    check(first["energy"], "Use a release observer with the active energy channel")
    t.send("mark energy")
    paths = []
    for mode in ("pulse", "hold", "burst"):
        t.send("back energy")
        start = t.state["frame"]
        records = []
        finish = False
        for step in range(1600):
            now = t.state["energy"][1]
            if not step:
                keys = "r6" if mode in ("pulse", "hold") else "N2,B2"
            elif mode == "burst" and now <= 30 and not finish:
                finish = True
                keys = "r42"
            elif mode in ("pulse", "hold") or finish:
                if now <= 30 and (t.state["state"] != "Block" or step % 16 == 0):
                    keys = "r3,rB1"
                else:
                    keys = "rB1" if now <= 12 else "rB12" if now <= 30 else (
                        "r3,rB48" if mode == "pulse" else "rB64")
            else:
                keys = "N2,B12"
            t.play(keys)
            row = snapshot(t)
            records.append((keys, row))
            if (not active(row, first, index) or exhausted(row, first, index)
                    or row["frame"] - start >= 42000):
                break
        paths.append(dict(mode=mode, records=records))
        lowest = {}
        for _, item in records:
            if active(item, first, index):
                kind, value = item["energy"]
                lowest[kind] = min(value, lowest.get(kind, value))
        print(index, mode, first["energy"], lowest, row["state"], len(records), flush=True)
        if exhausted(row, first, index):
            break
    t.send("back energy")
    check(snapshot(t) == first, "Changed gauge bookmark")
    return dict(initial=first, paths=paths)


def replay(root, out, binary, run, indexes):
    source = root / "verified" / f"run{run:03}"
    controls = (source / "buttons.txt").read_text(encoding="ascii").strip()
    stream = (key for key, n in commands(controls) for key in repeat(key, n))
    with Trace(out, source / "start.sav", binary) as t:
        for index in sorted(indexes, key=lambda i: CASES[i][2]):
            end = CASES[index][2]
            steps = islice(stream, end - t.state["frame"])
            t.send(" ".join(f"{key},{len(list(items))}" for key, items in groupby(steps)))
            check(t.state["frame"] == end, "Different playback cursor")
            before = digest(out / SLOT)
            evidence = try_gauge(t, index)
            check(digest(out / SLOT) == before, "Input variant changed the pad")
            (out / f"{index:02}.json").write_text(json.dumps(evidence), encoding="ascii")


def verify(sample, index, marker):
    first = sample["initial"]
    check(all(first[k] == marker["opening"][k] for k in ("area", "player", "current", "party", "story_flags"))
          and first["frame"] == CASES[index][2] and first["enemies"] == marker["enemies"]
          and first["energy"][1] > 1, "Wrong combat state")
    check(sample["paths"], "Missing gauge test")
    reached = None
    for path in sample["paths"]:
        frame = first["frame"]
        for keys, row in path["records"]:
            masks = list(commands(keys))
            frame += sum(n for _, n in masks)
            check(row["frame"] == frame and row["held"] == masks[-1][0], "Wrong gauge control")
            if exhausted(row, first, index):
                reached = dict(mode=path["mode"], energy=row["energy"], at=frame)
    return reached


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--exe", type=Path, required=True)
    p.add_argument("--review", action="store_true")
    args = p.parse_args()
    root, out = private(args.root), private(args.out)
    binary = args.exe.resolve(strict=True)
    reference = load(root / "native.json")
    check(reference["chain"] == CHAIN, "Use the earned route")
    rows = load(root / "responses.json")["rows"]
    check(set(rows) == {str(i) for i in range(len(CASES))}, "Incomplete response inventory")
    missing = [int(k) for k, v in rows.items() if not v["low"]]
    runs = sorted({CASES[i][0] for i in missing})
    if not args.review:
        os.environ["WF_MUSEUM_PILOT"] = "1"
        out.mkdir(parents=True)

        def worker(run):
            indexes = [i for i in missing if CASES[i][0] == run]
            replay(root, out / f"run{run:03}", binary, run, indexes)

        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(worker, runs))
    else:
        check(load(out / "gauge.json")["observer"] == digest(binary),
              "Recheck using the original gauge observer")
    result = {}
    for i in missing:
        sample = load(out / f"run{CASES[i][0]:03}" / f"{i:02}.json")
        result[i] = verify(sample, i, reference["cases"][str(i)])
    report = dict(observer=digest(binary), baseline=reference["observer"], cases=result)
    (out / "gauge.json").write_text(json.dumps(report, indent=2))
    print("Low gauge", sum(bool(v) for v in result.values()), "of", len(missing))
    check(all(result.values()), "Missing low energy observation")


if __name__ == "__main__":
    main()
