"""Reproduce a local two-controller win with the standard Balanced Dojo roster."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r4_branches import ROOT, check, digest, private


def pads():
    # Dash and fire, then approach into melee range. Stop pressing right
    # when the opponent reaches the wall so the punches stay in range.
    opening = [[0, 0, 140], [16, 0, 2], [0, 0, 3], [16, 0, 9],
               [0, 0, 2], [2, 0, 3], [0, 0, 65], [16, 0, 58]]
    return (opening + [[17, 0, 2], [16, 0, 7]] * 49
            + [[1, 0, 2], [0, 0, 7]] * 126 + [[0, 0, 120]])


def run(folder, binary):
    folder = private(folder)
    folder.mkdir(parents=True)
    env = dict(os.environ, WF_REPLAY_DIR=str(folder))
    for key in ("WF_CLASSIC", "WF_ROM", "WF_LEGACY_TEST_CONTENT", "WF_R4_SCRIPTS"):
        env.pop(key, None)
    (folder/"pads.json").write_text(json.dumps(pads()), encoding="ascii")
    with (folder/"test.log").open("wb") as log:
        subprocess.run([binary, "--ignored", "--exact", "replay_test::dojo::balanced"],
                       cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=180)
    check("1 passed" in (folder/"test.log").read_text(), "Dojo test did not run")
    result = json.loads((folder/"result.json").read_bytes())
    check(result["winner"] == {"Win": 0} and result["wins"] == [1, 0], "No P1 win")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--exe", type=Path, required=True)
    args = parser.parse_args()
    root = private(args.output)
    exe = args.exe.resolve(strict=True)
    stamp = digest(exe)
    for name in ("first", "repeat", "confirm"):
        run(root/name, exe)
    check(digest(exe) == stamp, "Dojo observer changed")
    (root/"observer.txt").write_text(stamp, encoding="ascii")
