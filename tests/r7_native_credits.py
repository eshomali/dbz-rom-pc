"""Earn the credits before starting the entire museum run, then reload both galleries."""
import argparse
import json
import os
from pathlib import Path
import tempfile

from campaign import ROOT, check
from earth import fly, transition, walk
from r6_continuous import play
from r7_journal import seed as seed_profile
from r4_replay import digest, private
from r5_ledger_play import segment
from r5_native import SLOT
from r7_museum import BAG, followups, lessons
from r7_native import finish, turn
from replay_trace import Trace, test_binary
from tournament import until
from tools.audit.r4_natural import DISPLAYS, ORIGIN, ROUTES, collection


def celebrate(t, museum):
    t.play(segment(museum, 0, 288))
    fly(t, 1193, 1113, 119, 183)
    turn(t, 152, 584, "U2,N4,A3,N40,A3,N62")
    finish(t)
    t.play("N40")
    for x, y, room, direction in [(840, 360, 20, "R"), (232, 112, 21, "U")]:
        walk(t, x, y, live=True, stop_event=True)
        transition(t, 4, room, direction, 600)
        t.play("N20")
    walk(t, 112, 78, live=True, stop_event=True)
    check([190, 1] in t.state["nodes"], "No invitation to the ending")
    until(t, "credits and title", lambda r: r["menu"] == "Title", 125000,
          lambda r: "N60" if r["menu"] == "Credits" else "A,N3")


def return_to_pyramid(t):
    t.play("N120,A2,N40,D2,N11,A2,N42,R2,N10,R2,N10,A2,N75")
    check(t.state["current"] == 2, "Could not switch to Goten")
    turn(t, 417, 363, "A2,N50")
    fly(t, 2137, 1161, 111, 95)
    turn(t, 97, 227, "A2,N40,A2,N142,A1,N4,A1,N94")
    check(t.state["area"][:2] == [14, 1], "No return to the pyramid")


def credited(folder, room, empty=True):
    path = folder / SLOT
    data = json.loads(path.read_bytes())
    check("iii.credits" in data["progress"]["events"] and data["room"] == room
          and data["chapter"] == "III  Epilogue", "Not a genuine post-credit slot")
    if empty:
        check(not any(data["story"]["supplies"][BAG]), "Already holding an exhibit")
    print("PASS", folder.name, room, digest(path), flush=True)
    return path


def replay_release(out, origin):
    # Only the first save comes from the observer. Each subsequent cold
    # Continue must load the preceding release save in the same profile.
    folder = out / "release"
    live = seed_profile(folder, origin)
    frames = {}
    for name in ("ending", "return", "collection"):
        buttons = (out / name / "buttons.txt").read_text("ascii").strip()
        frames[name] = play(folder, name, buttons)
        check(digest(live) == digest(out / name / SLOT), f"Release differs at {name}")
        print("PASS release", name, frames[name], digest(live), flush=True)
    return frames


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recordings", type=Path, help="Private R4 first directory with all five runs")
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--release", action="store_true", help="Reproduce the three saves on the installed build")
    args = parser.parse_args()
    binary = args.exe or test_binary()
    recordings = {name: private(args.recordings / name) for name in ROUTES}
    museum = recordings["museum"]
    seed = private(museum / "start.sav")
    check(digest(seed) == ORIGIN and "iii.credits" not in json.loads(seed.read_bytes())["progress"]["events"],
          "Use the earned pre-collection slot")
    for name, folder in recordings.items():
        check(digest(private(folder / "buttons.txt")) == ROUTES[name][1], "Wrong " + name + " controls")
    for flag in ("WF_MUSEUM_PILOT", "WF_R4_PIXELS", "WF_R5_IMPACTS", "WF_LEGACY_TEST_CONTENT", "WF_R6_DIALOG"):
        os.environ.pop(flag, None)
    os.environ["WF_MUSEUM"] = "1"
    root = ROOT / "checks/r7/native"
    root.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=root))
    print("Private traces", out, flush=True)
    result = dict(executable=digest(binary), origin=ORIGIN)

    with Trace(out / "ending", seed, binary) as t:
        celebrate(t, museum)
    start = credited(t.directory, "iii.field.4.1.1")
    result["ending"] = dict(frames=t.state["frame"], slot=digest(start))
    with Trace(out / "return", start, binary) as t:
        return_to_pyramid(t)
    returned = credited(t.directory, "iii.field.14.1.1")
    result["return"] = dict(frames=t.state["frame"], slot=digest(returned))

    with Trace(out / "collection", returned, binary) as t:
        t.play((museum / "buttons.txt").read_text(encoding="ascii").strip())
        check(DISPLAYS.issubset(t.state["story_flags"]) and not any(t.state["supplies"][BAG]),
              "Incomplete galleries")
    complete = credited(t.directory, "iii.field.4.1.1")
    report = collection(t.rows())
    lessons(t, report["donations"][82])
    result["collection"] = dict(frames=t.state["frame"], slot=digest(complete), **report)
    result["review"] = followups(out / "review", binary, complete, recordings)
    if args.release:
        result["release"] = replay_release(out, seed)
    check(digest(seed) == ORIGIN, "Original save changed")
    (out / "result.json").write_text(json.dumps(result, indent=2)+"\n", encoding="ascii")
    print("PASS all 40 after credits, both galleries and both flights", result["review"], flush=True)


if __name__ == "__main__":
    main()
