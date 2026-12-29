"""Trace Legacy I supplies and quest items against the local US image and imported pack."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from tools.audit import first
from tools.inventory.rom import Invalid, read_image, require


DESCRIPTORS = 0x5C224C
POPUPS = 0x5C2FB8
FIELD = {11: 30, 12: 38, 13: 26, 19: 6, 31: 23, 32: 70, 33: 41}
FLIGHT = {31: 5, 32: 10, 33: 20}


def placements(rom, pack=None):
    for room in range(42):
        area = rom.pointer(0x1CA09C + 4 * room, 24)
        body = rom.pointer(area + 20, 44)
        fields, obstacles = [], []
        for p in rom.indirect(body + 20, rom.word(body + 16), 8):
            fields.append(dict(at=[rom.half(p), rom.half(p + 2)], item=rom.word(p + 4)))
        for p in rom.indirect(body + 36, rom.word(body + 32), 8):
            obstacles.append(dict(at=[rom.half(p + 4), rom.half(p + 6)],
                                  kind=rom.half(p), group=rom.half(p + 2)))
        if pack is not None:
            source = json.loads((pack / "maps" / f"l1_{room:02}" / "source.json").read_bytes())
            require(source["index"] == room and source["game"] == 1 and source["pickups"] == fields
                    and source["obstacles"] == obstacles, "Field placement or cover differs from image")
        covers = {tuple(obj["at"]): i for i, obj in enumerate(obstacles)}
        require(len(covers) == len(obstacles), "Duplicate obstacle position")
        for index, obj in enumerate(fields):
            at = tuple(obj["at"])
            yield dict(room=room, index=index, at=at, item=obj["item"], cover=covers.get(at))


# These IDs address the Legacy I table, never the Windows supply table.
NAMES = {
    "flowers": (0, 1, 2, 3, 4), "stones": (5, 6, 7), "herbs": (11, 12, 13),
    "saplings": (14, 15, 16), "fruit": (18,), "beans": (19,), "capsules": (21, 22),
    "relics": (23, 24, 25), "egg": (26,), "boat": (27,), "magazines": (28, 29, 30),
    "flight": (31, 32, 33),
}
FAMILY = {item: label for label, ids in NAMES.items() for item in ids}
GRANTS = {0: 19, 1: 19, 2: 11, 11: 11, 38: 13, 39: 19, 41: 21, 43: 19}
SIDE_PATHS = {"Nest rescue": 2, "Toy boat": 2, "Flowers for Sue": 6, "Missing cat": 2,
              "Lost capsules": 2, "Shelter check": 3, "Evacuation": 3}
HAND_INS = {0: "i.island.return", 1: "i.island.return", 2: "i.island.return",
            6: "i.detour.nest", 16: "i.detour.sail", 18: "i.detour.sue",
            42: "i.detour.lab", 43: "i.detour.lab"}


def inventory(rows, spawns, grants):
    require(Counter(r["item"] for r in rows) == FIELD and len({r["room"] for r in rows}) == 22,
            "Legacy I field item counts changed")
    require(len({(r["room"], r["index"]) for r in rows}) == len(rows), "Duplicate field key")
    sites = defaultdict(list)
    for r in rows:
        sites[r["room"], r["at"]].append(r["item"])
    require({room: ids for (room, _), ids in sites.items() if len(ids) > 1} ==
            {30: [19, 32], 31: [12, 33]} and len(sites) == 232, "Stacked field items changed")
    covered = [r for r in rows if r["cover"] is not None]
    require(len(covered) == 24 and [(r["room"], r["item"]) for r in covered if r["room"] in (13, 14)]
            == [(14, 12)], "Item cover or room restriction changed")
    require(grants == GRANTS and set(spawns) == set(FAMILY) - set(FIELD) - {21},
            "Unexpected quest spawn or award")
    require(set(spawns) | set(FIELD) | set(grants.values()) == set(FAMILY),
            "Legacy I item definition coverage changed")
    return dict(placements=len(rows), sites=len(sites), obstacle_cover=len(covered),
                stacked_sites=len(rows) - len(sites), items=len(FAMILY), quest_spawns=len(spawns),
                grants=len(grants))


def bl(rom, site, target):
    # Decode a Thumb direct call, including a negative high displacement.
    hi, lo = rom.half(site), rom.half(site + 2)
    distance = ((((hi & 2047) ^ 1024) - 1024) << 12) + (lo & 2047) * 2
    require(hi & 0xF800 == 0xF000 and lo & 0xF800 == 0xF800 and site + 4 + distance == target,
            "Legacy I item call changed")


def descriptors(rom):
    # The images and messages stay in the private input. Validate addresses,
    # handler selection, group relationships and immediate operands only.
    for item in range(34):
        p = DESCRIPTORS + item * 24
        take = 0xD20B if item in FLIGHT else 0xD1CF if item == 18 else 0xD1E7
        use = 0x170D if item in NAMES["herbs"] else 0x1731 if item == 19 else 0x1709
        require(rom.pointer(p + 12) == take and rom.pointer(p + 16) == use,
                "Changed pickup or use handler")
        rom.pointer(p + 8)
        if use != 0x1709:
            rom.text_ref(p + 20)
        if item in FLIGHT:
            require(not rom.word(POPUPS + item * 4), "Flight pickup gained a message")
        else:
            rom.text_ref(POPUPS + item * 4)
    for ids in (NAMES["herbs"], NAMES["flight"]):
        require(len({rom.pointer(DESCRIPTORS + 24 * i + 8) for i in ids}) == 3
                and len({rom.word(POPUPS + 4 * i) for i in ids}) == 1,
                "Legacy I artwork variants changed")
    for site, target in [(0x2074, 0xD1A0), (0x2094, 0x697E), (0xD0AC, 0x926), (0x4A80, 0x926),
                         (0xD204, 0x28C4), (0xD1E0, 0x28C4), (0x1728, 0x324E), (0x1742, 0x324E)]:
        bl(rom, site, target)
    for item, pos in [(31, 0xD22E), (32, 0xD236), (33, 0xD226)]:
        require(rom.half(pos) == 0x2000 + FLIGHT[item], "Changed flight refill")
        bl(rom, pos + 2, 0x32A2)
    require(rom.half(0x93A) == 0x2806 and rom.half(0x948) == 0x2803
            and rom.half(0x171E) == 0x108A, "Changed capacity or herb fraction")
    require(rom.half(0x2F16) == 0x280D and rom.half(0x2F1A) == 0x280E
            and rom.half(0x2F18) == 0xD0F2 and rom.half(0x2F1C) == 0xD0F0,
            "Changed projectile restriction in rooms 13 and 14")


def quest_links(rom, quests, steps, dialogue_index):
    # Match the executable operations before assigning campaign meanings. An
    # exit's "item" is a world prop. A delivery kind is a group, not an ID.
    anchors = {s["args"]: s["id"] for s in steps if s["anchor"] == "Task"}
    spawns, grants, links, deliveries, slots, seals = {}, {}, {}, {}, {}, {}
    require(len(quests) == 75, "Wrong Legacy I quest count")
    for q, quest in enumerate(quests):
        record = rom.pointer(0x5439E0 + 4 * q, 20)
        require(q == quest["id"], "Wrong Legacy I quest index")
        for j, op, row, _ in first._operations(rom, record, quest, True):
            args = row["args"]
            if op == "spawn_item":
                item = args["item"]
                require((q, j) in anchors and item not in spawns, "Unlinked quest pickup")
                spawns[item] = anchors[q, j]
            elif op in ("deliver_item", "deliver_kind"):
                key = HAND_INS.get(q)
                require(key in dialogue_index and args["talk"] in dialogue_index[key]["approach"]
                        and q not in deliveries, "Missing or duplicated hand-in page")
                deliveries[q] = key
                ids = NAMES["flowers"] if op == "deliver_kind" else (args["item"],)
                for item in ids:
                    links[item] = key
            elif op == "place_item":
                slot = args["slot"]
                require(slot not in slots and 0 <= slot < 6
                        and args["group"] == (1 if slot < 3 else 3), "Unexpected placement group")
                slots[slot] = "i.bridge.cross" if slot < 3 else anchors[q, j]
            elif op == "obstacle":
                seals[args["item"]] = anchors[q, j]
        for _, op, row, _ in first._operations(rom, record, quest, False):
            if op == "give_item":
                require(q not in grants, "Duplicate item award")
                grants[q] = row["args"]
    require(deliveries == HAND_INS and set(slots) == set(range(6)) and set(seals) == set(NAMES["relics"]),
            "Hand-in, placement or seal changed")
    for family, offset in [("stones", 0), ("saplings", 3)]:
        for item in NAMES[family]:
            links[item] = list(dict.fromkeys(slots[offset + n] for n in range(3)))
    links.update(seals)
    links[18] = "i.fruit"
    require(links.keys() == spawns.keys() | {21}, "Legacy I unique receipt mapping incomplete")
    return spawns, grants, links


def side_receipts(steps, plays):
    town = {"Toy boat", "Flowers for Sue", "Missing cat"}
    for path, size in SIDE_PATHS.items():
        ids = [s["id"] for s in steps if s["path"] == path]
        require(len(ids) == size, "Missing Legacy I side objective")
        for run in ("Full", "Main"):
            route = run if run == "Full" or path in town else "Postgame"
            rows = [plays[run][key] for key in ids]
            require(all(r["route"] == route for r in rows)
                    and all(a["order"] < b["order"] for a, b in zip(rows, rows[1:]))
                    and [r["cash"] for r in rows] == [0] * (size - 1) + [125],
                    "Wrong side order, timing or payment")
            if path in town:
                require(rows[-1]["order"] < plays[run]["i.crater"]["order"],
                        "Town errand after crater")
            if path == "Nest rescue":
                require([r["xp"] for r in rows] == [0, 5], "Wrong egg XP")


def audit(rom, content, lines=None):
    from tools.audit import r3_first, route, story_first

    pack = content / "legacy-one"
    descriptors(rom)
    rows = list(placements(rom, pack))
    steps = route.read_routes()["legacy1"]
    require(Counter(s["path"] for s in steps if s["path"] != "main") == SIDE_PATHS,
            "Unexpected Legacy I side path")
    quests = json.loads((pack / "objectives.json").read_bytes())["quests"]
    _, index, installed, _ = r3_first._installed(rom, pack)
    spawns, grants, links = quest_links(rom, quests, steps, index)
    summary = inventory(rows, spawns, grants)
    grant_keys = {q: ["i." + key for key, related in story_first.RELATED.items() if q in related]
                  for q in grants}
    require(all(len(keys) == 1 for keys in grant_keys.values()), "Unlinked supply quest")
    summary.update(side_paths=len(SIDE_PATHS), hand_ins=len(HAND_INS), dialogue_installed=installed,
                   windows_checked=False)
    if lines is not None:
        require(any(line.startswith("R3 step ") for line in lines), "Missing Windows receipts")
        proof = r3_first.audit(rom, content, lines)["summary"]
        side_receipts(steps, r3_first._routes(lines, steps))
        require(proof["meetings"] == 6 and proof["escapes"] == 1 and proof["xp_only_matches"] == 2,
                "Incomplete reward evidence")
        summary.update(windows_checked=True, meetings=6, escapes=1)
    return dict(summary=summary, field=rows, spawns=spawns, hand_ins=links, grants=grants,
                related_objectives=grant_keys)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--content", type=Path, default=Path("userdata/content"))
    parser.add_argument("--log", type=Path, help="Optional passing Full and Direct Windows campaign log")
    parser.add_argument("--details", action="store_true", help="Include private field and objective links")
    args = parser.parse_args()
    try:
        title, _, rom = read_image(args.image)
        require(title == "legacy1", "Use standalone US Legacy I")
        lines = args.log.read_text(encoding="utf-8-sig").splitlines() if args.log else None
        result = audit(rom, args.content, lines)
        print(json.dumps(result if args.details else result["summary"]))
    except (Invalid, KeyError, TypeError, ValueError, OSError, IndexError) as exc:
        parser.error(str(exc) if isinstance(exc, Invalid) else "Invalid or missing local data")


if __name__ == "__main__":
    main()
