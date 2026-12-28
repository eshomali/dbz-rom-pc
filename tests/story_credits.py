"""Reach the ending with controls from a postgame pad earned by the wall replays."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

from campaign import ROOT, CONTINUE, TITLE, SELECT, check
from earth import fly, transition, walk
from legacy_one import play, read
from replay_trace import Trace, test_binary
from tournament import free, until


SLOT = Path("saves/legacy-one/slot1.sav")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ending(t):
    until(t, "start", free, 400)
    r = t.play("N50")
    check(r["area"] == [14, 1, 1] and r["current"] == 4 and 149 in r["story_flags"],
          "Expected Vegeta at the postgame pyramid")
    walk(t, 152, 216, live=True, stop_event=True)
    t.play("U2,N2,A2,N12")
    fly(t, 1193, 1113, 119, 183)
    check(t.state["area"] == [4, 1, 1], "Missed West City")
    walk(t, 152, 584, live=True, stop_event=True)
    t.play("U2,N4,A3,N40,A3,N62")
    until(t, "West City save", free, 1700, "A,N4")
    t.play("N40")
    for x, y, room, direction in [(840, 360, 20, "R"), (232, 112, 21, "U")]:
        walk(t, x, y, live=True, stop_event=True)
        transition(t, 4, room, direction, 600)
        t.play("N20")
    walk(t, 112, 78, live=True, stop_event=True)
    check(t.state["nodes"] and t.state["nodes"][0][0] == 190, "No ending on lobby entry")
    until(t, "credits and title", lambda r: r["menu"] == "Title", 125000,
          lambda r: "N60" if r["menu"] == "Credits" else "A,N3")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("earned", type=Path)
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    report = json.loads(args.earned.read_bytes())
    binary = args.exe or test_binary()
    check(digest(binary) == report["observer"] and not report["pending"], "Use the verified observer and replay")
    parent = next(key for key, row in report["runs"].items() if row["directory"] == "run019")
    source = args.earned.parent / "run019" / SLOT
    original = report["runs"][parent]["final"]
    check(digest(source) == original, "Earned pad changed")
    before = read(source, "iii.field.14.1.1")
    check("iii.credits" not in before["progress"]["events"], "Ending already paid")
    out = Path(tempfile.mkdtemp(dir=ROOT / "checks", prefix="r3-ending-"))
    print("Private ending", out, flush=True)
    first = out / "journey"
    with Trace(first, source, binary) as t:
        ending(t)
    with Trace(out / "repeat", source, binary) as cold:
        cold.play(",".join(t.buttons))
    files = ("trace.jsonl", "r3.jsonl", "buttons.txt", "start.sav", SLOT.as_posix())
    hashes = {name: digest(first / name) for name in files}
    check(all(digest(out / "repeat" / name) == h for name, h in hashes.items()), "Cold ending drifted")
    after = read(first / SLOT, "iii.field.4.1.1")
    check(after["chapter"] == "III  Epilogue" and after["spawn"] == [152, 584]
          and "iii.credits" in after["progress"]["events"], "Missing credited West City slot")
    check(after["story"]["chars"][9] == before["story"]["chars"][9]
          and after["story"]["chars"][1]["rec"]["points"] == before["story"]["chars"][1]["rec"]["points"],
          "Epilogue changed Future Trunks or Gohan's points")
    print("Passed identical controller journeys", t.state["frame"], flush=True)
    boots = {}
    for action, menu, prefix in [("launcher", CONTINUE, ""), ("title", TITLE, SELECT + ",N220,")]:
        folder = out / action
        slot = folder / "profile" / SLOT
        slot.parent.mkdir(parents=True)
        slot.write_bytes((first / SLOT).read_bytes())
        row = play(folder / "profile", "resume", menu, prefix + "N195")[-1]
        check(row["field"]["area"] == "4-1" and row["story"]["current"] == 0
              and read(slot, "iii.field.4.1.1") == after, f"Lost ending at {action} Continue")
        boots[action] = digest(folder / "resume/state.jsonl")
    check(digest(source) == original, "Changed the source slot")
    result = dict(parent=parent, observer=report["observer"], hashes=hashes, boots=boots)
    (out / "ending.json").write_text(json.dumps(result, indent=2), encoding="ascii")
    print("PASS both Continue paths", out / "ending.json")


if __name__ == "__main__":
    main()
