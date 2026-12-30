"""Replay private Classic inputs from an empty title launch and compare a second engine run."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from campaign import CONTINUE, ROOT, TITLE, check
from r4_replay import digest, private
from r8_saves import launch
from r9_import import environment
from replay_trace import Trace, commands, test_binary


SLOT = Path("saves/slot1.sav")
STEP = 600


def groups(script):
    """Split holds exactly on sample boundaries without adding release frames."""
    group = []
    left = STEP
    for token in script.split(","):
        buttons = token.rstrip("0123456789")
        count = int(token[len(buttons):] or 1)
        while count:
            n = min(count, left)
            group.append(buttons + str(n))
            count -= n
            left -= n
            if left == 0:
                yield ",".join(group)
                group = []
                left = STEP
    if group:
        yield ",".join(group)


def observe(out, script, binary):
    rows = []
    target = out / "observer"
    with Trace(target, binary=binary) as trace, (out / "observer.jsonl").open("x", encoding="utf8") as stream:
        check(trace.state["menu"] == "Title" and trace.state["frame"] == 0, "Expected a fresh Classic title")
        for group in groups(script):
            state = trace.play(group)
            row = {k: state[k] for k in ("frame", "tick", "area", "menu")}
            print(json.dumps(row), file=stream)
            rows.append(row)
    return rows


def run(out, game, source, total):
    profile = out / "profile"
    profile.mkdir()
    samples = out / "samples"
    cmd = [game / "bin/buus-fury.exe", "--headless", "--data", profile, "--content", game / "userdata/content",
           "--no-mods", "--launcher", "--launcher-keys", TITLE, "--size", "240x160", "--input-file", source,
           "--frames", str(total), "--dump", samples, "--dump-every", str(STEP)]
    started = last = time.monotonic()
    longest = written = 0
    path = samples / "state.jsonl"
    with (out / "player.log").open("xb") as log, subprocess.Popen(
            cmd, cwd=game, env=environment(), stdout=log, stderr=subprocess.STDOUT) as proc:
        try:
            while proc.poll() is None:
                now = time.monotonic()
                length = path.stat().st_size if path.exists() else 0
                if length > written:
                    if written:
                        longest = max(longest, now - last)
                    else:
                        print("First sample after", round(now - started, 3), "seconds", flush=True)
                    written, last = length, now
                check(now - last < (10 if written else 120), "Classic player stalled")
                time.sleep(.1)
        except BaseException:
            if proc.poll() is None:
                proc.terminate()
            raise
    log = (out / "player.log").read_bytes()
    check(proc.returncode == 0 and f"{total} steps (".encode() in log, "Classic did not finish the input")
    print("Player seconds", round(time.monotonic() - started, 3), "max polling interval", round(longest, 3))


def verify(out, game, *, opening):
    record = json.loads((out / "build.json").read_text())
    total = record["frames"]
    engine = game / "bin/buus-fury.exe"
    check(digest(engine) == record["release"] and digest(out / "buttons.txt") == record["buttons"],
          "Player or recording changed")
    observed = [json.loads(line) for line in (out / "observer.jsonl").read_bytes().splitlines()]
    states = [json.loads(line) for line in (out / "samples/state.jsonl").read_bytes().splitlines()]
    check(len(states) == total // STEP and len(observed) == (total + STEP - 1) // STEP
          and observed[-1]["frame"] == total, "Incomplete run")
    for i, row in enumerate(states):
        sample = observed[i]
        check(row["dump"] == sample["frame"] == (i + 1) * STEP, "Missing controller sample")
        area = sample["area"]
        expected = f"{area[0]}-{area[1]}" if area else None
        check((row["field"] or {}).get("area") == expected and row["frame"] == sample["tick"],
              f"Released game differs from observer at {sample['frame']}")
    slot = out / "profile" / SLOT
    saved = digest(slot)
    check(saved == digest(out / "observer" / SLOT), "Manual saves differ")
    check(not (slot.parent / "legacy-one").exists(), "Classic created a connected slot")
    if opening:
        check(observed[-1]["area"][:2] == [1, 10], "Expected the mansion opening")
        print("PASS opening", len(states), "matching samples", saved)
        return
    flags = {f for row in states if row["story"] for f in row["story"]["flags"]}
    check({53, 77, 149} <= flags, "Missing story milestones")
    after = next(i for i, row in enumerate(states) if row["story"] and 149 in row["story"]["flags"])
    credits = [r["frame"] for r in observed[after:] if r["menu"] == "Credits"]
    check(credits, "No ending credits after Kid Buu")
    title = [r["frame"] for r in observed if r["menu"] == "Title" and r["frame"] > credits[-1]]
    check(title, "No title after credits")
    resumed = Path(tempfile.mkdtemp(dir=out, prefix="continue-"))
    copy = resumed / SLOT
    copy.parent.mkdir()
    shutil.copyfile(slot, copy)
    log = launch(engine, resumed, "--launcher", "--launcher-keys", CONTINUE, "--frames", "600",
                 "--dump", resumed / "samples", "--dump-every", "100", content=game / "userdata/content")
    resume = json.loads((resumed / "samples/state.jsonl").read_bytes().splitlines()[-1])
    check("600 steps (" in log and digest(copy) == saved and 149 in resume["story"]["flags"],
          "Final save could not resume")
    print("PASS", total, "frames,", len(states), "matching samples, credits", credits[0],
          "title", title[0], "Continue", resume["field"]["area"], saved)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("install", type=Path)
    parser.add_argument("buttons", type=Path, nargs="?", help="Private uninterrupted recording under checks")
    parser.add_argument("--review", type=Path, help="Review a previous private output folder")
    args = parser.parse_args()
    game = args.install.resolve(strict=True)
    if args.review:
        check(not args.buttons, "Review takes an output folder only")
        verify(private(args.review), game, opening=False)
        return
    opening = args.buttons is None
    source = ROOT / "tests/inputs/story-first-save.txt" if opening else private(args.buttons)
    script = source.read_text(encoding="ascii").strip()
    total = sum(n for _, n in commands(script))
    check(0 < total <= 6_000_000, "Outside observer bounds")
    (ROOT / "checks").mkdir(exist_ok=True)
    out = private(Path(tempfile.mkdtemp(prefix="classic9-", dir=ROOT / "checks")))
    print(out, total, flush=True)
    recorded = out / "buttons.txt"
    recorded.write_text(script, encoding="ascii")
    binary = test_binary()
    record = dict(frames=total, release=digest(game / "bin/buus-fury.exe"), observer=digest(binary),
                  buttons=digest(recorded))
    (out / "build.json").write_text(json.dumps(record, indent=2))
    # Keep one observation per input group instead of logging millions of lines.
    # Trace.play accepts only button masks and durations. No bookmark commands.
    for key in list(os.environ):
        if key.startswith("WF_"):
            del os.environ[key]
    os.environ["WF_MUSEUM_PILOT"] = "1"
    with ThreadPoolExecutor(max_workers=1) as executor:
        task = executor.submit(observe, out, script, binary)
        run(out, game, recorded, total)
        task.result()
    verify(out, game, opening=opening)


if __name__ == "__main__":
    main()
