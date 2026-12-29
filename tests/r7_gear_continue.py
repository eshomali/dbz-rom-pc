"""Save at West City after each earned equipment route, then cold Continue."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import tempfile

from campaign import ROOT, check
from earth import transition, walk
from r4_replay import digest, private
from r5_native import SLOT
from r7_museum import save_west as save_on_pad
from r7_native_recipes import ORIGIN, RECIPES, TRIPS
from replay_trace import Trace, test_binary


OUTPUTS = {name: [RECIPES[i] for i in row[2]] for name, row in TRIPS.items()}


def save_west(t):
    if t.state["area"][:2] == [4, 31]:
        # The lab is west of the entrance hall.
        walk(t, 440, 108, live=True, stop_event=True)
        transition(t, 4, 21, "R", 600)
        walk(t, 112, 221, live=True, stop_event=True)
        transition(t, 4, 20, "D", 600)
    check(t.state["area"][:2] == [4, 20], "Expected the Capsule Corp grounds")
    walk(t, 16, 391, live=True, stop_event=True)
    transition(t, 4, 1, "L", 600)
    save_on_pad(t)


def verify(out, src, name, exe):
    initial = private(src / name / "start.sav")
    controls = private(src / name / "buttons.txt")
    original = digest(initial)
    check(original == ORIGIN and digest(controls) == TRIPS[name][3], "Unexpected route or seed")
    doc = json.loads(initial.read_bytes())
    check("iii.credits" in doc["progress"]["events"], "Expected an earned Epilogue")
    with Trace(out / name, initial, exe) as t:
        t.play(controls.read_text("ascii").strip())
        result = t.send("details")
        equipment = Counter(result["equipment"])
        check(Counter(OUTPUTS[name]) <= equipment - Counter(doc["story"]["equipment"]),
              f"Missing equipment from {name}")
        save_west(t)
        saved = t.directory / SLOT
        data = json.loads(saved.read_bytes())
        check(data["room"] == "iii.field.4.1.1" and digest(saved) != original
              and Counter(data["story"]["equipment"]) == equipment, "West City save lost gear")
    with Trace(out / (name + "-continue"), saved, exe) as cold:
        cold.play("N200")
        loaded = cold.send("details")
        check(loaded["area"][:2] == [4, 1] and Counter(loaded["equipment"]) == equipment,
              "Cold Continue lost gear")
    check(original == digest(initial), "Original profile changed")
    print("PASS", name, result["frame"], OUTPUTS[name], digest(saved), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("routes", type=Path, help="Private directory with the six earned runs")
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--case", choices=OUTPUTS, action="append")
    args = parser.parse_args()
    for key in ("WF_MUSEUM", "WF_R4_PIXELS", "WF_R5_IMPACTS", "WF_LEGACY_TEST_CONTENT"):
        os.environ.pop(key, None)
    os.environ["WF_MUSEUM_PILOT"] = "1"
    out = Path(tempfile.mkdtemp(prefix="gear-reload-", dir=ROOT / "checks"))
    print(out, flush=True)
    for name in args.case or OUTPUTS:
        verify(out, private(args.routes), name, args.exe or test_binary())
