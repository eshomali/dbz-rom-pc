"""Compare the active save interactions with every placement in the private pack."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from campaign import CONTENT, EXE, ROOT, SAVE, check
from journal import keys, receipts
from legacy_one import read
from r4_replay import digest, private
from r5_patrols import SLOT
from r6_continuous import play
from r7_journal import seed
from replay_trace import Trace, test_binary

sys.path.insert(0, str(ROOT))
from tools.audit.third import objects


def placements():
    base = CONTENT / "base"
    areas = json.loads((base / "world/areas.json").read_bytes())["areas"]
    layouts = {row["id"] for row in json.loads((base / "maps/index.json").read_bytes())["maps"]}
    expected = Counter()
    regular, repeated, special = [], [], []
    for a in areas:
        # The static audit compares every variant's object table before
        # returning one copy. Expand the same rows back to loaded layouts.
        for obj in objects(base, a, layouts):
            party = obj["type"] == "save_point"
            if party:
                check(obj.get("event") == "s011", f"Unexpected pad event at {a['key']}")
                regular.append(a["key"])
                if len(a["maps"]) > 1:
                    repeated.append(a["key"])
            elif obj.get("script") == "inline_0x08079A90":
                check(obj["type"] == "script_trigger", f"Unexpected special at {a['key']}")
                special.append(a["key"])
            else:
                continue
            check(obj["activation"] == {"mode": "button", "button": "A"}, a["key"])
            for v in range(1, len(a["maps"]) + 1):
                expected[a["world"], a["area"], v, int(party)] += 1
    check(len(regular) == 43 and repeated == ["7-1"], "Check regular save variants")
    check(sorted(special) == ["18-9", "6-20"], "Check special saves")
    check(len(expected) == expected.total() == 46, "Overlapping or missing save triggers")
    expected.update((99, i, 1, 1) for i in range(1, 103))
    return expected


def probe(directory, binary):
    expected = placements()
    log = directory / "pads.log"
    env = {k: v for k, v in os.environ.items() if not k.startswith("WF_")}
    env["WF_R8_PADS"] = str(directory)
    with log.open("wb") as output:
        result = subprocess.run(
            [binary, "--ignored", "--exact", "third_test::pads::save_points", "--nocapture"],
            cwd=directory, env=env, stdout=output, stderr=subprocess.STDOUT, timeout=600)
    check(result.returncode == 0, f"Native pad test failed. See {log}")
    seen = Counter(tuple(map(int, row)) for row in re.findall(
        r"^R8 pad (\d+) (\d+) (\d+) ([01])$", log.read_text("utf8"), re.M))
    check(seen == expected, f"Missing {expected - seen}, unexpected {seen - expected}")
    print("PASS 43 source pads, two 7-1 variants, 2 special triggers, 102 persistent Legacy rooms")


def tour(directory, binary, release):
    # One uninterrupted, input-only route. Wait for the actual file and
    # check it after each save, before the next flight can overwrite it.
    out = directory / "tour"
    source = directory / "revisit.sav"
    elapsed = read(source, "i.area.00")["story"]["play_frames"]
    table = (ROOT / "engine/crates/wf-core/src/legacy/second.rs").read_text("utf8")
    areas = re.findall(r'\((\d+),\s*"', table.split("pub const AREAS:")[1].split("];")[0])
    rooms = [f"i.area.{i:02}" for i in range(42)] + ["ii.future.training"]
    rooms += [f"ii.area.{int(area):03}" for area in areas]
    check(len(rooms) == len(set(rooms)) == 102, "Recheck the Revisit roster")
    with Trace(out, source, binary) as t:
        t.play("N190")
        for i, room in enumerate(rooms):
            choice = "R" * i if i <= 51 else "L" * (102 - i)
            t.play(keys("EDDD" + choice + "A") + "N170")
            check(t.state["area"] == [99, i + 1, 1], f"Missed Revisit destination {i}")
            spawn = t.state["player"][:2]
            t.play(SAVE + ",N120,B2,N45")
            check(not t.state["busy"] and not t.state["menu"], f"Stuck at pad {i}")
            slot = out / SLOT
            doc = read(slot, room)
            check(doc["spawn"] == spawn and doc["flag"], f"Wrong pad {i}")
            check(doc["story"]["play_frames"] > elapsed, f"Clock failed at {i}")
            elapsed = doc["story"]["play_frames"]
    print("PASS 102 different saves on disk in a continuous Revisit flight")
    if release:
        installed(directory, source, t, room, doc)


def installed(directory, source, t, room, doc):
    folder = directory / (t.directory.name + "-release")
    slot = seed(folder, source)
    frames = play(folder, "route", ",".join(t.buttons))
    check(read(slot, room) == doc, f"Release differs from observer on {t.directory.name}")
    print(f"PASS release {t.directory.name}, {frames} frames and matching final save")


def native_cold(directory):
    # Reload a real saved approach in a fresh process on each iteration.
    # Even at 10-30, the player can save again before the first enemy hit.
    for label, room in (("early", "iii.field.10.30.1"), ("late", "iii.field.4.1.1")):
        folder = directory / (label + "-release")
        slot = seed(folder, directory / f"{label}.sav")
        before = read(slot, room)
        for run in range(2):
            play(folder, f"cold{run}", "N70," + SAVE + ",N120")
            after = read(slot, room)
            check(after["spawn"] == before["spawn"] and after["progress"] == before["progress"],
                  f"Wrong native pad or progression at {room}")
            check(after["story"]["play_frames"] > before["story"]["play_frames"],
                  f"Failed native resave at {room}")
            for field in ("zenie", "equipment", "supplies", "current"):
                check(after["story"][field] == before["story"][field], f"Changed {field} at {room}")
            before = after
        print(f"PASS release {room} with two cold Continues and manual saves")


def refuse(directory, binary, release):
    source = directory / "departure.sav"
    room = "ii.area.263"
    start = read(source, room)
    check(not receipts(start), "Use a pre-Journal departure")
    with Trace(directory / "ring", source, binary) as t:
        slot = t.directory / SLOT
        home = t.play("N195")["area"]
        original = digest(slot)

        def unchanged():
            check(not t.state["menu"] and digest(slot) == original, "Unsafe manual save")
            check(list(slot.parent.iterdir()) == [slot], "Unexpected automatic save")

        # A while fading away from the legal pad, on the temporary
        # training field, in combat, then during the fade back home.
        check("FadeOut" in t.play(keys("EUARRA") + "A2")["fade"], "Missed fade out")
        unchanged()
        check(t.play("N145,A2,N9")["area"] == [99, 640, 1], "Missed training field")
        unchanged()
        t.play("R45,N8,A2,N5,R36,A2,N4")
        unchanged()
        for _ in range(150):
            if t.play("RA1,R5")["fade"] != "Normal":
                break
            unchanged()
        check("FadeOut" in t.play("A2")["fade"], "Missed ring return")
        unchanged()
        check(t.play("N165")["area"] == home, "Did not return to the original pad")
        unchanged()
        t.play(SAVE + ",N140")
        doc = read(slot, room)
        check(receipts(doc) == {"optional.212"}, "Training prize did not persist exactly once")
    print("PASS no changes on either fade, temporary outing or fight. Saved prize at home.")
    if release:
        installed(directory, source, t, room, doc)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    profiles = ("early", "late", "revisit", "departure")
    for name in profiles:
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--release", action="store_true", help="Also replay both tours on bin/buus-fury.exe")
    args = parser.parse_args()
    binary = (args.exe or test_binary()).resolve()
    root = ROOT / "checks/r8/pads"
    root.mkdir(parents=True, exist_ok=True)
    directory = private(Path(tempfile.mkdtemp(dir=root)))
    print(f"Private run {directory} with {digest(binary)}", flush=True)
    originals = {}
    for name in profiles:
        src = private(getattr(args, name))
        originals[src] = digest(src)
        shutil.copyfile(src, directory / f"{name}.sav")
    try:
        if args.release:
            print("Installed build", digest(EXE), flush=True)
            native_cold(directory)
        refuse(directory, binary, args.release)
        tour(directory, binary, args.release)
        probe(directory, binary)
    finally:
        check(all(digest(path) == before for path, before in originals.items()), "Source save changed")


if __name__ == "__main__":
    main()
