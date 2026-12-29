"""Controller branches from the R6 crossing, one-way chapter and credited Continue."""
import argparse
import json
import os
from pathlib import Path
import shutil
import tempfile

from PIL import Image

from campaign import ROOT, check
from earth import fly, walk
from r4_replay import digest, private
from r5_ledger_play import segment
from r5_native import SLOT
from r7_native import CASES, begin, finish, talk, turn, unchanged, unique
from replay_trace import Trace, test_binary
from tools.audit.r4_natural import ROUTES

ROUTE = {
    "0": ("ee19f8a6a8d3bc63d67a69ffcd751691602a888c1d0ba09815358a12b4d46524",
          "874ff3ea8e44f652168a7895c0ff41cda43f86adce5562cd5543ced3cb70f1b4"),
    "14": ("c1523f3356d7462a6d857836dc57b5b1a9bccd3f54b21d20740b0f6107b890a9",
           "7fb8865a3a0816398683480a87f12c96b6a2013958c0c6dd512d0202ea2c14fb"),
}
CREDITS = "a08f41b55f06161ba3ff39232329a55dc7b4b2d6a7c9d3ba7bd0cc4409b274d6"


def early(t, src):
    before = t.play(segment(src, 0, 13454))
    after = t.play(segment(src, 13454, 13464))
    check(after["area"][:2] == [1, 17] and after["last"][1] == "s099"
          and 5 not in before["equipment"] and after["equipment"] == before["equipment"] + [5],
          "Missing Cotton Gi")
    r = t.play(segment(src, 13464, 243087))
    check([230, 14] in r["nodes"] and r["supplies"][21] == 2, "Yajirobe route changed")
    t.play("A2,N6")
    finish(t)
    talk(t, 230, 12)
    final = t.state
    check(final["supplies"][21] == 3 and set(final["story_flags"]).intersection(range(350, 354)) == {351},
          "Wrong second chapter payout")
    for _ in range(3):
        talk(t, 230, 10)
        unchanged(t, final)


def photo(t, name):
    t.send("picture")
    target = t.directory / (name + ".png")
    shutil.copyfile(t.directory / "frame.png", target)
    return target


def warning(t, visible):
    r = t.state
    x, y = r["player"][:2]
    check(r["area"][:2] == [6, 20] and abs(x - 408) <= 56 and y >= 448 and not r["running"],
          "Away from south exit")
    with Image.open(photo(t, "warning" if visible else "collected")) as picture:
        # Test actual rendered pixels, including the accent and both lines of type.
        rgb = picture.convert("RGB")
        gold = (255, 209, 88)
        accent = all(rgb.getpixel((i, 34)) == gold for i in range(9, 231))
        line1 = sum(rgb.getpixel((i, j)) == gold for i in range(14, 226) for j in range(38, 46))
        line2 = sum(rgb.getpixel((i, j)) == (255, 252, 240) for i in range(14, 226) for j in range(48, 56))
        check(accent == visible and (not visible or min(line1, line2) > 200), "Unexpected chest hint")


def gloves(r, acquired):
    check((198 in r["story_flags"]) == acquired and r["equipment"].count(63) == int(acquired),
          "Wrong Super Gloves count or flag")


def chamber(t, src):
    gloves(t.play(segment(src, 0, 17670)), False)
    warning(t, True)
    t.send("mark exit")
    start = len(t.buttons)
    skip = t.play(segment(src, 17670, 17900))
    check(skip["area"][:2] == [6, 16] and skip["last"][1] == "s232", "Could not leave without reward")
    gloves(skip, False)
    del t.buttons[start:]
    t.send("back exit")
    for x, y in ((377, 368), (123, 334)):
        turn(t, x, y, "A2,N80")
    turn(t, 55, 290)
    unique(t, 236, 63, True)
    gloves(t.state, True)
    for x, y in ((56, 320), (278, 358)):
        turn(t, x, y, "A2,N80")
    turn(t, 407, 520, "D2,N5")
    warning(t, False)
    begin(t, 232)
    r = t.play("N175")
    check(r["area"][:2] == [6, 16], "Gloves blocked the return")
    gloves(r, True)


def dende(t):
    gloves(t.play("N120,U12"), False)
    turn(t, 417, 363, "A2,N50")
    fly(t, 593, 1025, 111, 103)
    turn(t, 318, 347, "U2,N3")
    before = t.state
    check(149 in before["story_flags"], "Missing postgame flag")
    begin(t, 208, 12)
    t.play("N160,A2,N10")
    finish(t)
    unchanged(t, before)
    begin(t, 208, 12)
    t.play("N160")
    photo(t, "offer")
    t.play("D3,N9,A2,N12")
    finish(t)
    final = t.state
    gloves(final, True)
    check(final["equipment"] == before["equipment"] + [63]
          and set(final["story_flags"]) == set(before["story_flags"]) | {198}
          and final["supplies"] == before["supplies"] and final["zenie"] == before["zenie"],
          "Unexpected recovery side effect")
    talk(t, 208, 10)
    unchanged(t, final)
    turn(t, 200, 531, "A2,N40,A2,N142,A1,N4,A1,N94")
    saved = json.loads((t.directory / SLOT).read_bytes())
    check("iii.credits" in saved["progress"]["events"] and saved["story"]["equipment"] == final["equipment"],
          "Credit or recovery lost on save")


def other_world(t, museum):
    gloves(t.play("N120,U12"), True)
    turn(t, 318, 347, "U2,N3")
    before = t.state
    talk(t, 208, 10)
    unchanged(t, before)
    turn(t, 142, 248)
    unique(t, 213, 76)
    walk(t, 305, 236, live=True, stop_event=True)
    check(t.state["area"][:2] == [6, 2], "Lookout hall inaccessible")
    # Reuse movement through the northwest doorway from a different recording.
    # The only save in this process is the one written at the Lookout above.
    t.play(segment(museum, 215486, 216017))
    check(t.state["area"][:2] == [0, 51], "Other World map inaccessible")
    t.send("mark world")
    start = len(t.buttons)
    records = {}
    for name in ("heaven", "hfil5", "hfil9", "hfil10", "office", "mansion", "weights", "ancients"):
        at, case = CASES[name]
        if at > 216017:
            t.play(segment(museum, 216017, at))
        unique(t, *case) if isinstance(case, tuple) else case(t)
        gloves(t.state, True)
        check(t.state["supplies"][76] == 1 and t.state["player"][2] > 0, "Lost exhibit or player")
        records[name] = dict(end=t.state["frame"], area=t.state["area"], buttons=t.buttons[start:])
        del t.buttons[start:]
        t.send("back world")
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path, help="Private R6 earned chain with 0, 14 and 999")
    parser.add_argument("museum", type=Path, help="Private earned R4 first/museum folder")
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    src, museum = private(args.recording), private(args.museum)
    binary = args.exe or test_binary()
    credits = private(src / "999" / SLOT)
    expected = {credits: CREDITS, private(museum / "buttons.txt"): ROUTES["museum"][1]}
    for name, (seed, buttons) in ROUTE.items():
        expected[private(src / name / "start.sav")] = seed
        expected[private(src / name / "buttons.txt")] = buttons
    check(all(digest(p) == d for p, d in expected.items()), "Expected earned recordings")
    check("iii.credits" in json.loads(credits.read_bytes())["progress"]["events"], "Uncredited slot")
    for flag in ("WF_R4_PIXELS", "WF_R5_IMPACTS", "WF_LEGACY_TEST_CONTENT"):
        os.environ.pop(flag, None)
    os.environ.update(WF_MUSEUM_PILOT="1", WF_R6_DIALOG="1")
    root = ROOT / "checks/r7/native"
    root.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=root))
    print("Private traces", out, flush=True)
    report = dict(executable=digest(binary), credits=CREDITS, cases={})
    for name, run in (("14", chamber), ("0", early)):
        with Trace(out / name, src / name / "start.sav", binary) as t:
            run(t, src / name)
            report["cases"][name] = t.state["frame"]
            print("PASS", run.__name__, t.state["frame"], flush=True)
    with Trace(out / "credits", credits, binary) as t:
        dende(t)
        report["cases"]["recovery"] = t.state["frame"]
        print("PASS recovery", t.state["frame"], flush=True)
    with Trace(out / "continue", out / "credits" / SLOT, binary) as t:
        report["cases"]["continue"] = other_world(t, museum)
        print("PASS Continue", list(report["cases"]["continue"]), flush=True)
    check(all(digest(p) == d for p, d in expected.items()), "Source recording changed")
    (out / "result.json").write_text(json.dumps(report, indent=2)+"\n", encoding="ascii")


if __name__ == "__main__":
    main()
