"""Controller-only, no-training escapes from two earned Goten pads in Story III."""
import argparse
import json
import os
from pathlib import Path
import tempfile

from campaign import ROOT, check
import earth
from r4_replay import digest, private
from r5_ledger_play import segment
from r5_native import SLOT
from replay_trace import Trace
from tournament import chase, free, until

# Each seed is a real save from the preceding 009 segment. Values are the
# airship pad earned by continuing the original 010 recording from that seed.
PADS = {
    "de6b6f41150c8eb408c454202859b7cbe66ac9e8d59c5d68f63075708b2f9001":
        "adc0fd89bbeb305b993acb4aee569546c97c66a5a6e007052f7e652b5d29039c",
    "f7637950fc22bbeb4371423dbbad69438603d80814dae6d67c55ef985e618078":
        "c11f441051c71d05f8caae5af99289cecd4a1528face8be8b6b18b4957655f08",
}
ROUTE = "890813b0f53e69e436562d26372b89f970ca1ca015a7c8977ccc86dcb79f5eb0"
CASTLE = [30, 28, 27, 21, 20, 15, 14, 12, 5, 4, 3, 2, 1]


def walk(t, x, y):
    earth.walk(t, x, y, tolerance=4, live=True, stop_event=True)


def pad(t, x, y):
    before = digest(t.directory / SLOT)
    walk(t, x, y)
    t.play("U2,N4,A3,N40,A3,N62")
    until(t, "leave save pad", free, 1500, "A,N4")
    check(digest(t.directory / SLOT) != before, "No new pad save")


def travel(t, world, rooms):
    graph = json.loads(earth.mounted()[0].winner("world/graph.json").read_bytes())["edges"]
    for target in rooms:
        area = t.state["area"][1]
        edge = next(e for e in graph if e["from"] == f"{world}-{area}" and e["to"] == f"{world}-{target}")
        x, y, w, h = (edge["rect"][k] for k in ("x", "y", "w", "h"))
        d = (edge.get("push") or "up")[0].upper()
        dx, dy = dict(U=(0, -1), D=(0, 1), R=(1, 0), L=(-1, 0))[d]
        tx, ty = x + w // 2 - 12 * dx, y + h // 2 - 12 * dy
        if "warp" in edge["kind"]:
            tx, ty = x + 8, y + 12
        if world == 10 and area in (28, 27):
            until(t, "clear pursuit", lambda r: not r["enemies"], 3000, chase)
        if world == 12 and d in "LR":
            # Double tap and hold along the straight decks.
            t.play(f"{d}2,N2,{d}" + ("215" if area in (9, 10, 19, 23) else "70"))
        if t.state["area"][:2] == [world, area]:
            walk(t, tx, ty)
            if t.state["area"][:2] == [world, area]:
                t.play(d + "40")
        until(t, "finish crossing or dialogue", free, 1500, lambda r: "A,N4" if r["running"] else "N4")
        if world == 12 and area in (6, 14, 24) and t.state["area"][1] == area:
            t.play("L65,N57")
        until(t, f"arrival {world}-{target}", lambda r: r["area"][:2] == [world, target] and free(r),
              350, "N4")
        t.play("N3")


def castle(t):
    r = t.play("N48")
    check(r["area"][:2] == [10, 30] and r["player"][6:] == [104, 779925], "Wrong Pilaf save")
    travel(t, 10, CASTLE[1:])
    check(t.state["player"][6:] == [104, 788300] and 114 in t.state["story_flags"], "Pilaf return")
    pad(t, 196, 122)


def shop(t):
    def takeoff():
        until(t, "world flight", lambda r: r["area"][:2] == [0, 50] and free(r), 2000, "A,N4")

    walk(t, 40, 120)
    t.play("A2,N12")
    takeoff()
    t.play("B42")
    earth.fly(t, 1953, 2041, 143, 159)
    walk(t, 224, 10)
    t.play("U39,N60")
    walk(t, 276, 590)
    t.play("U2,N2,A3,N60,A3,N100")
    check(t.state["menu"] == "Shop", "Shop closed")
    t.play("D3,N15," * 5 + "N20," + "A3,N40,A3,N45," * 2 + "B3,N100,A3,N60")
    check(t.state["supplies"][4] == 4 and t.state["zenie"] == 19110, "Onigiri purchase")
    walk(t, 224, 777)
    t.play("D43,N68")
    walk(t, 224, 332)
    t.play("U2,N2,A3,N55")
    takeoff()
    earth.fly(t, 1953, 423, 85, 85)
    check(t.state["area"][:2] == [12, 1], "Missed return landing")
    walk(t, 260, 125)


def eat(t, count):
    before = t.state
    t.play("N6,S3,N48,r3,N40," + "A3,N36,A3,N55," * count + "B3,N70")
    check(free(t.state) and before["supplies"][4] - t.state["supplies"][4] == count
          and t.state["player"][2] == min(922, before["player"][2] + count * 200), "Food effect")


def airship(t):
    r = t.play("N48")
    check(r["area"][:2] == [12, 1] and r["player"][6:] == [110, 1190660] and r["zenie"] == 23110
          and not r["supplies"][4] and not r["supplies"][30], "Wrong airship save")
    shop(t)
    travel(t, 12, range(2, 15))
    eat(t, 1)
    travel(t, 12, range(15, 25))
    eat(t, 3)
    travel(t, 12, (25, 26))
    walk(t, 576, 84)
    r = t.play("U42,N69")
    check(r["area"][:2] == [12, 27] and r["player"][6:] == [110, 1190660], "Airship arrival")
    pad(t, 188, 335)
    walk(t, 112, 356)
    r = t.play("U42,N82,U150,N40")
    check(r["area"][:2] == [12, 28] and any(e[1] == 0 for e in r["enemies"]), "No Warlord")
    until(t, "defeat Warlord", lambda r: not r["enemies"], 8000, chase)
    until(t, "claim Dragon Ball", lambda r: free(r) and r["supplies"][30] == 1, 4000, "A,N4")
    r = t.state
    check(r["player"][6:] == [110, 1211935] and r["supplies"][30] == 1
          and {95, 116}.issubset(r["story_flags"]) and free(r), "Missing Warlord rewards")


def review(t, world):
    visits = []
    hp = []
    for row in t.rows():
        if row["area"][0] == world and (not visits or visits[-1][0] != row["area"][1]):
            visits.append([row["area"][1], row["frame"], row["party"][2][3], row["party"][2][4]])
        check(row["menu"] != "Title" and row["current"] == 2, "Reload or leader change")
        if row["player"]:
            hp.append(row["player"][2])
    route = CASTLE if world == 10 else [1, *range(2, 29)]
    check([v[0] for v in visits] == route and min(hp) > 0, "Wrong path or KO")
    return dict(visits=visits, low_hp=min(hp), final_hp=hp[-1], frames=row["frame"],
                save=digest(t.directory / SLOT), trace=digest(t.directory / "trace.jsonl"))


def skip_shopping(t, current):
    check(digest(private(current / "buttons.txt")) ==
          "e2c7f61125e6314556cb6c43ee0ed6097083f54e832e7b24ce5f147d0e9b37a1",
          "Use the matching campaign 010 recording")
    cursor = 0
    for begin in (255187, 255230):
        t.play(segment(current, cursor, begin))
        check(t.state["menu"] == "Shop" and segment(current, begin, begin + 3) == "A3", "Expected buy")
        t.play("N3")
        cursor = begin + 3
    t.play(segment(current, cursor, 505000))


def compare_shopping(t, current):
    with private(current / "trace.jsonl").open("rb") as original:
        for i, r in enumerate(t.rows(), 1):
            before = json.loads(next(original))
            count = int(i >= 255191) + int(i >= 255234)
            if count:
                check(before["supplies"][4] == count and r["supplies"][4] == 0, "Unexpected Onigiri")
                before["supplies"][4] -= count
                before["zenie"] += count * 1000
            if 255188 <= i <= 255191 or 255231 <= i <= 255234:
                for key in ("held", "press", "release"):
                    before[key] &= ~1
            check(before == r, f"Unexpected divergence at frame {i}")
            if i == 255282:
                check(r["menu"] is None and r["zenie"] == 23110, "Shop exit")
            if i == 502858:
                check(r["area"][:2] == [12, 28] and r["supplies"][30] == 1
                      and r["player"][6:] == [120, 2303435] and {95, 116}.issubset(r["story_flags"]),
                      "Missing Warlord victory")
    check(i == 505000 and r["zenie"] == 35935, "Incomplete replay or wrong wallet")
    return dict(frames=i, wallet=r["zenie"], trace=digest(t.directory / "trace.jsonl"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", type=Path, help="Earned pad at the end of run 009")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--recording", type=Path, help="Original private run010 directory")
    group.add_argument("--airship", type=Path, help="Previously verified 12-1 pad from this recording")
    group.add_argument("--no-buy", type=Path, help="Only replay current 010 without both shop purchases")
    parser.add_argument("--exe", type=Path, default=ROOT / "checks/r6/v6.exe")
    args = parser.parse_args()
    seed = private(args.seed)
    origin = digest(seed)
    check(origin in PADS, "Unrecognized 009 campaign pad")
    for flag in ("WF_MUSEUM_PILOT", "WF_R4_PIXELS", "WF_R5_IMPACTS"):
        os.environ.pop(flag, None)
    os.environ["WF_MUSEUM"] = "1"
    root = ROOT / "checks/r6close/goten"
    root.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=root))
    print("Private traces", out, flush=True)
    results = dict(executable=digest(args.exe), seed=origin)
    if args.no_buy:
        current = private(args.no_buy)
        check(digest(private(current / "start.sav")) == origin, "Wrong recorded 010 start")
        with Trace(out / "no-buy", seed, args.exe) as t:
            skip_shopping(t, current)
        results["no_buy"] = compare_shopping(t, current)
        print("PASS", results["no_buy"])
        (out / "result.json").write_text(json.dumps(results, indent=2) + "\n", encoding="ascii")
        return
    if args.recording:
        source = private(args.recording)
        check(digest(private(source / "buttons.txt")) == ROUTE, "Wrong reference route")
        with Trace(out / "origin", seed, args.exe) as t:
            t.play(segment(source, 0, 216000))
        second = t.directory / SLOT
    else:
        second = private(args.airship)
    check(digest(second) == PADS[origin], "Wrong earned airship pad")
    for fn, start, world in ((castle, seed, 10), (airship, second, 12)):
        with Trace(out / fn.__name__, start, args.exe) as t:
            fn(t)
        result = review(t, world)
        results[fn.__name__] = result
        print("PASS", fn.__name__, result, flush=True)
    check(digest(seed) == origin and digest(second) == PADS[origin], "Changed source save")
    (out / "result.json").write_text(json.dumps(results, indent=2) + "\n", encoding="ascii")


if __name__ == "__main__":
    main()
