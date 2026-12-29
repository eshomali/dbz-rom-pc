"""Replay an earned museum save with the complete newly imported script pack."""
import argparse
import json
import os
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch

from campaign import ROOT, check
from r4_replay import digest, private
from r5_native import SLOT
from r7_museum import lessons
from replay_trace import Trace, test_binary
from tools.audit.r4_natural import ORIGIN, ROUTES, visits


def compare(installed, fresh):
    old, new = [json.loads((p / "bytecode.json").read_bytes()) for p in (installed, fresh)]
    check(old["events"].keys() == new["events"].keys() and old["inline"] == new["inline"],
          "Mismatched script sets")
    changed = {event: [len(v["events"][event]["nodes"]) for v in [old, new]]
               for event in old["events"] if old["events"][event] != new["events"][event]}
    check(changed == {"s519": [2, 77], "s520": [2, 47]}, "Expected the old and fresh museum viewers")
    return changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path, help="Private successful r7_museum.py output from the same binary")
    parser.add_argument("scripts", type=Path, help="Freshly imported base/scripts folder in checks")
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    binary = args.exe or test_binary()
    stock, fresh = private(args.stock), private(args.scripts)
    result = json.loads((stock / "result.json").read_bytes())
    check(result["origin"] == ORIGIN and result["executable"] == digest(binary), "Wrong baseline or binary")
    content = ROOT / "userdata/content"
    installed = content / "base/scripts"
    original = digest(installed / "bytecode.json")
    report = dict(executable=digest(binary), stock=original, fresh=digest(fresh / "bytecode.json"),
                  changed=compare(installed, fresh), runs={})
    for flag in ("WF_MUSEUM_PILOT", "WF_R5_IMPACTS"):
        os.environ.pop(flag, None)
    out = Path(tempfile.mkdtemp(dir=ROOT / "checks/r7/museum"))
    print("Private traces", out, flush=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        folder = Path(tmp) / "content"

        def exclude(path, names):
            if Path(path) == content / "base":
                return ["scripts"]
            return shutil.ignore_patterns(".legacy-previous-*", "mods")(path, names)

        shutil.copytree(content, folder, ignore=exclude)
        shutil.copytree(fresh, folder / "base/scripts")
        check(digest(folder / "base/scripts/bytecode.json") == report["fresh"], "Wrong script copy")
        with patch.dict(os.environ, WF_MUSEUM="1", WF_R4_PIXELS="1", WF_LEGACY_TEST_CONTENT=str(folder.resolve())):
            start = stock / "z-first" / SLOT
            check(digest(start) == result["reverse"]["partial"], "Wrong partial slot")
            for name in ("cafe-last", "reverse/cafe", "reverse/z"):
                run = stock / name
                ctrl = run / "buttons.txt"
                gallery = run.name
                if name != "cafe-last":
                    check(digest(ctrl) == ROUTES[gallery][1], "Unexpected gallery controls")
                check(digest(start) == digest(run / "start.sav"), "Wrong start")
                with Trace(out / name, start, binary) as t:
                    t.play(ctrl.read_text(encoding="ascii").strip())
                check(digest(t.directory / SLOT) == digest(run / SLOT) == result["reverse"]["slot"],
                      "Museum save differs after import")
                trace = digest(t.directory / "trace.jsonl")
                check(trace == digest(run / "trace.jsonl"), "Divergent trace for " + name)
                if name == "cafe-last":
                    lessons(t, result["reverse"]["lesson"])
                    start = t.directory / SLOT
                else:
                    visits(t.rows(), 520 if gallery == "z" else 519, 15 if gallery == "z" else 25)
                report["runs"][name] = dict(frames=t.state["frame"], trace=trace)
                print("PASS", name, t.state["frame"], flush=True)
    check(digest(installed / "bytecode.json") == original, "Changed installed scripts")
    (out / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="ascii")


if __name__ == "__main__":
    main()
