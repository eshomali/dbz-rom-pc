"""Verify native wall visits by replaying private input streams from the direct Snake Way save."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile

from campaign import ROOT, check
from replay_trace import Trace, commands, test_binary
from tournament import free

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.audit.r2_native import SLOTS
from tools.audit.r2_training import requirements, thresholds
from tools.audit.readiness_layers import Layers

# The original R1 141-objective handoff. Arbitrary save files, including
# saves that merely have the right chapter and a valid checksum, cannot seed a run.
DIRECT = "1e59eb74fdc6e7118e2df15b44a73a62414babcbc19405f61f29a7d7061d7789"
SLOT = "saves/legacy-one/slot1.sav"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def splits(path):
    # These are hints about when to query the cold observer only. The complete
    # frame stream must subsequently match byte-for-byte.
    cuts = {}
    saving = event = False
    with path.open("rb") as stream:
        for frame, line in enumerate(stream, 1):
            menu = b'"menu":"Save"' in line
            if saving and not menu:
                cuts[frame] = "pad"
            saving = menu
            active = b'"nodes":[[517,' in line or b'"nodes":[[518,' in line
            if active and not event:
                cuts[frame - 1] = "before"
            if event and not active:
                cuts[frame] = "after"
            event = active
    return cuts


def chunks(text, stops):
    """Split long holds at an exact observer frame without adding controller edges."""
    todo = iter(sorted(stops))
    stop = next(todo, None)
    frame = 0
    batch = []
    for mask, n in commands(text):
        while n:
            step = min(n, stop - frame) if stop is not None else n
            check(step > 0, "Unexpected replay boundary")
            batch.append(f"{mask},{step}")
            n -= step
            frame += step
            if frame == stop or len(batch) >= 16000:
                yield frame, " ".join(batch)
                batch = []
                if frame == stop:
                    stop = next(todo, None)
    if batch:
        yield frame, " ".join(batch)
    check(stop is None, "Trace extends beyond the input stream")


def replay(source, out, binary, accepted):
    seed = source / "start.sav"
    start = digest(seed)
    check(start in accepted and accepted[start] == seed.read_bytes(), "Save is outside the earned chain")
    path = source / "trace.jsonl"
    cuts = splits(path)
    script = (source / "buttons.txt").read_text(encoding="ascii").strip()
    details, saves = {}, {}
    with Trace(out, seed, binary) as t:
        check(digest(out / "start.sav") == start, "Copied a different starting slot")
        t.buttons.append(script)
        previous = start
        for frame, cmd in chunks(script, cuts):
            r = t.send(cmd)
            check(r["frame"] == frame, "Cold observation skipped input")
            kind = cuts.get(frame)
            if kind in ("before", "after"):
                details[frame] = t.send("details")
            if kind == "pad":
                data = (out / SLOT).read_bytes()
                key = hashlib.sha256(data).hexdigest()
                if key != previous:
                    check(r["last"] and r["last"][1] == "s011", "Unexpected manual save event")
                    saves[key] = frame, data
                    previous = key
    check(digest(out / "trace.jsonl") == digest(path), f"Frame stream mismatch in {source.name}")
    check((source / SLOT).read_bytes() == (out / SLOT).read_bytes(), "End save differs on replay")
    check(digest(out / SLOT) == previous, "Unobserved final pad save")
    return details, saves


def catalog():
    layers = Layers(ROOT / "userdata/content")
    check(not layers.edits, "Repeat the route with the baseline content stack")

    def read(name):
        return json.loads(layers.winner(name).read_bytes())

    def script(name):
        return layers.winner(f"scripts/inline/{name}.rhai").read_text(encoding="utf8")

    rooms = {r["key"]: r for r in read("world/areas.json")["areas"]}
    xp = thresholds(read("levels.json")["levels"])
    result = {}
    with (ROOT / "docs/PRE_8H_GATES.csv").open(encoding="utf-8-sig") as handle:
        gates = [v for v in csv.DictReader(handle) if v["Era"] == "III"]
    for g in gates:
        location = g["Location"]
        room, index = location.split(".")
        maps = rooms[room]["maps"]
        check(len(maps) == 1, f"Ambiguous wall map {room}")
        layout = read(f"maps/{maps[0]}/objects.json")
        entries = next(a["objects"] for a in layout["areas"] if a["key"] == room)
        trigger, = [obj for obj in entries if obj.get("list") == {"list": 0, "index": int(index)}]
        activation = trigger["activation"]
        check(trigger["type"] == "script_trigger" and activation.get("mode") == "button"
              and activation.get("button") == "A" and activation.get("facing") in (None, "up"),
              f"Unknown wall activation {location}")
        name = trigger["script"]
        source = script(name)
        calls = re.findall(r"run_event\((51[78]), (\d+), (\d+)(?:, \d+)?\);", source)
        event, fighter, level = map(int, calls[0])
        check(len(calls) == 1 and SLOTS[fighter] == g["Fighter"] and level == int(g["Reference level"]),
              f"Wrong mounted handler for {location}")
        box, = re.findall(r"open_area\((\d+), (\d+), (\d+), (\d+)\);", source)
        rect = trigger["rect"]
        left, top, right, bottom = map(int, box)
        set_flags = list(map(int, re.findall(r"set_flag\((\d+)\);", source)))
        check(name not in result and (event == 518 or set_flags), "Missing or duplicate wall script")
        check(left % 8 == top % 8 == 0 and right-left == 32 and bottom-top in (8, 32),
              f"Unexpected wall span {location}")
        result[name] = dict(id=g["Key"], gate=location, world=list(map(int, room.split("-"))),
                            index=int(index), facing=1 if "facing" in activation else None, event=event, fighter=fighter, required=level, xp_floor=xp[level],
                            box=[left, top, right, bottom], flag=187 if event == 518 else set_flags[0],
                            required_flags=requirements(trigger["condition"], script), set_flags=set_flags,
                            reset="clear_flag(187);" in source, rect=dict(x0=rect["x"], y0=rect["y"],
                            x1=rect["x"]+rect["w"], y1=rect["y"]+rect["h"]))
    check({r["id"] for r in result.values()} == {f"III{n:02}" for n in range(1, 27)},
          "Missing or unknown native wall")
    return result


def mask(detail, gate, value):
    x, y, r, b = gate["box"]
    return all(detail["walk"][j][x//8:r//8] == value*((r-x)//8) for j in range(y//8, b//8))


def start_gate(d, previous, gates, run, arrival):
    name = d["last"][1]
    check(name in gates and d["last"][0] == d["frame"], "Gate event without a current mounted action")
    gate = gates[name]
    key = gate["id"]
    check(previous and previous["frame"] == d["frame"] - 1 and d["press"] & 1
          and free(previous) and previous["area"] == d["area"] == gate["world"] + [1]
          and previous["current"] == d["current"] and previous["player"] == d["player"]
          and d["nodes"] == [[gate["event"], 0]], f"Unmatched button press for {key}")
    x, y, hp, _, _, _, level, xp = d["player"]
    active = [o for o in previous["triggers"] if o["obj"].get("List") == [0, gate["index"]]]
    rec = active[0] if len(active) == 1 else None
    rect = gate["rect"]
    check(rec and rec["act"] == {"Button": gate["facing"]} and rec["rect"] == rect and not rec["forced"]
          and (gate["facing"] is None or d["player"][5] == gate["facing"])
          and rect["x0"] <= x < rect["x1"] and rect["y0"] <= y < rect["y1"] and hp > 0,
          f"Missing active field trigger at {key}")
    flags = set(previous["story_flags"])
    check(all((abs(i) in flags) == (i > 0) for i in gate["required_flags"])
          and gate["flag"] not in flags, f"Out-of-order wall activation {key}")
    opened_from = "south" if y >= gate["box"][3] else "north"
    return dict(id=key, gate=gate["gate"], script=name, event=gate["event"], flag=gate["flag"],
                run=run, arrival=arrival, trigger=d["frame"], fighter=d["current"], level=level, xp=xp,
                required=gate["required"], xp_floor=gate["xp_floor"], position=[x, y],
                side=opened_from, blocked=mask(previous, gate, "0"), nodes=set())


def verdict(sample, gate, after):
    key = sample["id"]
    check(after and after["area"][:2] == gate["world"] and after["current"] == sample["fighter"]
          and after["last"][1] == sample["script"], f"Missing terminal wall state {key}")
    sample["resolved"] = after["frame"]
    nodes = sample.pop("nodes")
    flags = set(after["story_flags"])
    sample["open"] = mask(after, gate, "1")
    right_leader = sample["fighter"] == gate["fighter"]
    enough = sample["level"] >= gate["required"] and sample["xp"] >= gate["xp_floor"]
    if 4 in nodes:
        check(1 not in nodes and not (right_leader and enough) and gate["flag"] not in flags
              and mask(after, gate, "0"), f"Conflicting refusal {key}")
        sample["reason"] = "level" if right_leader else "fighter"
        return "denied"
    check(1 in nodes and right_leader and enough and sample["open"]
          and set(gate["set_flags"]) <= flags and (gate["flag"] in flags) != gate["reset"],
          f"Missing success transition for {key}")
    return "opened"


def movement(sample, gate, rows, outcome):
    """Only an unbroken walk through the marked lane proves a crossing."""
    x0, y0, x1, y1 = gate["box"]
    if not sample["blocked"]:
        return "already passable on entry"
    reverse = sample["side"] == "north"
    if reverse and outcome == "denied":
        return "denial from the north"
    last_x, last_y = sample["position"]
    pushes = 0
    for r in rows:
        p = r["player"]
        if not (free(r) and r["current"] == sample["fighter"] and r["area"] == gate["world"] + [1]
                and p[2] > 0 and p[6] >= sample["level"] and p[7] >= sample["xp"]):
            return "lost control or left the field before crossing"
        x, y = p[:2]
        if not (x0 - 16 < x < x1 and max(abs(x-last_x), abs(y-last_y)) <= 6):
            return "left lane or jumped over wall"
        toward = (r["held"] & 192) == (128 if reverse else 64)
        if outcome == "denied":
            # Count actual pressure on the sealed lip, never motion toward
            # the lip or a pause at a distance.
            pressure = toward and (x, y) == (last_x, last_y) and y <= y1 + 1
            pushes = pushes + 1 if pressure else 0
        elif toward and (y > last_y if reverse else y < last_y):
            pushes += 1
        last_x, last_y = x, y
        if outcome == "denied":
            if y < y1 or gate["flag"] in r["story_flags"]:
                return "denial did not block movement"
            if pushes >= 8:
                sample.update(push_frame=r["frame"], end=[x, y])
                return None
        elif pushes >= 2 and (y >= y1 if reverse else y + 8 <= y0):
            if (gate["flag"] in r["story_flags"]) == gate["reset"]:
                return "opening expired"
            sample.update(crossing=r["frame"], end=[x, y])
            return None
    return "no completed approach after interaction"


def inspect(directory, details, gates, run):
    from itertools import islice
    # Pair exact before/after observer samples with the inline event, and
    # use the original directional input after control returns.
    with (directory / "trace.jsonl").open("rb") as stream:
        area = arrival = active_key = None
        entry = 0
        frame = 0
        frames = iter(stream)
        marks = sorted(details)
        check(len(marks) % 2 == 0, "Truncated gate interaction")
        for start, stop in zip(marks[::2], marks[1::2]):
            check(frame <= start < stop, "Overlapping gate observations")
            for line in islice(frames, start-frame):
                if arrival is not None and active_key in line:
                    continue
                d = json.loads(line)
                if d["area"] != area:
                    area, arrival, entry = d["area"], None, d["frame"]
                    active_key = b'"area":' + json.dumps(area, separators=(",", ":")).encode() + b","
                if arrival is None and free(d):
                    arrival = dict(frame=d["frame"], area=area, fighter=d["current"],
                                   position=d["player"][:2], level=d["player"][6], xp=d["player"][7])
            check(arrival is not None and entry <= start, "Action without a controllable arrival")
            action = json.loads(next(frames))
            check(action["frame"] == start + 1, "Incomplete approach")
            sample = start_gate(action, details[start], gates, run, arrival)
            gate = gates[sample["script"]]
            frame = stop
            for line in islice(frames, stop-start-2):
                d = json.loads(line)
                check(d["area"] == area and d["current"] == sample["fighter"]
                      and d["last"] == action["last"] and d["nodes"][0][0] == sample["event"],
                      "Interrupted gate handler")
                sample["nodes"].add(d["nodes"][0][1])
            last = json.loads(next(frames))
            check(last["frame"] == stop, "Truncated action")
            if sample["id"] == "III01":
                continue  # R1 covers the wider first barrier and its initial scripted lesson.
            outcome = verdict(sample, gate, details[stop])
            # Keep the main stream's area tracking intact for the next
            # visit even if two actions are close together.
            pos = stream.tell()
            reason = movement(sample, gate, map(json.loads, islice(frames, 240)), outcome)
            stream.seek(pos)
            if reason:
                sample["reason"] = reason
                outcome = "incomplete"
            elif sample["side"] == "north":
                outcome = "return"
            yield outcome, sample


def verify(sources, binary, out):
    check(sources and digest(sources[0] / "start.sav") == DIRECT, "First replay needs the original R1 save")
    gates = catalog()
    report = dict(schema=1, root=DIRECT, observer=digest(binary), runs={}, verified={}, alternatives={},
                  denials={}, returns={}, incomplete={})
    first = (sources[0] / "start.sav").read_bytes()
    check(hashlib.sha256(first).hexdigest() == DIRECT, "Source changed")
    accepted = {DIRECT: first}
    owners = {DIRECT: None}
    for index, source in enumerate(sources):
        start = digest(source / "start.sav")
        check(start in accepted, f"Unproven starting save in {source}")
        print(f"Replaying {index+1}/{len(sources)}", source, flush=True)
        cold = out / f"run{index:03}"
        details, saves = replay(source, cold, binary, accepted)
        run = digest(cold / "trace.jsonl")
        check(run not in report["runs"], "Duplicate cold trace")
        final = digest(cold / SLOT)
        frames = sum(n for _, n in commands((cold / "buttons.txt").read_text(encoding="ascii")))
        report["runs"][run] = dict(start=start, parent=owners[start], final=final, frames=frames,
                                   buttons=digest(cold / "buttons.txt"), directory=cold.name,
                                   saves={k: frame for k, (frame, _) in saves.items()})
        if (cold / "r3.jsonl").is_file():
            report["runs"][run]["r3"] = digest(cold / "r3.jsonl")
        for key, (frame, data) in saves.items():
            accepted.setdefault(key, data)
            owners.setdefault(key, dict(run=run, frame=frame))
        for outcome, sample in inspect(cold, details, gates, run):
            key = sample["id"]
            print(key, outcome, sample["level"], sample["xp"], flush=True)
            if outcome == "opened" and key not in report["verified"]:
                report["verified"][key] = sample
                continue
            bucket = {"opened": "alternatives", "return": "returns", "denied": "denials",
                      "incomplete": "incomplete"}[outcome]
            report[bucket].setdefault(key, []).append(sample)
    check(digest(binary) == report["observer"], "Observer changed during replay")
    report["pending"] = [f"III{n:02}" for n in range(2, 27) if f"III{n:02}" not in report["verified"]]
    (out / "earned.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    return report


def repeat(report_path, binary):
    """Regenerate a saved proof from private cold inputs in a fresh, isolated profile."""
    path = report_path.resolve()
    raw = path.read_bytes()
    report = json.loads(raw)
    check(report["schema"] == 1 and report["root"] == DIRECT and report["observer"] == digest(binary),
          "Earned report needs the same observer and original R1 input")
    sources = []
    for index, run in enumerate(report["runs"].values()):
        name = f"run{index:03}"
        source = path.parent / name
        check(run["directory"] == name and source.resolve().parent == path.parent,
              "Unrecognized replay directory")
        sources.append(source)
    with tempfile.TemporaryDirectory(dir=ROOT / "checks", prefix="repeat-walls-") as tmp:
        replayed = verify(sources, binary, Path(tmp))
        check((Path(tmp) / "earned.json").read_bytes() == raw, "Report differs from the cold replay")
    return replayed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", nargs="+", type=Path, help="Completed private traces, parents before branches")
    parser.add_argument("--exe", type=Path, help="Native test binary with the Story observer")
    args = parser.parse_args()
    out = Path(tempfile.mkdtemp(dir=ROOT / "checks", prefix="earned-walls-"))
    print("Private output", out, flush=True)
    report = verify(args.trace, args.exe or test_binary(), out)
    print("Verified", sorted(report["verified"]), "pending", report["pending"])


if __name__ == "__main__":
    main()
