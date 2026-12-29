"""Exercise cartridge field groups with real Windows movement, combat, saves and reloads."""
import argparse
from datetime import datetime
import os
from pathlib import Path
import re

from campaign import ROOT, SAVE, check
from earth import walk
from legacy_one import read
from r4_replay import capture, private
from r5_patrols import REST, SLOT, prefix
from replay_trace import Trace, test_binary
from tournament import chase, free, until

SOUTH = "E2,N5," + "D2,N5," * 3 + "L2,N5,A2,N165"
DRONES = [(104, 232), (112, 152), (208, 176), (224, 120), (224, 248), (312, 200), (328, 144)]
EXTRAS = {
    "scout": ("ii.scout", "ii.area.050", [(144, 492, 152), (144, 32, 152)]),
    "egg": ("ii.egg", "ii.area.108", [(604, 124, 212)]),
    "highway": ("ii.highway", "ii.area.134", [(184, 4, 240), (100, 4, 241)]),
    "capsule": ("ii.ball.5", "ii.area.320", [(140, 308, 421), (0, 72, 424), (128, 80, 425)]),
}


def go(t, x, y, quiet=False):
    walk(t, x, y, tolerance=2, live=True, quiet=quiet)


def cross(t, x, y, dest, quiet=False):
    go(t, x, y, quiet=quiet)
    t.play("N5,Ar2,N175")
    check(t.state["area"] == [99, dest, 1], (x, y, dest, t.state["area"]))


def fight(t):
    if t.state["enemies"]:
        until(t, "patrol defeat", lambda s: not s["enemies"] and free(s), 1600, chase)
        t.play("N30")


def xp(t):
    return t.state["party"][t.state["current"]][4]


def south(t):
    t.play("N180," + SOUTH)
    check(t.state["area"] == [99, 70, 1], "South Island revisit")
    for x, y, dest in ((212, 140, 283), (212, 280, 284), (212, 140, 289)):
        cross(t, x, y, dest)


def save(t):
    t.play(REST + ",N60," + SAVE + ",N120")


def gate(t, allowed):
    go(t, 192, 104)
    t.send("picture")
    t.play("N5,A2,N175")
    check((t.state["player"][1] < 90) == allowed, "Wrong gate decision")


def kill_order(t):
    seen = {}
    for frame in t.rows():
        if frame["area"] != [99, 289, 1]:
            continue
        for _, ty, x, y, _ in frame["enemies"]:
            slot = ty - (4500 + 186 * 16)
            if slot not in seen:
                check(0 <= slot < len(DRONES) and DRONES[slot] == (x, y), (ty, x, y))
                seen[slot] = frame["frame"]
    return list(seen)


def drones(root, profile, exe, last):
    directory = root / f"last-{last}"
    with Trace(directory, profile, exe) as t:
        south(t)
        start, wallet = xp(t), t.state["zenie"]
        if last == 1:
            # Stay south of the second drone. Defeat its eastern counterpart
            # first, just as in the original flag-79 early-opening branch.
            go(t, 48, 248)
            order = [0, 4, 2, 3, 5, 6]
        else:
            order = [0, 1, 2, 3, 4, 5]
        for slot in order:
            if last == 1 and slot == 5:
                go(t, 240, 248)
                go(t, 288, 240)
                fight(t)
            go(t, *DRONES[slot])
            fight(t)
        check(xp(t) == start + 180, "Expected exactly six defeats")
        gate(t, False)
        check(xp(t) == start + 180, "A denied crossing defeated the seventh guard")
        go(t, *DRONES[last])
        fight(t)
        check(xp(t) == start + 210, "Seventh defeat or XP missing")
        gate(t, True)
        cross(t, 200, 4, 290)
        ordered = kill_order(t)
        check(len(ordered) == 7 and ordered[-1] == last, ordered)
        if last == 1:
            check(ordered[-2] == 6, ordered)
        print("Gate PASS", ordered, "six denied, seven admitted, XP +210, Z", t.state["zenie"] - wallet, flush=True)
        save(t)
    data = read(directory / SLOT, "ii.area.141")
    check({f"ii.patrol.186.{n}" for n in range(7)} <= set(data["progress"]["events"]), "Missing receipts")
    with Trace(root / f"reload-{last}", directory / SLOT, exe) as t:
        south(t)
        check(xp(t) == start + 210, "Saved XP changed")
        for point in DRONES:
            go(t, *point)
            check(not t.state["enemies"], "A cleared patrol respawned")
        gate(t, True)
        cross(t, 200, 4, 290)
        print("Reload PASS", ordered[-1], "gate open, seven receipts, XP retained", flush=True)


def visit(t, tag):
    t.play("N180")
    for x, y, dest in EXTRAS[tag][2]:
        cross(t, x, y, dest, quiet=True)
    check(not t.state["enemies"], "Patrol appeared during quiet walk")
    if tag == "scout":
        check(t.state["player"][:2] == [144, 64], ("South bank", t.state["player"]))


def extra(root, tag, profile, exe):
    points = {
        "scout": [(136, 120), (88, 232), (144, 336)],
        "egg": [(224, 216)],
        "highway": [(192, 208), (248, 104), (96, 152)],
        "capsule": [(144, 184)],
    }[tag]
    events = {
        "scout": ["ii.patrol.49.0", "ii.patrol.49.1", "ii.patrol.49.2", "ii.patrol.49.clear"],
        "egg": ["ii.patrol.109.0"],
        "highway": ["ii.field.138"],
        "capsule": ["ii.patrol.322.0", "ii.field.322"],
    }[tag]
    directory = root / tag
    with Trace(directory, profile, exe) as t:
        visit(t, tag)
        before = xp(t)
        for i, point in enumerate(points):
            if tag == "scout" and i in (0, 2):
                cross(t, 144, 64, 152, quiet=True)
                check(t.state["player"][1] >= 62 and xp(t) == before + 20 * i,
                      ("Scout barrier passed early", i, t.state["player"]))
            go(t, *point)
            fight(t)
        check(xp(t) > before, (tag, "No patrol rewards"))
        if tag == "highway":
            go(t, 192, 128)
        if tag == "capsule":
            go(t, 144, 184)
        if tag in ("highway", "capsule"):
            t.play("N10,A2,N60")
        if tag == "highway":
            # Slot 2 remains live for this visit after the rescue.
            go(t, 208, 104, quiet=True)
            go(t, 248, 104)
            check(t.state["enemies"] and t.state["enemies"][0][1] == 4500 + 138 * 16 + 2,
                  "The rescue removed an existing guard before departure")
            fight(t)
        if tag == "capsule":
            go(t, 136, 240)
            go(t, 144, 184)
            check(not t.state["enemies"], "Replacement arrived before leaving 322")
            t.play("N10,A2,N60")
        if tag == "scout":
            check(xp(t) == before + 60, "Expected three scout defeats")
            cross(t, 144, 64, 152, quiet=True)
            check(t.state["player"][:2] == [144, 32], ("North bank", t.state["player"]))
        print(tag, "defeated", "XP", xp(t) - before, flush=True)
        save(t)
    data = read(directory / SLOT, EXTRAS[tag][1])
    check(set(events) <= set(data["progress"]["events"]), (tag, events, data["progress"]["events"]))
    if tag == "capsule":
        prior = read(profile, EXTRAS[tag][1])
        leader = prior["story"]["current"]
        change = data["story"]["chars"][leader]["rec"]["points"] - prior["story"]["chars"][leader]["rec"]["points"]
        check(change == 5, f"Expected one five-point capsule, got {change}")
        print("Capsule PASS +5 points once after two interactions", flush=True)
    with Trace(root / (tag + "-reload"), directory / SLOT, exe) as t:
        visit(t, tag)
        for point in points:
            go(t, *point)
        if tag == "capsule":
            check(t.state["enemies"] and t.state["enemies"][0][1] == 4500 + 322 * 16 + 1, "Wrong replacement")
            fight(t)
        else:
            check(not t.state["enemies"], "Cleared encounter returned")
        if tag == "scout":
            cross(t, 144, 64, 152, quiet=True)
            check(t.state["player"][:2] == [144, 32], "Scout barrier relocked on Continue")
        print(tag, "PASS receipts and reload", flush=True)


def menu(t, row, choice=0):
    t.play("E2,N5," + "D2,N5," * row + "R2,N5," * choice + "A2,N175")


def forest(t):
    t.play("N180")
    menu(t, 3, 1)
    check(t.state["area"] == [99, 48, 1], ("Gohan's house", t.state["area"]))
    for x, y, dest in ((220, 144, 120), (112, 388, 110), (344, 1004, 115), (0, 424, 116)):
        cross(t, x, y, dest, quiet=True)
    menu(t, 4, 3)
    check(t.state["current"] == 4, "Vegeta did not take over")
    cross(t, 72, 24, 125, quiet=True)


def caves(root, profile, exe, room):
    directory = root / f"region-{room}"
    with Trace(directory, profile, exe) as t:
        forest(t)
        if room == 23:
            for x, y, ax, ay in ((471,112,471,72), (120,144,160,144), (304,136,344,136)):
                if x == 120:
                    cross(t, 304, 64, 126, quiet=True)
                go(t, ax, ay, quiet=True)
                go(t, x, y)
                fight(t)
            targets = {(22, 0), (23, 0), (23, 1)}
        else:
            for x, y, dest in ((0, 96, 127), (200, 4, 129), (284, 4, 131)):
                cross(t, x, y, dest, quiet=True)
            menu(t, 4)
            check(t.state["current"] == 0, "Goku did not take over")
            cross(t, 432, 72, 134, quiet=True)
            for x, y, dest in {
                38: ((0, 256, 138), (136, 112, 141)),
                39: ((236, 4, 139), (144, 112, 142)),
                40: ((484, 256, 140), (144, 112, 143)),
            }[room]:
                cross(t, x, y, dest, quiet=True)

            def reenter():
                cross(t, 140, 284, room + 100, quiet=True)
                cross(t, 136 if room == 38 else 144, 112, room + 103, quiet=True)

            # Check both sides of the threshold. Three kills must reset
            # on exit. Four in one visit must replace the entire group.
            guards = [(104, 200), (192, 200), (192, 128), (164, 128), (104, 128)]
            first = xp(t)
            for x, y in guards[:-1]:
                go(t, x, y)
                fight(t)
                if xp(t) == first + 60:
                    break
            check(xp(t) == first + 60, (room, "expected three provisional guards", xp(t) - first))
            reenter()
            before = xp(t)
            for x, y in guards:
                go(t, x, y)
                fight(t)
            check(xp(t) == before + 80, (room, "missing guard after partial clear", xp(t)-before))
            go(t, 104, 112, quiet=True)
            go(t, 152, 112)
            check(not t.state["enemies"], (room, "same-visit replacement"))
            reenter()
            go(t, 104, 200)
            check(not t.state["enemies"], (room, "first guard returned after full clear"))
            go(t, 104, 112, quiet=True)
            # Room 39 used to send ordinary punches to the switch when
            # the last enemy pinned Goku over it. Stand on the switch
            # there. Exercise a flanking approach in the other rooms.
            if room == 39:
                go(t, 152, 112)
            else:
                t.play("R3,N3")
            check(t.state["enemies"] and t.state["enemies"][0][1] == 4500 + room * 16 + 4,
                  (room, "missing replacement after full clear"))
            fight(t)
            check(xp(t) == before + 100, (room, "expected four guards and one replacement", xp(t)-before))
            targets = {(room, i) for i in range(5)}
        observed = {}
        for r in t.rows():
            for _, ty, x, y, _ in r["enemies"]:
                key = divmod(ty-4500, 16)
                if key in targets:
                    observed.setdefault(key, (x, y))
        check(observed.keys() == targets, (room, observed))
        if room != 23:
            check(list(observed)[-1] == (room, 4), "Replacement spawned early")
            if room == 39:
                check(any(r["area"] == [99, 142, 1] and r["state"] == "Punch" and r["press"] & 1
                          and r["enemies"] and r["enemies"][0][1] == 4500 + 39 * 16 + 4
                          and max(abs(r["player"][0] - 144), abs(r["player"][1] - 104)) <= 10
                          for r in t.rows()), "No punch over the switch")
            save(t)
        print("Region PASS", room, "first positions", observed, flush=True)
    if room != 23:
        receipts = read(directory / SLOT, "ii.area.061")["progress"]["events"]
        check(all(f"ii.patrol.{room}.{n}" in receipts for n in range(4)), "Missing guard receipt")


def jungle(root, tag, profile, exe):
    early = tag == "dino"
    sites = {
        103: [(768, 272), (792, 296)],
        104: [(128, 40), (152, 40)],
        106: [(48, 288), (72, 304)],
    }
    if early:
        # The middle of three 100 -> 102 lanes is the one connected
        # to the southern door. The other two land on different banks.
        route = [(492, 160, 204), (400, 96, 201), (388, 492, 203),
                 (472, 620, 205), (888, 540, 206), (488, 980, 207), (372, 400, 209)]
    else:
        route = [(112, 492, 209), (0, 400, 207), (72, 4, 206)]
    with Trace(root / tag, profile, exe) as t:
        t.play("N180")
        if not early:
            t.play("E2,N5," + "D2,N5," * 3 + "L2,N5," * 5 + "A2,N175")
            check(t.state["area"] == [99, 60, 1], ("Valley pad", t.state["area"]))
        for x, y, dest in route:
            cross(t, x, y, dest, quiet=True)
            room = dest - 103
            if room not in sites:
                continue
            approach, target = sites[room]
            go(t, *approach, quiet=True)
            go(t, *target)
            check(bool(t.state["enemies"]) == early, (tag, room, t.state["enemies"]))
            if early:
                check((t.state["enemies"][0][1] - 4500) // 16 == room, "Unexpected patrol type")
            start = xp(t)
            fight(t)
            check((xp(t) > start) == early, (tag, room, "unexpected reward"))
            print("Dino valley PASS", tag, room, "XP", xp(t) - start, flush=True)


def earn(profile, log, out, exe, cases):
    for tag in dict.fromkeys(cases):
        key = {"south": "ii.evacuate", "cave": "ii.ball.1", "dino": "ii.jungle", "meal": "ii.meal"}.get(tag)
        if key is None:
            key = EXTRAS[tag][0]
        match = re.search(r"step \d+ " + re.escape(key) + r" room .*? frame (\d+)", log)
        check(match, "Missing story step " + key)
        path = out / (tag + ".txt")
        path.write_text(prefix(profile / "second.txt", int(match[1])) + ",N60," + SAVE + ",N120", encoding="ascii")
        capture(exe, out / tag, path, profile / SLOT)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Existing earned pads or a private full Legacy II run")
    parser.add_argument("--log", type=Path, help="Step log matching the private full run")
    parser.add_argument("--exe", type=Path)
    names = ["south", *EXTRAS, "cave", "dino", "meal"]
    parser.add_argument("--cases", nargs="+", choices=names, default=names)
    parser.add_argument("--regions", nargs="+", type=int, choices=[23, 38, 39, 40], default=[23, 38, 39, 40])
    args = parser.parse_args()
    os.environ.pop("WF_MUSEUM_PILOT", None)
    os.environ.pop("WF_LEGACY_TEST_CONTENT", None)
    os.environ.pop("WF_R4_PIXELS", None)
    os.environ["WF_MUSEUM"] = "1"
    folder = ROOT / "checks" / "r5" / ("fields-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    folder.mkdir(parents=True)
    print(folder, flush=True)
    pads = private(args.input)
    binary = (args.exe or test_binary()).resolve(strict=True)
    if args.log:
        earn(pads, private(args.log).read_text(encoding="utf8"), folder, binary, args.cases)
        pads = folder
    for case in args.cases:
        source = pads / case / SLOT
        if case == "south":
            for remaining in (1, 6):
                drones(folder / "proof", source, binary, remaining)
        elif case == "cave":
            for region in args.regions:
                caves(folder / "proof", source, binary, region)
        elif case in ("dino", "meal"):
            jungle(folder / "proof", case, source, binary)
        else:
            extra(folder / "proof", case, source, binary)
