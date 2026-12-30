"""Play one private Phase 8H controller route on a fresh Windows release profile."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

from campaign import check, ROOT, EXE, CONTENT, QUICK, CONTINUE
from legacy_one import ARGS, read
from replay_trace import commands
from r4_replay import private, digest

SLOT = Path("saves/legacy-one/slot1.sav")
KINDS = {"main", "mixed", "full"}
CHECKS = ROOT / "checks"


def plan(path, archive=None):
    data = json.loads(private(path).read_bytes())
    check(data["route"] in KINDS and data["legs"], "Choose a campaign route")
    names = set()
    for index, leg in enumerate(data["legs"]):
        name = leg["name"]
        check(re.fullmatch("[a-z0-9-]{1,32}", name) and name not in names
              and name not in {"observer", "profile"}, "Invalid or duplicate leg")
        names.add(name)
        check(not leg.get("crossing") and (index != 0 or leg["room"] == "ii.area.263"),
              "Save on the final Legacy II pad before continuing")
        source = private(archive / name / "buttons.txt" if archive else CHECKS / leg["input"])
        check(source.suffix == ".txt" and source.is_file(), "Use private button scripts only")
        inputs = source.read_text("ascii").strip()
        check(sha256(inputs.encode()).hexdigest() == leg["sha256"], f"Changed controls at {name}")
        check(sum(n for _, n in commands(inputs)) == leg["frames"] > 0, f"Input length at {name}")
        leg["buttons"] = inputs
    check(len(names) > 2, "Expected an opening, story and postgame")
    return data


def launch(profile, *args):
    return [EXE, "--headless", "--content", CONTENT, "--data", profile, "--no-mods", *ARGS, *args]


def environment():
    return {k: v for k, v in os.environ.items() if not k.startswith("WF_")}


def observe_progress(proc, path, start, label):
    """Check the elapsed interval before new bytes can reset the deadline."""
    last, size = start, 0
    while True:
        done = proc.poll() is not None
        length = path.stat().st_size if path.exists() else 0
        now = time.monotonic()
        gap = now - last
        check(gap < (10 if size else 120), f"{label} stalled for {gap:.3f}s at byte {size}")
        if done:
            return
        if length > size:
            yield now, length
            last, size = now, length
        time.sleep(.10)


def run(profile, dest, leg, first, *, executable=EXE, measure_load=False):
    script = dest / "buttons.txt"
    script.write_text(leg["buttons"], encoding="ascii")
    frames = leg["frames"]
    # The native menu also offers Quit Game, one row below Quit to Main Menu.
    exit_keys = ",".join(f"{frames}:{key}" for key in ("Escape", "ArrowUp", "ArrowUp", "Enter"))
    cmd = launch(profile, "--launcher-keys", QUICK if first else CONTINUE, "--input-file", script,
                 "--host-keys", exit_keys, "--frames", str(frames + 1), "--dump", dest,
                 "--dump-every", str(min(900, frames)))
    log = dest / "release.log"
    cmd[0] = executable
    env = environment()
    if measure_load:
        env["WF_STARTUP_TIMING"] = "1"
    state = dest / "state.jsonl"
    start = last = time.monotonic()
    intervals = []
    with log.open("wb") as stream, (dest / "time.csv").open("w", encoding="ascii") as record:
        print("seconds,state_bytes", file=record)
        with subprocess.Popen(cmd, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, env=env) as proc:
            try:
                for now, length in observe_progress(proc, state, start, dest.name):
                    intervals.append(now - last)
                    print(f"{now-start:.4f},{length}", file=record, flush=True)
                    last = now
            except BaseException:
                if proc.poll() is None:
                    proc.terminate()
                raise
    elapsed = time.monotonic() - start
    output = log.read_bytes()
    check(proc.returncode == 0 and output.count(b"system menu:") == 1
          and f"QuitToLauncher at host frame {frames}".encode() in output,
          f"Missing menu exit at {dest.name}, see {log}")
    dumps = [json.loads(line)["dump"] for line in state.read_bytes().splitlines()]
    step = min(900, frames)
    check(dumps == list(range(step, frames + 1, step)), "Missing game samples")
    return dict(seconds=round(elapsed, 3), dumps=len(dumps), startup=round(intervals[0], 3) if intervals else None,
                longest_poll_gap=round(max([*intervals[1:], elapsed - (last - start)]), 3) if intervals else None)


def play(out, route, legs):
    profile = out / "profile"
    profile.mkdir()
    slot = profile / SLOT
    previous = None
    release = digest(EXE)
    result = dict(route=route, release=release, legs=[])
    for leg in legs:
        name = leg["name"]
        dest = out / name
        dest.mkdir()
        check(digest(EXE) == release, "Changed Windows build")
        before = digest(slot) if slot.exists() else None
        check(previous == before, "Profile changed between launches")
        print("Playing", name, leg["frames"], flush=True)
        timing = run(profile, dest, leg, previous is None)
        doc = read(slot, leg["room"])
        story, progress = doc["story"], doc["progress"]
        quests = sum(v == "complete" for v in progress["quests"].values())
        claims = sorted(r for r in progress["rewards"] if r.startswith("optional."))
        credits = "iii.credits" in progress["events"]
        previous = digest(slot)
        history = ["era.i-to-ii"] if before is None else ["era.i-to-ii", "era.ii-to-iii"]
        check(before != previous and doc["history"][:len(history)] == history,
              f"Missing save or crossing at {name}")
        check(not (profile / "saves/slot1.sav").exists(), "Unexpected Classic save")
        (dest / "result.sav").write_bytes(slot.read_bytes())
        row = dict(name=name, room=doc["room"], before=before, after=previous, timing=timing,
                   frames=leg["frames"], buttons=leg["sha256"], quests=quests, credits=credits,
                   claims=len(claims), zenie=story["zenie"], time=story["play_frames"],
                   levels=[c["rec"]["level"] for c in story["chars"][:5]])
        result["legs"].append(row)
        (out / "run.json").write_text(json.dumps(result, indent=2), encoding="ascii")
        print(name, doc["room"], quests, credits, len(claims), row["levels"], row["zenie"], timing, flush=True)
        for k in ("quests", "credits", "claims", "zenie", "levels"):
            if k in leg:
                check(row[k] == leg[k], f"Unexpected {k} at {name}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path, help="Private JSON list of input scripts and expected outcomes")
    args = parser.parse_args()
    data = plan(args.plan)
    out = private(Path(tempfile.mkdtemp(prefix=f"phase8h-{data['route']}-", dir=CHECKS)))
    print(out, flush=True)
    (out / "plan.json").write_bytes(args.plan.read_bytes())
    result = play(out, data["route"], data["legs"])
    print("Finished", sum(r["frames"] for r in result["legs"]), "input frames", flush=True)


if __name__ == "__main__":
    main()
