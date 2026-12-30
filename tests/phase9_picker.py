"""Exercise the packaged Windows file picker and native Open/Cancel controls on a private desktop."""
import argparse
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import tempfile
import time

from PIL import ImageChops

from campaign import ROOT, check
from phase9_windows import SETUP, extract, setup_window
from r4_replay import digest, private
from r9_import import manual
from r9_launcher_window import H, N, P, api, enum_children, finish, get_rect, image, launch, post, require, user, windows


control_id = api(user, "GetDlgCtrlID", c.c_int, H)
set_text = api(user, "SendMessageTimeoutW", w.LPARAM, H, N, w.WPARAM, w.LPCWSTR, N, N, P)


def key(hwnd, vk, scan):
    code = 1 + (scan << 16)
    require(post(hwnd, 0x100, vk, code))
    time.sleep(.09)
    require(post(hwnd, 0x101, vk, code | 0xC0000000))
    time.sleep(.24)


def click(button):
    rect = w.RECT()
    require(get_rect(button, c.byref(rect)))
    point = (rect.right // 2) | ((rect.bottom // 2) << 16)
    # These are client messages to the native dialog button, never global input.
    for msg, held in ((0x200, 0), (0x201, 1), (0x202, 0)):
        require(post(button, msg, held, point))
        time.sleep(.12)


def until(read, message, timeout=20):
    limit = time.monotonic() + timeout
    while time.monotonic() < limit:
        if result := read():
            return result
        time.sleep(.1)
    raise TimeoutError(message)


def exercise(stage, out, games):
    with launch(stage / SETUP, out, include_desktop=True) as (hwnd, cls, title, proc, desk):
        check(cls == "TkTopLevel" and title == "Trilogy Setup", "Expected the setup window")
        time.sleep(1)
        inner = windows(hwnd, enum_children)[0][0]

        def focus():
            for handle in (hwnd, inner):
                for msg, value in ((0x86, 1), (0x06, 1), (0x07, 0)):
                    require(post(handle, msg, value, 0))
                    time.sleep(.08)

        def picker():
            return next((h for h, ctype, label in windows(desk)
                         if ctype == "#32770" and label == "Select one or more games"), None)

        def choose(names=None):
            key(inner, 32, 57)
            dialog = until(picker, "Browse did not open the Windows file picker")

            def find(kind, number):
                return next((h for h, cls, _ in windows(dialog, enum_children)
                             if cls == kind and control_id(h) == number), None)

            if names:
                field = until(lambda: find("Edit", 1148), "Missing file name edit")
                result = w.LPARAM()
                require(set_text(field, 0x0C, 0, names, 2, 3500, c.byref(result)))
                check(result.value, "File name entry failed")
                time.sleep(.25)
            action = 1 if names else 2
            click(until(lambda: find("Button", action), "Missing native dialog button"))
            until(lambda: not picker(), "Windows file picker did not close")
            time.sleep(.6)
            check(not any(c == "#32770" for _, c, _ in windows(desk)), "Unexpected selection error")
            focus()
            return image(hwnd)

        focus()
        key(inner, 9, 15)
        initial = image(hwnd)
        one = choose(str(games[0]))
        one.save(out / "one.png")
        check(ImageChops.difference(initial, one).getbbox(), "First selection had no visible effect")
        cancelled = choose()
        check(ImageChops.difference(one, cancelled).getbbox() is None, "Cancel changed the previous selection")
        print("PASS native Browse, first selection and Cancel preserved selection", flush=True)
        # The common dialog remembers the directory selected above.
        complete = choose(" ".join(f'"{p.name}"' for p in games[1:]))
        complete.save(out / "verified.png")
        check(ImageChops.difference(one, complete).getbbox(), "Multiple selection had no visible effect")
        for _ in range(4):
            key(inner, 9, 15)
        key(inner, 32, 57)
        log = stage / "setup.log"
        until(log.is_file, "Install did not start after selection")

        def ready():
            check(not any(c == "#32770" for _, c, _ in windows(desk)), "Setup failed. Check setup.log")
            return log.read_text(encoding="utf8").rstrip().endswith("Ready to play.")

        until(ready, "Setup did not complete", timeout=1800)
        image(hwnd).save(out / "ready.png")
        finish(hwnd, proc)
        print("PASS multiple selection and Install Trilogy", flush=True)
    setup_window(stage, out)
    engine = stage / "bin/buus-fury.exe"
    content = stage / "userdata/content"
    manual(engine, content, stage / "userdata", new=True)
    manual(engine, content, stage / "userdata")
    print("PASS fresh gameplay, pad save and Continue after the installer handoff")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("games", type=Path, nargs=3, help="Standalone games in the same directory")
    args = parser.parse_args()
    games = [path.resolve(strict=True) for path in args.games]
    check(len({p.parent for p in games}) == 1, "Multiple selection requires a common input directory")
    original = [digest(p) for p in games]
    (ROOT / "checks").mkdir(exist_ok=True)
    out = private(Path(tempfile.mkdtemp(dir=ROOT / "checks", prefix="picker9-")))
    print(out, flush=True)
    stage = out / "First installation"
    extract(args.archive, stage)
    exercise(stage, out, games)
    check([digest(p) for p in games] == original, "Input file changed")
    check(not list(stage.rglob("*.gba")), "Unexpected input copy in installation")


if __name__ == "__main__":
    main()
