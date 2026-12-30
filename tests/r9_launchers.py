"""Run all six Windows executables in a private desktop with disposable copies."""
import argparse
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile
import time

from PIL import Image, ImageChops, ImageStat

from campaign import ROOT, check
from r4_replay import digest, private
from r9_launcher_window import enum_children, finish, image, launch, send, windows


PROGRAMS = {
    "classic": ("Play Buu's Fury.exe", "Buu's Fury", "play.log"),
    "lab": ("Play Trilogy Lab.exe", "Trilogy Lab", "trilogy-lab.log"),
    "samples": ("Play Legacy Trials.exe", "Legacy Trials", "legacy-trials.log"),
    "era": ("Play Era Test.exe", "Era Test", "era-test.log"),
    "one": ("Play Legacy I.exe", "Legacy I  |", "legacy-one.log"),
    "trilogy": ("Play Trilogy.exe", "Legacy I + II + Buu's Fury", "legacy-one.log"),
}
LAYERS = ("base", "legacy-samples", "legacy-overrides", "legacy-one", "legacy-one-overrides",
          "legacy-art", "legacy-art-overrides", "legacy-two", "legacy-two-overrides",
          "legacy-travel", "legacy-travel-overrides")
ENGINE = Path("bin/buus-fury.exe")


def text(hwnd):
    return "\n".join(s for _, _, s in windows(hwnd, enum_children) if s)


def dialog(stage, out, key, label, reason, code, *args):
    program = stage / PROGRAMS[key][0]
    with launch(program, out, "--mute", *args) as (hwnd, cls, title, proc):
        check(cls == "#32770", f"{label} opened the game instead of a dialog")
        message = text(hwnd)
        check(reason in message, f"{label} showed {title}: {message}")
        image(hwnd).save(out / (label + ".png"))
        finish(hwnd, proc, code)
    print(f"PASS {label} displayed {reason}", flush=True)


def stage_files(source, stage, out):
    hashes = {}
    for program, _, _ in PROGRAMS.values():
        binary = source / program
        hashes[program] = digest(binary)
        shutil.copyfile(binary, stage / program)
        check(digest(stage / program) == hashes[program], f"Wrong build for {program}")

    dialog(stage, out, "classic", "missing-engine", "Build-Windows.ps1", 1)
    (stage / ENGINE.parent).mkdir()
    shutil.copyfile(source / ENGINE, stage / ENGINE)
    hashes[str(ENGINE)] = digest(source / ENGINE)
    check(digest(stage / ENGINE) == hashes[str(ENGINE)], "Engine changed")
    (out / "hashes.json").write_text(json.dumps(hashes, indent=2))
    dialog(stage, out, "classic", "profile-argument", "Expected a folder", 1, "--data", "--mute")
    dialog(stage, out, "trilogy", "missing-ii", "wf-legacy --campaign-two", 1)
    dialog(stage, out, "lab", "missing-lab", "missing campaign pack", 2)
    dialog(stage, out, "one", "missing-base", "import Classic first", 2)
    first_use(stage, out)
    lab = Path("examples/trilogy-lab/campaign.json")
    (stage / lab.parent).mkdir(parents=True)
    shutil.copyfile(source / lab, stage / lab)
    return hashes


def copy_layer(src, destination):
    # Copy only named layers. Never follow a preview junction or copy a profile.
    check(not src.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,
          f"Unexpected linked layer {src.name}")
    destination.mkdir(parents=True)
    with os.scandir(src) as entries:
        for entry in entries:
            check(not entry.stat(follow_symlinks=False).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                  f"Unexpected link under {src.name}")
            if entry.is_dir(follow_symlinks=False):
                copy_layer(Path(entry.path), destination / entry.name)
            else:
                shutil.copyfile(entry.path, destination / entry.name)


def shot(hwnd, out, name):
    frame = image(hwnd)
    check(sum(ImageStat.Stat(frame).stddev) > 15, f"Blank window at {name}")
    frame.save(out / (name + ".png"))
    return frame.resize((240, 160))


def changed(a, b, label):
    diff = ImageStat.Stat(ImageChops.difference(a, b))
    check(sum(diff.mean) > 8, f"Expected a different screen at {label}")


def first_use(stage, out):
    program, prefix, _ = PROGRAMS["classic"]
    for label, invalid in (("no-cartridge", False), ("wrong-cartridge", True)):
        if invalid:
            (stage / "input").mkdir(exist_ok=True)
            (stage / "input/other.gba").write_bytes(b"invalid cartridge for a negative test")
        with launch(stage / program, out, "--mute") as (hwnd, cls, title, proc):
            check(cls != "#32770" and title == prefix, f"{label} opened {title}: {text(hwnd)}")
            time.sleep(1.3)
            frame = shot(hwnd, out, label)
            # A red explanation appears below the same prompt after bad input.
            red = sum(n for n, (r, g, b) in frame.getcolors(240 * 160)
                      if r > 120 and g < .72 * r and b > .35 * r)
            check((red > 50) == invalid, f"Unexpected warning at {label}")
            finish(hwnd, proc)
        check(not (stage / "userdata/rom.gba").exists(), "Cached a bad cartridge")
    print("PASS fresh Classic prompt and rejection of an invalid input", flush=True)


def restored_classic(stage, out):
    # Simulate interruption between the two renames in the private installation.
    base = private(stage / "userdata/content/base")
    previous = base.with_name(".base-swap-previous")
    manifest = digest(base / "pack.json")
    base.rename(previous)
    program, prefix, log = PROGRAMS["classic"]
    for label, options in (("restored", []), ("explicit-profile", ["--data", stage / "userdata"])):
        with launch(stage / program, out, "--mute", *options) as (hwnd, cls, title, proc):
            check(cls != "#32770" and title == prefix, f"{label} opened {title}: {text(hwnd)}")
            time.sleep(1.3)
            shot(hwnd, out, label)
            finish(hwnd, proc)
        check(not previous.exists() and digest(base / "pack.json") == manifest, "Changed base after recovery")
        check(not (stage / "userdata/rom.gba").exists(), "Discovered an unexpected cartridge")
    # The menu does not start audio. The quick-start case checks --mute.
    check((stage / "userdata/logs" / log).is_file(), "Classic did not honor --data")
    print("PASS Classic recovered after interrupted swap and reopened with --data", flush=True)


def verify_pause(out):
    # Motion alone could fool a full-screen comparison. Match the static
    # PAUSED header against this build's Classic window in all six campaigns.
    def header(key, name):
        with Image.open(out / key / (name + ".png")) as frame:
            return frame.resize((240, 160)).crop((60, 41, 180, 53))

    reference = header("classic", "05-pause")
    for key in PROGRAMS:
        check(header(key, "05-pause").tobytes() == reference.tobytes(), f"Wrong pause menu for {key}")
        for step in ("04-field", "06-resume"):
            changed(reference, header(key, step), key + " " + step)
    print("PASS all six pause headers matched Classic and cleared on resume", flush=True)


def play(stage, out, key):
    program, prefix, log = PROGRAMS[key]
    path = out / key
    path.mkdir()
    if key == "classic":
        # Leave a lone unrelated file beside an installed base with no cached ROM.
        # The default launcher must honor the existing installation.
        check((stage / "input/other.gba").is_file(), "Missing discovery test fixture")
        profile = stage / "userdata"
        logfile = stage / "logs" / log
        opts = []
    else:
        profile = path / "separate profile"
        logfile = profile / "logs" / log
        opts = ["--data", profile]

    with launch(stage / program, out, "--mute", *opts) as (hwnd, cls, title, proc):
        check(cls != "#32770" and title.startswith(prefix), f"{key} opened {title}: {text(hwnd)}")
        time.sleep(1.3)
        main = shot(hwnd, path, "01-main")
        send(hwnd, "enter")
        menu = shot(hwnd, path, "02-slots")
        changed(main, menu, key + " slot menu")
        for _ in range(4):
            send(hwnd, "down")
        selection = shot(hwnd, path, "03-start")
        send(hwnd, "enter")
        time.sleep(6)
        # Launch loads the field synchronously. Wait for it to repaint.
        image(hwnd)
        time.sleep(2)
        field = shot(hwnd, path, "04-field")
        changed(selection, field, key + " new game")
        send(hwnd, "back")
        pause = shot(hwnd, path, "05-pause")
        changed(field, pause, key + " pause")
        send(hwnd, "back")
        resumed = shot(hwnd, path, "06-resume")
        changed(pause, resumed, key + " resume")
        finish(hwnd, proc)

    check(logfile.is_file(), f"No launcher log for {key}")
    evidence = logfile.read_text(encoding="utf8", errors="replace")
    check("audio disabled: muted" in evidence and "panicked" not in evidence, f"Review {key} log")
    check(not (profile / "rom.gba").exists(), f"Unexpected import in {key}")
    print("PASS", key, title, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", type=Path, default=ROOT)
    parser.add_argument("--content", type=Path)
    args = parser.parse_args()
    source = args.install.resolve(strict=True)
    content = (args.content or source / "userdata/content").resolve(strict=True)
    root = private(ROOT / "checks/r9/launcher")
    root.mkdir(parents=True, exist_ok=True)
    out = private(Path(tempfile.mkdtemp(dir=root)))
    stage = out / "Windows test"
    stage.mkdir()
    print(out, flush=True)
    for name in list(os.environ):
        if name.startswith("WF_"):
            del os.environ[name]

    hashes = stage_files(source, stage, out)
    target = stage / "userdata/content"
    for layer in LAYERS:
        src = content / layer
        if src.is_dir() or not layer.endswith("-overrides"):
            copy_layer(src, target / layer)
        if layer == "base":
            dialog(stage, out, "samples", "missing-samples", "wf-legacy", 2)
            dialog(stage, out, "one", "missing-i", "wf-legacy", 2)
            play(stage, out, "classic")
            restored_classic(stage, out)
            play(stage, out, "lab")
        elif layer == "legacy-overrides":
            play(stage, out, "samples")
            play(stage, out, "era")
        elif layer == "legacy-art-overrides":
            play(stage, out, "one")
    play(stage, out, "trilogy")
    verify_pause(out)
    check(all(digest(source / p) == old for p, old in hashes.items()), "Source executables changed")


if __name__ == "__main__":
    main()
