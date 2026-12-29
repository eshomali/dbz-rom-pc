"""Verify native boss roles and callback ownership against earned Windows runs."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from tools.audit import third
from r4_cast_b import closure
from r5_ledger_play import BLISTERS, target
from r5_native import CASES, CHAIN, SLOT, check, digest, private, reward

BASE = ROOT / "userdata" / "content" / "base"
LAST = re.compile(rb'"last":\[(\d+),"([^"]+)"\]')
NO_ACTIVATION = {11, 26, 34, 81, 84, 114, 117, 126, 132, 135, 144}
EXTRA = {39: "trunks", 112: "yamu", 13: "ghost", 56: "janemba", 146: "yakon"}
MUSEUM = ("6db2b818df061b19c88b6c4512bb774e24d3299325b95ecb4a396a5438b30c53",
          "369eeb54169f08f3092640183b137db6ba3977dfac9440830f063ef7dbb7f3f2",
          "e335672a7a06f60b4304b6cf365b246242d47ef4c3167e73e59aebe7e6e4330b")
# Ordered by CASES, including the intentionally callback-free windows.
EVENTS = """
090 102 103 122 290 291 292 293 294 296 297 298 299 300 301 305 306
308 309 0807CDAC 329 337 325 338 340 341 344 365 080853E8 398 420
436 027 021 450 451 452 226 228 222 233 235 470 - 477 0808DF28
0808DFE4 0808E09C 489 458 459 460 - - - -
""".split()


def room(row):
    return "%s-%s" % tuple(row["area"][:2])


def ledger():
    bosses = dict(third.catalog(BASE, "bosses", "type"))
    layouts = {m["id"] for m in third.read(BASE, "maps/index.json")["maps"]}
    slots = []
    for area in third.read(BASE, "world/areas.json")["areas"]:
        for obj in third.objects(BASE, area, layouts):
            if obj["type"] != "enemy" or obj["enemy_type"] not in bosses:
                continue
            slots.append(dict(kind=obj["enemy_type"], room=area["key"], position=obj["pos"],
                              slot=obj["list"], condition=obj["condition"],
                              callback=next(iter((obj.get("on_defeat") or {}).values()), None)))
    refs = {s["callback"] for s in slots if s["callback"]}
    sandbox = [s for s in slots if s["room"] == "0-99"]
    check(len(bosses) == 71 and len(slots) == 175 and len(refs) == 72
          and len(sandbox) == 28 and all(s["condition"].get("never") for s in sandbox),
          "revisit the encounter ledger")
    check(len({s["kind"] for s in slots}) == 58 and
          sum(bool(s["condition"].get("never")) for s in slots) == 87, "changed placement mix")
    return bosses, slots, refs


def script(n):
    return (BASE / f"scripts/events/s{n:03}.rhai").read_text(encoding="utf8")


def super_buu(rows):
    """119 progresses by a reaction script. 120 is a separate encounter."""
    enemy = dict(third.catalog(BASE, "enemies", "type"))[119]
    graph = closure(enemy["ai_state"], lambda n: third.read(BASE, f"ai/state_{n:03x}.json"))
    for state, event, frame in ((671, 474, 6820), (676, 475, 8027), (681, 476, 9443)):
        action = graph[state]["reaction"]["children"][0]
        header = script(event).splitlines()[0]
        check(action["name"] == "RunScript" and "ai_run_script" in header
              and "0x%08X" % action["params"]["script"]["raw"] in header
              and rows[frame]["last"] == [frame, "s" + str(event)], "wrong reaction script")
    check(all(target(rows[n], 119)[4] == enemy["hp"] * 1024 == 128000000
              and rows[n]["party"][0][4] == 23486159 for n in range(4408, 9442)),
          "119 HP or reward timing changed")
    check(not target(rows[9442], 119) and rows[9442]["party"][0][4] == 23486159
          and rows[9443]["party"][0][4] == 23604899 and rows[11541]["current"] == 6
          and target(rows[11543], 120) and rows[12622]["last"] == [12622, "s477"],
          "wrong fusion handoff")


def check_case(i, rows, slots, starts):
    run, kind, begin, end, leader, _ = CASES[i]
    a = rows[begin]
    area = room(a)
    check(a["current"] == leader and target(a, kind) and not a["running"], f"case {i} opener")
    paid = rows[end + (250 if i == 39 else 3)]
    xp = reward(i, a["party"], paid["party"])
    marker = EVENTS[i]
    entry = dict(run=run, room=area, kind=kind, start=begin, end=end, awards=xp)
    if marker != "-":
        name = ("s" if len(marker) == 3 else "inline_0x") + marker
        owner, = [s for s in slots if s["kind"] == kind and s["room"] == area and s["callback"] == name]
        tick, = [n for r, n in starts[name] if r == run and end < n <= end + 250]
        entry.update(callback=name, frame=tick, slot=owner["slot"])
    elif i == 43:
        super_buu(rows)
    elif i == 52:
        check(target(rows[end], 60) and target(rows[end], 61)
              and not target(rows[end+1], 60) and target(rows[end+1], 61), "wrong split")
    elif i == 54:
        check(sum(e[1] == 100 for e in a["enemies"]) == 2 and not target(paid, 100), "wrong pair")
    else:
        event = {53: 462, 55: 463}[i]
        check(not target(rows[end+1], 61) and rows[end+1]["nodes"][0][0] == event, "wrong timer")
    return entry


def campaign(root, bosses, slots, refs):
    chain = hashlib.sha256()
    starts = defaultdict(list)
    seen, cases = {}, {}
    total = 0
    for run in range(35):
        folder = root / "verified" / f"run{run:03}"
        indexes = [i for i, c in enumerate(CASES) if c[0] == run]
        wanted = set(range(4408, 9444)) | {11541, 11543, 12622} if run == 19 else set()
        for index in indexes:
            begin, end = CASES[index][2:4]
            wanted.update((begin, end, end+1, end+3, end+250))
        rows, last, sha = {}, None, hashlib.sha256()
        with (folder / "trace.jsonl").open("rb", buffering=1 << 22) as stream:
            for n, line in enumerate(stream, 1):
                sha.update(line)
                if n in wanted:
                    rows[n] = json.loads(line)
                    check(rows[n]["frame"] == n, "wrong frame number")
                m = LAST.search(line)
                if m and m[1] != last:
                    last = m[1]
                    event = m[2].decode()
                    if event in refs:
                        starts[event].append([run, n])
                if b'"enemies":[[' not in line:
                    continue
                foes = json.loads(line.split(b'"enemies":', 1)[1].split(b',"flags"', 1)[0])
                area = None
                for kind, count in Counter(e[1] for e in foes if e[1] in bosses).items():
                    if area is None:
                        area = room({"area": json.loads(line.split(b'"area":', 1)[1].split(b',"fade"', 1)[0])})
                    row = seen.setdefault(kind, {}).setdefault(area, [run, n, count])
                    row[2] = max(row[2], count)
        total += n
        for stamp in (digest(folder / "start.sav"), digest(folder / "buttons.txt"),
                      sha.hexdigest(), digest(folder / SLOT)):
            chain.update(bytes.fromhex(stamp))
        for i in indexes:
            cases[i] = check_case(i, rows, slots, starts)
        print("verified", run, total, flush=True)
    check(chain.hexdigest() == CHAIN and total == 5081582, "wrong campaign recording")
    check(len(cases) == len(EVENTS) == 56 and len(starts) == 61 and len(seen) == 54,
          "missing cases, callbacks or observations")
    return seen, cases, starts


def museum_rooms(folder, slots):
    check(tuple(digest(folder / f) for f in ("start.sav", "buttons.txt", "trace.jsonl")) == MUSEUM,
          "wrong museum recording")
    frames = {25135, 75692, 77737, 89595, 96259}
    seen = {}
    with (folder / "trace.jsonl").open("rb") as stream:
        for i, raw in enumerate(stream, 1):
            if i not in frames:
                continue
            row = json.loads(raw)
            slot, = [s for s in slots if s["room"] == room(row) and s["kind"] == 100]
            check(target(row, 100)[2:4] == slot["position"] and
                  slot["condition"]["flag_set"] in row["story_flags"], "wrong Colossus")
            seen[room(row)] = i
            if i == max(frames):
                break
    check(len(seen) == len(frames), "missing museum rooms")
    return seen


def hands(folder, compare):
    for name in ("start.sav", "buttons.txt", "trace.jsonl"):
        check(digest(folder / name) == digest(compare / name), "hand recording differs")
    ticks = defaultdict(list)
    with (folder / "impacts.jsonl").open("rb") as stream:
        for n, raw in enumerate(stream, 302532):
            row = json.loads(raw)
            check(row["frame"] == n and row["probe"] == "hand", "wrong hand branch")
            for ident, tick, hit, x, y, sprite in row["hands"]:
                ticks[ident].append([n, tick, hit])
                check(hit == (tick >= 16), "wrong hand hit marker")
    check(n == 304156 and len(ticks) == 10 and sum(map(len, ticks.values())) == 390
          and all(sum(t == 16 for _, t, _ in group) == 1 for group in ticks.values()),
          "missing strike")
    return [next(frame for frame, t, _ in group if t == 16) for group in ticks.values()]


def replay_results(root, museum, folder, slots, refs, starts):
    data = json.loads((folder / "replays.json").read_bytes())
    for name, run in (("yamu", 0), ("trunks", 14), ("yakon", 1), ("janemba", 13),
                      ("ghost", 19), ("flights", 2), ("barriers", 19), ("credits", 19), ("volcano", 0)):
        src = museum if name == "volcano" else root / "verified" / f"run{run:03}"
        start = src / (SLOT if name == "credits" else "start.sav")
        d = data[name]
        check(digest(start) == d["source"] == digest(folder / name / "start.sav")
              and digest(folder / name / "trace.jsonl") == d["trace"]
              and digest(folder / name / "buttons.txt") == d["buttons"], "wrong supplemental recording")
    extra = {}
    for kind, name in EXTRA.items():
        result = data[name]["result"]
        row = result.get("phase", result)
        check(target(row, kind), f"missing {kind}")
        extra[kind] = dict(run=name, frame=row["frame"], room=room(row))
    check(data["credits"]["result"] == {"190": 2914, "311": 9309, "312": 13323}
          and "spawn_actor(273, 405, 420)" in script(311) and "jump: 312" in script(311),
          "wrong Uub scene")
    added = {"s312": "credits"}
    for flag, (_, (tick, name), _) in data["flights"]["result"].items():
        marker, = [s for s in slots if s["kind"] == 141 and s["callback"] == name]
        check(marker["slot"]["index"] + 392 == int(flag), "wrong flight marker")
        added[name] = ["flights", tick]
    for frame, x, y, direction, _, _, suffix in BLISTERS:
        name = "inline_0x0808" + suffix
        owner, = [s for s in slots if s["kind"] == 6 and s["callback"] == name]
        check([x, y] == owner["position"] and "open_area(" in
              (BASE / f"scripts/inline/{name}.rhai").read_text(encoding="utf8"), "wrong opening")
        closed, opened = data["barriers"]["result"][name]
        axis, sign = (1 if direction in "LR" else 2), (-1 if direction in "LU" else 1)
        pos = owner["position"][axis-1] * sign
        check(closed[axis] * sign <= pos < opened[axis] * sign, "unchanged barrier")
        added[name] = ["barriers", frame]
    check(set(added) == refs - starts.keys(), "unresolved callback")
    volcano = data["volcano"]["result"]
    check(target(volcano, 100) and room(volcano) == "15-27" and 180 in volcano["story_flags"],
          "wrong postgame branch")
    return extra, added, volcano["frame"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "museum", "supp", "hand", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    root, museum, supp, hand, out = map(private, (args.root, args.museum, args.supp, args.hand, args.out))
    bosses, slots, refs = ledger()
    other = museum_rooms(museum, slots)
    hits = hands(hand, supp / "janemba")
    seen, cases, starts = campaign(root, bosses, slots, refs)
    extra, added, other["15-27"] = replay_results(root, museum, supp, slots, refs, starts)
    check(bosses.keys() - seen.keys() - extra.keys() - {54} == NO_ACTIVATION
          and not seen.keys() & extra.keys(), "unclassified actors")
    for s in slots:
        k, area = s["kind"], s["room"]
        if area == "0-99":
            source = "sandbox"
        elif area in seen.get(k, {}):
            source = "campaign"
        elif k == 100 and area in other:
            source = "volcano" if area == "15-27" else "museum"
        elif extra.get(k, {}).get("room") == area:
            source = extra[k]["run"]
        else:
            check(s["condition"].get("never") and k in (26, 132), "unreviewed placement")
            source = "unactivated"
        s["room_evidence"] = source
    report = dict(cases=cases, callbacks=starts, additions=added, slots=slots,
                  campaign=seen, extra=extra, hand_ticks=hits, other=other,
                  unactivated=sorted(NO_ACTIVATION))
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", encoding="utf8") as stream:
        json.dump(report, stream, indent=2)
    print(len(bosses), "definitions,", len(slots), "slots,", len(cases), "cases,", len(refs), "handlers")


if __name__ == "__main__":
    main()
