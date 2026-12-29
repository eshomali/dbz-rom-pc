"""Cold Windows controller replays of shared defeat slots and scripted losses."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from itertools import repeat, zip_longest
import os
from pathlib import Path

from r5_native import (CASES, SLOT, TRAINING, Trace, check, commands, digest,
                       line_state, load, private, reward, validate_retry)

# In playback order, including both halves of the first survival timer.
ROUTES = (
    (0, 1, 2, *range(4, 19)), (19,), (20,), (21, 22, 23, 24, 25), (26,),
    (27,), (28,), (29,), (30,), (31,), (34, 35, 36), (41,), (42,), (45, 46, 47),
    (48, 49, 50, 51, 52, 53, 55), (54,),
)
# First durable event after the loss, next playable location and fighter.
FOLLOW = {3: ("s192", (4, 1), 3), 33: ("s022", (1, 1), 0), 37: ("s225", (6, 20), 5)}


def record(root, cases, ids, inputs, folder, exe):
    i = ids[0]
    retry = root / "retry" / f"{i:02}"
    start = retry / ("start.sav" if i in TRAINING else SLOT)
    for j in ids:
        save = root / "retry" / f"{j:02}" / SLOT
        loss = cases[str(j)]["loss"]
        check(digest(save) == loss["slot"], f"Changed loss slot {j}")
        if i not in TRAINING:
            check(loss["title"] and digest(start) == loss["slot"], f"Different checkpoint {j}")
    controls = (inputs / f"s{i}" / "won.txt").read_text(encoding="ascii").strip()
    if i in TRAINING:
        approach = (retry / "buttons.txt").read_text(encoding="ascii").strip()
        check(controls.startswith(approach + ","), f"Missing original defeat {i}")
    if exe:
        with Trace(folder, start, exe) as t:
            t.play(controls)
    check(digest(folder / "start.sav") == digest(start)
          and (folder / "buttons.txt").read_text(encoding="ascii") == controls,
          f"Recording changed {i}")
    check(digest(folder / SLOT) == cases[str(i)]["loss"]["slot"], f"Slot overwritten {i}")
    return controls


def frames(folder, controls):
    masks = (key for key, n in commands(controls) for key in repeat(key, n))
    with (folder / "trace.jsonl").open("rb", buffering=1024 * 1024) as stream:
        for n, (line, mask) in enumerate(zip_longest(stream, masks), 1):
            check(line and mask is not None, f"Truncated route at {n}")
            state = json.loads(line)
            check(state["frame"] == n and state["held"] == mask, f"Different input at {n}")
            yield state


def follow_loss(rows, i, case):
    event, destination, fighter = FOLLOW[i]
    loss = case["loss"]
    defeat = seen = ready = False
    for z in rows:
        n = z["frame"]
        if n < loss["frames"]:
            defeat |= n == loss["knockout"] and bool(z["player"]) and z["player"][2] <= 0
            continue
        if n == loss["frames"]:
            check(defeat and line_state(z) == loss["restored"], f"Loss changed {i}")
            continue
        check(z["menu"] != "Title" and (not z["player"] or z["player"][2] > 0),
              f"Knocked out again {i}")
        seen |= bool(z["last"] and z["last"][1] == event)
        if seen and tuple(z["area"][:2]) == destination and z["current"] == fighter:
            ready |= bool(z["player"] and z["player"][2] and z["fade"] == "Normal"
                          and not any(z[k] for k in ("busy", "menu", "running", "arrival")))
    check(ready, f"Missing playable follow-up for {i}")
    if i == 37:
        check(131 in z["story_flags"] and 283 not in z["story_flags"], "Fusion unresolved")
    return {"frames": n, "loss": i, "follow": event}


def finished(i, z, callback):
    # Survive both timers. The first changes enemy type in the same room.
    if i == 52:
        return 277 in z["story_flags"] and all(e[1] != 60 for e in z["enemies"])
    if i == 53:
        return 277 not in z["story_flags"] and any(s == 462 for s, _ in z["nodes"])
    if i == 55:
        return 278 not in z["story_flags"] and any(s == 463 for s, _ in z["nodes"])
    if i == 54:
        # A field pair, with no linked boss callback.
        return all(e[1] != 100 for e in z["enemies"])
    return callback and not any(e[1] == CASES[i][1] for e in z["enemies"])


def victories(rows, ids, cases):
    result = []
    opening = None
    recovered = False
    previous = None
    for z in rows:
        p = z["player"]
        n = z["frame"]
        check(z["menu"] != "Title" and (not p or p[2] > 0), f"Unexpected defeat {ids[0]} at {n}")
        if not recovered:
            if p and not z["menu"] and z["fade"] == "Normal":
                validate_retry(cases[str(ids[0])]["loss"]["restored"], z)
                recovered = True
            continue
        if previous and n <= result[-1]["end"] + 2:
            reward(result[-1]["case"], previous["party"], z["party"])
        if len(result) == len(ids):
            continue
        i = ids[len(result)]
        case = cases[str(i)]
        _, target, _, _, leader, xp = CASES[i]
        if not opening:
            if not (p and z["current"] == leader and not z["running"] and not z["menu"]
                    and z["area"] == case["opening"]["area"]
                    and any(e[1] == target for e in z["enemies"])):
                continue
            if i in (53, 55) and (277 if i == 53 else 278) not in z["story_flags"]:
                continue
            opening = z
            callback = None
            tag = (case["follow"] if case["callback"][1] == "s003" else case["callback"])[1]
        event = z["last"]
        if event and event[1] == tag and event[0] >= opening["frame"]:
            callback = event[0]
        if not finished(i, z, callback):
            continue
        # Split copies and the paired battle can pay over several ticks.
        owner = 0 if leader == 7 else leader
        total = z["party"][owner][4] - opening["party"][owner][4]
        if total < xp:
            continue
        payout = reward(i, opening["party"], z["party"])
        result.append(dict(case=i, first=opening["frame"], end=n, xp=payout,
                           callback=callback if i not in (52, 53, 54, 55) else None))
        previous = opening
        opening = None
    check(len(result) == len(ids), f"Incomplete rematch {ids[len(result):]} from {ids[0]}")
    check(z["player"] and z["fade"] == "Normal" and not any(
        z[key] for key in ("running", "busy", "menu", "arrival")), f"No return to play {ids}")
    if 55 in ids:
        check(149 in z["story_flags"] and z["area"][:2] == [0, 50], "No postgame flight")
    return {"frames": n, "wins": result}


def verify(root, inputs, out, binary, jobs, review):
    cases = load(root / "native.json")["cases"]
    groups = ROUTES + tuple((i,) for i in TRAINING)
    for k in ("WF_MUSEUM_PILOT", "WF_MUSEUM", "WF_R4_PIXELS", "WF_R5_IMPACTS"):
        os.environ.pop(k, None)
    if not review:
        out.mkdir(parents=True)

    def play(ids):
        i = ids[0]
        folder = out / f"{i:02}"
        controls = record(root, cases, ids, inputs, folder, None if review else binary)
        rows = frames(folder, controls)
        report = (follow_loss(rows, i, cases[str(i)]) if i in TRAINING
                  else victories(rows, ids, cases))
        print("PASS", ids, report["frames"], flush=True)
        return dict(report, inputs=digest(folder / "buttons.txt"),
                    trace=digest(folder / "trace.jsonl"))

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        reports = list(pool.map(play, groups))
    done = sorted(r["case"] for route in reports for r in route.get("wins", []))
    check(sorted(done + list(TRAINING) + [32, 38, 39, 40, 43, 44]) == list(range(len(CASES))),
          "Missing or duplicate cases")
    target = out / "retries.json"
    data = dict(observer=digest(binary), routes=reports)
    if review:
        check(json.loads(json.dumps(data)) == load(target), "Changed retry records")
    else:
        target.write_text(json.dumps(data, indent=2), encoding="ascii")
    print(len(done), "wins,", len(TRAINING), "scripted losses,", sum(r["frames"] for r in reports), "frames")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "inputs", "out", "exe"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=2)
    parser.add_argument("--review", action="store_true")
    args = parser.parse_args()
    verify(private(args.root), private(args.inputs), private(args.out),
           args.exe.resolve(strict=True), args.jobs, args.review)
