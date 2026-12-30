"""Compare the complete new and compatibility museum packs through gameplay."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from unittest.mock import patch

from campaign import CONTENT, CONTINUE, EXE, ROOT, check
from legacy_one import ARGS
from r4_replay import digest, private
from r5_native import SLOT
from r7_museum import lessons
from r7_museum_fresh import compare
from r8_saves import launch
from r9_import import binary
from replay_trace import Trace, commands, test_binary
from tools.audit.r4_natural import ORIGIN, ROUTES, visits


def gallery(out, folder, stock, exe, observer, result):
    start = private(stock / "z-first" / SLOT)
    check(digest(start) == result["partial"], "Expected partially completed gallery")
    outcomes = {}
    with patch.dict(os.environ, WF_MUSEUM="1", WF_R4_PIXELS="1", WF_LEGACY_TEST_CONTENT=str(folder)):
        for name in ("cafe-last", "reverse/cafe", "reverse/z"):
            reference = stock / name
            controls = private(reference / "buttons.txt")
            text = controls.read_text(encoding="ascii").strip()
            count = sum(n for _, n in commands(text))
            check(digest(start) == digest(reference / "start.sav"), "Wrong gallery start")
            if name != "cafe-last":
                check(digest(controls) == ROUTES[reference.name][1], "Unexpected controls")
            path = out / name
            with Trace(path / "observer", start, observer) as t:
                t.play(text)
            if name == "cafe-last":
                lessons(t, result["lesson"])
            else:
                cafe = reference.name == "cafe"
                visits(t.rows(), 519 if cafe else 520, 25 if cafe else 15)
            profile = path / "release"
            slot = profile / SLOT
            slot.parent.mkdir(parents=True)
            shutil.copyfile(start, slot)
            log = launch(exe, profile, *ARGS, "--launcher-keys", CONTINUE, "--frames", str(count),
                         "--input-file", controls, content=folder)
            match = re.search(r"\bstate ([0-9a-f]{16})\b", log)
            check(match and f"{count} steps (" in log and "extracting " not in log, f"Short run {name}")
            check(digest(slot) == digest(t.directory / SLOT) == result["slot"], f"Different save {name}")
            outcomes[name] = (count, digest(t.directory / "trace.jsonl"), match[1], digest(slot))
            print("PASS", out.name, name, count, "frames", flush=True)
            if name == "cafe-last":
                start = slot
    return outcomes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("museum", type=Path, help="Private successful r7_museum.py run")
    parser.add_argument("fresh", type=Path, help="Complete fresh content tree under checks")
    parser.add_argument("--installed", type=Path, default=CONTENT)
    parser.add_argument("--exe", type=Path, default=EXE)
    parser.add_argument("--observer", type=Path)
    args = parser.parse_args()
    exe = args.exe.resolve(strict=True)
    observer = (args.observer or test_binary()).resolve(strict=True)
    stock, fresh = private(args.museum), private(args.fresh)
    result = json.loads((stock / "result.json").read_bytes())
    check(result["origin"] == ORIGIN, "Use the R7 earned museum recordings")
    for flag in ("WF_MUSEUM_PILOT", "WF_R5_IMPACTS", "WF_R8_BRIDGE", "WF_ROM"):
        os.environ.pop(flag, None)
    base = ROOT / "checks/r9/import"
    base.mkdir(parents=True, exist_ok=True)
    out = private(Path(tempfile.mkdtemp(dir=base, prefix="viewers-")))
    exe = binary(exe, out, "buus-fury.exe")
    observer = binary(observer, out, "observer.exe")
    installed = args.installed.resolve(strict=True)
    print("Private profiles", out, digest(exe), digest(observer), flush=True)
    compare(installed / "base/scripts", fresh / "base/scripts")
    sources = [d / "base/scripts/bytecode.json" for d in (installed, fresh)]
    sources += [stock / "z-first" / SLOT]
    before = list(map(digest, sources))
    old = gallery(out / "compatibility", installed, stock, exe, observer, result["reverse"])
    new = gallery(out / "fresh", fresh, stock, exe, observer, result["reverse"])
    check(old == new, "Different controller traces, release states or saves")
    check(before == list(map(digest, sources)), "Changed a source file")
    (out / "result.json").write_text(json.dumps(new, indent=2), encoding="ascii")
    print("PASS 77/47 and compatibility viewers, 40 exhibits, matching saves and states")


if __name__ == "__main__":
    main()
