"""Exercise native window focus and monitor changes on a never-activated desktop."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes as c
import json
from pathlib import Path
import shutil
import sys
import tempfile
import time

import r9_windows
from campaign import ROOT, check
from r4_replay import digest, private
from r9_launcher_window import H, N, P, S, api, finish, kernel, launch, post, require, send, user, w
from r9_launchers import changed, shot
from r9_windows import change_view, key, resize, rows, until


context = api(user, "SetThreadDpiAwarenessContext", H, H)
set_desktop = api(user, "SetThreadDesktop", w.BOOL, H)
current_thread = api(kernel, "GetCurrentThreadId", N)
window_thread = api(user, "GetWindowThreadProcessId", N, H, P)
attach = api(user, "AttachThreadInput", w.BOOL, N, N, w.BOOL)
create = api(user, "CreateWindowExW", H, N, S, S, N, c.c_int, c.c_int, c.c_int, c.c_int, H, H, H, P)
destroy = api(user, "DestroyWindow", w.BOOL, H)
set_focus = api(user, "SetFocus", H, H)
set_active = api(user, "SetActiveWindow", H, H)
focus = api(user, "GetFocus", H)
active = api(user, "GetActiveWindow", H)
monitor = api(user, "MonitorFromWindow", H, H, N)
position = api(user, "SetWindowPos", w.BOOL, H, H, c.c_int, c.c_int, c.c_int, c.c_int, N)
dpi = api(user, "GetDpiForWindow", N, H)
monitor_callback = c.WINFUNCTYPE(w.BOOL, H, H, c.POINTER(w.RECT), w.LPARAM)


def displays():
    found = {}

    @monitor_callback
    def collect(handle, dc, bounds, data):
        area = bounds.contents
        found[handle] = (area.left, area.top, area.right, area.bottom)
        return True

    require(api(user, "EnumDisplayMonitors", w.BOOL, H, P, monitor_callback, w.LPARAM)(None, None, collect, 0))
    check(found, "No monitor on the test desktop")
    return found


def activate(target, game):
    set_active(target)
    set_focus(target)
    check(active() == focus() == target, "Windows did not transfer the input queue")
    # Winit requires active nonclient chrome in addition to keyboard focus.
    # This desktop never comes to the foreground. Supply only the chrome state.
    # The system delivers WM_KILLFOCUS and WM_SETFOCUS during the real transfer.
    if target == game:
        require(post(game, 0x86, 1, 0))


def switch(hwnd, peer, path, label):
    activate(hwnd, hwnd)
    key(hwnd, "up", True)
    moving = until(path, lambda r: r.active and not r.paused and not r.blurred)
    until(path, lambda r: r.active and r.frame >= moving.frame + 4)
    activate(peer, hwnd)
    frozen = until(path, lambda r: r.blurred and r.paused and r.menu and not r.active)
    send(hwnd, "back")  # A late message to the blurred game must not dismiss pause.
    key(hwnd, "up", False)
    paused = shot(hwnd, path.parent, label + "-paused")
    activate(hwnd, hwnd)
    restored = until(path, lambda r: not r.blurred and r.us > frozen.us)
    check(frozen.frame == restored.frame and restored.paused and restored.menu, "Game resumed without consent")
    send(hwnd, "back")
    key(hwnd, "up", True, repeat=True)
    until(path, lambda r: not r.paused and not r.menu and r.frame >= restored.frame + 24)
    key(hwnd, "up", False)
    history = [r for r in rows(path) if r.us >= frozen.us]
    check(not any(r.active for r in history), "Original hold or auto-repeat leaked into play")
    check(all(r.frame == frozen.frame and r.menu and r.paused for r in history if r.us <= restored.us),
          "Field advanced or the menu closed while blurred")
    changed(paused, shot(hwnd, path.parent, label + "-resumed"), label + " resume")
    key(hwnd, "up", True)
    until(path, lambda r: r.active and not r.paused and r.frame > restored.frame)
    key(hwnd, "up", False)
    resumed = until(path, lambda r: not r.active and not r.paused)
    return {"paused": frozen.frame, "returned": restored.frame, "new_press": resumed.frame}


def traverse(hwnd, path, monitors, wide):
    results = []
    for i, (handle, (x, y, right, bottom)) in enumerate(monitors.items()):
        before = until(path, lambda r: not r.paused and not r.full)
        require(position(hwnd, None, x + 12, y + 12, 0, 0, 0x15))  # keep size, Z order and activation
        until(path, lambda r: r.frame >= before.frame + 10 and monitor(hwnd, 0) == handle)
        desired = (960, 540 if wide else 640)
        r = resize(hwnd, path, *desired)
        scale = dpi(hwnd)
        check(r.dpi == scale / 96 and monitor(hwnd, 0) == handle, "Wrong monitor or scale")
        if wide:
            # Wide adjusts magnification according to the map.
            check(r.vw > 240 and (r.vw * r.zoom, r.vh * r.zoom) == desired, f"Wrong wide fit {r}")
        else:
            check((r.vw, r.vh, r.zoom) == (240, 160, 4), f"Wrong classic fit {r}")
        change_view(hwnd, "full")
        full = until(path, lambda s: s.full and s.width == right - x and s.height == bottom - y)
        check(monitor(hwnd, 0) == handle and full.dpi == scale / 96, "Fullscreen changed monitor")
        check(full.vw * full.zoom <= full.width and full.vh * full.zoom <= full.height, "Clipped playfield")
        if not wide:
            check((full.vw, full.vh) == (240, 160), "Classic aspect ratio changed")
        until(path, lambda s: s.frame >= full.frame + 12 and not s.paused)
        shot(hwnd, path.parent, f"display-{i}-{'wide' if wide else 'classic'}")
        change_view(hwnd, "full")
        until(path, lambda s: not s.full and (s.width, s.height) == desired and s.frame > full.frame)
        check(monitor(hwnd, 0) == handle, "Window restored on a different monitor")
        results.append(dict(monitor=i, dpi=scale, size=[full.width, full.height], fit=[full.vw, full.vh, full.zoom]))
    return results


def exercise(desk, hwnd, path):
    # This fresh thread owns no windows. It joins only the private test
    # desktop and game queue. The interactive Windows desktop stays active.
    require(set_desktop(desk))
    require(context(-4))
    a = current_thread()
    b = require(window_thread(hwnd, None))
    monitors = displays()
    peer = require(create(0, "STATIC", "Focus test", 0x10CF0000, 32, 64, 512, 384, None, None, None, None))
    result = {}
    try:
        require(attach(a, b, True))
        try:
            result["windowed"] = switch(hwnd, peer, path, "windowed")
            result["classic"] = traverse(hwnd, path, monitors, False)
            change_view(hwnd, "wide")
            result["wide"] = traverse(hwnd, path, monitors, True)
            change_view(hwnd, "full")
            until(path, lambda r: r.full and not r.paused)
            result["fullscreen"] = switch(hwnd, peer, path, "fullscreen")
            change_view(hwnd, "full")
            until(path, lambda r: not r.full and not r.paused)
        finally:
            require(attach(a, b, False))
    finally:
        require(destroy(peer))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("install", type=Path)
    parser.add_argument("--classic", type=Path)
    parser.add_argument("--trilogy", type=Path)
    args = parser.parse_args()
    check(args.classic or args.trilogy, "Supply a private save under checks")
    require(context(-4))
    stage = args.install.resolve(strict=True)
    exe = stage / "bin/buus-fury.exe"
    out = private(Path(tempfile.mkdtemp(prefix="focus9-", dir=ROOT / "checks")))
    print(out, flush=True)
    report = {"player": digest(exe)}
    for name, source in (("classic", args.classic), ("trilogy", args.trilogy)):
        if not source:
            continue
        source = private(source)
        initial = digest(source)
        profile = out / name
        slot = profile / "saves" / ("legacy-one" if name == "trilogy" else "") / "slot1.sav"
        slot.parent.mkdir(parents=True)
        shutil.copyfile(source, slot)
        cmd = [exe, "--window", "--launcher", "--mute", "--no-mods",
               "--content", stage / "userdata/content", "--data", profile]
        if name == "trilogy":
            cmd.extend(["--campaign", "legacy-one"])
        path = profile / "window.log"
        with launch(Path(sys.executable).with_name("pythonw.exe"), ROOT, "-B", Path(r9_windows.__file__),
                    "--worker", profile, *cmd, include_desktop=True) as (hwnd, cls, title, proc, desk):
            check(cls != "#32770" and title.startswith(("Legacy I + II", "Buu's Fury")), title)
            time.sleep(1)
            for button in ("enter", "down", "enter"):
                send(hwnd, button)
            until(path, lambda r: r.frame > 0, 150)
            with ThreadPoolExecutor(max_workers=1) as pool:
                report[name] = pool.submit(exercise, desk, hwnd, path).result()
            finish(hwnd, proc)
        check(digest(slot) == digest(source) == initial, "Save changed during the test")
        (out / "results.json").write_text(json.dumps(report, indent=2))
        print("PASS", name, report[name], flush=True)
    check(digest(exe) == report["player"], "Game changed during verification")


if __name__ == "__main__":
    main()
