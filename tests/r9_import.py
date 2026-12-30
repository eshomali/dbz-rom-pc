"""Build a separate Windows installation and test interruption, overrides and rollback."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from campaign import CONTINUE, EXE, QUICK, ROOT, SAVE, TITLE, check
from legacy_one import ARGS, SEARCH, read
from r4_replay import digest, private
from r5_native import SLOT
from r8_saves import launch
from replay_trace import commands


def environment():
    return {k: v for k, v in os.environ.items() if not k.startswith("WF_")}


def binary(source, folder, name):
    # Windows locks running executables. Pin a copy for the duration of
    # the test and leave the installed tools free for other build jobs.
    target = folder / name
    expected = digest(source)
    shutil.copyfile(source, target)
    check(digest(target) == expected, "Binary changed while copying")
    return target


def convert(exe, content, *args, error=None):
    proc = subprocess.run([exe, *args, content], cwd=content.parent, env=environment(),
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
    text = proc.stdout.decode("utf8", errors="replace")
    if error:
        check(proc.returncode != 0 and error in text, f"Expected {error}. Got {text[-500:]}")
    else:
        check(proc.returncode == 0 and "installed" in text, text[-500:])


@contextmanager
def changed(path, **values):
    old = path.read_bytes()
    path.write_text(json.dumps({**json.loads(old), **values}), encoding="utf8")
    try:
        yield
    finally:
        path.write_bytes(old)


def manual(exe, content, profile, new=False):
    buttons = ("N155," + (SEARCH + ",") * 3 if new else "N195,") + SAVE + ",N160"
    slot = profile / SLOT
    before = None if new else slot.read_bytes()
    frames = sum(n for _, n in commands(buttons))
    log = launch(exe, profile, *ARGS, "--launcher-keys", QUICK if new else CONTINUE, "--frames",
                 str(frames), "--input", buttons, content=content)
    check("extracting " not in log and f"{frames} steps (" in log, log[-400:])
    current = read(slot, "i.area.01")
    if before:
        old = json.loads(before)
        check(current["progress"] == old["progress"]
              and current["story"]["play_frames"] > old["story"]["play_frames"]
              and slot.with_suffix(".sav.bak").read_bytes() == before,
              "Upgrade changed progress, time or the previous generation")
    return current


def rejected(exe, content, profile, message):
    before = {p: digest(p) for p in (profile / SLOT).parent.glob("slot*.sav*")}
    launch(exe, profile, *ARGS, "--launcher-keys", CONTINUE, "--frames", "2", content=content, error=message)
    check({p: digest(p) for p in (profile / SLOT).parent.glob("slot*.sav*")} == before,
          "Rejected content changed the profile")


def interruption(exe, content, out, rom):
    # Only stop the child started here. It is writing to a brand new staging
    # folder in this test's private installation, with the old pack intact.
    folder = out / "interrupted"
    log = out / "interrupted.log"
    old = content / "base/pack.json"
    before = digest(old)
    with log.open("wb") as output, subprocess.Popen(
        [exe, rom, "--headless", "--reextract", "--no-mods", "--content", content,
         "--data", folder, "--frames", "2"], cwd=out, env=environment(),
        stdout=output, stderr=subprocess.STDOUT,
    ) as child:
        try:
            until = time.monotonic() + 240
            while time.monotonic() < until:
                check(child.poll() is None, "Extraction ended before the interruption")
                if b"extracting maps" in log.read_bytes():
                    break
                time.sleep(0.05)
            else:
                raise RuntimeError("Did not reach map extraction")
            launch(exe, out / "competitor", rom, "--reextract", "--frames", "2", content=content,
                   error="another session is importing Classic")
            while time.monotonic() < until:
                stage = next(content.glob(".base-import-*"), None)
                if stage and any(stage.iterdir()):
                    break
                check(child.poll() is None, "Missed the pending file writes")
                time.sleep(0.01)
            else:
                raise RuntimeError("No staging folder")
        finally:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=25)
    check(digest(old) == before and stage.is_dir(), "Interrupted extraction published a partial pack")
    print("PASS competing importer refused and interrupted write preserved the pack", flush=True)


def install(args, out):
    exe, converter = args.exe, args.converter
    one, two, three = args.one, args.two, args.three
    content = out / "content"
    base = content / "base"
    # Keep data and content separate. Only the extracting process can use
    # its ROM cache. No input or environment setting is passed to gameplay.
    empty = out / "empty"
    play = ("--launcher-keys", TITLE, "--frames", "120")
    launch(exe, empty, *play, content=content, error="no content and no ROM")
    launch(exe, empty, out / "missing.gba", *play, content=content, error="cannot read")
    launch(exe, empty, one, *play, content=content, error="not Dragon Ball Z")
    check(not base.exists(), "Bad input created a pack")
    convert(converter, content, two, one, error="Expected the standalone")
    convert(converter, content, one, out / "absent.gba", error="Cannot read input")
    print("PASS absent, wrong and reversed inputs", flush=True)
    log = launch(exe, out / "extract", three, *play, content=content)
    check("extracted + written" in log and digest(out / "extract/rom.gba") == digest(three),
          "Fresh extraction or its local cache failed")
    check([p.name for p in content.iterdir() if p.is_dir()] == ["base"], "Unexpected optional packs")
    with changed(base / "pack.json", generated_by="wf-extract 0.0.0"):
        launch(exe, empty, *play, content=content, error="no content and no ROM")
    check("120 steps (" in launch(exe, empty, *play, content=content), "Classic did not play")
    check(not (empty / "rom.gba").exists(), "Classic silently cached a ROM")
    print("PASS Classic alone with no source media and stale version refusal", flush=True)
    convert(converter, content, "--campaign-one", one, two)
    manual(exe, content, out / "one", new=True)
    print("PASS standalone Legacy I without II, travel links or optional art", flush=True)
    convert(converter, content, one, two)
    convert(converter, content, "--campaign-two", two)
    convert(converter, content, "--campaign-travel", two)
    convert(converter, content, "--campaign-art", one, two)
    profile = out / "full"
    doc = manual(exe, content, profile, new=True)
    check(not (profile / "rom.gba").exists(), "Trilogy silently cached a ROM")
    print("PASS fresh Trilogy gameplay with both Legacy packs, travel and art", flush=True)
    return content, profile, doc


def exercise(args, out, content, profile, doc):
    exe, converter = args.exe, args.converter
    one, two, three = args.one, args.two, args.three
    base = content / "base"
    overrides = content / "legacy-one-overrides"
    for target, change, message in (
        ("legacy-one", {"revision": 500}, "unsupported sample pack"),
        ("legacy-art", {"revision": 500}, "Incompatible era artwork"),
        ("legacy-one-overrides", {"format_version": 500}, "incompatible campaign manifest"),
        ("legacy-one-overrides", {"id": "legacy-one"}, "incompatible campaign manifest"),
        ("legacy-one-overrides", {"depends": ["absent"]}, "Invalid campaign load order"),
        ("legacy-one-overrides", {"depends": ["legacy-one-overrides"]}, "Invalid campaign load order"),
        ("legacy-travel", {"load_after": ["legacy-two-overrides"]}, "Invalid campaign load order"),
    ):
        with changed(content / target / "pack.json", **change):
            rejected(exe, content, profile, message)
    print("PASS stale packs, invalid overlay identity, missing dependencies, cycle and wrong order", flush=True)

    # Make a harmless local edit with a different file identity. Re-importing
    # a generated layer must preserve the customization and its own save.
    rel = Path("maps/l1_00/collision.json")
    custom = overrides / rel
    custom.parent.mkdir(parents=True)
    custom.write_bytes((content / "legacy-one" / rel).read_bytes() + b"\n")
    original = digest(custom)
    report = launch(exe, profile, *ARGS, "--save-report", content=content)
    check("incompatible campaign or content pack" in report, "Override was ignored")
    alternate = out / "custom"
    check(manual(exe, content, alternate, new=True)["fingerprint"] != doc["fingerprint"],
          "Unbound override")
    convert(converter, content, "--campaign-one", one, two)
    check(original == digest(custom), "Lost override on upgrade")
    previous = list(content.glob(".legacy-previous-*"))
    check(len(previous) == 1 and digest(previous[0] / rel) == digest(content / "legacy-one" / rel),
          "Missing previous Legacy pack")
    manual(exe, content, alternate)
    custom.rename(out / "preserved-override.json")
    manual(exe, content, profile)
    print("PASS distinct override save, preservation on upgrade and stock restoration", flush=True)

    interruption(exe, content, out, three)
    manual(exe, content, profile)
    # Reproduce the other interruption window after the old directory has
    # moved but before the new one has acquired its final name.
    original = digest(base / "scripts/bytecode.json")
    base.rename(content / ".base-swap-previous")
    manual(exe, content, profile)
    check(digest(base / "scripts/bytecode.json") == original, "Interrupted swap recovery failed")
    print("PASS automatic restoration between directory renames", flush=True)

    # Only test-owned folders are renamed. Never follow a preview junction
    # when replacing a pack or discard a pre-existing temporary folder.
    if os.name == "nt":
        target = out / "link-target"
        target.mkdir()
        marker = target / "marker"
        marker.write_bytes(b"retained")
        linked = out / "link-content"
        linked.mkdir()
        subprocess.run(["pwsh", "-NoProfile", "-Command",
                        "New-Item -ItemType Junction -Path $env:TEST_LINK -Target $env:TEST_TARGET | Out-Null"],
                       check=True, env=dict(environment(), TEST_LINK=str(linked / "base"), TEST_TARGET=str(target)))
        link = linked / "base"
        check(link.is_junction() and link.resolve() == target.resolve(), "Wrong test link")
        try:
            launch(exe, out / "link-profile", three, "--reextract", "--frames", "1", content=linked,
                   error="refusing to replace a link")
            check(marker.read_bytes() == b"retained", "Link target changed")
        finally:
            if link.is_junction() and link.resolve() == target.resolve():
                link.rmdir()  # Remove this disposable junction only, never recurse.
        print("PASS protected a private junction target during replacement", flush=True)

    temp = content / "base.tmp"
    temp.mkdir()
    (temp / "keep").write_bytes(b"keep")
    (base / "private-edit").write_bytes(b"preserve")
    launch(exe, out / "reimport", three, "--reextract", "--frames", "2", content=content)
    backups = list(content.glob(".base-previous-*"))
    check(len(backups) == 1 and (backups[0] / "private-edit").read_bytes() == b"preserve"
          and (temp / "keep").read_bytes() == b"keep" and not (base / "private-edit").exists()
          and digest(base / "scripts/bytecode.json") == original, "Wrong Classic upgrade")
    manual(exe, content, profile)
    print("PASS fresh Classic replacement, preserved backup, Trilogy Continue and re-save", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("one", "two", "three"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--exe", type=Path, default=EXE)
    parser.add_argument("--converter", type=Path, default=ROOT / "bin/wf-legacy.exe")
    args = parser.parse_args()
    for name, path in vars(args).items():
        setattr(args, name, path.resolve(strict=True))
    parent = private(ROOT / "checks/r9/import")
    parent.mkdir(parents=True, exist_ok=True)
    out = private(Path(tempfile.mkdtemp(dir=parent, prefix="install-")))
    args.exe = binary(args.exe, out, "buus-fury.exe")
    args.converter = binary(args.converter, out, "wf-legacy.exe")
    originals = {path: digest(path) for path in vars(args).values()}
    print("Private install", out, digest(args.exe), digest(args.converter), flush=True)
    try:
        exercise(args, out, *install(args, out))
    finally:
        check(all(digest(p) == h for p, h in originals.items()), "A source file changed")


if __name__ == "__main__":
    main()
