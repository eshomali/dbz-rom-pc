"""Verify individual sales, then replay private purchase routes in the Windows player."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
import tempfile

from campaign import check, CONTENT, EXE, ROOT
from phase8h import CHECKS, SLOT, digest, private, run
from replay_trace import commands

sys.path.insert(0, str(ROOT))
from tools.audit import third


def catalog(base):
    """Split the two city inventories at the actual chapter break."""
    layouts = {m["id"] for m in third.read(base, "maps/index.json")["maps"]}
    expected = {}
    for area in third.read(base, "world/areas.json")["areas"]:
        for obj in third.objects(base, area, layouts):
            if "shop" not in obj:
                continue
            vendor = int(obj["event"][1:])
            counts = Counter()
            for item in obj["shop"]["items"]:
                kind = int(item["category"] == "equipment")
                phase = None
                if vendor in (28, 30):
                    first = (13 if vendor == 28 else 14) if kind else 8
                    phase = counts[kind] >= first
                counts[kind] += 1
                key = (vendor, phase, kind, item["item"])
                check(key not in expected, "Duplicate listing")
                expected[key] = (item["base_price"], item["flag"])
    check(len(expected) == 179, "Check installed shop inventory")
    expected[179, None, 0, 23] = (5500, 0)
    for item, price in [(1, 125), (3, 350), (7, 1550)]:
        expected["ii", None, 0, item] = (price, 0)
    return expected


def receipt(before, after, expected):
    vendor = before["shop"]
    kind, item, price, limited = before["row"]
    late = 119 in before["flags"] if vendor in (28, 30) else None
    key = vendor, late, kind, item
    check(expected.get(key) == (price, limited), f"Wrong listing or price at {key}")
    check(after["action"] == "bought" and before["frame"] < after["frame"]
          and after["shop"] == vendor and after["row"] == before["row"]
          and before["z"] - after["z"] == price and after["z"] >= 0, "Incorrect debit")
    bag, stock = before["bag"].copy(), before["supplies"].copy()
    if kind:
        bag.append(item)
    else:
        stock[item] += 1
    check((bag, stock) == (after["bag"], after["supplies"]), "Incorrect delivery")
    return key


def purchases(events, expected):
    check(events[0]["action"] == "baseline" and events[-2]["action"] == "save"
          and events[-1]["action"] == "readback", "Incomplete shop route")
    opened = None
    bought = defaultdict(set)
    total = 0
    for i, event in enumerate(events[:-2]):
        if event["action"] == "open":
            opened = i
        elif event["action"] == "bought":
            check(i and events[i-1]["action"] == "select", "Sale without a selection")
        elif event["action"] == "select":
            key = receipt(event, events[i+1], expected)
            if event["shop"] in ("ii", 179):
                visit = i
            else:
                check(opened is not None and events[opened]["shop"] == event["shop"]
                      and event["row"] in events[opened]["offers"], "Not in the open shop")
                visit = opened
            check(visit not in bought[key], "Reopen the store for a repeat purchase")
            bought[key].add(visit)
            total += event["row"][2]
    return Counter({key: len(visits) for key, visits in bought.items()}), total


def audit(folder, campaign):
    expected = catalog(CONTENT / "base")
    run_rows = json.loads(private(campaign / "run.json").read_bytes())["legs"]
    earned = {r["after"] for r in run_rows
              if digest(private(campaign / r["name"] / "result.sav")) == r["after"]}
    sales, repeats = Counter(), Counter()
    total = 0
    branches = []
    seen = set()
    for entry in json.loads(private(folder / "branches.json").read_bytes()):
        source, inputs, result = [private(CHECKS / entry[k]) for k in ("source", "buttons", "result")]
        data = json.loads(private(inputs.parent / "evidence.json").read_bytes())
        name = inputs.parent.name
        check(data["sha256"] == digest(source) and data["sha256"] in earned
              and data["buttons"] == digest(inputs) and data["end"] == digest(result)
              and data["end"] != data["sha256"], f"Unknown branch source or output at {name}")
        key = data["sha256"], data["buttons"]
        check(key not in seen, "Repeated branch")
        seen.add(key)
        earned.add(data["end"])
        events = data["events"]
        counts, paid = purchases(events, expected)
        total += paid
        sales.update(counts)
        repeats |= counts
        story = json.loads(result.read_bytes())["story"]
        for snapshot in events[-2:]:
            check((snapshot["z"], snapshot["bag"], snapshot["supplies"]) ==
                  (story["zenie"], story["equipment"], story["supplies"]), "Lost items on load")
        text = inputs.read_text("ascii").strip()
        frames = sum(n for _, n in commands(text))
        check(frames == data["steps"] == events[-2]["frame"], "Incomplete controls")
        branches.append((name, source, dict(buttons=text, frames=frames), data["end"]))
    for key, (_, limited) in expected.items():
        check(sales[key] == 1 if limited else repeats[key] >= 2, f"Missing purchase or repeat on one wallet at {key}")
    print(len(sales), "listings,", sum(sales.values()), "sales,", total, "Z", flush=True)
    return branches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("campaign", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--review-only", action="store_true")
    args = parser.parse_args()
    branches = audit(private(args.archive), private(args.campaign))
    if args.review_only:
        return
    out = Path(tempfile.mkdtemp(prefix="phase8h-shops-", dir=CHECKS))
    print(out, flush=True)
    report = dict(player=digest(EXE), routes=[])
    for i, (name, source, leg, end) in enumerate(branches):
        path = out / str(i)
        profile = path / "profile"
        slot = profile / SLOT
        slot.parent.mkdir(parents=True)
        slot.write_bytes(source.read_bytes())
        check(digest(EXE) == report["player"], "Player changed")
        timing = run(profile, path, leg, False)
        check(digest(slot) == end, f"Different Windows save at {name}")
        report["routes"].append(dict(name=name, timing=timing, frames=leg["frames"], result=end))
        print(name, leg["frames"], timing["startup"], flush=True)
    (out / "report.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
