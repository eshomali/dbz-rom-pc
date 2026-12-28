"""Reproduce the old Other World clock drift with private inputs and the native test binary.

Example: python -B tests/tournament_drift.py path/to/classic.txt path/to/buus_fury-HASH.exe
The optional --logic input is the little-endian u16 reference sampled on logic changes
during the local reset-1002 capture. It defaults to logic1002.raw beside classic.txt.
"""
import argparse
import itertools
import json
from pathlib import Path
import struct
import tempfile

from replay_trace import KEYS, ROOT, Trace, check, commands

START = 1 << 3
RIGHT = 1 << 4
# Frame counts in this particular recording. The capture arrived at the mansion
# three logic ticks later than the original manifest's 12448.
SNAKE, MANSION = 6290, 13630
LOGIC_SNAKE, LOGIC_MANSION = 5952, 12451
FIRST, STOP = 7938, 8048  # Zero-based video offsets. Trace frames are one-based.


def video_keys(path):
    keys = []
    for mask, count in commands(path.read_text(encoding="ascii").strip()):
        check(count > 0, "Non-positive input duration")
        keys.extend([mask] * min(MANSION - len(keys), count))
        if len(keys) == MANSION:
            break
    check(len(keys) == MANSION, "Expected the recording from the title through Snake Way")
    check(keys[FIRST:STOP] == [RIGHT | START, RIGHT] * 55, "Wrong START block in reference")
    return keys


def replay(exe, directory, keys):
    def chord(mask):
        return "".join(c for i, c in enumerate(KEYS) if mask & (1 << i)) or "N"

    with Trace(directory, binary=exe) as trace:
        trace.play(",".join(f"{chord(k)}{sum(1 for _ in g)}" for k, g in itertools.groupby(keys)))
    return directory / "trace.jsonl"


def rows(path, keys):
    with path.open(encoding="utf8") as source:
        for frame, (raw, key) in enumerate(itertools.zip_longest(source, keys), 1):
            check(raw is not None and key is not None, f"Trace length mismatch at {frame} in {path}")
            row = json.loads(raw)
            check((row["frame"], row["held"]) == (frame, key), f"Trace desync at {frame} in {path}")
            yield row


def compare(left, right):
    # Compare every observed property. Report the first changes rather than
    # attributing later RNG or script changes to a different combat outcome.
    first = {}
    samples = {}
    for a, b in zip(left, right, strict=True):
        frame = a["frame"]
        for field in a:
            if field not in first and a[field] != b[field]:
                first[field] = frame
        if frame in (FIRST, FIRST + 1, FIRST + 2, 7956, 7988, 8020, MANSION):
            samples[frame] = (a, b)
    return {"first_difference": first, "samples": samples}


def clock_reference(path, video):
    # Keep the same native title sequence. From the first controllable
    # Snake Way position, use the recorded game updates including menu input.
    with path.open("rb") as source:
        source.seek(2 * LOGIC_SNAKE)
        data = source.read(2 * (LOGIC_MANSION - LOGIC_SNAKE))
    check(len(data) == 2 * (LOGIC_MANSION - LOGIC_SNAKE), "Short logic capture")
    logic = [mask for mask, in struct.iter_unpack("<H", data)]
    check(all(mask < 1024 for mask in logic), "Invalid logic mask")
    return video[:SNAKE] + logic


def clock_compare(video_rows, logic_rows):
    # Local reset-1002 measurements of the original logic counter (0x03000F94).
    # Both clocks press START. While the menu draws or closes, video frames
    # 7956..7960 and 7964..7986 repeat the last logical frame.
    window = dict(zip(range(7938, 7956), range(7361, 7379), strict=True))
    window.update(dict.fromkeys(range(7956, 7961), 7378))
    window.update({7961: 7379, 7962: 7380})
    window.update(dict.fromkeys(range(7963, 7987), 7381))
    window.update({8100: 7468, 8127: 7495})
    raw = {row["frame"]: row for row in video_rows if row["frame"] in window}
    wanted = set(window.values())
    timed = {}
    route = []
    for row in logic_rows:
        counter = row["frame"] - SNAKE + LOGIC_SNAKE
        if counter in wanted:
            timed[counter] = row
        if row["frame"] >= SNAKE and (not route or route[-1][1] != row["area"]):
            route.append((row["frame"], row["area"]))
    first = {}
    for frame, counter in window.items():
        a, b = raw[frame], timed[counter]
        if counter != window.get(frame - 1):
            check(a["held"] == b["held"], f"Control mismatch at video frame {frame} / logic {counter}")
        for field in ("menu", "player", "area", "rng", "party", "flags", "nodes", "collision"):
            if a[field] != b[field] and field not in first:
                first[field] = (frame, counter, a[field], b[field])
    return {"route": route, "end": row, "first_in_window": first}


def verify(report):
    first = report["first_difference"]
    expected = {
        "held": 7939, "press": 7939, "menu": 7939, "player": 7940, "tick": 7940,
        "fade": 7956, "collision": 7986, "area": 7988, "rng": 7988, "last": 7988,
    }
    check(min(first.values(), default=0) == 7939, "Shared prefix diverged")
    check(all(first.get(k) == v for k, v in expected.items()), f"Changed first differences {first}")
    check(not {"current", "party", "flags", "nodes", "running", "enemies"} & first.keys(),
          "Unexpected change in the party, XP, combat, flags or active script")
    snap = report["samples"]
    raw, masked = snap[7939]
    check(raw["menu"] == "Status" and masked["menu"] is None and raw["press"] == START,
          "START did not open Status")
    check(raw["player"][:2] == masked["player"][:2] == [945, 169]
          and raw["collision"] == [1] * 5, "Unexpected Snake Way position or collision")
    raw, masked = snap[7940]
    check(raw["tick"] == snap[7939][0]["tick"] == masked["tick"] - 1
          and raw["player"][:2] == [945, 169] and masked["player"][:2] == [947, 169],
          "Expected movement to pause during Status")
    raw, masked = snap[8020]
    check(raw["area"] == [1, 1, 1] and masked["area"] == [1, 2, 1] and masked["fade"] == "Normal",
          "Expected only the START-masked branch to cross the first exit")
    check(snap[MANSION][0]["area"] == [1, 2, 1], "The original recording no longer stalls")
    if "logic" in report:
        timed = report["logic"]
        delta = timed["first_in_window"]
        check(delta["menu"] == (7957, 7378, None, "Status"), "Unexpected START timing")
        check(delta["player"][:2] == (7974, 7381) and delta["player"][2][:2] == [947, 169]
              and delta["player"][3][:2] == [945, 169], "Unexpected clock movement drift")
        check([a for _, a in timed["route"]] == [[1, n, 1] for n in (1, 2, 5, 3, 4, 10)],
              "Unexpected logic-clock path")
        end = timed["end"]
        check(end["player"][:2] == [272, 248] and end["menu"] is None and not end["busy"]
              and not end["running"] and end["fade"] == "Normal", "Mansion control was not restored")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("classic", type=Path)
    parser.add_argument("exe", type=Path)
    parser.add_argument("--logic", type=Path)
    args = parser.parse_args()
    video = video_keys(args.classic)
    masked = video.copy()
    for i in range(FIRST, STOP):
        masked[i] &= ~START
    exe = args.exe.resolve(strict=True)
    checks = ROOT / "checks" / "r1-agent"
    checks.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="tournament-drift-", dir=checks))
    print(f"Private traces in {out}", flush=True)
    original = replay(exe, out / "video", video)
    edited = replay(exe, out / "without-start", masked)
    report = compare(rows(original, video), rows(edited, masked))
    logic = args.logic or args.classic.with_name("logic1002.raw")
    if args.logic or logic.is_file():
        timed = clock_reference(logic, video)
        path = replay(exe, out / "logic", timed)
        report["logic"] = clock_compare(rows(original, video), rows(path, timed))
    (out / "comparison.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    verify(report)
    print("PASS START-only comparison, Status 7939, movement 7940, fade 7956, area and RNG 7988")
    if "logic" in report:
        print("PASS clock comparison, menu 7957, position 7974, route", report["logic"]["route"])
    else:
        print("SKIP clock comparison, provide --logic for the local reset-1002 capture")


if __name__ == "__main__":
    main()
