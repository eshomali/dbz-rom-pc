"""Retake obstructed Forest motions and clipped first glide frames with ordinary controls."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r4_branches import ROOT, check, private, run, play
from r4_confirm import verify
from r4_matches import plans
from replay_trace import KEYS

GLIDES = {
    110: ("roster/ledge12", "ledge", 20439),
    111: ("roster/ledge19", "ledge", 5965),
    115: ("roster/run031", "jump", 775),
    120: ("gotenks/paired/run023", "ss", 4246),
    261: ("roster/swap", "trunks", 1027),
}


def prefix(steps, count):
    for mask, n in steps:
        if count == 0:
            break
        yield mask, min(count, n)
        count -= min(count, n)
    check(count == 0, "Incomplete glide prefix")


def cases(root):
    for name, config, buttons, pair in plans():
        if pair and pair[0] in (95, 96, 104, 264):
            config["arena"] = "crater"
            if pair == (104, 18):
                buttons = "R36,N3100"
            yield name, pair, None, buttons, [], config
    for sheet, (path, label, first) in GLIDES.items():
        original = private(root/path)
        plan = json.loads((original/"plan.json").read_bytes())
        branch = next(x for x in plan["branches"] if x["label"] == label)
        steps = list(prefix(plan["base"], branch["at"])) + branch["steps"]
        # Continue holding neutral when the source ends during the glide.
        steps.append([0, 120])
        def token(mask, n):
            return ("".join(k for i, k in enumerate(KEYS) if mask & (1 << i)) or "N") + str(n)
        buttons = ",".join(token(*s) for s in prefix(steps, first+90))
        # The observer normally saves only the first instance of each cel.
        # A neutral branch resets capture history without changing the game.
        branches = [dict(at=first+t, label=f"glide{t}", steps=[[0, 6]]) for t in (18, 36, 54, 72, 84)]
        yield f"fly{sheet}", (sheet, 16), original, buttons, branches, None


def replay(item, dest, exe):
    name, pair, original, buttons, branches, config = item
    source, folder = dest/"inputs"/name, dest/name
    source.mkdir(parents=True)
    (source/"buttons.txt").write_text(buttons, encoding="ascii")
    if original:
        shutil.copyfile(private(original/"start.sav"), source/"start.sav")
    run(source, branches, folder, binary=exe, battle=config, frames=True, each=True, watch=[pair[0]])
    play(exe, folder, folder/"confirm", json.loads((folder/"plan.json").read_bytes()), None)
    verify(folder, folder/"confirm")
    draws = [x for x in map(json.loads, (folder/"pixels.jsonl").read_bytes().splitlines())
             if (x["sheet"], x["raw"]) == pair and x["file"]]
    print(name, max(((x["pixels"], x["tick"], x["bounds"]) for x in draws), default=None), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--exe", type=Path, required=True)
    args = parser.parse_args()
    dest = private(args.output)
    dest.mkdir(parents=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda item: replay(item, dest, args.exe.resolve(strict=True)), cases(dest.parent)))
