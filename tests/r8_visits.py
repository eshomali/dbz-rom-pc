"""Windows input checks for Options credits, West City and a suspended Revisit quest."""
import argparse
from itertools import groupby
import json
import os
from pathlib import Path
import subprocess
import tempfile

from campaign import CONTENT, CONTINUE, EXE, ROOT, SAVE, SELECT, TITLE, check
from legacy_one import ARGS, read
from r4_replay import digest, private
from replay_trace import commands

SLOT = Path("saves/legacy-one/slot1.sav")
WEST, ISLAND, NEST = "4-1", "i.area.00", "i.area.04"
WEST_SAVE = "iii.field.4.1.1"
ENTER = "E3,N175,"


def flight(row):
    return "E3,N8," + "D3,N8," * row + "A3,N175,"


BACK = flight(4)
OUTING = ENTER + flight(2) + flight(0) + "A3,N8,A3,N175," + flight(1)


def play(exe, root, name, menu, buttons):
    dump = root / name
    count = sum(n for _, n in commands(buttons))
    count = (count + 99) // 100 * 100
    proc = subprocess.run(
        [exe, "--headless", "--content", CONTENT, "--data", root / "profile", "--no-mods",
         *ARGS, "--launcher-keys", menu, "--input", buttons, "--frames", str(count),
         "--dump", dump, "--dump-every", "100", "--size", "480x320"],
        env={k: v for k, v in os.environ.items() if not k.startswith("WF_")},
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=240,
    )
    log = proc.stdout.decode("utf8", errors="replace")
    check(proc.returncode == 0 and f"{count} steps (" in log, log[-1000:])
    rows = [json.loads(s) for s in (dump / "state.jsonl").read_bytes().splitlines()]
    check(len(rows) == count // 100 and rows[-1]["outcome"] == "Running" and rows[-1]["players"],
          f"Did not resume play after {name}")
    return rows, log


def seed(root, first, other):
    slot = root / "profile" / SLOT
    slot.parent.mkdir(parents=True)
    slot.write_bytes(first)
    slot.with_name("slot2.sav").write_bytes(other)
    return slot


def options(exe, root, earth, clear):
    slot = seed(root, earth, clear)
    before = read(slot, "iii.field.2.8.1")
    check("iii.credits" not in before["progress"]["events"] and before["story"]["current"] == 1,
          "Expected a precredits Earth save")

    # Skip a title Options roll. Continue, pause, open Options via Journal,
    # let the second roll run untouched, then leave the pause screen.
    title = "N780,D3,N51,A3,N60,U3,N35,A3,N300,B3,N60,B3,N60,S3,N51,S3,N51,A3,N218"
    pause = "S3,N90,l3,N90,l3,N90,U3,N45,A3,N7900,B3,N214"
    rows, log = play(exe, root, "roll", TITLE, title + "," + pause)

    def image(frame):
        return digest(root / "roll" / f"f{frame:06}.png")

    # Both independent entry paths render the same first two pages. Each
    # Options menu must reappear before we attempt to close it.
    check(image(900) == image(1300) and image(2000) == image(9900)
          and image(1000) == image(2100) and image(1200) == image(2300)
          and len({image(n) for n in (900, 1000, 1200, 2000, 9500)}) == 5,
          "Credits did not render and return to the correct menus")
    check(log.count("PlaySfx { id: 38,") == 1
          and len({image(n) for n in range(2100, 9600, 100)}) >= 47,
          "Expected one skip and an uninterrupted second roll")
    check(all(r["field"]["area"] == "2-8" and r["story"]["current"] == 1
              and r["story"]["flags"] == rows[16]["story"]["flags"] and 149 not in r["story"]["flags"]
              for r in rows[16:]) and rows[-1]["frame"] > rows[98]["frame"],
          "Earth did not resume cleanly")
    files = {p.name: p.read_bytes() for p in slot.parent.iterdir() if p.is_file()}
    check(files == {"slot1.sav": earth, "slot2.sav": clear}, "Options wrote the save directory")
    print("PASS title skip, full pause Options credits and untouched Earth slots", flush=True)


def revisit(exe, root, clear, earth):
    slot = seed(root, clear, earth)
    original = read(slot, WEST_SAVE)
    check("iii.credits" in original["progress"]["events"]
          and "i.detour.egg" not in original["progress"]["quests"], "Expected an unfinished nest quest")

    def excursion(name, route, expected, location, menu=CONTINUE):
        before = slot.read_bytes()
        rows, _ = play(exe, root, name, menu, route + SAVE + ",N205")
        areas = [key for key, _ in groupby(row["field"]["area"] for row in rows if row["field"])]
        check(areas == expected and rows[-1]["field"]["area"] == expected[-1], f"{name} saw {areas}")
        after = read(slot, location)
        check(slot.with_suffix(".sav.bak").read_bytes() == before
              and after["story"]["play_frames"] > json.loads(before)["story"]["play_frames"],
              f"{name} lost elapsed time or the previous generation")
        check(slot.with_name("slot2.sav").read_bytes() == earth, f"{name} changed another slot")
        return after

    twice = excursion("twice", "N195," + (ENTER + BACK) * 2, [WEST, ISLAND, WEST, ISLAND, WEST], WEST_SAVE)
    durable = ("current", "chars", "equipment", "supplies", "zenie", "flags", "quests")
    check(twice["progress"] == original["progress"] and all(
        twice["story"][k] == original["story"][k] for k in durable), "West City return changed progress")
    print("PASS two consecutive West City round trips, saved at the original pad", flush=True)

    half = excursion("half", "N175," + OUTING, [WEST, ISLAND, NEST], NEST)
    first = {**twice["progress"]["quests"], "i.detour.egg": "complete", "i.detour.nest": "active"}
    check(half["chapter"] == "III  Revisit" and half["progress"] == {**twice["progress"], "quests": first}
          and half["story"]["zenie"] == twice["story"]["zenie"], "Incorrect partial quest or early reward")
    done = excursion("resume", SELECT + ",N395," + BACK + OUTING, ["1-1", NEST, WEST, ISLAND, NEST], NEST, TITLE)
    expected = {**first, "i.detour.nest": "complete"}
    check(done["progress"] == {**half["progress"], "quests": expected}
          and done["story"]["zenie"] == half["story"]["zenie"] + 125, "Wrong resumed quest reward")
    finish = excursion("finish", "N195," + BACK + ENTER + BACK, [NEST, WEST, ISLAND, WEST], WEST_SAVE)
    check(finish["progress"] == done["progress"] and all(
        finish["story"][k] == done["story"][k] for k in durable), "Missing or duplicate reward after reload")
    print("PASS partial nest quest, title Continue, single 125 Zeni reward and launcher Continue", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clear", type=Path, help="Postcredits West City save with the egg quest untouched")
    parser.add_argument("earth", type=Path, help="Precredits Earth save at 2-8")
    parser.add_argument("--exe", type=Path, default=EXE)
    args = parser.parse_args()
    exe = args.exe.resolve(strict=True)
    clear, earth = private(args.clear), private(args.earth)
    sources = clear.read_bytes(), earth.read_bytes()
    parent = ROOT / "checks/r8/visits"
    parent.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=parent))
    print("Private profiles", out, digest(exe), flush=True)
    options(exe, out / "options", sources[1], sources[0])
    revisit(exe, out / "revisit", *sources)
    check((clear.read_bytes(), earth.read_bytes()) == sources, "Original files changed")
    print("PASS both sources unchanged", flush=True)
