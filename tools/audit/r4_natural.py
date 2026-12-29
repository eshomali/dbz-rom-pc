"""Verify museum acquisitions and donations, then fly after two independent reloads."""
import argparse
from collections import Counter
from itertools import repeat, zip_longest
import json
from pathlib import Path

from tests.r4_replay import capture, commands, digest, private, ROOT
from tools.inventory.rom import require
from .r4_followup import check_draw, DIRECTIONS, INVENTORY, lines, page, read

INPUT = ROOT / "checks/museumR4"
START = ROOT / "checks/r4close/stable/run023/start.sav"
SLOT = "saves/legacy-one/slot1.sav"
ORIGIN = "6db2b818df061b19c88b6c4512bb774e24d3299325b95ecb4a396a5438b30c53"
ROUTES = {
    "museum": ("trip.txt", "369eeb54169f08f3092640183b137db6ba3977dfac9440830f063ef7dbb7f3f2"),
    "z": ("zReview.txt", "2e3871b951389e94a767083bdc6f6e8197b5c1c461c361c02d001390e8fd3de5"),
    "cafe": ("cafeReview.txt", "7b7c2af5a817b6c559227d9e1e0f07ddf53f89375d5d9a649ef276450499e730"),
    "flight": ("flight4.txt", "c1a1e6457432ea9c31f5041aa132af593f8ce2074bd51274183bfb1f59a16240"),
    "vegeta": ("vegeta.txt", "369107ff76dc8e454d3537839c45aea221c73735a9242f0a2d002486f429a5e8"),
}
REVIEWS = {
    "final": "d1ac0865220b86f21d653ddb52092b83e2be4c00a70b55dba3f99d2c2928c0ec",
    "all": "1eea9d57af747501e77349c6223dd44aa3e3a6ad2969f8da92d2f3fde090cf4f",
}
DISPLAYS = set(range(216, 258))
# One source map per ID in this recording, in inventory order from 43 to 82.
MAPS = """
9-11 13-2 13-2 13-2 13-2 13-2 13-2 0-92 9-9 9-9
14-25 15-19 3-6 9-9 2-18 12-28 9-9 9-9 3-13 9-9
4-1 4-1 13-45 7-2 7-2 8-17 11-9 2-4 2-46 2-2
1-16 4-31 1-3 6-1 15-32 11-24 8-12 6-13 1-10 10-31
""".split()


def stream(folder):
    steps = commands((folder / "buttons.txt").read_text(encoding="ascii").strip())
    masks = (value for key, n in steps for value in repeat(key, n))
    for i, (row, mask) in enumerate(zip_longest(lines(folder / "trace.jsonl"), masks), 1):
        require(row and row["frame"] == i and row["held"] == mask, f"Controller mismatch at {i}")
        yield row


def collection(rows):
    pickups, donations = {}, {}
    before = [0] * 40
    flags = set()
    saved = False
    for row in rows:
        frame, area = row["frame"], (row["area"] or [])[:2]
        bag = row["supplies"][43:83]
        require(len(bag) == 40 and (frame != 1 or bag == before), "Missing or stocked inventory")
        events = {n for n, _ in row["nodes"]}
        if bag != before:
            changes = [i for i in range(40) if bag[i] != before[i]]
            require(len(changes) == 1, "Expected one exhibit per interaction")
            index = changes[0]
            item = 43 + index
            if bag[index] == 1:
                require(not donations and item not in pickups, "Unexpected repeated pickup")
                require(MAPS[index] == f"{area[0]}-{area[1]}", f"Wrong award location for {item}")
                if item == 61:
                    require(row["stopwatch"] == [False, 941] and 164 in events, "School race missing")
                pickups[item] = dict(frame=frame, area=row["area"])
            else:
                require(bag[index] == 0 and len(pickups) == 40 and item not in donations,
                        "Lost, duplicate or prematurely donated exhibit")
                event, room, display = (170, [3, 20], item + 173) if item < 68 else (189, [4, 23], item + 174)
                require(area == room and event in events, "Wrong curator")
                donations[item] = frame
                flags.add(display)
                if item in (67, 82):
                    flags.add(display + 1)
            before = bag
        require(DISPLAYS.intersection(row["story_flags"]) == flags, f"Wrong display flags at {frame}")
        if len(donations) == 40 and area == [4, 1] and [11, 7] in row["nodes"]:
            saved = True
    require(flags == DISPLAYS and saved and not any(before), "Missing donations or West City save")
    return dict(pickups=pickups, donations=donations, complete=max(v["frame"] for v in pickups.values()))


def lesson(history, earned):
    transitions = [r["frame"] for r in history if 12 in r["goku_visible"] and 12 in r["goku_known"]]
    require(transitions and transitions[0] == earned, "Lesson missing or received early")


def flight(rows, leader, samples):
    """Only count the displayed cel. A requested pose can precede its sprite by a frame."""
    dance = fused = False
    flight_frames = {}
    for row in rows:
        require(DISPLAYS.issubset(row["story_flags"]) and not any(row["supplies"][43:83]),
                "Reload lost museum state")
        player = row["player"]
        if row["menu"] == "Minigame" and row["current"] == leader and [13, 1] in row["nodes"]:
            dance = True
        if player and player[4] == 41:
            require(dance, "Gogeta before fusion")
            fused = True
        frame = row["frame"]
        if frame in samples:
            require(fused and player and player[4] == 41, "Wrong form")
            for shot in samples[frame]:
                action = shot["raw"]
                ground = action == 15
                require(shot["area"] == row["area"] and row["area"][:2] == ([4, 1] if ground else [0, 50]),
                        "Wrong flight location")
                if ground:
                    require([515, 1] in row["nodes"], "Missing departure")
                else:
                    require(row["flight"] and row["flight"]["raw"] == 17, "Missing bank")
                flight_frames[action, shot["dir"], shot["frame"]] = shot
    require(row["area"][:2] == [0, 50] and row["player"][4] == 41, "Did not finish airborne")
    # Event 515 explicitly requests the first and third takeoff poses.
    expected = {(15, 0, 125), (15, 0, 127)} | {(17, i, 153 + 4*i + n) for i in range(4) for n in range(4)}
    require(flight_frames.keys() == expected, "Missing takeoff pose or bank direction")
    return list(flight_frames.values())


def visits(rows, event, count):
    # The event log gives the next node while a text box is open.
    seen = set()
    for row in rows:
        require(DISPLAYS.issubset(row["story_flags"]) and row["supplies"][43:83] == [0] * 40,
                "Missing displays or returned exhibits on reload")
        seen.update(node for script, node in row["nodes"] if script == event and node)
    expected = {i * 3 + j for i in range(1, count + 1) for j in (0, 1)}
    require(seen == expected, "Missing title or description")


def paired(root, route, observer, origin):
    a, b = (private(root / p / route) for p in ("first", "repeat"))
    left, right = read(a / "verified.json"), read(b / "verified.json")
    require(right["verified"] and dict(left, verified=True) == right and right["observer"] == observer,
            "Missing independent confirmation")
    for filename, stamp in [("buttons.txt", ROUTES[route][1]), ("start.sav", origin),
                            ("pixels.jsonl", left["samples"]), ("trace.jsonl", left["trace"]),
                            (SLOT, left["slot"]), ("r3.jsonl", digest(a / "r3.jsonl"))]:
        require(digest(private(a / filename)) == digest(private(b / filename)) == stamp,
                f"Changed {route} {filename}")
    require(left["buttons"] == ROUTES[route][1] and (left["slot"] != origin) == (route == "museum"),
            "Wrong controls or save boundary")
    return right


def shots(root, name, tracks, end):
    a, b = (root / label / name for label in ("first", "repeat"))
    selected = {}
    for shot in lines(a / "pixels.jsonl"):
        raw, direction = shot["raw"], shot["dir"]
        if shot["sheet"] != 93 or raw not in tracks or shot["kind"] != "player":
            continue
        frames = tracks[raw]["directions"][DIRECTIONS[direction]]
        if shot["frame"] not in {v["frame"] for v in frames}:
            continue  # The previous sprite can persist at a change of direction.
        check_draw(shot, tracks[raw], end)
        frame = shot["tick"]
        path = Path(f"pixels/{frame}.png")
        require(digest(private(a / path)) == digest(private(b / path)), "Different rendered frames")
        shot.update(file=(a / path).relative_to(ROOT).as_posix(), label=name, ty=41)
        selected.setdefault(frame, []).append(shot)
    return selected


def verify(root, binary):
    source = digest(binary)
    runs = {}
    for route in ROUTES:
        start = ORIGIN if route == "museum" else runs["museum"]["slot"]
        runs[route] = paired(root, route, source, start)
    first = root / "first"
    data = collection(stream(first / "museum"))
    lesson(lines(first / "museum/r3.jsonl"), data["donations"][82])
    tracks = {t["raw_index"]: t for s in read(INVENTORY)["sheets"].values() if s["sheet"] == 93
              for t in s["animations"].values() if t["raw_index"] in (15, 17)}
    flights = {}
    for name, leader in [("flight", 0), ("vegeta", 4)]:
        lesson(lines(first / name / "r3.jsonl"), 1)
        samples = shots(root, name, tracks, runs[name]["frames"])
        flights[name] = flight(stream(first / name), leader, samples)
    visits(stream(first / "z"), 520, 15)
    visits(stream(first / "cafe"), 519, 25)
    return dict(data, runs=runs, flights=flights, inventory=digest(INVENTORY), observer=source)


def gallery(data, folder):
    """Retain the earlier review intact. Replace only its two provisional witnesses."""
    for label, stamp in REVIEWS.items():
        source = private(ROOT / "checks/r4finish/review" / (label + ".json"))
        require(digest(source) == stamp, "Review changed, reconcile before updating")
        old = read(source)
        require(old["inventory"] == data["inventory"], "Changed sprite inventory")
        rows = old["rows"]
        pending = [r for r in rows if r["status"] == "fixture"]
        require(sorted((r["sheet"], r["raw"]) for r in pending) == [(93, 15), (93, 17)], "Scope changed")
        for r in pending:
            raw = r["raw"]
            action = "Takeoff" if raw == 15 else "Banking"
            goku, vegeta = ([x for x in data["flights"][name] if x["raw"] == raw]
                            for name in ("flight", "vegeta"))
            controls = [("Vegeta", vegeta[0])]
            if raw == 15:
                controls.append(("Ascent", goku[1]))
            else:
                controls.extend((DIRECTIONS[i].title(), next(x for x in goku if x["dir"] == i))
                                for i in range(4) if i != goku[0]["dir"])
            r.update(status="story", reason=f"{action} after 40 earned exhibits, both donations, "
                     "a cold reload and the dance. Both partners tested.", shot=goku[0], controls=controls)
        legend = old["legend"].replace("Fixture uses a test bag of exhibits. ", "")
        report = dict(schema=1, prior=stamp, inventory=data["inventory"], observer=old["observer"],
                      flight_observer=data["observer"],
                      legend=legend, rows=rows, summary=dict(status=Counter(r["status"] for r in rows)))
        (folder / (label + ".json")).write_text(json.dumps(report, indent=2), encoding="utf8")
        file = "index" if label == "final" else label
        (folder / (file + ".html")).write_text(page(report, folder), encoding="utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--review-only", action="store_true", help="Recheck existing paired recordings")
    args = parser.parse_args()
    binary, root = args.exe.resolve(strict=True), private(args.out)
    if not args.review_only:
        require(digest(private(START)) == ORIGIN, "Wrong initial save")
        root.mkdir(parents=True)
        for label in ("first", "repeat"):
            for name, (file, stamp) in ROUTES.items():
                buttons = private(INPUT / file)
                require(digest(buttons) == stamp, "Changed controls")
                slot = START if name == "museum" else root / label / "museum" / SLOT
                ref = root / "first" / name if label == "repeat" else None
                capture(binary, root / label / name, buttons, slot, compare=ref, museum=True)
    data = verify(root, binary)
    folder = private(root / "review")
    folder.mkdir(exist_ok=True)
    gallery(data, folder)
    (folder / "museum.json").write_text(json.dumps(data, indent=2), encoding="utf8")
    print("Verified both collections, reloads and flights in", folder)


if __name__ == "__main__":
    main()
