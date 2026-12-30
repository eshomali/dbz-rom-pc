"""Reach all native save points by controller, then reload on both Windows paths."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

from campaign import CONTINUE, EXE, ROOT, SAVE, SELECT, TITLE, check
from legacy_one import read
from r4_replay import digest, private
from r5_ledger_play import segment
from r5_patrols import SLOT
from r7_journal import seed
from r8_pads import placements
from r8_storage import run
from replay_trace import Trace, commands, test_binary


# Earned route, frames to play before branching, additional controls up to A.
# Numbers are the R6 campaign legs. Two side trips use separate recordings.
CITY, ISLAND = "from-2-8", "from-6-1"
ROUTES = {
    (1, 10, 1): (0, 5324, "N5"),
    (2, 8, 1): (0, 27216, "LU43,LD3,L10,N5"),
    (2, 14, 1): (CITY, 1730,
        "D127,"
        + ("A1,N4," * 7)
        + "D11,R51,"
        + ("A1,N4," * 7)
        + "RU23,R36,RD49,R82,D22,R2,D39,"
        + ("A1,N4," * 7)
        + "RD4,R31,D5,R22,D39,RD2,R48,"
        + ("A1,N4," * 7)
        + "U76,R5,RU3,N20"),
    (3, 1, 1): (0, 29489, "RD9,LD3,D29,N5"),
    (3, 10, 1): (0, 33658, "N5"),
    (4, 1, 1): (0, 39727, "L57,D5,L130,D152,N5"),
    (5, 1, 1): (0, 38933,
        ("A1,N4," * 13)
        + "BRU58,RU83,U23,LU1,U39,LU1,U4,"
        + ("AU1,BU1," * 21)
        + "ALU1,"
        + ("BU1,AU1," * 15)
        + "BLU1,"
        + ("AU1,BU1," * 7)
        + "AU3,ALU1,AU15,ALU1,AU2,ALU1,AU11,ALU1,AU4,ALU3,AU7,ALU3,A7,AL26,"
        "L88,LU10,L28,LU1,L1,LU3,L20,LU1,L5,LU2,L26,LU1,L9,LU1,L4,A6,"
        + ("N4,A1," * 26)
        + "N4,R278,D220,RD2,N5"),
    (6, 1, 1): (0, 241660, "LU12,LD3,L58,N5"),
    (6, 6, 1): (14, 6124, "LD8,LU4,L17,N5"),
    (6, 20, 1): (14, 17637, "U25,D3,U1,R15,L3,N5"),
    (7, 1, 1): (0, 151507, "LD67,RD12,LD5,RD3,D89,N5"),
    (7, 1, 2): (0, 38933,
        ("A1,N4," * 13)
        + "BLU58,LU82,U27,RU1,U64,RU1,U53,RU1,U45,RU1,U35,AU1,BU1,ARU1,"
        + ("BU1,AU1," * 14)
        + "BU1,ARU1,"
        + ("BU1,AU1," * 10)
        + "BU1,ARU1,"
        + ("BU1,AU1," * 8)
        + "BU1,ARU1,"
        + ("BU1,AU1," * 6)
        + "BRU1,AU1,BU1,AU10,ARU2,AU16,ARU2,AU1,A60,"
        + ("N4,A1," * 27)
        + "N4,U6,L61,LU3,N5"),
    (7, 5, 1): (0, 229553, "L25,D79,L17,D22,LD2,N5"),
    (8, 1, 1): (0, 260459, "N5"),
    (8, 15, 1): (1, 4410, "RD27,U7,N5"),
    (8, 18, 1): (1, 10726, "N5"),
    (8, 26, 1): (1, 27388, "LD7,L18,N5"),
    (8, 28, 1): (1, 31707, "N5"),
    (8, 38, 1): (1, 42139, "LD8,L21,N5"),
    (8, 41, 1): (1, 45927, "N5"),
    (8, 66, 1): (2, 79655, "N5"),
    (9, 1, 1): (8, 202528, "N5"),
    (9, 11, 1): (9, 3993, "RD41,LU13,R3,N5"),
    (10, 1, 1): (9, 21522, "N5"),
    (10, 14, 1): (9, 30210, "LD6,N5"),
    (10, 30, 1): (9, 45905, "LD28,LU12,D4,N5"),
    (11, 13, 1): (10, 206158, "R18,D5,R27,D6,R5,D5,R22,D6,R5,D5,R32,D49,L15,U5,L124,U2,N5"),
    (12, 1, 1): (10, 215657, "N5"),
    (12, 27, 1): (10, 487089, "N5"),
    (13, 1, 1): (10, 515710, "N5"),
    (13, 47, 1): (10, 537325, "RU7,LU3,U9,N5"),
    (14, 1, 1): (10, 563168, "N5"),
    (14, 16, 1): (10, 568686, "N5"),
    (15, 1, 1): (10, 600137, "RD112,LD26,RU8,D3,N5"),
    (15, 19, 1): (11, 33684, "N5"),
    (15, 31, 1): (11, 63683, "LU6,RU3,U10,N5"),
    (18, 1, 1): (12, 69791, "LU12,LD3,L46,N5"),
    (18, 9, 1): (13, 32965, "R53,D11,R87,U2,N5"),
    (18, 11, 1): (13, 115864, "RD5,D12,N5"),
    (18, 13, 1): (13, 155691, "U3,N5"),
    (20, 1, 1): (17, 10391, "N5"),
    (20, 6, 1): (19, 2773, "LD36,R5,N5"),
    (21, 1, 1): (19, 15478, "LD4,D4,N5"),
    (21, 14, 1): (19, 33910, "RD3,N5"),
    (21, 25, 1): (19, 41078, "N5"),
    (22, 1, 1): (ISLAND, 1495, "L2,N45,A2,N120,U41,L46,LU2,N20"),
}


def duration(text):
    return sum(n for _, n in commands(text))


def observe(folder, binary, start, approach, room, location, party):
    with Trace(folder / "observer", start, binary) as t:
        slot = t.directory / SLOT
        row = t.play(approach)
        check(row["area"] == list(location) and row["fade"] == "Normal"
              and not row["running"] and not row["busy"] and not row["menu"],
              f"Not in control at {location}: {row['area']} frame {row['frame']}")
        position = row["player"][:2]
        previous = slot.read_bytes()
        moving = {
            (10, 14, 1): ([193, 139], [193, 140]),
            (21, 14, 1): ([170, 240], [170, 239]),
        }
        if location in moving:
            # A script can start on a frame that still has movement. Check
            # both sides of the button press, then require the latter on disk.
            pressed = t.play("A1")
            check(pressed["running"] and (position, pressed["player"][:2]) == moving[location],
                  f"Missed the moving save interaction at {room}")
            position = pressed["player"][:2]
            t.play("A2,N172,A3,N60,N120")
        else:
            t.play(SAVE + ",N120")
        doc = read(slot, room)
        check(doc["spawn"] == position and doc["flag"] == party, f"Wrong pad at {room}")
        check(slot.with_suffix(".sav.bak").read_bytes() == previous, f"Lost backup at {room}")
        check(doc["story"]["play_frames"] > json.loads(previous)["story"]["play_frames"],
              f"No new save at {room}")
        return slot


def check_resume(before, after, label):
    check(after["story"]["play_frames"] > before["story"]["play_frames"], f"No new save {label}")
    # Gohan has just reverted on these routes. The two Continue scripts
    # each allow 70 live updates before the save menu freezes the field.
    # Check every cooldown tick instead of ignoring this transient field.
    if before["room"] in ("iii.field.7.5.1", "iii.field.8.1.1"):
        before = deepcopy(before)
        player = before["story"]["chars"][before["story"]["current"]]
        check(player["form"] == 15 and player["equip"] == [0, 44, 77, 112]
              and player["ss_cooldown"] > 0, f"Expected Gohan's cooldown {label}")
        player["ss_cooldown"] = max(0, player["ss_cooldown"] - 70 * (0x4000 >> 6))
    for name in before:
        if name != "story":
            check(before[name] == after[name], f"Changed {name} {label}")
    # Continue rebases lf_bias against the new session's frame clock.
    for name in before["story"]:
        if name not in ("play_frames", "lf_bias"):
            check(before["story"][name] == after["story"][name], f"Changed story.{name} {label}")


def check_attack(folder, binary, saved):
    # A shot is already incoming on this first visit. With no input the
    # fighter must survive the fade, then be vulnerable again on the pad.
    with Trace(folder / "incoming", saved, binary) as t:
        start = t.play("N1")["player"][:3]
        ready = t.play("N87")
        check(ready["fade"] == "Normal" and ready["player"][:3] == start,
              "Hit or displaced before being able to react at 10-30")
        hit = t.play("N172")
        check(hit["area"] == [10, 30, 1] and 0 < hit["player"][2] < start[2],
              "Expected enemy damage to resume after Continue at 10-30")
        check((t.directory / SLOT).read_bytes() == saved.read_bytes(), "Idle hit changed disk save")
    # The same shot must still land if the player moves into it or attacks
    # from the pad. Start each alternative from the unmodified earned slot.
    for name, action, position in (("move", "R7", [70, 94]), ("attack", "B7", [62, 94])):
        with Trace(folder / name, saved, binary) as t:
            active = t.play("N57," + action)
            check(active["area"] == [10, 30, 1] and active["player"][:3] == [*position, 135],
                  f"Unexpected protection during {name} at 10-30")
            check((t.directory / SLOT).read_bytes() == saved.read_bytes(), f"{name} changed disk save")


def release(folder, exe, slot, name, menu, text):
    controls = folder / (name + ".txt")
    controls.write_text(text, encoding="ascii")
    count = duration(text)
    log = run(exe, folder / "profile", "--launcher-keys", menu, "--input-file", controls,
              "--frames", str(count))
    (folder / (name + ".log")).write_text(log, encoding="utf8")
    check(f"{count} steps (" in log, f"Stopped early at {folder.name} {name}")
    snapshot = folder / (name + ".sav")
    snapshot.write_bytes(slot.read_bytes())
    return count, snapshot


def approach_one(args, root, location, party):
    key = "-".join(map(str, location))
    room = "iii.grand_kai" if location == (1, 10, 1) else "iii.field." + key.replace("-", ".")
    leg, frames, walk = ROUTES[location]
    source = {CITY: args.city, ISLAND: args.island}.get(leg, args.campaign / str(leg))
    start = private(source / "start.sav")
    check(json.loads(start.read_bytes())["room"] != room, f"Already at {room}")
    prefix = segment(source, 0, frames)
    check(duration(prefix) == frames, f"Short recording {leg}")
    approach = prefix + "," + walk
    folder = root / key
    slot = seed(folder, start)
    reference = observe(folder, args.observer, start, approach, room, location, party)
    total, saved = release(folder, args.exe, slot, "approach", CONTINUE, approach + "," + SAVE + ",N120")
    check(saved.read_bytes() == reference.read_bytes(), f"Release differed from observer at {room}")
    if location == (10, 30, 1):
        check_attack(folder, args.observer, saved)
    for name, menu, wait in (("launcher", CONTINUE, "N70"), ("title", TITLE, SELECT + ",N86")):
        before = read(saved, room)
        raw = saved.read_bytes()
        count, saved = release(folder, args.exe, slot, name, menu, wait + "," + SAVE + ",N120")
        total += count
        check(slot.with_suffix(".sav.bak").read_bytes() == raw, f"Wrong backup {room} {name}")
        check_resume(before, read(saved, room), f"{room} {name}")
    print("PASS", key, total, "release frames", flush=True)
    return total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for label in ("campaign", "city", "island"):
        parser.add_argument(label, type=Path)
    parser.add_argument("--observer", type=Path)
    parser.add_argument("--exe", type=Path, default=EXE)
    parser.add_argument("--jobs", type=int, choices=range(1, 7), default=2)
    parser.add_argument("--only", action="append", choices=["-".join(map(str, loc)) for loc in ROUTES],
                        help="Replay a single world-area-variant. Repeat for additional locations.")
    args = parser.parse_args()
    args.observer = (args.observer or test_binary()).resolve(strict=True)
    args.exe = args.exe.resolve(strict=True)
    for label in ("campaign", "city", "island"):
        setattr(args, label, private(getattr(args, label)))
    expected = {(w, a, v): bool(party) for w, a, v, party in placements() if w != 99}
    check(expected.keys() == ROUTES.keys(), "Reconcile the route list with the installed content")
    if args.only:
        expected = {loc: flag for loc, flag in expected.items() if "-".join(map(str, loc)) in args.only}
    sources = [args.city, args.island] + [args.campaign / str(leg) for leg in
               {v[0] for v in ROUTES.values() if isinstance(v[0], int)}]
    files = {private(p / name): digest(private(p / name)) for p in sources
             for name in ("start.sav", "buttons.txt")}
    root = private(Path(tempfile.mkdtemp(dir=ROOT / "checks", prefix="r8-arrivals-")))
    print(root, digest(args.exe), digest(args.observer), flush=True)
    total = 0
    failures = []
    try:
        # Pilot mode suppresses multi-gigabyte frame logs. Only button commands
        # are sent. Each approach and both Continues use fresh processes.
        with patch.dict(os.environ, {"WF_MUSEUM_PILOT": "1"}), ThreadPoolExecutor(args.jobs) as pool:
            jobs = {pool.submit(approach_one, args, root, loc, flag): loc for loc, flag in expected.items()}
            for job in as_completed(jobs):
                try:
                    total += job.result()
                except Exception as exc:
                    failures.append(jobs[job])
                    print("FAIL", jobs[job], exc, flush=True)
    finally:
        check(all(digest(p) == old for p, old in files.items()), "Changed an earned input")
    check(not failures, f"Review failed locations {failures}")
    print(f"PASS {len(expected)} earned arrivals, {2 * len(expected)} cold saves, {total} release frames")


if __name__ == "__main__":
    main()
