"""Replay the school race from an earned save and verify the exact museum reward cutoff."""
import argparse
from datetime import datetime
from itertools import repeat, zip_longest
import json
import os
from pathlib import Path
import subprocess
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r4_replay import ROOT, check, commands, digest, private

SLOT = ROOT / "checks/r4close/stable/run022/start.sav"
SOURCE = ROOT / "checks/museumR4/city"
HASHES = {
    "start.sav": "235f23bf554cb3e5ec0920928f150de9502e383d7feed22403972245a5c475be",
    "starting.txt": "ea21d5fb1531bfcd0aa9bf33553afb67e5811035daa9aabffeac8a621da6df5b",
    "fast.txt": "0592332efd4653198b80f49634746577b4a647a760225a39e4b20e201afaaafd",
    "slow.txt": "ac73cce132d72b849850b58b67107501d370a4805f4dab702abe7bc4818f14fe",
}
LIMIT = 1027


def cases(prefix, fast, slow):
    check(fast.startswith(prefix + ",") and slow.startswith(prefix + ","), "Different starts")
    yield "fast", fast + ",N400", 941
    yield "slow", slow + ",N400", 1614
    # Both boundary trials use the fast run. Only the idle period changes.
    for delay in (86, 87):
        yield str(941 + delay), prefix + f",N{delay}" + fast[len(prefix):] + ",N400", 941 + delay


def bits(flags, start, width):
    return sum(1 << i for i in range(width) if start + i in flags)


def verify(rows, steps, expected):
    """Require one complete race, every controller sample and the final record."""
    start = stop = award = None
    laps = 0
    enrolled = ready = False
    masks = (value for key, count in steps for value in repeat(key, count))
    for frame, (row, mask) in enumerate(zip_longest(rows, masks), 1):
        check(row is not None and mask is not None and row["frame"] == frame
              and row["held"] == mask, "Incomplete or changed controls")
        running, elapsed = row["stopwatch"]
        count = row["supplies"][61]
        check(234 not in row["story_flags"], "Already donated")
        nodes = {node[0] for node in row["nodes"]}
        if start is None:
            check(not count, "Reward held before race")
            enrolled |= 162 in nodes
            ready |= enrolled and 163 in nodes
            if not running:
                continue
            check(ready, "Missing race start")
            start = frame
        check(row["area"][:2] == [3, 13] and not row["menu"], "Left the course")
        if stop is None:
            check(elapsed == frame - start, "Clock skipped or repeated a tick")
            lap = bits(row["story_flags"], 284, 2)
            check(lap in (laps, laps + 1), "Invalid lap sequence")
            laps = lap
            if not running:
                check(164 in nodes and laps == 3 and elapsed == expected, "Wrong finish")
                stop = frame
        else:
            check(not running and elapsed == expected, "Clock changed after finish")
        if count and award is None:
            check(stop is not None and 164 in nodes and expected <= LIMIT, "Invalid award")
            award = frame
        check(count == int(award is not None), "Lost or duplicate award")
    check(stop is not None and not row["running"] and frame >= stop + 400, "Unfinished race")
    check(bits(row["story_flags"], 293, 13) == expected, "Wrong school record")
    check((award is not None) == (expected <= LIMIT), "Wrong reward at cutoff")
    return dict(start=start, finish=stop, ticks=expected, award=award, frames=frame)


def replay(folder, binary, buttons, expected):
    folder.mkdir()
    (folder / "start.sav").write_bytes(private(SLOT).read_bytes())
    (folder / "buttons.txt").write_text(buttons, encoding="ascii")
    steps = list(commands(buttons))
    env = {k: v for k, v in os.environ.items() if not k.startswith("WF_")}
    env.update(WF_REPLAY_DIR=str(folder), WF_MUSEUM="1")
    with (folder / "observer.log").open("wb") as log:
        subprocess.run([binary, "--ignored", "--exact", "replay_test::trace_story", "--nocapture"],
                       cwd=folder, env=env, check=True, timeout=240, stdout=log, stderr=subprocess.STDOUT,
                       input=(" ".join(f"{key},{n}" for key, n in steps) + "\n").encode("ascii"))
    check(b"1 passed" in (folder / "observer.log").read_bytes(), "Missing race observer")
    check(digest(folder / "start.sav") == HASHES["start.sav"], "Changed race save")
    with (folder / "trace.jsonl").open("rb") as log:
        result = verify(map(json.loads, log), steps, expected)
    return dict(result, buttons=digest(folder / "buttons.txt"), trace=digest(folder / "trace.jsonl"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--out", type=Path,
                        default=ROOT / "checks/museumR4" / datetime.now().strftime("school-%Y%m%d-%H%M%S-%f"))
    args = parser.parse_args()
    source, output = private(args.source), private(args.out)
    binary = args.exe.resolve(strict=True)
    stamp = digest(binary)
    for name, sha in HASHES.items():
        path = SLOT if name == "start.sav" else source / name
        check(digest(private(path)) == sha, f"Unverified input {name}")
    output.mkdir(parents=True)
    controls = [(source / name).read_text(encoding="ascii").strip()
                for name in ("starting.txt", "fast.txt", "slow.txt")]
    results = {}
    for label, buttons, ticks in cases(*controls):
        results[label] = replay(output / label, binary, buttons, ticks)
        print(label, results[label], flush=True)
    check(digest(binary) == stamp, "Observer changed")
    report = dict(inputs=HASHES, observer=stamp, races=results)
    (output / "report.json").write_text(json.dumps(report, indent=2), encoding="ascii")
    print("Verified", output)


if __name__ == "__main__":
    main()
