"""Earn the children's levels from the postgame 20-1 pad and cross the village wall."""
import argparse
from pathlib import Path
import tempfile

from campaign import ROOT, check
from earth import fly, walk
from field_fusion import dance
from legacy_one import read
from replay_trace import Trace, test_binary
from tournament import chase, free, until

START = [[126, 3_165_175], [111, 1_342_895]]
TARGET = [[145, 7_567_325], [135, 4_812_825]]
XP = 51_790


def gates(r):
    bits = set(r["story_flags"])
    prior = {128, 149, 162, 163, 165, 166, 167, 169, 170, 175, 176, 178, 183, 185, 186}
    check(prior <= bits, f"Missing prior gate or credits {prior - bits}")
    check(not bits.intersection({164, 168, 171, 177, 179, 180, 408}), "Unexpected wall change")


def checkpoint(r, leader, expected):
    check(free(r) and r["area"] == [20, 1, 1] and r["current"] == leader, "Wrong pad or leader")
    actual = [row[3:] for row in r["party"][2:4]]
    check(actual == expected, f"Expected {expected}, saw {actual}")
    gates(r)


def settle(t):
    until(t, "regain control", free, 1000, lambda r: "A,N3" if r["running"] or r["menu"] else "N4")


def cross(t, room):
    x, y, direction = (64, 20, "U") if room == 2 else (68, 452, "D")
    walk(t, x, y, live=True, stop_event=True)
    if t.state["area"][1] != room:
        t.play(direction + "39")
    settle(t)
    t.play("N22")
    check(t.state["area"] == [20, room, 1], f"Missed exit into 20-{room}")
    gates(t.state)


def allocate(t, fraction):
    points = t.send("details")["record"]["points"]
    if points:
        defense = int(points * fraction)
        keys = "S3,N45,A2,N20," + "R2,N4," * (points - defense)
        if defense:
            keys += "D2,N5,D2,N5," + "R2,N4," * defense
        t.play(keys + "A2,N45,S3,N50")
        check(free(t.state), "Stat allocation did not close")


def defeated(r):
    # Enemy slot 2 is the first fighter at the south entrance.
    return not any(e[0] == 2 for e in r["enemies"])


def train(t, leader, wins):
    # Switch characters on the pad, then favor Endurance as levels arrive.
    moves = leader - t.state["current"]
    t.play("U2,N4,A3,N40,D3,N12,A3,N80," + "R3,N20," * moves + "A3,N62")
    settle(t)
    check(t.state["current"] == leader, "Party switch failed")
    allocate(t, .85)
    for i in range(wins):
        if i % 8 == 7:
            allocate(t, .75)
        before = t.state["player"][7]
        cross(t, 2)
        check(not defeated(t.state), "Entrance enemy missing")
        until(t, "defeat entrance enemy", defeated, 1200, chase)
        settle(t)
        t.play("N12")
        check(t.state["player"][7] == before + XP, f"Unexpected XP on win {i + 1}")
        cross(t, 1)
        check(t.state["current"] == leader and t.state["player"][7] == before + XP,
              f"Lost fighter or XP on return {i + 1}")
    allocate(t, .70)
    walk(t, 232, 220, live=True)
    t.play("U2,N4,A3,N40,A3,N80,A2,N70")
    check(t.state["last"][1] == "s011", "Pad save did not run")


def village(t):
    """Use the saved XP in a real field dance, then fly to III22 before expiry."""
    def approach(x, y):
        walk(t, x, y, live=True, stop_event=True)

    def takeoff(x, y):
        approach(x, y)
        t.play("U2,N3,A2,N60")
        settle(t)
        check(t.state["area"][:2] == [0, 50], "Missed flight pad")

    takeoff(152, 224)
    t.play("B42")
    fly(t, 849, 1785, 31, 23)
    t.play("N25")
    check(t.state["area"][:2] == [8, 1], "Missed forest landing")
    approach(280, 20)
    t.play("U39")
    settle(t)
    t.play("N22")
    check(t.state["area"][:2] == [8, 2], "Missing combat area")
    dance(t, True)
    check(t.state["player"][6:] == [140, 6_190_075], "Wrong combined level")
    approach(112, 372)
    t.play("D39")
    settle(t)
    t.play("N22")
    takeoff(280, 264)
    fly(t, 2161, 857, 71, 71)
    t.play("N25")
    check(t.state["area"][:2] == [15, 1], "Missed village landing")
    gates(t.state)
    approach(272, 156)
    r = t.play("U25,N4")
    check(r["current"] == 5 and 128 <= r["player"][1] <= 129, "Unblocked approach")
    t.play("A3,N57")
    settle(t)
    check(179 in t.state["story_flags"] and 180 not in t.state["story_flags"], "Wrong village stage")
    t.play("U90")
    settle(t)
    check(t.state["current"] == 5 and t.state["area"] == [15, 2, 1], "Did not cross III22 as Gotenks")
    print("PASS village", t.state["frame"], "frames", t.state["player"][6:])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slot", type=Path)
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    binary = args.exe or test_binary()
    (ROOT / "checks").mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="wasteland-", dir=ROOT / "checks"))
    print("Training traces", out, flush=True)
    source = args.slot
    original = source.read_bytes()
    expected, active = START.copy(), 0
    for name, leader, wins in (("goten", 2, 85), ("trunks", 3, 67), ("continue", 3, 0)):
        read(source, "iii.field.20.1.1")
        with Trace(out / name, source, binary) as t:
            until(t, "continue from pad", free, 400)
            t.play("N50")
            checkpoint(t.state, active, expected)
            if not wins:
                village(t)
                break
            train(t, leader, wins)
            expected[leader - 2] = TARGET[leader - 2]
            active = leader
            checkpoint(t.state, active, expected)
            source = t.directory / "saves/legacy-one/slot1.sav"
            check(source.is_file(), "Missing manual save")
            print(name, wins, "wins", t.state["frame"], "frames", expected, flush=True)
    check(args.slot.read_bytes() == original, "Source save changed")
    print("PASS fresh Continue", source)


if __name__ == "__main__":
    main()
