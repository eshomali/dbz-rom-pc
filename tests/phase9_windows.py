"""Exercise a locally built ZIP on a private desktop. Keep all inputs and outputs private."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

from campaign import CONTINUE, ROOT, check
from legacy_one import ARGS
from r4_replay import digest, private
from r5_native import SLOT
from r8_saves import launch as play
from r9_import import environment, manual
from r9_launcher_window import enum_children, image, post, require, wait, windows
from r9_launchers import changed, dialog, finish, launch, send, shot, text
from regression import INPUTS

sys.path.insert(0, str(ROOT))
from tools.windows.package import FILES, SETUP


def extract(archive, target):
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        check(len(names) == len(FILES) + 1 and set(names) == {*FILES, "SHA256.json"}, "Unexpected ZIP members")
        record = json.loads(z.read("SHA256.json"))
        check(set(record) == set(FILES), "Unexpected digest list")
        for name in FILES:
            check(hashlib.sha256(z.read(name)).hexdigest() == record[name], "Invalid ZIP member " + name)
        z.extractall(target)
    check(all(digest(target / name) == record[name] for name in FILES), "Extraction mismatch")
    print("PASS archive", digest(archive), "player", record["bin/buus-fury.exe"], flush=True)


def setup_window(stage, out, inputs=()):
    # In a fresh folder the fifth enabled control is Install. When relaunched
    # with no inputs or backups it is Play. Target only this desktop's Tk window.
    with launch(stage / SETUP, out, *inputs, include_desktop=True) as (hwnd, cls, title, proc, desk):
        check(cls == "TkTopLevel" and title == "Trilogy Setup", title)
        time.sleep(1)
        inner = windows(hwnd, enum_children)[0][0]
        for handle in (hwnd, inner):
            for msg, key in ((0x86, 1), (0x06, 1), (0x07, 0)):
                require(post(handle, msg, key, 0))
                time.sleep(.09)
        for vk, scan in [(9, 15)] * 5 + [(32, 57)]:
            code = 1 + (scan << 16)
            require(post(inner, 0x100, vk, code))
            time.sleep(.09)
            require(post(inner, 0x101, vk, code | 0xC0000000))
            time.sleep(.24)
        if inputs:
            deadline = time.monotonic() + 1800
            log = stage / "setup.log"
            while time.monotonic() < deadline:
                check(not any(c == "#32770" for _, c, _ in windows(desk)), "Setup error. Check setup.log")
                if log.is_file() and log.read_text(encoding="utf8").rstrip().endswith("Ready to play."):
                    break
                time.sleep(.5)
            else:
                raise TimeoutError("Install did not complete")
            image(hwnd).save(out / "installed.png")
            finish(hwnd, proc)
            print("PASS packaged setup installed all three games", flush=True)
            return
        # The one-file bootstrap can outlive its window until the child
        # releases the extracted runtime. Check the visible handoff first.
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            for handle, _, caption in windows(desk):
                if caption.startswith("Legacy I + II"):
                    time.sleep(1.3)
                    check(not any(t == "Trilogy Setup" for _, _, t in windows(desk)), "Setup stayed visible")
                    shot(handle, out, "setup-to-launcher")
                    require(post(handle, 0x10, 0, 0))
                    check(wait(proc, 30000) == 0, "Setup did not exit after the game closed")
                    print("PASS setup opened the Trilogy launcher", flush=True)
                    return
            time.sleep(.2)
        raise TimeoutError("Play did not open Trilogy")


def exercise(stage, out, inputs, old, classic):
    data = stage / "userdata"
    content = data / "content"
    engine = stage / "bin/buus-fury.exe"
    slot = data / SLOT
    sources = [digest(p) for p in inputs]

    def setup(*args, result=0, expected=""):
        log = stage / "setup.log"
        offset = log.stat().st_size if log.is_file() else 0
        start = time.perf_counter()
        process = subprocess.run([stage / SETUP, *args], cwd=out, timeout=1800,
                                 env=dict(environment(), TEMP=str(out), TMP=str(out)))
        message = log.read_bytes()[offset:].decode("utf8")
        check(process.returncode == result and expected in message, message[-700:])
        print("PASS", args[0], result, expected, round(time.perf_counter() - start, 2), "s", flush=True)

    dialog(stage, out, "trilogy", "missing-content", "Open Trilogy Setup", 1)
    setup("--install", *inputs[:2], result=1, expected="Still needed")
    setup("--install", *inputs, inputs[0], result=1, expected="Two files")
    check(not content.exists(), "Rejected files created live packs")
    setup_window(stage, out, inputs)
    setup_window(stage, out)
    setup("--check", expected="Save checks passed")
    check(not slot.exists() and not (data / "rom.gba").exists(), "Setup created a player save or cartridge copy")
    manual(engine, content, data, new=True)
    manual(engine, content, data)

    with launch(stage / "Play Trilogy.exe", out, "--mute") as (hwnd, cls, title, proc):
        check(cls != "#32770" and title.startswith("Legacy I + II"), f"{title}: {text(hwnd)}")
        setup("--check", result=1, expected="Close the game")
        menu = shot(hwnd, out, "menu")
        for key in ("enter", "down", "enter"):
            send(hwnd, key)
        time.sleep(6)
        field = shot(hwnd, out, "continue")
        changed(menu, field, "Continue")
        send(hwnd, "back")
        pause = shot(hwnd, out, "pause")
        changed(field, pause, "pause")
        send(hwnd, "back")
        changed(pause, shot(hwnd, out, "resume"), "resume")
        finish(hwnd, proc)
    print("PASS packaged Continue, pause, resume and sharing lock", flush=True)

    if old:
        shutil.copyfile(private(old), slot.with_name("slot2.sav"))
    mansion = data / "saves/slot1.sav"
    if classic:
        shutil.copyfile(private(classic), mansion)
    # Exercise genuine edits in an isolated tree. Reject any mismatch before publishing.
    override = content / "legacy-one-overrides/maps/l1_00/collision.json"
    override.parent.mkdir(parents=True, exist_ok=True)
    with override.open("xb") as stream:
        stream.write((content / "legacy-one/maps/l1_00/collision.json").read_bytes() + b"\n")
    primary = digest(slot)
    manifest = content / "legacy-one/pack.json"
    saved = (digest(manifest), manifest.stat().st_mtime_ns)
    setup("--install", *inputs, result=1, expected="incompatible campaign or content pack")
    check(digest(slot) == primary and (digest(manifest), manifest.stat().st_mtime_ns) == saved
          and not (data / "pack-backups").exists(), "Rejected import changed live content or progress")
    override.unlink()

    notes = content / "legacy-one-overrides/player-notes.txt"
    notes.write_text("first", encoding="ascii")
    shutil.copytree(ROOT / "examples/starter-stats", content / "mods/starter-stats")
    disabled = content / "mods/disabled"
    disabled.mkdir()
    (disabled / "pack.json").write_text(json.dumps(dict(id="disabled", format_version=1, depends=["absent"])))
    settings = data / "settings.json"
    settings.write_text(json.dumps(dict(view="gba:0", volume=0, fullscreen=False, disabled_mods=["disabled"],
                                        battle={}, classic_default=True)))
    bindings = data / "bindings.json"
    bindings.write_text(json.dumps(dict(keys=[["KeyV", "A"], ["KeyB", "B"]], pad=[[0, "A"]], stick_threshold=.42)))

    def snapshot():
        return {p.relative_to(data): (digest(p), p.stat().st_mtime_ns)
                for p in [settings, bindings, *(data / "saves").rglob("*.sav*")] if not p.name.endswith(".lock")}

    def resume(label):
        if old:
            log = play(engine, data, *ARGS, "--launcher-keys", "Enter,ArrowDown,ArrowDown,Enter",
                       "--frames", "600", content=content)
            check("600 steps (" in log, f"Earlier Trilogy save failed at {label}")
        if classic:
            dumps = out / label
            dumps.mkdir()
            play(engine, data, "--launcher", "--launcher-keys", CONTINUE, "--frames", "450",
                 "--input-file", INPUTS / "continue-campaign.txt", "--dump", dumps, "--dump-every", "30",
                 content=content)
            states = [json.loads(line) for line in (dumps / "state.jsonl").read_bytes().splitlines()]
            check(states[1]["field"]["area"] == "1-10" and states[-1]["field"]["area"] == "1-11",
                  f"Earlier Classic save could not leave the mansion at {label}")
        check(snapshot() == before, f"Continue changed a save or preference at {label}")

    before = snapshot()
    setup("--install", *reversed(inputs), expected="Previous content saved")
    check(before == snapshot(), "Upgrade rewrote progress or controls")
    check(notes.read_text() == "first" and (content / "mods/starter-stats/pack.json").is_file(), "Lost edits")
    check((disabled / "pack.json").is_file(), "Lost disabled mod")
    resume("upgraded")
    notes.write_text("second", encoding="ascii")
    setup("--restore", expected="Previous content saved")
    check(notes.read_text() == "first" and before == snapshot(), "Restore did not isolate content")
    content.rename(data / ".trilogy-previous")
    dialog(stage, out, "trilogy", "interrupted", "interrupted upgrade", 1)
    setup("--recover", expected="Previous installation recovered")
    setup("--check", expected="Save checks passed")
    check(before == snapshot(), "Recovery changed save or preferences")
    resume("recovered")
    manual(engine, content, data)
    check(sources == [digest(p) for p in inputs], "An input changed")
    check(not list(stage.rglob("*.gba")), "Cartridge copy in installation")
    print("PASS upgrade, restore, interrupted swap, saved progress, settings, mods and Continue", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("games", nargs=3, type=Path)
    parser.add_argument("--old-slot", type=Path, help="Earlier earned Trilogy save under checks")
    parser.add_argument("--classic-slot", type=Path, help="Earlier mansion save from tests/regression.py under checks")
    args = parser.parse_args()
    parent = ROOT / "checks"
    parent.mkdir(exist_ok=True)
    out = private(Path(tempfile.mkdtemp(dir=parent, prefix="windows9-")))
    print(out, flush=True)
    stage = out / "New installation"
    extract(args.archive, stage)
    exercise(stage, out, [p.resolve(strict=True) for p in args.games], args.old_slot, args.classic_slot)


if __name__ == "__main__":
    main()
