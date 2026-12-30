"""Measure a long Windows field replay against a completed R9 visual run."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

from campaign import CONTENT, CONTINUE, EXE, ROOT, check
from journal import receipts
from legacy_one import ARGS, read
from r4_replay import digest, private
from r7_journal import seed
from r9_windows import process_memory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path, help="The full subdirectory from r9_visual.py")
    parser.add_argument("--exe", type=Path, default=EXE)
    parser.add_argument("--content", type=Path, default=CONTENT)
    args = parser.parse_args()
    buttons = private(args.run / "buttons.txt")
    expected = private(args.run / "profile/saves/legacy-one/slot1.sav")
    source = private(expected.with_suffix(".sav.bak"))
    read(source, "ii.future.training")
    before = [digest(p) for p in (buttons, expected, source, args.exe)]
    out = private(Path(tempfile.mkdtemp(prefix="r9-session-", dir=ROOT / "checks")))
    slot = seed(out, source)
    print(out, before[-1], flush=True)
    cmd = [args.exe.resolve(), "--headless", "--content", args.content.resolve(), "--data",
           out / "profile", "--no-mods", *ARGS, "--launcher-keys", CONTINUE,
           "--input-file", buttons, "--frames", "94560", "--size", "240x160",
           "--dump", out, "--dump-every", "240"]
    env = {k: v for k, v in os.environ.items() if not k.startswith("WF_")}
    samples = []
    with (out / "log.txt").open("wb") as log, subprocess.Popen(
            cmd, cwd=ROOT, env=env, stdout=log, stderr=log) as game:
        start = time.monotonic()
        try:
            while game.poll() is None:
                elapsed = time.monotonic() - start
                check(elapsed < 900, "Long replay timed out")
                try:
                    working, committed = process_memory(game.pid)
                except OSError:
                    if game.poll() is not None:
                        break
                    raise
                samples.append([round(elapsed, 2), working, committed])
                time.sleep(.5)
        finally:
            if game.poll() is None:
                game.terminate()
                game.wait(timeout=15)
    check(game.returncode == 0, "Failed replay")
    check(len(samples) > 1, "No process samples")
    (out / "memory.json").write_text(json.dumps(samples), encoding="utf8")
    dumps = [json.loads(line)["dump"] for line in (out / "state.jsonl").read_bytes().splitlines()]
    check(dumps == list(range(240, 94561, 240)), "Incomplete field session")
    check(len(receipts(read(slot, "ii.area.263"))) == 52, "Journal not saved")
    check(slot.read_bytes() == expected.read_bytes(), "Replay changed the saved result")
    check(before == [digest(p) for p in (buttons, expected, source, args.exe)], "Inputs changed")
    print("PASS 94,560 frames, 52 receipts and identical save, samples", len(samples),
          "peak working/private MiB", max(r[1] for r in samples), max(r[2] for r in samples),
          "last", samples[-1])


if __name__ == "__main__":
    main()
