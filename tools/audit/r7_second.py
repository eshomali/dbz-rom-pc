"""Audit Legacy II pickups, guest rewards and Journal anchors in a private installation."""
import argparse
import base64
from collections import Counter
import csv
import json
from pathlib import Path
import re
import tempfile

from tools.inventory import legacy2
from tools.inventory.rom import Invalid, read_image, require
from . import encounters, optional, r3_events, r7_second_items, route, second, story_second

ROOT = Path(__file__).resolve().parents[2]
CONTENT = ROOT / "userdata/content"
OPPONENTS = (
    # Source profile record, name, sprite, speaker, enemy class and placed slot.
    (0x6F982C, "Yamcha", 156, 114, 106, 3),
    (0x6F9368, "Krillin", 76, 73, 64, 4),
    (0x6F9610, "Tien", 121, 95, 98, 5),
    (0x6F900C, "Cooler", 34, 44, 29, 1),
)


def walk(encoded, width, height):
    """Decode the installed map's packed width before the engine pads it to 256."""
    require(4 <= width <= 256 and 4 <= height <= 256, "invalid walk dimensions")
    cells = bytearray()
    count = shift = value = 0
    for byte in base64.b64decode(encoded, validate=True):
        count |= (byte & 127) << shift
        require(shift <= 14 and count <= width * height - len(cells), "invalid walk run")
        if byte & 128:
            shift += 7
        else:
            cells.extend(bytes([value]) * count)
            count = shift = 0
            value ^= 1
    require(len(cells) == width * height and not shift, "incomplete walk grid")
    return cells


def approach(grid, width, height, anchor):
    """Mirror install::nearest with no avoidance list and Journal stride priority."""
    ax, ay = anchor
    for run in (9, 7, 5, 4):
        best = None
        for y in range(1, height - 1):
            for x in range(1 + run, width - 2):
                distance = (8*x - ax)**2 + (8*y - ay)**2
                if best and best[0] <= distance:
                    continue
                if all(0 not in grid[v*width + x-run-1:v*width + x+3] for v in range(y-1, y+2)):
                    best = distance, x*8, y*8
        if best:
            _, x, y = best
            return dict(target=[x, y], landing=[x-run*8, y], stride=run*8)
    raise Invalid("no walkable approach")


def _opponents(rom, areas, content, report):
    ring = (ROOT / "engine/crates/wf-app/src/story/ring.rs").read_text(encoding="utf8")
    result = []
    for i, (record, name, sprite, speaker, cls, slot) in enumerate(OPPONENTS):
        room = 175 if i < 3 else 172
        require([rom.word(record+off) for off in (8, 12, 16)] == [sprite, speaker, cls],
                "opponent profile changed")
        pos = rom.pointer(record)
        require(rom.data[pos:pos+len(name)+1] == name.encode() + b"\0", "opponent name mismatch")
        actors = areas[room]["objects"]
        fighter, = [o for o in actors if o["kind"] == "enemy" and o["index"] == slot]
        idle, = [o for o in actors if o["kind"] == "walking_npc" and o["sprite"] == sprite]
        sheet = sprite + 1200
        require(fighter["sprite"] == sprite and fighter["enemy_class"] == cls
                and (content / f"legacy-art/sprites/{sheet}_era_actor_{sprite:03}").is_dir(),
                "missing local opponent or art")
        row = dict(area=room, actor=sprite, speaker=speaker, enemy_class=cls, profile=record,
                   name=name, slot=slot, sheet=sheet, at=fighter["at"], idle=idle["at"])
        if i < 3:
            fight = report["sparring"][i]
            entry, = [o for o in actors if o.get("role") == "sequence" and o["index"] == i+1]
            require(fight["enemy"] == cls and fighter["at"] == [128, 140] and idle["at"] == [128, 136]
                    and entry["rect"] == (104, 232, 161, 289), "ring placement changed")
            defeat = fighter["event"]
            require(rom.byte(rom.pointer(defeat + 4) + 3) == speaker, "wrong defeat speaker")
            pattern = rf'\b{fight["sets"]}\s*=>\s*\(\s*"{name}"\s*,\s*Some\({sheet}\)'
            require(re.search(pattern, ring), "Windows sparring order or sheet differs")
            row.update(receipt=fight["sets"], item=fight["item"], approach=entry["rect"])
        result.append(row)
    return result


def _npc(rom, areas, site):
    area = site["area"]
    matches = [o for o in areas[area]["objects"] if o["kind"] == "npc" and
               o["sprite"] == site["actor"] and o.get("event") == site["event"]]
    require(matches and sorted(o["at"] for o in matches) == sorted(site["positions"]),
            "unmatched NPC placement")
    points = []
    for npc in matches:
        cond = npc["condition"]
        placement = dict(slot=npc["index"], at=npc["at"], condition=cond)
        if "script" in cond:
            ops = list(story_second.instructions_at(rom, cond["script"]))
            placement["tests"] = [(call, arg) for (op, arg), (n, call) in zip(ops, ops[1:])
                                  if op == 0 and n == 2 and call in (19, 20)]
        points.append(placement)
    return dict(role="npc", area=area, actor=site["actor"], event=site["event"], placements=points)


def join_calls(item, calls):
    """Separate the slot-bit writes from the conditional numeric floor."""
    sequence = [(op, args) for op, args in calls if op in (79, 80, 98)]
    expected = [(79, (5,)), (80, (5,))]
    if item != 48:
        expected.insert(1, (98, (5, 40)))
    require(sequence == expected, "unreviewed guest initialization path")
    return sequence


def _joins(rom, report):
    # The two one-argument functions OR independent bits into the same
    # character field. The two-argument function limits its second argument
    # to 50 and skips the two update calls if the current value is >= it.
    for native, target, bit in ((79, 0xA9B6, 1), (80, 0xAA10, 2)):
        require(rom.pointer(r7_second_items.NATIVES + native*4) == target + 1
                and rom.half(target+16) == 0x2200 + bit
                and [rom.half(target+i) for i in (28, 30, 32)] == [0x6941, 0x4311, 0x6141],
                "changed guest slot writes")
    require(rom.pointer(r7_second_items.NATIVES + 98*4) == 0xAC11
            and [rom.half(p) for p in (0xAC28, 0xAC2A, 0xAC2C, 0xAC42, 0xAC44, 0xAC5A)] ==
            [0x2C32, 0xDD00, 0x2432, 0x42A0, 0xDA09, 0xBDF8], "changed conditional raise")
    for r in report["trophies"]["sources"]:
        calls = story_second._calls(rom, r["event"], r["join_step"])
        r["join_calls"] = join_calls(r["item"], calls)


def _ship(rom, areas):
    """Distinguish the passenger display and the two travel triggers from awards."""
    zones = {rom.half(optional._area(n)): n for n in range(327)}
    area = areas[169]
    passengers = [o for o in area["objects"] if o["kind"] == "npc"]
    require(len(passengers) == 7, "unexpected passenger count")
    for flag, p in enumerate(passengers, 291):
        require(p["sprite"] == 95 and optional._condition(rom, p["condition"]["script"], flag, -299),
                "wrong passenger condition")
    require(list(story_second.instructions_at(rom, areas[166]["scripts"]["48"])) ==
            [(0, 300), (2, 28), (17, None)], "ship reset changed")
    for n, dest in ((169, 170), (170, 169)):
        trigger, = [o for o in areas[n]["objects"] if o.get("role") == "inline"]
        if n == 169:
            require(optional._condition(rom, trigger["condition"]["script"], 298, -300),
                    "wrong departure condition")
        else:
            require(trigger["condition"] == {"set": 300}, "wrong return condition")
        calls = list(encounters.effects(rom, trigger["script"]))
        require(calls[0][0] == "warp" and zones[calls[0][1] + 256*calls[0][2]] == dest
                and calls[1:] == ([("set", 299), ("set", 300)] if n == 169 else []),
                "unexpected ship dispatch")
    # Physical exit edges are checked in each direction. The gap between
    # the two ship interiors is a script transition, not a normal door.
    pairs = [(166, 169), *[(n, n+1) for n in range(170, 174)]]
    for start, end in pairs:
        for a, b in ((start, end), (end, start)):
            layout, _, _ = legacy2.room(rom, a, optional._area(a))
            dests = [zones[rom.half(rom.pointer(slot) + 17)]
                     for slot in rom.indirect(layout+72, rom.word(layout+68), 4)]
            require(b in dests, "missing return route from New Namek")
    return dict(passengers=[dict(flag=flag, at=p["at"]) for flag, p in enumerate(passengers, 291)],
                doors=pairs, outward=[169, 170], homeward=[170, 169], reset=166)


def _sources(rom, areas, report, inventory, fighters):
    caps, rescues = report["capsules"], report["namekians"]
    sources = {206: caps["contact"], 1: caps["contact"],
               211: rescues["contact"], 298: rescues["review"]}
    for source in caps["awards"] + rescues["rescues"]:
        if "actor" not in source:
            continue
        sources[source["flag"]] = source
        if trade := source.get("trade"):
            sources[trade["obtained"]] = trade
            if "request_flag" in trade:
                sources[trade["request_flag"]] = source
    linked = {receipt: _npc(rom, areas, site) for receipt, site in sources.items()}
    require(linked[221]["placements"][0]["tests"] == [(20, 221), (20, 196)],
            "missable capsule predicate changed")
    for pickup in inventory["pickups"]:
        if pickup["role"] in ("capsule", "trophy"):
            linked[pickup["flag"]] = dict(role=pickup["role"], area=pickup["area"],
                                          at=pickup["xy"], item=pickup["item"], event=pickup["event"])
    for fighter in fighters[:3]:
        linked[fighter["receipt"]] = dict(role="ring", **fighter)
    for key in range(400, 405):
        linked[key] = dict(role="guest practice", area=175, at=[128, 136])
    ending = report["trophies"]["ending"]
    ending_zone, = [o for o in areas[67]["objects"] if o.get("event") == ending["trigger"]]
    gate, = [o for o in areas[67]["objects"] if o.get("role") == "inline"
             and "script" in o["condition"] and
             second._level_condition(rom, o["condition"]["script"]) == (5, 50, None)]
    linked[196] = dict(role="ending", area=67, trigger=ending_zone["rect"], gate=gate["rect"])
    return linked


def inside(rect, point):
    x, y, r, b = rect
    return x <= point[0] < r and y <= point[1] < b


def _locations(content, stops, sources, adapted):
    require(stops.keys() == sources.keys() and len(stops) == 52, "unmatched original Journal stop")
    require(set(adapted) == {196, 212, 213, 214, *range(400, 405)}, "adaptation set changed")
    results = []
    for key, stop in stops.items():
        area, xy = stop["area"], stop["xy"]
        obj = sources[key]
        require(area == obj["area"], "Journal room changed")
        if key == 196:
            require(inside(obj["trigger"], xy), "ending marker outside the ALFE scene")
        elif key in adapted:
            require(xy == [128, 136], "unexpected ring staging position")
        elif obj["role"] == "npc":
            require(xy in [o["at"] for o in obj["placements"]], "wrong NPC marker")
        else:
            require(xy == obj["at"], "wrong field marker")
        folder = content / f"legacy-two/maps/l2_{area:03}"
        col = json.loads((folder / "collision.json").read_bytes())
        scene = json.loads((folder / "map.json").read_bytes())
        w, h = col["width"], col["height"]
        require((scene["width"], scene["height"], scene["tilewidth"], scene["tileheight"]) ==
                (w, h, 8, 8), "installed map dimensions changed")
        position = approach(walk(col["walk"], w, h), w, h, xy)
        if key == 196:
            require(inside(obj["gate"], position["target"]), "safe marker outside the finale gate")
        results.append(dict(receipt=key, declared=xy, source=obj, adapted=key in adapted, **position))
    return results


def audit(rom, content=CONTENT):
    report = optional.inspect(rom)
    _joins(rom, report)
    anchors = optional._guided(report)
    stops = optional._stops((route.SOURCE / "optional.rs").read_text(encoding="utf8"))
    areas, inline = r3_events._areas(rom, content, [])
    report["namekians"]["ship"].update(_ship(rom, areas))
    items = r7_second_items.inventory(rom, areas, inline)
    fighters = _opponents(rom, areas, content, report)
    linked = _sources(rom, areas, report, items, fighters)
    journal = _locations(content, stops, linked, anchors["adapted_anchors"])
    balls = story_second._balls(rom, story_second._pickup_sources(rom))
    objectives = {step["id"]: step for step in route.read_routes()["legacy2"]}
    for i, ball in enumerate(balls, 1):
        require(ball["area"] == objectives[f"ii.ball.{i}"]["room"], "ball room differs")
    require(objectives["ii.ship"]["room"] == report["namekians"]["ship"]["area"] and
            objectives["ii.cooler"]["room"] == report["cooler"]["area"], "ship route changed")
    summary = dict(items=len(items["definitions"]), placements=len(items["pickups"]),
                   stops=len(journal), roles=Counter(r["source"]["role"] for r in journal),
                   adapted=anchors["adapted_anchors"], rooms=len({s["area"] for s in stops.values()}),
                   shifted=sum(r["declared"] != r["target"] for r in journal))
    return dict(summary=summary, inventory=items, journal=journal, opponents=fighters, balls=balls,
                rewards=report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("--content", type=Path, default=CONTENT)
    args = parser.parse_args()
    try:
        title, revision, rom = read_image(args.game)
        require(title == "legacy2", "select the supported US Legacy II image")
        result = audit(rom, args.content)
        result["source_revision"] = revision
        root = ROOT / "checks/r7"
        root.mkdir(exist_ok=True, parents=True)
        out = Path(tempfile.mkdtemp(prefix="second-", dir=root))
        (out / "report.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
        with (out / "stat-locations.csv").open("w", encoding="ascii", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["flag", "area", "x", "y", "item", "kind"])
            for row in result["inventory"]["stat_locations"]:
                writer.writerow([row["flag"], row["area"], *row["xy"], row["item"], row["kind"]])
        print(json.dumps(result["summary"]))
        print(out.relative_to(ROOT))
    except (OSError, Invalid, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
