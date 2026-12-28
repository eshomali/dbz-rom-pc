"""Input-only Fusion Dance regression from a post-lesson slot with Goten in 10-1 or Trunks in 13-1."""
import argparse
import json
from pathlib import Path
import re
import tempfile

from campaign import ROOT, check
from earth import walk
from replay_trace import Trace, test_binary
from tournament import free, until


def displayed(t):
    """Collect only the icons uploaded to the visible box before the input prompt."""
    icons = None
    for _ in range(90):
        screen = t.send("details")["screen"]
        check(screen and "kind: Watch" in screen, "Missing dance prompt")
        match = re.search(r"vram: Surf \{ text: \d+, icons: \[([0-5](?:, [0-5]){4})\]", screen)
        if match:
            icons = ["ABRLUD"[int(k)] for k in match[1].split(", ")]
        if "state: Input" in screen:
            check(icons, "Did not see all five dance icons")
            return icons
        t.play("N7")
    raise RuntimeError("Dance did not accept input")


def select(t):
    for _ in range(12):
        r = t.send("details")
        check(12 in r["skills"], "Fusion Dance is not learned")
        if r["skills"][r["selected"]] == 12:
            return
        t.play("l2,N6")
    raise RuntimeError("Could not select Fusion Dance")


def dance(t, correct):
    select(t)
    ep = t.state["player"][3]
    row = t.play("N4,B3,N6")
    check(row["last"] == [row["frame"] - 8, "s013"] and row["running"]
          and row["player"][3] == ep, "B did not start the field dance without an EP charge")
    until(t, "dance display", lambda r: r["menu"] == "Minigame", 500, "N4")
    buttons = displayed(t)
    if not correct:
        buttons[0] = "B" if buttons[0] == "A" else "A"
    t.play("N," + ",".join(key + ",N" for key in buttons))
    until(t, "dance outcome", free, 750)
    r = t.state
    slots = r["party"]
    expected_xp = (slots[2][4] + slots[3][4]) // 2
    check(r["current"] == 5 and r["player"][4] in ((31,) if correct else (32, 33))
          and r["player"][7] == expected_xp and slots[5][4] == expected_xp
          and [slots[i][1] & 1 for i in (2, 3, 5)] == [0, 0, 1],
          "Incorrect dance form, component XP or active party")
    return dict(frame=r["frame"], form=r["player"][4], xp=expected_xp)


def split(t, sample, ticks, original, leader):
    # The first controllable frame includes the first countdown tick.
    target = sample["frame"] + ticks - 1
    left = target - t.state["frame"] - 1
    check(left > 0, "Fusion expired during travel")
    t.play(f"N{left}")
    check(free(t.state) and t.state["current"] == 5, "Premature split")
    r = t.play("N")
    check(r["running"] and r["last"] == [target, "s014"], "Missing timed split")
    until(t, "restore original fighter", free, 700)
    r = t.state
    check(r["current"] == leader and r["party"][2:4] == original and not (r["party"][5][1] & 1)
          and r["player"][6:] == original[leader - 2][3:], "Split did not restore both components")
    sample.update(split=target, recovered=r["frame"])


def verify(t):
    until(t, "Continue", free, 400)
    r = t.play("N50")
    leader = r["current"]
    check((leader, r["area"]) in [(2, [10, 1, 1]), (3, [13, 1, 1])] and 128 in r["story_flags"]
          and all(r["party"][i][1] & 1 for i in (2, 3)), "Expected Goten and Trunks after the lesson")
    original = r["party"][2:4]
    if leader == 2:
        walk(t, 256, 119, live=True)
        t.play("U80,N80")
        check(free(t.state) and t.state["area"] == [10, 2, 1], "Enter 10-2 through the earned gate")
    missed = dance(t, False)
    # An imperfect form expires below zero. A successful one expires at zero.
    split(t, missed, 301, original, leader)
    success = dance(t, True)
    if leader == 2:
        walk(t, 176, 206, live=True)
        t.play("D70,N100")
        check(free(t.state) and t.state["area"] == [10, 1, 1], "Return across the room boundary")
    split(t, success, 300 * 60, original, leader)
    return dict(leader=leader, missed=missed, success=success)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slot", type=Path)
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    root = Path(tempfile.mkdtemp(prefix="field-fusion-", dir=ROOT / "checks"))
    with Trace(root / "dance", args.slot, args.exe or test_binary()) as t:
        result = verify(t)
    (root / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print(root, result)


if __name__ == "__main__":
    main()
