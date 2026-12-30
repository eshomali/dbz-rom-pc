"""Exercise Trilogy menu and gameplay music on private Windows desktops, with silent output."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes as c
from itertools import groupby
import json
from pathlib import Path
import shutil
import sys
import tempfile
import time
from typing import NamedTuple

from campaign import ROOT, check
from legacy_one import read
from phase9_focus import attach, current_thread, set_desktop, window_thread
from phase9_pacing import key
from r4_replay import digest, private
from r5_native import SLOT
from r9_import import binary
from r9_launcher_window import P, api, finish, launch, require, send, user, w
from r9_windows import until


TITLE, KAME, LANDING, SKY, WEST = 45, 38, 28, 21, 6


class Music(NamedTuple):
    phase: str
    track: int
    starts: int
    active: int
    invalid: int


def music(path):
    # The asynchronous writer may be partway through the last line.
    data = path.read_bytes().rpartition(b"\n")[0]
    check(b"WF_DROPPED" not in data, "Incomplete music measurements")
    result = []
    for line in data.splitlines():
        if line.startswith(b"WF_MUSIC "):
            _, phase, *numbers = line.split()
            row = Music(phase.decode("ascii"), *map(int, numbers))
            check(not row.invalid, f"Invalid mixer output: {row}")
            result.append(row)
    return result


def playing(path, phase, track, starts, timeout=15):
    """Wait for actual nonzero buffers, including on an idle launcher before any key."""
    deadline = time.monotonic() + timeout
    expected = (phase, track, starts)
    first = None
    while time.monotonic() < deadline:
        rows = music(path)
        if rows:
            check(rows[-1].starts <= starts, f"Unexpected song restart waiting for {expected}: {rows[-1]}")
            if rows[-1].phase == phase:
                # Allow the launcher or field to take time loading, but give
                # the mixer a shorter deadline once the phase is presented.
                deadline = min(deadline, time.monotonic() + 10)
        if rows and rows[-1][:3] == expected:
            first = first or rows[-1]
            if rows[-1].active - first.active >= 45:
                return
        time.sleep(.1)
    raise AssertionError(f"Expected active music {expected}, last sample {rows[-1:]}")


def shift_escape(desk, hwnd):
    # Winit reads Shift from the receiving input queue. Join only that queue
    # on this never-activated desktop. No SendInput or global keyboard events.
    require(set_desktop(desk))
    source, target = current_thread(), require(window_thread(hwnd, None))
    require(attach(source, target, True))
    try:
        state = (c.c_ubyte * 256)()
        set_keys = api(user, "SetKeyboardState", w.BOOL, P)
        state[0x10] = state[0xA0] = 0x80
        require(set_keys(state))
        key(hwnd, 16, 42, True)
        time.sleep(.1)
        send(hwnd, "back")
        state[0x10] = state[0xA0] = 0
        require(set_keys(state))
        key(hwnd, 16, 42, False)
    finally:
        require(attach(source, target, False))


def walk(hwnd, path):
    before = music(path)[-1]
    key(hwnd, 39, 0x14D, True)
    try:
        held = until(path, lambda r: r.active and not r.paused and not r.menu)
        until(path, lambda r: r.active and r.frame >= held.frame + 10)
    finally:
        key(hwnd, 39, 0x14D, False)
    until(path, lambda r: not r.active and not r.paused and r.frame >= held.frame + 120)
    check(music(path)[-1].active - before.active >= 45, "Mixer fell silent during field play")


def transitions(path, track):
    """Check every presentation for leaked, missing or restarted songs."""
    expected = [("launcher", TITLE, 1), ("field", track, 2), ("launcher", TITLE, 3),
                ("field", TITLE, 3), ("field", track, 4)]
    summary = []
    lag = 0
    for state, group in groupby(music(path), key=lambda row: row[:3]):
        samples = list(group)
        check(len(summary) < len(expected), f"Extra music transition: {state}")
        phase, cue, starts = expected[len(summary)]
        if state != (phase, cue, starts):
            # The audio callback may still report the prior song or silence
            # for a few paints. A stray PlaySong still increments the count.
            previous = summary[-1]["track"] if summary else -1
            lag += len(samples)
            check(lag <= 8 and state[0] == phase and state[1] in (-1, previous) and state[2] == starts - 1,
                  f"Expected {(phase, cue, starts)}, got {state} for {lag} presentations")
            continue
        active = samples[-1].active - samples[0].active
        check(active >= 45, f"Silent or interrupted music in {phase}, track {cue}")
        summary.append(dict(phase=phase, track=cue, starts=starts, active_buffers=active, lag_frames=lag))
        lag = 0
    check(len(summary) == len(expected), f"Incomplete music transitions: {summary}")
    return summary


def exercise(folder, install, source, exe, track):
    folder.mkdir()
    if source:
        (folder / SLOT).parent.mkdir(parents=True)
        shutil.copyfile(source, folder / SLOT)
    settings = dict(view="gba:0", volume=25, classic_default=True)
    (folder / "settings.json").write_text(json.dumps(settings))
    path = folder / "window.log"
    wrapper = Path(__file__).resolve().with_name("phase9_pacing.py")
    with launch(Path(sys.executable).with_name("pythonw.exe"), ROOT, "-B", wrapper, install, source or folder,
                "--exe", exe, "--worker", folder, "--probe", include_desktop=True) as window:
        hwnd, cls, title, proc, desk = window
        check(cls != "#32770" and title.startswith("Legacy I + II"), title)
        playing(path, "launcher", TITLE, 1)
        send(hwnd, "enter")
        for _ in range(1 if source else 4):
            send(hwnd, "down")
        playing(path, "launcher", TITLE, 1)
        send(hwnd, "enter")  # New Adventure or direct Continue
        playing(path, "field", track, 2, 180)
        walk(hwnd, path)
        with ThreadPoolExecutor(max_workers=1) as pool:
            pool.submit(shift_escape, desk, hwnd).result()
        playing(path, "launcher", TITLE, 3)
        send(hwnd, "enter")
        send(hwnd, "enter")  # Story > Title screen
        playing(path, "field", TITLE, 3, 180)
        for _ in range(2):  # START > Single Player > Select Game
            send(hwnd, "enter")
            time.sleep(.6)
        playing(path, "field", TITLE, 3)
        send(hwnd, "x")  # A on the first slot
        playing(path, "field", track, 4)
        walk(hwnd, path)
        finish(hwnd, proc)

    summary = transitions(path, track)
    if source:
        check(digest(folder / SLOT) == digest(source), f"Changed the copied {folder.name} save")
    print(folder.name, summary, flush=True)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("install", type=Path)
    parser.add_argument("source", type=Path, help="Earned Trilogy West City save in checks")
    parser.add_argument("--legacy-two", type=Path, help="Also exercise a Legacy II Sky platform save in checks")
    parser.add_argument("--landing", type=Path, help="Also exercise a Legacy I landing site save in checks")
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    install = args.install.resolve(strict=True)
    west = private(args.source)
    read(west, "iii.field.4.1.1")
    cases = [("new", None, KAME), ("continue", west, WEST)]
    for label, slot, room, track in (("legacy-two", args.legacy_two, "ii.area.263", SKY),
                                     ("landing", args.landing, "i.area.02", LANDING)):
        if slot:
            source = private(slot)
            read(source, room)
            cases.append((label, source, track))
    originals = {source: digest(source) for _, source, _ in cases if source}
    out = private(Path(tempfile.mkdtemp(dir=ROOT / "checks", prefix="music9-")))
    exe = binary(args.exe or install / "bin/buus-fury.exe", out, "player.exe")
    print(out, digest(exe), flush=True)
    player = exe.read_bytes()
    check(b"WF_WINDOW_SILENT_PROBE" in player and b"WF_MUSIC" in player, "Player lacks silent music diagnostics")
    result = dict(exe=digest(exe))
    for label, source, track in cases:
        result[label] = exercise(out / label, install, source, exe, track)
    check(all(digest(path) == original for path, original in originals.items()), "Changed a source save")
    (out / "result.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
