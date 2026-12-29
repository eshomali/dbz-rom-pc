"""Keep controlled exhibit-inventory starts separate from unassisted story evidence."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r4_branches import ROOT, check, digest, private, run

SOURCE = ROOT/"checks/r4close/stable/run022/start.sav"


def prepare(folder, binary):
    folder = private(folder)
    check(folder.is_relative_to(private(ROOT/"checks/r4finish")), "Unexpected fixture folder")
    folder.mkdir(parents=True)
    shutil.copyfile(private(SOURCE), folder/"earned.sav")
    env = dict(os.environ, WF_REPLAY_DIR=str(folder))
    for key in ("WF_CLASSIC", "WF_ROM", "WF_LEGACY_TEST_CONTENT", "WF_R4_SCRIPTS"):
        env.pop(key, None)
    with (folder/"fixture.log").open("wb") as log:
        subprocess.run([binary.resolve(strict=True), "--ignored", "--exact", "third_test::exhibits::bag"],
                       cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=120)
    check("1 passed" in (folder/"fixture.log").read_text() and (folder/"start.sav").is_file()
          and digest(SOURCE) == digest(folder/"earned.sav") != digest(folder/"start.sav"), "Invalid exhibit start")
    return folder


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--exe", required=True, type=Path)
    parser.add_argument("--buttons", type=Path, help="Private museum and flight controller sequence")
    args = parser.parse_args()
    source = prepare(args.output/"input", args.exe)
    if args.buttons:
        other = prepare(args.output/"repeat_input", args.exe)
        check(digest(source/"start.sav") == digest(other/"start.sav"), "Inconsistent exhibit start")
        shutil.copyfile(private(args.buttons), source/"buttons.txt")
        run(source, [], args.output/"travel", binary=args.exe, watch=[93, 95, 96], frames=True)
