"""Earn the first five Dragon Ball search gates from the West City story pad."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import tempfile

from campaign import ROOT, check
from earth import fly, transition, walk
from legacy_one import read
from replay_trace import Trace, test_binary
from tournament import event, fight, free, move, until
from tournament_verify import compare

# Flight rectangles, takeoff pads, and approach coordinates at the door.
AIRSHIP = 12
SITES = {
    8: (9, (3145, 2001, 95, 79), (48, 240), (232, 160), 165),
    9: (10, (2289, 1561, 31, 23), (96, 80), (256, 72), 166),
    12: (11, (1505, 985, 143, 159), (232, 272), (232, 192), 169),
    15: (13, (721, 809, 143, 135), (88, 248), (112, 88), 187),
    18: (14, (2177, 1201, 31, 23), (152, 216), (232, 80), 175),
}
PADS = {site[0]: site[2] for site in SITES.values()}
PADS.update({4: (413, 359), AIRSHIP: (40, 120)})
RECEIPTS = {165, 166, 169, 175}


def step(t, x, y):
    walk(t, x, y, live=True, stop_event=True)
    check(not t.state["running"], f"Unexpected event {t.state['nodes']} approaching {x}, {y}")


def flight(t, target):
    source = t.state["area"][0]
    step(t, *PADS[source])
    t.play("U2,N2,A2,N12")
    until(t, "reach world map", lambda r: r["area"][:2] == [0, 50] and free(r), 2000, "A,N4")
    if source == AIRSHIP:
        # Gain altitude before thrust or Goten/Trunks can land straight back on the ship.
        t.play("B42")
    if target == "airship":
        world, rect = AIRSHIP, (1929, 401, 95, 79)
    else:
        world, rect = SITES[target][:2]
    fly(t, *rect)
    check(t.state["area"][:2] == [world, 1], f"Wrong destination {t.state['area']}")


def interact(t, stage, opening):
    flight(t, stage)
    _, _, _, (x, y), flag = SITES[stage]
    step(t, x, y + 11)
    t.play("U17")
    r = t.state
    check(r["current"] == (2 if stage in (12, 15) else 3)
          and r["player"][1] in (y, y+1) and flag not in r["story_flags"],
          f"Unexpected approach to III{stage:02}")
    event(t, 518 if flag == 187 else 517, "A,N4")
    until(t, "finish interaction", free, 1200, "A,N4")
    t.play("U31")
    check((flag in t.state["story_flags"]) == opening, "Wrong gate state")
    if opening:
        check(t.state["player"][1] < y - 10, "Failed to walk past open gate")
    else:
        check(t.state["player"][1] >= y, "Under-level crossing")


def switch(t, x, y, direction, fighter):
    step(t, x, y)
    t.play("A,N32,D2,N8,A2,N25")
    check(t.state["menu"] == "CharSelect", "Missing character menu")
    t.play(direction + "2,N10,A2,N40")
    check(t.state["current"] == fighter and free(t.state), "Wrong leader")


def train(t, count):
    flight(t, "airship")
    for i in range(count):
        check(t.state["player"][6] < 80, "Unexpected early level 80")
        transition(t, 12, 2, "R")
        old = t.state["player"][7]
        check(len(t.state["enemies"]) == 1 and t.state["enemies"][0][1] == 17, "Missing cyborg")
        fight(t)
        check(t.state["player"][7] == old + 2950, f"XP mismatch on fight {i+1}")
        move(t, 1, 122)
        transition(t, 12, 1, "L")
    check(t.state["player"][6] == 80, "Training did not reach level 80")


def return_forest(t):
    transition(t, 13, 2, "U")
    transition(t, 13, 1, "D")
    t.play("D82")
    check(187 not in t.state["story_flags"] and t.state["player"][1] < 80,
          "Temporary wall failed to close")
    event(t, 518, "A,N4")
    until(t, "open III15 from the north", free, 1200, "A,N4")
    t.play("D45")
    check(187 in t.state["story_flags"] and t.state["player"][1] > 88, "No reverse crossing")


def revisit(t, stage):
    flight(t, stage)
    _, _, _, (x, y), flag = SITES[stage]
    check(flag in t.state["story_flags"] and 187 not in t.state["story_flags"], "Wrong visit flags")
    step(t, x, y + 16)
    t.play("U34")
    check(t.state["player"][1] < y - 10 and free(t.state), f"Lost III{stage:02}")


def route(t):
    until(t, "resume in West City", free, 180)
    check(t.state["area"][:2] == [4, 1] and {76, 77} <= set(t.state["story_flags"])
          and not (RECEIPTS | {119, 128, 149, 187}) & set(t.state["story_flags"]),
          "Expected the start of the Dragon Ball search")
    for gate in (8, 9, 18):
        interact(t, gate, False)
    switch(t, 96, 232, "L", 2)
    for gate in (12, 15):
        interact(t, gate, False)
    train(t, 13)
    for gate in (12, 15):
        interact(t, gate, True)
    return_forest(t)
    revisit(t, 12)
    flight(t, 15)
    check(187 not in t.state["story_flags"], "Temporary receipt survived another visit")
    switch(t, 196, 230, "R", 3)
    train(t, 24)
    for gate in (8, 9, 18):
        interact(t, gate, True)
    transition(t, 14, 2, "U")
    transition(t, 14, 1, "D")
    check(175 in t.state["story_flags"], "Lost pyramid flag")
    revisit(t, 9)
    revisit(t, 8)
    step(t, 68, 172)
    t.play("A,N32,A2,N25")
    check(t.state["menu"] == "Save", "Expected save menu")
    until(t, "save in Thieves Den", free, 600, "A,N4")


def inspect(t):
    events, gains = [], Counter()
    previous = {2: 55825, 3: 23710}
    for r in t.rows():
        flags = set(r["story_flags"])
        check(not flags & {107, 109, 112, 113, 114, 115, 116, 117, 118, 119, 128, 149},
              f"Crossed a story boundary at {r['frame']}")
        actor = r["current"]
        level, xp = r["party"][actor][3:]
        if xp != previous[actor]:
            check(r["area"][:2] == [12, 2] and xp - previous[actor] == 2950, "Unexpected XP")
            previous[actor] = xp
            gains[actor] += 1
        if [517, 0] in r["nodes"] or [518, 0] in r["nodes"]:
            events.append([r["frame"], r["area"][0], actor, level, xp])
    denied = [[world, 3, 65, 23710] for world in (9, 10, 14)] + [[world, 2, 75, 55825] for world in (11, 13)]
    opened = [[world, 2, 80, 94175] for world in (11, 13, 13)] + [[world, 3, 80, 94510] for world in (9, 10, 14)]
    check([e[1:] for e in events] == denied + opened, f"Unexpected checks {events}")
    check(gains == {2: 13, 3: 24} and RECEIPTS <= flags and 187 not in flags, "Wrong final progress")
    return dict(frames=r["frame"], attempts=events, wins=dict(gains))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("west_city_save", type=Path, help="Unedited West City pad after receiving the radar")
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    source = args.west_city_save.resolve(strict=True)
    original = source.read_bytes()
    read(source, "iii.field.4.1.1")
    binary = args.exe or test_binary()
    out = Path(tempfile.mkdtemp(dir=ROOT / "checks", prefix="earth-search-"))
    print("Private traces", out, flush=True)
    with Trace(out / "first", source, binary) as first:
        route(first)
    report = inspect(first)
    print("PASS search", report, flush=True)
    slot = first.directory / "saves/legacy-one/slot1.sav"
    read(slot, "iii.field.9.1.1")
    with Trace(out / "continued", slot, binary) as resumed:
        until(resumed, "resume at Thieves Den", free, 180)
        check(RECEIPTS <= set(resumed.state["story_flags"]) and 187 not in resumed.state["story_flags"]
              and resumed.state["party"][2][3:] == [80, 94175]
              and resumed.state["party"][3][3:] == [80, 94510], "Lost progress after loading")
        step(resumed, 232, 176)
        resumed.play("U34")
        check(resumed.state["player"][1] < 150, "Could not cross III08 after loading")
    with Trace(out / "repeat", source, binary) as repeat:
        repeat.play(",".join(first.buttons))
    compare(first.rows(), repeat.rows())
    check(slot.read_bytes() == (repeat.directory / "saves/legacy-one/slot1.sav").read_bytes(),
          "Cold replay save mismatch")
    check(original == source.read_bytes(), "Source save changed")
    report.update(exe_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
                  save_sha256=hashlib.sha256(original).hexdigest(), repeat=repeat.state["frame"],
                  continued=resumed.state["frame"])
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print("PASS cold replay and Continue", out / "results.json")


if __name__ == "__main__":
    main()
