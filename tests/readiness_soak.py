"""Keep an earned Trilogy field running on a private Windows desktop, checking live responses."""
import argparse
import json
import os
from pathlib import Path
import shutil
import tempfile
import time

from campaign import CONTENT, EXE, ROOT, check
from r4_replay import digest, private
from r9_launcher_window import finish, post, require, send
from r9_windows import memory, quantiles, rows, until, window


def exercise(hwnd, log):
    # Hold Guard briefly. A held key must clear before the menu is opened.
    code = 1 + (0x1F << 16)
    require(post(hwnd, 0x100, ord("S"), code))
    try:
        held = until(log, lambda r: r.active and not r.paused)
    finally:
        require(post(hwnd, 0x101, ord("S"), code | 0xC0000000))
    until(log, lambda r: not r.active and r.frame > held.frame)
    send(hwnd, "back")
    paused = until(log, lambda r: r.paused and r.menu)
    send(hwnd, "back")
    return until(log, lambda r: not r.paused and not r.menu and r.frame > paused.frame)


def summarize(log, first, last):
    previous = first
    frames, callbacks = [], []
    for r in rows(log):
        if first.us < r.us <= last.us:
            check(r.us >= previous.us and not r.blurred, "Clock or focus changed")
            frames.append(r.us - previous.us)
            if r.gap_us:
                callbacks.append(r.gap_us)
            previous = r
    check(previous == last, "Last sample missing from window log")
    return dict(presents=len(frames), present_ms=quantiles(frames), callback_ms=quantiles(callbacks))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slot", type=Path, help="Earned, safe Trilogy save at the mansion pad")
    parser.add_argument("--minutes", default=120, type=int)
    parser.add_argument("--exe", default=EXE, type=Path)
    args = parser.parse_args()
    check(os.name == "nt" and args.minutes > 0, "Use a positive duration on Windows")
    source = private(args.slot)
    original = digest(source)
    root = private(Path(tempfile.mkdtemp(prefix="readiness-soak-", dir=ROOT / "checks")))
    exe = root / "soak.exe"
    shutil.copyfile(args.exe, exe)
    check(digest(exe) == digest(args.exe), "Build changed")
    slot = root / "saves/legacy-one/slot1.sav"
    slot.parent.mkdir(parents=True)
    shutil.copyfile(source, slot)
    settings = dict(view="gba:0", volume=0, fullscreen=False, disabled_mods=[],
                    battle={}, classic_default=True)
    (root / "settings.json").write_text(json.dumps(settings), encoding="utf8")
    print(root, digest(exe), flush=True)
    log = root / "window.log"
    with window(root, exe, "--window", "--launcher", "--no-mods", "--content", CONTENT,
                "--data", root, "--campaign", "legacy-one") as (hwnd, cls, title, proc):
        check(cls != "#32770" and title.startswith("Legacy I + II"), title)
        time.sleep(1)
        for action in ("enter", "down", "enter"):
            send(hwnd, action)
        until(log, lambda r: r.frame >= 180 and r.audio > 0, 240)
        first = previous = exercise(hwnd, log)
        start = time.monotonic()
        target = args.minutes * 60
        cycles = 0
        peak = 0
        print("Live field and guard, pause and resume confirmed", flush=True)
        with (root / "samples.jsonl").open("w", encoding="utf8") as stream:
            while True:
                elapsed = time.monotonic() - start
                if elapsed >= cycles * 60:
                    exercise(hwnd, log)
                    cycles += 1
                sample = until(log, lambda r: r.frame > previous.frame and r.audio > previous.audio)
                check(not (sample.blurred or sample.paused or sample.menu), "Unexpected pause")
                working, committed = memory(hwnd)
                peak = max(peak, committed)
                result = dict(seconds=round(elapsed, 2), frames=sample.frame-first.frame,
                              callbacks=sample.audio-first.audio, cycles=cycles,
                              working_mib=working, private_mib=committed)
                print(json.dumps(result), file=stream, flush=True)
                previous = sample
                if elapsed >= target:
                    break
                time.sleep(min(5, target-elapsed))
        finish(hwnd, proc)
    check(digest(source) == digest(slot) == original, "Unrequested slot change")
    result.update(summarize(log, first, sample), peak_private_mib=peak, exe=digest(exe),
                  quantiles=["median", "p95", "p99", "max"])
    (root / "results.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    check(result["callback_ms"][-1] < 250, "Audio callback stalled")
    check(result["present_ms"][-1] < 10000, "No presentation for ten seconds")
    check(result["frames"] >= 50 * target and cycles >= args.minutes, "Insufficient active time")
    print("PASS", result, flush=True)


if __name__ == "__main__":
    main()
