"""Private Win32 desktop test with a paired Classic and Trilogy field sample."""
import argparse
import ctypes as c
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from typing import NamedTuple

from campaign import CONTENT, EXE, ROOT, check
from r4_replay import digest, private
from replay_trace import test_binary
from r9_launcher_window import (
    H, N, P, api, close, exit_code, finish, get_rect, image, kernel, launch,
    post, require, send, user, w, wait,
)


class Present(NamedTuple):
    us: int
    frame: int
    width: int
    height: int
    vw: int
    vh: int
    zoom: int
    dpi: float
    full: int
    blurred: int
    paused: int
    menu: int
    pads: int
    active: int
    key_us: int
    audio: int
    gap_us: int


def rows(path, tail=False):
    with path.open("rb") as stream:
        if tail and stream.seek(0, 2) > 8192:
            stream.seek(-8192, 2)
        else:
            stream.seek(0)
        for line in stream:
            if line.startswith(b"WF_PRESENT ") and line.endswith(b"\n"):
                parts = line.split()[1:]
                yield Present(*(float(v) if i == 7 else int(v) for i, v in enumerate(parts)))


def until(path, predicate, timeout=10):
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        samples = list(rows(path, True))
        if samples:
            last = samples[-1]
            if predicate(last):
                return last
        time.sleep(.04)
    raise AssertionError(f"Timeout waiting for game state, last sample {last}")


def key(hwnd, name, down, repeat=False):
    vk, scan = {"wide": (112, 59), "full": (122, 87), "up": (38, 0x148)}[name]
    code = 1 + (scan << 16)
    if repeat:
        code |= 1 << 30
    require(post(hwnd, 0x100 if down else 0x101, vk, code if down else code | 0xC0000000))


def change_view(hwnd, name):
    key(hwnd, name, True)
    key(hwnd, name, True, repeat=True)
    key(hwnd, name, False)
    time.sleep(.3)


def resize(hwnd, path, width, height):
    outer, inner = w.RECT(), w.RECT()
    require(api(user, "GetWindowRect", w.BOOL, H, P)(hwnd, c.byref(outer)))
    require(get_rect(hwnd, c.byref(inner)))
    set_pos = api(user, "SetWindowPos", w.BOOL, H, H, c.c_int, c.c_int, c.c_int, c.c_int, N)
    require(set_pos(hwnd, None, 0, 0, width + outer.right - outer.left - inner.right,
                    height + outer.bottom - outer.top - inner.bottom, 0x16))
    return until(path, lambda r: (r.width, r.height) == (width, height))


def focus(hwnd, path):
    # Send window notifications to this private desktop only. Do not switch
    # the user's foreground window or inject keys into the global input queue.
    # A desktop which was never switched to can start inactive in winit.
    require(post(hwnd, 0x86, 1, 0))
    require(post(hwnd, 7, 0, 0))
    key(hwnd, "up", True)
    until(path, lambda r: r.active and not r.paused)
    for msg in (8, 0x86):
        require(post(hwnd, msg, 0, 0))
    frozen = until(path, lambda r: r.blurred and r.menu and r.paused and not r.active)
    send(hwnd, "back")
    key(hwnd, "up", False)
    for msg in (0x86, 7):
        require(post(hwnd, msg, 1 if msg == 0x86 else 0, 0))
    restored = until(path, lambda r: not r.blurred and r.us > frozen.us)
    check(restored.menu and restored.paused and frozen.frame == restored.frame,
          "Focus loss failed to hold the pause")
    send(hwnd, "back")
    key(hwnd, "up", True, repeat=True)
    until(path, lambda r: not r.paused and r.frame >= restored.frame + 12)
    key(hwnd, "up", False)
    sample = [r for r in rows(path) if r.us >= frozen.us]
    check(not any(r.active for r in sample), "Held or repeated input leaked across focus change")
    send(hwnd, "back")
    until(path, lambda r: r.paused and r.menu)
    send(hwnd, "back")
    until(path, lambda r: not r.paused and not r.menu)


def geometry(hwnd, path):
    boxes = []
    for wide in (False, True):
        if wide:
            change_view(hwnd, "wide")
        for width, height in [(240, 160), (480, 320), (600, 400), (720, 480), (960, 640),
                              (960, 540), (1200, 675), (1440, 810), (961, 541)]:
            r = resize(hwnd, path, width, height)
            check(r.vw >= 240 and r.vh >= 160 and r.zoom >= 1 and
                  r.vw * r.zoom <= width and r.vh * r.zoom <= height, f"Cropped viewport {r}")
            if not wide:
                check((r.vw, r.vh, r.zoom) == (240, 160, min(width // 240, height // 160)),
                      f"Expected auto integer fit {r}")
            elif width == 960 and height == 540:
                check(r.vw > 240 and abs(r.vw / r.vh - 16/9) < .02, f"Missing wide view {r}")
            if width in (240, 960):
                # DWM can still expose the preceding window size to PrintWindow
                # on the first successful present after a resize.
                until(path, lambda s: s.frame >= r.frame + 12)
                capture = image(hwnd)
                check(capture.getbbox() is not None, "Empty game window")
                if width == 240:
                    check(any(capture.getpixel((x, y)) != capture.getpixel((x+1, y))
                              for y in range(160) for x in range(0, 240, 2)),
                          "Capture still shows the previous scaled surface")
                capture.save(path.parent / f"{'wide' if wide else 'classic'}-{width}x{height}.png")
            boxes.append(r[2:9])
        change_view(hwnd, "full")
        full = until(path, lambda r: r.full and r.width > 961)
        check(full.vw * full.zoom <= full.width and full.vh * full.zoom <= full.height,
              f"Cropped fullscreen {full}")
        change_view(hwnd, "full")
        until(path, lambda r: not r.full and r.width == 961 and r.height == 541)
    change_view(hwnd, "wide")
    resize(hwnd, path, 960, 640)
    return boxes


def memory(hwnd):
    pid = N()
    require(api(user, "GetWindowThreadProcessId", N, H, P)(hwnd, c.byref(pid)))
    return process_memory(pid.value)


def process_memory(pid):
    class Counters(c.Structure):
        _fields_ = [("size", N), ("faults", N), ("bytes", c.c_size_t * 9)]

    proc = require(api(kernel, "OpenProcess", H, N, w.BOOL, N)(0x410, False, pid))
    try:
        data = Counters()
        data.size = c.sizeof(data)
        require(api(kernel, "K32GetProcessMemoryInfo", w.BOOL, H, P, N)(proc, c.byref(data), data.size))
        return [round(data.bytes[i] / (1024**2), 2) for i in (1, 8)]
    finally:
        close(proc)


def quantiles(values):
    values = sorted(values)
    check(values, "No samples")
    return [round(values[int((len(values)-1) * q)] / 1000, 3) for q in (.5, .95, .99, 1)]


def measure(hwnd, path, seconds):
    time.sleep(3)
    start = until(path, lambda r: not r.paused and not r.blurred)
    samples = []
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        samples.append(memory(hwnd))
        time.sleep(1)
    end = until(path, lambda r: r.us > start.us)
    # A separate key sample avoids including menu transitions in field pacing.
    for _ in range(10):
        send(hwnd, "back")
        until(path, lambda r: r.paused)
        send(hwnd, "back")
        until(path, lambda r: not r.paused)
    all_rows = list(rows(path))
    field = [r for r in all_rows if start.us <= r.us <= end.us]
    check(end.frame > start.frame and not any(r.paused or r.blurred for r in field), "Field stopped")
    check(end.audio > start.audio and not any(r.gap_us >= 250000 for r in field),
          "Audio callback stopped or stalled")
    keys = [r.key_us for r in all_rows if r.us > end.us and r.key_us]
    check(len(keys) == 20, f"Missing pause transitions {len(keys)}")
    return dict(first_frame_ms=all_rows[0].us / 1000, load_ms=all_rows[0].key_us / 1000,
                field_seconds=(end.us-start.us)/1e6, presents=len(field)-1, steps=end.frame-start.frame,
                present_ms=quantiles([b.us-a.us for a, b in zip(field, field[1:])]),
                key_ms=quantiles(keys), callbacks=end.audio-start.audio,
                gap_ms=quantiles([r.gap_us for r in field if r.gap_us]),
                working_private_mib=samples)


def worker(directory, command):
    env = {k: v for k, v in os.environ.items() if not k.startswith("WF_")}
    env["WF_WINDOW"] = "1"
    if "--window" in command:
        env["WF_WINDOW_METRICS"] = "1"
    if "window_dpi::win32_scale_changes" in command:
        env.update(WF_R9_DESKTOP=str(directory), WF_R9_CONTENT=command.pop())
    with (directory / "window.log").open("wb") as log:
        return subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=log,
                              creationflags=subprocess.CREATE_NO_WINDOW).returncode


def window(directory, *cmd):
    return launch(Path(sys.executable).with_name("pythonw.exe"), ROOT, "-B",
                  Path(__file__).resolve(), "--worker", directory, *cmd)


def stock(directory):
    name = "r9-" + uuid.uuid4().hex[:10]
    with window(directory, shutil.which("pwsh"), "-NoProfile", "-File",
                ROOT / "tests/Window-Test.ps1", "-RunName", name) as (_, _, _, proc):
        check(wait(proc, 240000) == 0, "Stock window test timed out")
        code = N()
        require(exit_code(proc, c.byref(code)))
        check(code.value == 0, f"Stock window test failed, see {directory}")
    return name


def dpi(root, content):
    directory = root / "scale"
    directory.mkdir()
    with window(directory, test_binary(), "--ignored", "--exact", "window_dpi::win32_scale_changes",
                "--nocapture", content.resolve()) as (_, _, _, proc):
        check(wait(proc, 120000) == 0, "DPI test timed out")
        code = N()
        require(exit_code(proc, c.byref(code)))
        check(code.value == 0, f"DPI check failed, see {directory}")
    report = (directory / "window.log").read_text(encoding="utf8")
    check("1 passed" in report and report.count("DPI ") == 10, "Incomplete per-window DPI test")
    return [line for line in report.splitlines() if line.startswith("DPI ")]


def trial(args, root, name, source):
    directory = root / name
    campaign = name == "trilogy"
    slot = directory / "saves" / ("legacy-one" if campaign else "") / "slot1.sav"
    slot.parent.mkdir(parents=True)
    source = private(source)
    before = digest(source)
    shutil.copyfile(source, slot)
    settings = dict(view="gba:0", volume=0, fullscreen=False, disabled_mods=[],
                    battle={}, classic_default=True)
    (directory / "settings.json").write_text(json.dumps(settings), encoding="utf8")
    cmd = [args.exe.resolve(), "--window", "--launcher", "--no-mods",
           "--content", args.content.resolve(), "--data", directory]
    if campaign:
        cmd.extend(["--campaign", "legacy-one"])
    path = directory / "window.log"
    print("Launching", name, flush=True)
    with window(directory, *cmd) as (hwnd, cls, title, proc):
        check(cls != "#32770" and title.startswith(("Legacy I + II", "Buu's Fury")), title)
        time.sleep(1)
        for button in ("enter", "down", "enter"):
            send(hwnd, button)
        first = until(path, lambda r: r.frame > 0, 150)
        print("Playing", first, flush=True)
        time.sleep(.5)
        focus(hwnd, path)
        boxes = geometry(hwnd, path)
        print("Focus and geometry passed", name, flush=True)
        result = measure(hwnd, path, args.seconds)
        result["boxes"] = boxes
        finish(hwnd, proc)
    check(before == digest(source), "Changed source profile")
    print(name, {k: v for k, v in result.items() if k not in ("boxes", "working_private_mib")},
          result["working_private_mib"][::30], flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--classic", type=Path)
    parser.add_argument("--trilogy", type=Path)
    parser.add_argument("--exe", type=Path, default=EXE)
    parser.add_argument("--content", type=Path, default=CONTENT)
    parser.add_argument("--seconds", type=int, default=180)
    parser.add_argument("--stock", action="store_true", help="Also run the installed Window-Test.ps1")
    parser.add_argument("--dpi", action="store_true", help="Run per-window Win32 DPI notifications")
    args = parser.parse_args()
    check(args.classic or args.trilogy or args.stock or args.dpi, "Choose a save, --stock or --dpi")
    check(args.seconds >= 5, "Use at least five seconds")
    root = private(Path(tempfile.mkdtemp(prefix="r9-desktop-", dir=ROOT / "checks")))
    print(root, flush=True)
    require(api(user, "SetThreadDpiAwarenessContext", H, H)(-4))
    result = {"exe": digest(args.exe)}
    for name in ("classic", "trilogy"):
        if source := getattr(args, name):
            result[name] = trial(args, root, name, source)
            (root / "results.json").write_text(json.dumps(result), encoding="utf8")
    if args.stock:
        result["stock"] = stock(root)
        print("Stock passed", result["stock"])
    if args.dpi:
        result["dpi"] = dpi(root, args.content)
        print("DPI checks passed", result["dpi"])
    if args.stock or args.dpi:
        (root / "results.json").write_text(json.dumps(result), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        sys.exit(worker(private(Path(sys.argv[2])), sys.argv[3:]))
    main()
