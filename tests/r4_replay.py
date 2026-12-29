"""Capture pixel contributions during controller replays in fresh Windows profiles."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from campaign import ROOT, check
from replay_trace import commands, test_binary


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def private(path):
    path = path.resolve()
    # On Windows realpath can return the extended spelling for a path that
    # another worker is creating. Normalize only absolute local drive paths.
    if os.name == "nt" and str(path).startswith("\\\\?\\") and str(path)[5:7] == ":\\":
        path = Path(str(path)[4:]).resolve()
    check(path.is_relative_to(ROOT / "checks") and path != ROOT / "checks", f"Use a private checks subfolder, got {path}")
    return path


def capture(binary, output, controls, slot=None, expected=None, content=None, compare=None, *, museum=False):
    output = private(output)
    output.mkdir(parents=True)
    if slot:
        shutil.copyfile(private(slot), output / "start.sav")
    script = output / "buttons.txt"
    shutil.copyfile(private(controls), script)
    steps = list(commands(script.read_text(encoding="ascii").strip()))
    frames = sum(n for _, n in steps)
    if expected:
        check(frames == expected["frames"] and digest(script) == expected["buttons"]
              and digest(output / "start.sav") == expected["start"], "Unexpected route inputs")
    env = dict(os.environ, WF_REPLAY_DIR=str(output), WF_R4_PIXELS="1", WF_R4_SCRIPTS="routes")
    # Final runs always log every frame. Never inherit exploratory bookmarks.
    env.pop("WF_MUSEUM_PILOT", None)
    env.pop("WF_MUSEUM", None)
    if museum:
        env["WF_MUSEUM"] = "1"
    env.pop("WF_CLASSIC", None)
    env.pop("WF_LEGACY_TEST_CONTENT", None)
    if content:
        env["WF_LEGACY_TEST_CONTENT"] = str(content.resolve(strict=True))
    with (output/"stdout.log").open("wb") as out, (output/"stderr.log").open("wb") as err:
        subprocess.run([binary, "--ignored", "--exact", "replay_test::trace_story", "--nocapture"],
                       env=env, cwd=ROOT, check=True, stdout=out, stderr=err,
                       input=(" ".join(f"{key},{count}" for key, count in steps)+"\n").encode(), timeout=1500)
    check("test result: ok. 1 passed" in (output/"stdout.log").read_text(errors="replace"), "Missing run result")
    stream = output / "trace.jsonl"
    trace = digest(stream)
    slot_out = output / "saves/legacy-one/slot1.sav"
    final = digest(slot_out) if slot_out.exists() else None
    if expected:
        check(expected["trace"] == trace and expected["final"] == final, f"Replay diverged in {output.name}")
    if compare:
        baseline = private(compare)
        previous = json.loads((baseline / "verified.json").read_bytes())
        check(previous["trace"] == digest(baseline / "trace.jsonl") == trace
              and previous["slot"] == final and previous["buttons"] == digest(script)
              and previous["frames"] == frames, f"Controller run changed in {output.name}")
        for name in ("start.sav", "saves/legacy-one/slot1.sav"):
            check((baseline/name).exists() == (output/name).exists()
                  and (not (output/name).exists() or digest(baseline/name) == digest(output/name)),
                  f"Slot mismatch for {name}")
    seen = (output / "pixels.jsonl").read_bytes().splitlines()
    with stream.open("rb") as f:
        f.seek(max(0, stream.stat().st_size-65536))
        last = json.loads(f.readlines()[-1])
    check(last["frame"] == frames and seen, f"Incomplete {output.name}")
    data = dict(observer=digest(binary), trace=trace, slot=final, buttons=digest(script), frames=frames,
                records=len(seen), verified=bool(expected or compare), area=last["area"],
                samples=digest(output / "pixels.jsonl"))
    (output/"verified.json").write_text(json.dumps(data), encoding="utf8")
    print(output.name, frames, len(seen), "draws", last["area"], flush=True)
    return data


def main(args):
    binary = (args.exe or test_binary()).resolve(strict=True)
    root = private(args.out)
    if args.buttons:
        return capture(binary, root, args.buttons, args.slot, content=args.content, compare=args.compare)
    check(not args.compare and not args.slot and not args.content, "Use --buttons for custom fixtures")
    source = private(args.earned)
    root.mkdir(parents=True, exist_ok=True)
    data = json.loads(source.read_bytes())
    check(data["schema"] == 1 and not data["pending"], "Use a complete earned route report")
    def visit(pair):
        trace, row = pair
        name = row["directory"]
        check(Path(name).name == name and name.startswith("run"), "Bad fixture name")
        folder = source.parent / name
        dest = private(root/name)
        if args.resume and (dest/"verified.json").is_file():
            proof = json.loads((dest/"verified.json").read_bytes())
            check(proof["observer"] == digest(binary) and proof["verified"]
                  and digest(dest/"trace.jsonl") == proof["trace"] == trace
                  and digest(dest/"saves/legacy-one/slot1.sav") == proof["slot"] == row["final"]
                  and digest(dest/"start.sav") == row["start"] and digest(dest/"buttons.txt") == row["buttons"]
                  and proof["frames"] == row["frames"], f"Stale replay {name}")
            return proof
        return capture(binary, root/name, folder/"buttons.txt", folder/"start.sav",
                       dict(row, trace=trace), args.content)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = list(pool.map(visit, data["runs"].items()))
    print("Verified", len(results), "runs and", sum(r["frames"] for r in results), "ticks")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--earned", type=Path)
    src.add_argument("--buttons", type=Path)
    parser.add_argument("--slot", type=Path)
    parser.add_argument("--compare", type=Path, help="Require a matching earlier --buttons trace and saves")
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--content", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--resume", action="store_true", help="Recheck complete runs before continuing")
    main(parser.parse_args())
