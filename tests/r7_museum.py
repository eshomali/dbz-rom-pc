"""Collect and donate 40 exhibits in either order and check both curators' lessons."""
import argparse
from itertools import chain
import json
import os
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch

from campaign import ROOT, check
import earth
from r4_replay import digest, private
from r5_ledger_play import segment
from r5_native import SLOT
from replay_trace import Trace, test_binary
from tournament import free, until
from tools.audit.r4_natural import DISPLAYS, ORIGIN, ROUTES, collection, lesson, visits

BAG = slice(43, 83)
Z_ONLY = set(range(242, 258))
OBJECTS = Path("base/maps/area_04_026/objects.json")


def exhibits(t, flags, remaining):
    r = t.send("details")
    check(DISPLAYS.intersection(r["story_flags"]) == flags
          and r["supplies"][BAG] == [int(i in remaining) for i in range(43, 83)],
          "Display flags and exhibits disagree")


def donate(t, event, count):
    for _ in range(count):
        r = t.play("A2,N4")
        check(r["nodes"] and r["nodes"][0][0] == event, "Wrong curator")
        until(t, "curator dialogue", free, 5000, "A1,N5")
        t.play("N12")


def save_west(t):
    before = digest(t.directory / SLOT)
    earth.walk(t, 152, 582, live=True, stop_event=True)
    r = t.play("N6,A2,N40,A2,N142,A1,N4,A1,N94")
    check(free(r) and r["area"][:2] == [4, 1] and digest(t.directory / SLOT) != before,
          "West City save missing")


def z_first(t, museum):
    t.play(segment(museum, 0, 234800))
    exhibits(t, set(), range(43, 83))
    earth.fly(t, 1137, 1137, 71, 119)
    t.play(segment(museum, 242067, 243905))
    donate(t, 189, 16)  # greeting and fifteen individual handoffs
    exhibits(t, Z_ONLY, range(43, 68))
    donate(t, 189, 1)  # ask again
    exhibits(t, Z_ONLY, range(43, 68))
    check(12 not in t.state["skills"], "Early Fusion Dance")
    t.play(segment(museum, 246335, 247260))
    save_west(t)


def cafe_last(t, cafe, museum):
    t.play(segment(cafe, 0, 2299))
    exhibits(t, Z_ONLY, range(43, 68))
    earth.walk(t, 152, 240, live=True, stop_event=True)
    t.play("U2,N2")
    donate(t, 170, 25)
    exhibits(t, Z_ONLY | set(range(216, 240)), [67])
    check(12 not in t.state["skills"], "Lesson with one missing")
    for _ in range(2):
        donate(t, 170, 1)
        exhibits(t, DISPLAYS, [])
        check(t.state["skills"].count(12) == 1, "Missing or duplicated Fusion Dance")
    t.play(segment(museum, 240327, 241350))
    earth.fly(t, 1137, 1137, 71, 119)
    save_west(t)


def lessons(t, at):
    history = [json.loads(line) for line in (t.directory / "r3.jsonl").read_bytes().splitlines()]
    if at:
        lesson(history, at)
    check(history and all(row[k].count(12) == int(bool(at) and row["frame"] >= at)
                          for row in history for k in ("goku_visible", "goku_loadout", "goku_known")),
          "Early, missing or duplicate lesson in Goku's record")


def partners(out, binary, start, controls, complete):
    with Trace(out, start, binary) as t:
        t.play(segment(controls, 0, 116))
        exhibits(t, DISPLAYS if complete else Z_ONLY, [] if complete else range(43, 68))
        check(t.state["current"] == 0 and t.state["skills"].count(12) == int(complete), "Goku lesson")
        t.play(segment(controls, 116, 410))
        r = t.send("details")
        check(r["current"] == 4 and r["skills"].count(12) == int(complete), "Vegeta lesson")


def check_objects():
    path = ROOT / "userdata/content" / OBJECTS
    check(earth.mounted()[0].winner(OBJECTS.relative_to("base").as_posix()).resolve() == path.resolve(),
          "Unexpected map override")
    data = json.loads(path.read_bytes())
    records = data["areas"][0]["objects"]
    first, last = records[0], records[15]
    fields = ("type", "condition", "rect", "activation", "script")
    check(first["list"] == {"list": 0, "index": 0} and last["list"] == {"list": 0, "index": 15}
          and first["condition"] == {"flag_set": 244} and first["rom"]["def"] != last["rom"]["def"]
          and first["activation"] == {"mode": "button", "button": "A", "facing": "up"}
          and all(first[k] == last[k] for k in fields), "Changed sword display records")
    return first["script"]


def sword(t, controls, script, isolated):
    t.play(segment(controls, 0, 1937))
    exhibits(t, Z_ONLY, range(43, 68))
    triggers = [q for q in t.state["triggers"]
                if q["obj"].get("List") in ([0, 0], [0, 15])]
    check([q["obj"]["List"] for q in triggers] == ([[0, 15]] if isolated else [[0, 0], [0, 15]])
          and all(q["rect"] == triggers[0]["rect"] and q["act"] == {"Button": 1} for q in triggers),
          "Wrong active displays in 4-26")
    for a, b in ((1937, 1942), (1942, 2142)):
        t.play(segment(controls, a, b))
        r = t.send("details")
        check(r["nodes"] == [[520, 9]] and r["last"] == [b - 1, script], "Wrong sword display")
    t.play(segment(controls, 2142, 2390))
    exhibits(t, Z_ONLY, range(43, 68))


def sword_rows(t, script):
    starts, pages = [], []
    for r in t.rows():
        check(DISPLAYS.intersection(r["story_flags"]) == Z_ONLY and r["supplies"][BAG] == [1]*25 + [0]*15,
              "Gallery changed before the café")
        if r["last"] == [r["frame"], script]:
            check(r["press"] & 1 and r["area"][:2] == [4, 26] and r["nodes"] == [[520, 0]],
                  "Unexpected item 70 activation")
            starts.append([r["frame"], *r["player"][:2]])
        if r["nodes"] in ([[520, 9]], [[520, 10]]):
            node = r["nodes"][0][1]
            if not pages or pages[-1] != node:
                pages.append(node)
    check(starts == [[1941, 49, 90], [2141, 49, 88]] and pages == [9, 10, 9, 10],
          "Expected two separate title/description cycles")
    return starts


def isolate(out, binary, start, controls, script):
    # The stock activation scan stops at the first matching record. Keep
    # list index 15 unchanged in a temporary pack and suppress only index 0.
    content = ROOT / "userdata/content"
    original = digest(content / OBJECTS)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        folder = Path(tmp) / "content"
        shutil.copytree(content, folder, ignore=shutil.ignore_patterns(".legacy-previous-*", "mods"))
        objfile = folder / OBJECTS
        check(digest(objfile) == original, "Private content copy differs")
        data = json.loads(objfile.read_bytes())
        data["areas"][0]["objects"][0]["condition"] = {"flag_clear": 244}
        objfile.write_text(json.dumps(data), encoding="utf-8")
        with patch.dict(os.environ, WF_R4_PIXELS="1", WF_LEGACY_TEST_CONTENT=str(folder.resolve())):
            with Trace(out / "isolated", start, binary) as t:
                sword(t, controls, script, True)
    check(original == digest(content / OBJECTS), "Changed installed objects")
    check(digest(out / "stock/trace.jsonl") == digest(out / "isolated/trace.jsonl"),
          "Second record did not reproduce stock behavior")
    return sword_rows(t, script)


def followups(out, binary, start, recordings):
    result = {}
    partners(out / "partners", binary, start, recordings["vegeta"], True)
    for name in ("z", "cafe", "flight", "vegeta"):
        with Trace(out / name, start, binary) as t:
            t.play((recordings[name] / "buttons.txt").read_text(encoding="ascii").strip())
        check(digest(t.directory / SLOT) == digest(start), "Unexpected save during review")
        result[name] = t.state["frame"]
        if name in ("z", "cafe"):
            visits(t.rows(), 520 if name == "z" else 519, 15 if name == "z" else 25)
            continue
        leader = 0 if name == "flight" else 4
        dance = False
        for r in t.rows():
            check(DISPLAYS.issubset(r["story_flags"]) and not any(r["supplies"][BAG]), "Reload lost exhibits")
            if r["menu"] == "Minigame" and [13, 1] in r["nodes"] and r["current"] == leader:
                dance = True
        check(dance and r["area"][:2] == [0, 50] and r["current"] == 7 and r["player"][4] == 41
              and r["flight"]["raw"] == 17, "No earned Gogeta flight")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recordings", type=Path, help="Private R4 first directory containing all five runs")
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--isolate", action="store_true", help="Also test the shadowed trigger in a temporary pack")
    args = parser.parse_args()
    binary = args.exe or test_binary()
    recordings = {name: private(args.recordings / name) for name in ROUTES}
    museum = recordings["museum"]
    seed = private(museum / "start.sav")
    check(digest(seed) == ORIGIN, "Use the earned pre-collection save")
    for name, folder in recordings.items():
        check(digest(private(folder / "buttons.txt")) == ROUTES[name][1], "Wrong " + name + " controls")
    for flag in ("WF_MUSEUM_PILOT", "WF_R4_PIXELS", "WF_R5_IMPACTS", "WF_LEGACY_TEST_CONTENT"):
        os.environ.pop(flag, None)
    os.environ["WF_MUSEUM"] = "1"
    root = ROOT / "checks/r7/museum"
    root.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=root))
    print("Private traces", out, flush=True)
    result = dict(executable=digest(binary), origin=ORIGIN)

    with Trace(out / "forward", seed, binary) as forward:
        forward.play((museum / "buttons.txt").read_text(encoding="ascii").strip())
    normal = collection(forward.rows())
    lessons(forward, normal["donations"][82])
    complete = forward.directory / SLOT
    check(digest(complete) == digest(private(recordings["z"] / "start.sav")), "Different original gallery save")
    result["forward"] = dict(lesson=normal["donations"][82], slot=digest(complete),
                             review=followups(out / "normal", binary, complete, recordings))
    print("PASS café first", result["forward"], flush=True)

    with Trace(out / "z-first", seed, binary) as first:
        z_first(first, museum)
    lessons(first, None)
    partial = first.directory / SLOT
    partners(out / "untrained", binary, partial, recordings["vegeta"], False)
    with Trace(out / "cafe-last", partial, binary) as second:
        cafe_last(second, recordings["cafe"], museum)
    reverse = collection(chain(first.rows(), second.rows()))
    check(reverse["pickups"] == normal["pickups"], "Collection changed between routes")
    lessons(second, reverse["donations"][67])
    complete = second.directory / SLOT
    result["reverse"] = dict(lesson=reverse["donations"][67], partial=digest(partial), slot=digest(complete),
                             review=followups(out / "reverse", binary, complete, recordings))
    print("PASS Z-Fighter first", result["reverse"], flush=True)

    script = check_objects()
    with Trace(out / "stock", partial, binary) as t:
        sword(t, recordings["z"], script, False)
    result["stock"] = sword_rows(t, script)
    if args.isolate:
        result["isolated"] = isolate(out, binary, partial, recordings["z"], script)
    check(digest(seed) == ORIGIN and digest(partial) == result["reverse"]["partial"], "Changed source save")
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="ascii")
    print("PASS sword", result["stock"], "isolated", args.isolate)


if __name__ == "__main__":
    main()
