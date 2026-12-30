"""Interactive, opt-in USB/Bluetooth gamepad test on a disposable Trilogy save."""
import argparse
import ctypes as c
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from campaign import CONTENT, EXE, ROOT, check
from r4_replay import digest, private
from r9_launcher_window import H, N, P, api, callback, finish, read_text, send, user, visible
from r9_windows import rows


def game_window(proc):
    pid = N()
    identify = api(user, "GetWindowThreadProcessId", N, H, P)
    found = []

    @callback
    def inspect(hwnd, unused):
        identify(hwnd, c.byref(pid))
        if pid.value == proc.pid and visible(hwnd) and read_text(hwnd).startswith("Legacy I + II"):
            found.append(hwnd)
        return True

    enum = api(user, "EnumWindows", c.c_int, callback, c.c_ssize_t)
    deadline = time.monotonic() + 120
    while not found:
        enum(inspect, 0)
        check(proc.poll() is None and time.monotonic() < deadline, "Missing game window")
        time.sleep(.1)
    return found[0]


def verify(path):
    # The field accepts both devices. A keyboard down while the pad is
    # unplugged is valid. Unexplained button activity in that gap is not.
    stages = []
    held = False
    for r in rows(path):
        if not stages or stages[-1]["pads"] != r.pads:
            stages.append(dict(pads=r.pads, presses=0, releases=0, keys=0, idle=0))
        stage = stages[-1]
        if r.blurred or r.paused:
            check(not r.active or not r.blurred, "Input leaked while unfocused")
            held = False
            continue
        if r.active and not held:
            stage["keys" if r.key_us else "presses"] += 1
        if held and not r.active:
            stage["releases"] += 1
        if not r.active:
            stage["idle"] += 1
        held = bool(r.active)
    print("Device transitions", stages)
    for a, b, d in zip(stages, stages[1:], stages[2:]):
        if (a["pads"], b["pads"], d["pads"]) != (1, 0, 1):
            continue
        check(b["idle"] and not b["presses"], "Unexplained button input with no pad")
        if a["presses"] and d["presses"] and d["releases"]:
            return
    raise AssertionError("Need controller presses before and after unplugging, then release")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("save", type=Path)
    parser.add_argument("--exe", default=EXE, type=Path)
    parser.add_argument("--seconds", type=int, default=240)
    args = parser.parse_args()
    source = private(args.save)
    original = digest(source)
    directory = private(Path(tempfile.mkdtemp(prefix="r9-pad-", dir=ROOT / "checks")))
    slot = directory / "saves/legacy-one/slot1.sav"
    slot.parent.mkdir(parents=True)
    shutil.copyfile(source, slot)
    print("Private window test", directory, digest(args.exe), flush=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("WF_")}
    env.update(WF_WINDOW="1", WF_WINDOW_METRICS="1")
    with (directory / "window.log").open("wb") as log:
        proc = subprocess.Popen([args.exe.resolve(), "--window", "--launcher", "--mute", "--no-mods",
                                 "--campaign", "legacy-one", "--content", CONTENT, "--data", directory],
                                cwd=ROOT, env=env, stderr=log, stdout=log)
        print("Game PID", proc.pid, flush=True)
        try:
            hwnd = game_window(proc)
            time.sleep(1)
            for button in ("enter", "down", "enter"):
                send(hwnd, button)
            print("Continue requested. Use only the gamepad for movement.", flush=True)
            try:
                proc.wait(timeout=args.seconds)
            except subprocess.TimeoutExpired:
                finish(hwnd, int(proc._handle))
            check(proc.wait(timeout=15) == 0, "Game did not close normally")
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=15)
            check(digest(source) == original, "Source save changed")
    verify(directory / "window.log")


if __name__ == "__main__":
    main()
