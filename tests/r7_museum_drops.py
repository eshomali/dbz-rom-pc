"""Leave an exhibit on the floor, recover it on a rematch and check for duplicates."""
import argparse
import json
import os
from pathlib import Path
import tempfile

from campaign import ROOT, check
from earth import walk
from r4_replay import digest, private
from r5_ledger_play import segment
from r6_drops import train
from replay_trace import Trace, test_binary
from tournament import chase, free, until
from tools.audit.r4_natural import ORIGIN, ROUTES


def approach(t, x, y, tol=3):
    walk(t, x, y, tolerance=tol, live=True, stop_event=True)


def floor(t, room, item, owned, dropped):
    r = t.send("details")
    seen = [p for p in r["pickups"] if p[0].get("Supply") == item or p[0].get("MapItem", {}).get("item") == item]
    check(r["area"][:2] == room and r["supplies"][item] == owned and len(seen) == dropped,
          f"Wrong room, inventory or floor count for {item}")
    return r


def desert(t, src):
    def prop(owned):
        r = floor(t, [11, 9], 69, owned, 1 - owned)
        script = "inline_0x08082854" if owned else "inline_0x08082A05"
        check(r["last"][1] == script and r["current"] == 2, "Wrong prop or character")
        return r["last"][0]

    def go_back(leave, owned=0):
        t.play(leave)
        floor(t, [11, 10], 69, owned, 0)
        t.play("L73,N35")
        floor(t, [11, 9], 69, owned, 0)
        approach(t, 144, 273)
        t.play("U2,N8,B4,N28,B4,N29,B4,N67")
        return prop(owned)

    t.play(segment(src, 0, 44930))
    first = prop(0)
    second = go_back("N40,R290,N68")
    t.play("N38,U73,N40")
    floor(t, [11, 9], 69, 0, 1)
    third = go_back("D73,R290,N68")
    approach(t, 137, 167, 4)
    t.play("A2,N68")
    floor(t, [11, 9], 69, 1, 0)
    approach(t, 146, 273)
    approach(t, 450, 273)
    return_frame = go_back("R65,N68", 1)
    t.play("N38")
    floor(t, [11, 9], 69, 1, 0)
    check(first < second < third < return_frame and free(t.state), "Missing desert visit")
    return dict(frames=t.state["frame"], callbacks=[first, second, third], revisit=return_frame)


def castle(t, src):
    def defeated(owned):
        r = floor(t, [10, 31], 82, owned, 1 - owned)
        check(r["last"][1] == "inline_0x080819E4" and not r["enemies"], "Missing Pilaf encounter clear")
        return r["last"][0]

    def rematch(leave, owned):
        t.play(leave)
        floor(t, [10, 30], 82, owned, 0)
        t.play("U45,N45")
        r = floor(t, [10, 31], 82, owned, 0)
        check([e[1] for e in r["enemies"] if e[4] > 0] == [94, 94], "Missing guardians")
        until(t, "guardians", lambda state: not state["enemies"] and free(state), 4000, chase)
        t.play("N80")
        return defeated(owned)

    t.play(segment(src, 0, 7020))
    first = defeated(0)
    second = rematch("R12,D96,N55", 0)
    approach(t, 47, 176, 4)
    t.play("A2,N60")
    check(t.state["last"][1] == "s367", "Expected pickup event")
    until(t, "pickup dialogue", free, 6000, "A,N4")
    floor(t, [10, 31], 82, 1, 0)
    approach(t, 192, 290)
    third = rematch("D47,N50", 1)
    check(first < second < third and free(t.state), "Missing repeat clear")
    return dict(frames=t.state["frame"], callbacks=[first, second, third])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path, help="Private R4 first/museum directory")
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    binary = args.exe or test_binary()
    src = private(args.recording)
    seed = private(src / "start.sav")
    check(digest(seed) == ORIGIN and digest(private(src / "buttons.txt")) == ROUTES["museum"][1],
          "Use the original earned recording")
    for flag in ("WF_MUSEUM_PILOT", "WF_R4_PIXELS", "WF_R5_IMPACTS"):
        os.environ.pop(flag, None)
    os.environ["WF_MUSEUM"] = "1"
    root = ROOT / "checks/r7/museum"
    root.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=root))
    print("Private traces", out, flush=True)
    report = dict(executable=digest(binary), origin=ORIGIN)
    for case in (castle, desert, train):
        with Trace(out / case.__name__, seed, binary) as t:
            result = case(t, src)
        report[case.__name__] = dict(result, trace=digest(t.directory / "trace.jsonl"))
        print("PASS", case.__name__, result, flush=True)
    check(digest(seed) == ORIGIN, "Changed source")
    (out / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="ascii")


if __name__ == "__main__":
    main()
