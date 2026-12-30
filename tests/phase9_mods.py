"""Check Trilogy layer diagnostics and slot protection on a disposable Windows installation."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import tempfile

from campaign import CONTENT, CONTINUE, EXE, QUICK, ROOT, check
from legacy_one import ARGS
from r4_replay import digest, private
from r5_native import SLOT
from r9_import import binary, changed, environment, manual

PLAY = ("--launcher-keys", CONTINUE, "--frames", "60")
ACTIONS = (("--save-report",), ("--restore-slot", "1"), ("--recover-slot", "1"), ("--recover-previous", "1"))


@contextmanager
def overlay(layer, path, data):
    target = layer / path
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as file:
        file.write(data)
    try:
        yield
    finally:
        target.unlink()


def exercise(exe, content, profile):
    slot = profile / SLOT

    def snapshot():
        return {p.name: (digest(p), p.stat().st_mtime_ns) for p in slot.parent.glob("*") if p.is_file()}

    def run(args, *expected, fail=False, classic=False):
        before = snapshot()
        proc = subprocess.run(
            [exe, "--headless", "--content", content, "--data", profile, *(() if classic else ARGS), *args],
            env=environment(), cwd=content.parent, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
        output = proc.stdout.decode("utf8", errors="replace")
        check(snapshot() == before, f"Unexpected save or backup change during {args}")
        check((proc.returncode != 0) == fail and all(s in output for s in expected),
              f"Expected {expected} for {args}. Got {output[-800:]}")
        return output

    # The first mount reads thousands of newly staged files. Verify the empty
    # profile before the shorter gameplay timeout in the shared save test.
    run(("--save-report",), "slot1.sav: missing")
    initial = manual(exe, content, profile, new=True)
    manual(exe, content, profile)
    check(slot.read_bytes() != slot.with_suffix(".sav.bak").read_bytes(), "Need two distinct earned generations")
    print("PASS fresh play, save and Continue", flush=True)

    # Classic can opt out of this mod stack. Trilogy must isolate it even without --no-mods.
    for name in ("qa-one", "qa-two", "qa-three"):
        folder = content / "mods" / name
        folder.mkdir(parents=True)
        pack = {"id": name, "format_version": 1, "depends": ["absent" if name == "qa-three" else "base"]}
        (folder / "pack.json").write_text(json.dumps(pack))
        (folder / "review.json").write_text(json.dumps({"layer": name}))
    run(("--modcheck",), "missing dependency absent", "qa-two/review.json", "qa-one", "load_after", "hint:",
        fail=True, classic=True)
    run(("--modcheck", ROOT / "examples/starter-stats"), "starter-stats", "goku.patch.json", "OK", classic=True)
    for args, classic in ((("--no-mods", "--launcher", "--launcher-keys", QUICK, "--frames", "60"), True),
                          (PLAY, False)):
        check("qa-" not in run(args, "60 steps (", classic=classic), "Unwanted optional mod loaded")
    run(("--mod", content / "mods/qa-one", *PLAY), "without mods", fail=True)
    print("PASS mod checker, optional mods off and Trilogy isolation", flush=True)

    # A failed mount must block discovery and all three restore paths before opening a slot for writing.
    with changed(content / "legacy-travel/pack.json", load_after=["legacy-two-overrides"]):
        reason = "legacy-travel must load before legacy-two-overrides"
        run(PLAY, reason, fail=True)
        for args in ACTIONS:
            run(args, reason, "Correct the content layers", fail=True)
    with changed(content / "legacy-two/pack.json", revision=500):
        run(PLAY, "unsupported sample pack", "legacy-two", "wf-legacy", fail=True)
    with changed(content / "legacy-one-overrides/pack.json", depends=["absent"]):
        run(PLAY, "Invalid campaign load order", "missing dependency absent", fail=True)
    with changed(content / "base/pack.json", generated_by="wf-extract 0.0.0"):
        run(PLAY, "incompatible base pack", "reimport Classic", fail=True)
    run(("--content", content.parent / "absent", *PLAY), "missing base pack", "import Classic", fail=True)
    print("PASS missing, incompatible and misordered content leaves all save generations intact", flush=True)

    one = content / "legacy-one-overrides"
    two = content / "legacy-two-overrides"
    path = "maps/l1_01/collision.json"
    original = (content / "legacy-one" / path).read_bytes()
    with overlay(one, path, original), overlay(two, path, original + b"\n"):
        reason = "Campaign map conflict: legacy-two-overrides/" + path
        run(PLAY, reason, "belongs in legacy-one-overrides", fail=True)
        run(("--restore-slot", "1"), reason, "belongs in legacy-one-overrides", fail=True)
    with overlay(one, path, original + b"\n"):
        run(PLAY, "incompatible campaign or content pack", "restore the matching packs and overrides", fail=True)
    # Travel display corrections intentionally sit below the player's II map edits.
    path = "maps/l2_001/map.json"
    with overlay(content / "legacy-travel-overrides", path, (content / "legacy-travel" / path).read_bytes()), \
            overlay(two, path, (content / "legacy-two" / path).read_bytes()):
        run(PLAY, "60 steps (")
    run(("--save-report",), "slot1.sav: valid", "slot1.sav.bak: valid")
    restored = manual(exe, content, profile)
    check(restored["fingerprint"] == initial["fingerprint"], "Restored pack identity changed")
    print("PASS cross-era conflict rejection, supported travel overlay and restored play", flush=True)


def main():
    from r9_launchers import copy_layer

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=EXE)
    args = parser.parse_args()
    parent = private(ROOT / "checks/9mods")
    parent.mkdir(parents=True, exist_ok=True)
    out = private(Path(tempfile.mkdtemp(dir=parent, prefix="install-")))
    exe = binary(args.exe, out, "buus-fury.exe")
    print("Private install", out, digest(exe), flush=True)
    content = out / "content"
    for layer in ("base", "legacy-one", "legacy-two", "legacy-art", "legacy-travel"):
        copy_layer(CONTENT / layer, content / layer)
        if layer != "base":
            copy_layer(CONTENT / (layer + "-overrides"), content / (layer + "-overrides"))
    exercise(exe, content, out / "profile")
    check(digest(exe) == digest(args.exe), "Player changed during verification")


if __name__ == "__main__":
    main()
