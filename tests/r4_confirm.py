"""Replay all final R4 controller plans once more against one current Windows test binary."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r4_branches import ROOT, check, digest, play, private

GROUPS = ("cast_a", "cast_b", "roster", "gotenks")


def paths(root):
    for name in GROUPS:
        for run in json.loads(private(root/name/"report.json").read_bytes())["runs"]:
            folder = private(ROOT/run)
            check(folder.is_relative_to(root/name), "Cross-group run")
            yield folder
    yield root/"level"
    for sub in ("matches", "controls"):
        for item in sorted((root/sub).glob("*/proof.json")):
            yield item.parent
    yield root/"museum/travel"


def verify(directory, dest):
    files = {"plan.json", "results.jsonl", "pixels.jsonl", "transitions.jsonl", "start.sav"}
    for name in files:
        path = private(directory/name)
        copy = private(dest/name)
        check(path.exists() == copy.exists() and (not path.exists() or digest(path) == digest(copy)),
              f"Changed {directory.name} {name}")
    for stream in ("pixels.jsonl", "transitions.jsonl"):
        if not (directory/stream).exists():
            continue
        for row in map(json.loads, (directory/stream).read_bytes().splitlines()):
            path = row.get("zero", row).get("file")
            if path:
                check(digest(private(directory/path)) == digest(private(dest/path)), "Frame changed")


def confirm(root, binary, jobs, extra=False):
    root = private(root)
    output = root/"confirm"
    if extra:
        output = output/"knockdowns"
    output.mkdir()
    binary = binary.resolve(strict=True)
    sha = digest(binary)
    parent = root/"knockdowns" if extra else root
    folders = sorted(parent.glob("m*_*")) if extra else list(paths(root))
    check(len(set(folders)) == len(folders) == (6 if extra else 57), "Unexpected replay count")

    def again(folder):
        target = output/folder.relative_to(parent)
        play(binary, folder, target, json.loads((folder/"plan.json").read_bytes()), None)
        verify(folder, target)
        print(folder.relative_to(root), flush=True)

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        list(pool.map(again, folders))
    check(digest(binary) == sha, "Observer changed during verification")
    (output/"observer.txt").write_text(sha, encoding="ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=2)
    parser.add_argument("--knockdowns", action="store_true")
    args = parser.parse_args()
    confirm(args.root, args.exe, args.jobs, args.knockdowns)
