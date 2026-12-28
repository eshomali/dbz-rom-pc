"""Play III04 and III07 from an earned 8-1 pad save using controller input only."""
import argparse
import json
from pathlib import Path
import tempfile

from campaign import ROOT, check
import earth
from replay_trace import Trace, test_binary
from tournament import chase, free, until


def settle(t):
    until(t, "control after interaction", free, 2000,
          lambda r: "A,N4" if r["running"] or r["menu"] else "N4")


def walk(t, x, y):
    earth.walk(t, x, y, live=True)


def flight(t, x, y, width, height):
    t.play("U2,N2,A2,N50")
    earth.fly(t, x, y, width, height)


def current(t):
    return tuple(t.state["area"][:2])


def cross(t, destination, direction, approach=None):
    if approach:
        earth.walk(t, *approach, limit=1800)
    until(t, "training exit", lambda r: current(t) == destination, 130, direction)
    until(t, "training arrival", free, 300, "N4")


def close_distance(t, cells):
    # Follow the live mask around trees. Re-evaluate targeting every six
    # tiles because a nearby opponent can move across the route.
    r = t.state
    x, y = r["player"][:2]
    _, _, u, v, _ = min(r["enemies"], key=lambda e: abs(x - e[2]) + abs(y - e[3]))
    if cells is None:
        cells = earth.live_tiles(t)
    for a, b in earth.route(cells, x, y, u, v)[:6]:
        if not free(t.state) or not t.state["enemies"]:
            break
        x, y = t.state["player"][:2]
        dx, dy = a-x, b-y
        if max(abs(x-u), abs(y-v)) <= 25:
            break
        if max(abs(dx), abs(dy)) < 2:
            continue
        keys = earth.keys(dx if abs(dx) > 1 else 0, dy if abs(dy) > 1 else 0)
        t.play(keys + str(min(7, max(1, int(max(abs(dx), abs(dy)) / 1.6)))))
    return cells


def clear_room(t):
    room = current(t)
    types, award = {
        (2, 9): ([15, 15], 140),
        (8, 3): ([68]*4, 4900),
        (8, 6): ([68]*4, 4900),
        (8, 7): ([68, 68, 69, 69], 5780),
    }[room]
    leader = 0 if room == (2, 9) else 4
    check(t.state["current"] == leader, "Unexpected active trainee")
    check(sorted(e[1] for e in t.state["enemies"]) == types, f"Missing opponents at {room}")
    xp = t.state["player"][7]
    deadline = t.state["frame"] + 5800
    stuck = 0
    cells = None
    while not free(t.state) or t.state["enemies"]:
        r = t.state
        check(current(t) == room and r["frame"] < deadline and not r["menu"]
              and r["player"] and r["player"][2] > 0, f"Interrupted fight at {room}")
        if room != (2, 9) and free(r):
            x, y = r["player"][:2]
            foe = min(r["enemies"], key=lambda e: abs(x - e[2]) + abs(y - e[3]))
            if max(abs(x - foe[2]), abs(y - foe[3])) > 54 or stuck >= 5:
                cells = close_distance(t, cells)
                stuck = 0
        before = t.state["player"][:2]
        t.play(chase(t.state))
        stuck = stuck + 1 if t.state["player"] and t.state["player"][:2] == before else 0
    t.play("N30")
    until(t, "recover after combat", free, 500, "N4")
    check(current(t) == room and t.state["current"] == leader and t.state["player"][7] == xp + award,
          f"Incorrect XP for a clear at {room}")


def goku(t):
    until(t, "load Southwest Forest", free, 400)
    check(current(t) == (8, 1) and t.state["current"] == 0 and 162 not in t.state["story_flags"]
          and t.state["player"][6:] == [65, 23279], "Expected earned 8-1 Goku save")
    walk(t, 280, 266)
    flight(t, 2632, 1465, 80, 71)
    walk(t, 248, 440)
    earth.transition(t, 2, 9, "D")
    for i in range(79):
        if i:
            cross(t, (2, 10), "R", (448, 220))
            cross(t, (2, 9), "L")
        check(t.state["player"][6] < 70, "Goku reached the threshold early")
        clear_room(t)
    check(t.state["player"][6:] == [70, 34339], "Goku missed level 70")
    walk(t, 248, 32)
    earth.transition(t, 2, 8, "U")
    walk(t, 176, 380)
    flight(t, 849, 1785, 31, 23)
    walk(t, 280, 24)
    earth.transition(t, 8, 2, "U")
    walk(t, 104, 56)
    t.play("U2,N2,A2,N80")
    settle(t)
    check(162 in t.state["story_flags"], "III04 failed to open")
    earth.transition(t, 8, 3, "U")
    crossed = t.state["frame"]
    earth.transition(t, 8, 2, "D")
    walk(t, 112, 360)
    earth.transition(t, 8, 1, "D")
    walk(t, 148, 186)
    return crossed


def enter_forest(t):
    walk(t, 280, 24)
    earth.transition(t, 8, 2, "U")
    check(162 in t.state["story_flags"], "III04 did not persist")
    walk(t, 104, 32)
    earth.transition(t, 8, 3, "U")


def vegeta(t):
    t.play("U2,N2,A3,N40,D3,N12,A3,N80,R3,N20,R3,N20,A3,N60")
    settle(t)
    check(t.state["current"] == 4 and t.state["player"][6:] == [75, 55825],
          "Unexpected Vegeta at the party pad")
    check(t.send("details")["record"]["points"] == 66, "Unexpected stat budget")
    t.play("N6,S3,N72,A3,N40," + "R3,N11,"*45 + "D3,N20,D3,N20," + "R3,N11,"*27 + "A3,N25,B3,N80")
    rec = t.send("details")["record"]
    check((rec["str_"], rec["end"], rec["points"]) == (85, 60, 0), "Stat allocation changed")
    enter_forest(t)
    prefix = None
    for i in range(435):
        if i % 2:
            cross(t, (8, 6), "U", (88, 24))
        elif i:
            cross(t, (8, 3), "D", (72, 364))
        check(t.state["player"][6] < 120, "Vegeta reached the threshold early")
        clear_room(t)
        if i == 430:
            check(t.state["player"][6:] == [119, 2167725], "Unexpected refusal branch point")
            prefix = ",".join(t.buttons)
    check(t.state["player"][6:] == [120, 2187325], "Vegeta missed level 120")
    return prefix


def spur(t):
    cross(t, (8, 6), "U", (88, 24))
    clear_room(t)
    visit(t)


def visit(t):
    walk(t, 104, 24)
    earth.transition(t, 8, 7, "U")
    clear_room(t)


def barrier(t, opened):
    check(current(t) == (8, 7) and t.state["current"] == 4, "Not at Vegeta's gate")
    check((187 in t.state["story_flags"]) == opened, "Temporary gate flag mismatch")
    check(t.send("details")["walk"][8][56:60] == ("1111" if opened else "0000"),
          "Temporary gate collision mismatch")


def gate(t, allowed):
    barrier(t, False)
    walk(t, 452, 72)
    check((t.state["player"][6] >= 120) == allowed, "Unexpected Vegeta level")
    t.play("U3,N3,A2,N85")
    settle(t)
    check(t.state["last"][1] == "inline_0x0807B580", "Wrong interaction near III07")
    barrier(t, allowed)
    if allowed:
        earth.transition(t, 8, 8, "U")
    else:
        y = t.state["player"][1]
        t.play("U16")
        check(t.state["player"][1] == y and y >= 72, "Passed through a closed wall")


def return_to_pad(t):
    # The wall closes behind the player. Open it from the far side, then
    # descend to the original 8-1 save pad by ordinary field movement.
    earth.transition(t, 8, 7, "D")
    barrier(t, False)
    t.play("D18")
    check(t.state["player"][1] == 56, "Return was not blocked at the upper edge")
    t.play("N3,A2,N85")
    settle(t)
    barrier(t, True)
    t.play("D32")
    clear_room(t)
    walk(t, 272, 200)
    earth.transition(t, 8, 6, "D")
    clear_room(t)
    walk(t, 72, 364)
    earth.transition(t, 8, 3, "D")
    clear_room(t)
    walk(t, 432, 520)
    earth.transition(t, 8, 2, "D")
    walk(t, 112, 360)
    earth.transition(t, 8, 1, "D")
    walk(t, 148, 186)
    t.play("U2,N2,A3,N40")
    settle(t)
    t.play("N60")
    check(t.state["player"][6:] == [120, 2213585] and 187 not in t.state["story_flags"],
          "Unexpected Vegeta return state")


def recover(t, prefix):
    # Replay exactly the inputs through clear 431. Take the first north
    # exit earlier, without modifying any level, position or prior result.
    t.play(prefix)
    check(t.state["player"][6:] == [119, 2167725], "Replay diverged before the fork")
    spur(t)
    check(t.state["player"][6:] == [119, 2178405], "Not one level short at III07")
    gate(t, False)
    denied = t.state["frame"]
    walk(t, 272, 200)
    earth.transition(t, 8, 6, "D")
    clear_room(t)
    visit(t)
    check(t.state["player"][6:] == [120, 2189085], "Missing recovery XP")
    gate(t, True)
    return denied


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pad", type=Path, help="Unedited Southwest Forest save with Goku at 23,279 XP")
    parser.add_argument("--exe", type=Path, help="Native test binary with Story observer")
    args = parser.parse_args()
    binary = args.exe or test_binary()
    source = args.pad.resolve(strict=True)
    original = source.read_bytes()
    out = Path(tempfile.mkdtemp(dir=ROOT / "checks", prefix="forest-training-"))
    print("Private controller traces", out, flush=True)
    with Trace(out / "route", source, binary) as t:
        crossed = goku(t)
        print("PASS III04", crossed, flush=True)
        prefix = vegeta(t)
        spur(t)
        check(t.state["player"][6:] == [120, 2198005], "Unexpected XP on approach")
        gate(t, True)
        north = t.state["frame"]
        return_to_pad(t)
        saved = t.state["frame"]
        slot = t.directory / "saves/legacy-one/slot1.sav"
    print("PASS III07 and return", north, saved, flush=True)
    with Trace(out / "reload", slot, binary) as t:
        until(t, "resume after save", free, 400)
        check(current(t) == (8, 1) and t.state["current"] == 4
              and t.state["player"][6:] == [120, 2213585] and 187 not in t.state["story_flags"],
              "Resume lost progression or kept a temporary opening")
        enter_forest(t)
        clear_room(t)
        spur(t)
        gate(t, True)
        reload_frame = t.state["frame"]
    print("PASS reload and reopening", reload_frame, flush=True)
    with Trace(out / "recovery", source, binary) as t:
        denied = recover(t, prefix)
        recovered = t.state["frame"]
    print("PASS III07 denial and recovery", denied, recovered, flush=True)
    check(source.read_bytes() == original, "Source save changed")
    report = dict(iii04_crossing=crossed, iii07_crossing=north, return_save=saved,
                  reload_crossing=reload_frame, refusal=denied, recovery_crossing=recovered)
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
