"""Rebind Start through F5 on two real launches of an installed Windows package."""
import argparse
import json
from pathlib import Path
import tempfile
import time

from PIL import ImageChops, ImageStat

from campaign import ROOT, check
from r4_replay import digest, private
from r9_launcher_window import finish, image, launch, post, require, send
from r9_launchers import ENGINE, PROGRAMS, changed, shot, text


def press(hwnd, key):
    if key not in ("f5", "v"):
        return send(hwnd, key)
    vk, scan = (116, 0x3F) if key == "f5" else (86, 0x2F)
    code = 1 + (scan << 16)
    require(post(hwnd, 0x100, vk, code))
    time.sleep(.09)
    require(post(hwnd, 0x101, vk, code | 0xC0000000))
    time.sleep(.24)


def expect(frame, target, other, label):
    # Compare against this build's own field and Start menu, allowing for animation.
    def distance(reference):
        return sum(ImageStat.Stat(ImageChops.difference(frame, reference)).mean)

    match, miss = distance(target), distance(other)
    check(2 * match < miss, f"{label} differs from the expected screen ({match:.1f} vs {miss:.1f})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("install", type=Path, help="Extracted package after Trilogy Setup")
    stage = parser.parse_args().install.resolve()
    program, prefix, log = PROGRAMS["trilogy"]
    manifest = json.loads((stage / "SHA256.json").read_text(encoding="utf8"))
    for name in (program, ENGINE.as_posix()):
        check(digest(stage / name) == manifest[name], f"Package mismatch for {name}")
    (ROOT / "checks").mkdir(exist_ok=True)
    out = private(Path(tempfile.mkdtemp(prefix="phase9-controls-", dir=ROOT / "checks")))
    profile = out / "private profile"
    bindings = profile / "bindings.json"
    print(f"Private captures in {out}", flush=True)

    for run in ("first", "restart"):
        with launch(stage / program, out, "--mute", "--data", profile) as (hwnd, cls, title, proc):
            check(cls != "#32770" and title.startswith(prefix), f"Opened {title} {text(hwnd)}")

            def capture(label, key=None):
                if key:
                    press(hwnd, key)
                    time.sleep(.5)
                return shot(hwnd, out, run + "-" + label)

            time.sleep(1.3)
            send(hwnd, "enter")
            for _ in range(4):
                send(hwnd, "down")
            selection = capture("quick-start")
            send(hwnd, "enter")
            time.sleep(6)
            image(hwnd)  # Wait for synchronous loading and a repaint.
            time.sleep(2)
            field = capture("field")
            changed(selection, field, "new game")
            if run == "first":
                defaults = json.loads(bindings.read_text())
                check(["Enter", "Start"] in defaults["keys"], "Expected Enter as Start")
                menu = capture("default-start", "enter")
                changed(field, menu, "default Start menu")
                expect(capture("resume", "z"), field, menu, "resume")
                press(hwnd, "f5")
                for _ in range(4):  # Wrap up from Up to Start.
                    send(hwnd, "up")
                send(hwnd, "enter")
                capture("remapped", "v")
                press(hwnd, "f5")
                remapped = json.loads(bindings.read_text())
                keys = [item for item in defaults["keys"] if item != ["Enter", "Start"]]
                check(remapped == dict(defaults, keys=keys + [["KeyV", "Start"]]), "Wrong F5 mapping")
                (out / "remapped.json").write_bytes(bindings.read_bytes())
            else:
                check(json.loads(bindings.read_text()) == remapped, "Lost binding on restart")
            expect(capture("enter-ignored", "enter"), field, menu, run + " Enter")
            expect(capture("v-start", "v"), menu, field, run + " V")
            expect(capture("v-resume", "z"), field, menu, run + " resume")
            if run == "restart":
                for key in ("f5", "up", "up", "enter"):  # Reset to defaults.
                    press(hwnd, key)
                capture("reset")
                press(hwnd, "f5")
                expect(capture("v-ignored", "v"), field, menu, "reset V")
                expect(capture("enter-start", "enter"), menu, field, "reset Enter")
            finish(hwnd, proc)
        data = (profile / "logs" / log).read_text(encoding="utf8", errors="replace")
        check("audio disabled: muted" in data and "panicked" not in data, f"Review {run} log")
        (out / (run + ".log")).write_text(data, encoding="utf8")
        print(f"PASS {run} confirmed Start on V only", flush=True)
    check(json.loads(bindings.read_text()) == defaults, "Reset failed to restore defaults")
    print("PASS F5 reset restored Enter and all original bindings")


if __name__ == "__main__":
    main()
