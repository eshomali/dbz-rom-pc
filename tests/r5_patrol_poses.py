"""Compare field enemy render commands with the installed artwork and live site inventory."""
import argparse
import json
from pathlib import Path

from campaign import check
from r4_replay import private

WILDLIFE = {1090, 1097}
PATROL = {1, 2, 5, 8, 10}
BRANCHES = ("capsule", "capsule-reload", "dino", "egg", "last-1", "region-23",
            "region-38", "region-39", "region-40", "scout")
REPLAYS = (*BRANCHES, "island", "early-1080", "early-1101", "wildlife-1090", "wildlife-1097")


def frames(sheets):
    """An action is identifiable only when no other action uses the same frame index."""
    table = {}
    for key, sprite in sheets.items():
        sheet = int(key)
        if sprite.get("style") != "patrol" and sheet != 1208:
            continue
        for action in sprite["animations"].values():
            raw = action["raw_index"]
            for track in action["directions"].values():
                for step in track:
                    cell = sheet, step["frame"]
                    check(table.setdefault(cell, raw) == raw, f"Ambiguous frame {cell}")
    return table


def draws(text, table, locations, route="third_test::play_third"):
    check(f"test {route} ... ok" in text and "test result: ok. 1 passed" in text,
          f"Run {route} to completion")
    seen, changed, active = set(), set(), None
    for line in text.splitlines():
        if line.startswith("R5 encounterI"):
            active = int(line.split()[4])
        if not line.startswith(("R5 patrol pose ", "R5 patrol pixels ")):
            continue
        event = line.split()
        sheet, action, frame, enemy, plan, tick = map(int, event[3:9])
        check(active == enemy and locations.get(enemy) == sheet, f"Wrong activation for {sheet}")
        check(table.get((sheet, frame)) == action, f"Wrong frame on {sheet}/{action}")
        check(0 <= plan < 39 and 0 <= tick < 360, "Unknown input branch")
        pair = sheet, action
        if event[2] == "pose":
            check(len(event) == 9 and pair not in seen, f"Duplicate or invalid draw {pair}")
            seen.add(pair)
        else:
            check(len(event) == 10 and pair in seen and pair not in changed
                  and 0 < int(event[9]) <= 240 * 160, f"Invalid changed pixels {pair}")
            changed.add(pair)
    return seen, changed


def pixels(folder, table):
    seen = set()
    for name in REPLAYS:
        path = private(folder / name / "pixels.jsonl")
        for line in path.read_bytes().splitlines():
            row = json.loads(line)
            sheet = row["sheet"]
            key = sheet, row["frame"]
            if key not in table or row["pixels"] <= 0 or (sheet, table[key]) in seen:
                continue
            if sheet == 1208:
                if row["kind"] != "actor" or row["area"] != [99, 400, 1]:
                    continue
            elif row["kind"] != "enemy":
                continue
            capture = path.parent / "pixels" / f"{row['tick']}.png"
            check(private(capture).is_file(), f"Missing framebuffer at tick {row['tick']}")
            seen.add((sheet, table[key]))
    return seen


def coverage(required, issued, visible):
    # Passive one-HP wildlife bypasses the pursuit, attack and block tree.
    # The beam can still trigger a surviving hit via the independent damage handler.
    passive = {(n, action) for n in WILDLIFE for action in (2, 5, 8)}
    check({(1208, 1), (1208, 2)} <= visible, "Missing island idle or movement")
    check(issued <= visible, f"Unconfirmed draws {sorted(issued - visible)}")
    missing = required - visible
    check(missing <= passive, f"Missing visible field actions {sorted(missing - passive)}")
    return missing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("log", "starter", "inventory", "sites", "replays"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    table = frames(json.loads(private(args.inventory).read_bytes())["sheets"])
    required = {(sheet, action) for (sheet, _), action in table.items()}
    patrols = {sheet for sheet, _ in required} - {1208}
    check(len(patrols) == 56 and WILDLIFE <= patrols, "Expected 56 revision 5 patrols")
    check(required == {(s, a) for s in patrols for a in PATROL} | {(1208, 1), (1208, 2)},
          "Unexpected patrol or island animations")
    sites = json.loads(private(args.sites).read_bytes())
    locations = {s["type"]: s["sheet"] for s in sites if "probe" in s or "replay" in s}
    check(len(locations) == 836, "Need all live placements")
    passive = [s for s in sites if s["sheet"] in WILDLIFE]
    check(len(passive) == 62 and all(s["game"] == 1 and s["hp"] == 1 and not s["drops"]
                                    and 1500 <= s["type"] < 4200 for s in passive),
          "Recheck passive wildlife exclusions")
    issued, changed = draws(private(args.log).read_text(encoding="utf-8-sig"), table, locations)
    early, samples = draws(private(args.starter).read_text(encoding="utf-8-sig"),
                           table, locations, "legacy_test::play_legacy_two")
    issued.update(early)
    changed.update(samples)
    captures = pixels(private(args.replays), table)
    check({(1080, 10), (1101, 10)} <= captures, "Missing visible ledge hit reactions")
    check({(s, 10) for s in WILDLIFE} <= captures, "Missing visible wildlife hit reactions")
    print("Field render commands", len(issued), "on", len({s for s, _ in issued}), "sheets")
    print("Changed pixels in probes", len(changed), "and replays", len(captures),
          "combined", len(changed | captures))
    missing = coverage(required, issued, changed | captures)
    print("Passive movement, attack and guard slots without a trigger", sorted(missing))


if __name__ == "__main__":
    main()
