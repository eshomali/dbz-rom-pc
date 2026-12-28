"""Check ALFE encounter placements, defeat callbacks and the guided round table.

Inspect static call sites only. A conditional branch can skip a site. The
inventory and instruction formats are documented in docs/INVENTORY.md.
"""
import argparse
from collections import defaultdict
from pathlib import Path
import re

from tools.inventory import legacy2
from tools.inventory.rom import BUS, Invalid, read_image, require
from . import route
from .story_second import instructions_at

# Reviewed room/class pairs from the boss index cited in docs/PHASE_8A.md.
GROUPS = (
    ("Nightmare", [14], [41]), ("Tao", [46], [44]), ("Valley", [105], [101]),
    ("Gravity drive", [155], [74]), ("Cooler", [172], [29]), ("Sparring", [175], [106, 64, 98]),
    ("Android 19", [191], [5]), ("Gero", [195, 215, 229, 242], [6, 7]),
    ("Android 18", [251], [4]), ("Imperfect Cell", [287], [60]), ("Android 17", [296, 297, 298], [3]),
    ("Cell transformations", [302, 304], [76, 78, 79]), ("Cell Games", [324, 325], [21, 22, 23, 26, 24, 25]),
)
FIGHTERS = ("Gohan", "Piccolo", "Vegeta", "FutureTrunks", "Goku", "Hercule")
ROUND = re.compile(
    r'(?:round\(\s*"(ii\.[\w.]+)"\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\w+)\s*,?\s*\)'
    r'|Round\s*\{\s*id:\s*"(i\.[\w.]+)"\s*,\s*room:\s*(\d+)\s*,\s*object:\s*(\d+)\s*,\s*class:\s*None'
    r'\s*,\s*icon:\s*(\d+)\s*,\s*leader:\s*(\w+)\s*,?\s*\})\s*,\s*'
)


def rounds(steps, src=None):
    """Resolve explicit additional rounds. Retain their separate object slots."""
    if src is None:
        src = (route.SOURCE / "combat.rs").read_text(encoding="utf8")
    table = re.search(r"\bconst\s+ROUNDS\s*:[^=]+=\s*&\[(.*?)\]\s*;", src, re.S)
    require(table, "missing combat table")
    by_id = {s["id"]: s for s in steps}
    prefixes = {key.partition(".")[0] for key in by_id}
    counts = defaultdict(int)
    for match in route.sequence(ROUND, re.sub(r"//[^\n]*", "", table[1]).strip()):
        ident, room, obj, cls, icon, leader = match.groups()[:6]
        if not ident:
            ident, room, obj, icon, leader = match.groups()[6:]
        if ident not in by_id:
            require(ident.partition(".")[0] not in prefixes, "orphan combat round")
            continue
        base = by_id[ident]
        require(base["level"] and leader in FIGHTERS, "invalid combat round")
        counts[ident] += 1
        yield dict(base, room=int(room), anchor="Actor", args=(int(obj),), icon=int(icon),
                   cls=int(cls) if cls else None, leader=leader, stage=counts[ident] + 1)


# Names/arity of the native calls relevant to this review. Ignore incidental
# actor movement, dialogue, effects and timing. Both ways to change leaders
# matter, as the Android 19 script uses 0x73 rather than 0x46.
NATIVES = {
    0x13: ("read", 1), 0x1B: ("set", 1), 0x1C: ("clear", 1),
    0x26: ("warp", 5), 0x27: ("warp", 5), 0x46: ("leader", 1), 0x73: ("leader", 1),
    0x49: ("form", 2), 0x54: ("spawn", 1), 0x68: ("replace", 2), 0x8B: ("xp", 1),
}


def effects(rom, pos):
    """Read contiguous literals, unary negatives and the HP/ki refill pairs."""
    args = []
    previous = None
    for op, arg in instructions_at(rom, pos):
        if op == 0:
            args.append(arg)
        elif op == 6 and args:
            args[-1] = -args[-1]
        else:
            if op == 2 and arg in NATIVES:
                name, count = NATIVES[arg]
                require(len(args) == count, f"nonliteral or ambiguous {name} in encounter")
                if name == "leader":
                    require(0 <= args[0] < len(FIGHTERS), "invalid encounter leader")
                yield (name, *args)
            elif op == 3 and arg in (13, 15) and previous == (2, arg + 1):
                yield ("refill HP" if arg == 13 else "refill ki",)
            args.clear()
        previous = op, arg


def sequence(rom, addr):
    """Follow numbered steps, including index links. Visit each at most once."""
    seen = set()
    i = 0
    while i not in seen:
        require(i < 512 and len(seen) < 512, "oversized encounter sequence")
        seen.add(i)
        entry = addr + 4 * i
        target = rom.word(entry)
        if not target:
            return
        if target < BUS:
            i = target
            continue
        step = rom.pointer(entry, 3)
        require(rom.byte(step + 2) <= 5, "unknown encounter command")
        if rom.byte(step + 2) == 0:
            yield from effects(rom, step + 3)
        i = rom.half(step)
        if not i:
            return


def _objects(rom, area):
    for i, link in enumerate(rom.indirect(area + 20, rom.byte(area + 4), 4)):
        obj = rom.pointer(link)
        yield i, obj, legacy2.FACTORIES[rom.pointer(obj)]


def _triggers(rom, area):
    for i, link in enumerate(rom.indirect(area + 16, rom.byte(area + 3), 8)):
        obj = rom.pointer(link + 4)
        fn = rom.pointer(obj)
        if fn in (0xC2C3, 0xD7E1):
            read = effects if fn == 0xC2C3 else sequence
            bounds = tuple(rom.half(obj + n) for n in (8, 10, 12, 14))
            yield f"trigger {i}", rom.word(link), bounds, list(read(rom, rom.pointer(obj + 16)))
    for i, obj, kind in _objects(rom, area):
        if kind == "npc" and rom.word(obj + 12):
            yield f"NPC {i}", rom.word(obj + 4), None, list(sequence(rom, rom.pointer(obj + 12)))


def _death(rom, obj):
    node = rom.pointer(obj + 20)
    fn = rom.pointer(node)
    if fn == 0x106B3:
        return "sequence", list(sequence(rom, rom.pointer(node + 4)))
    if fn == 0x1069B:
        return "script", list(effects(rom, rom.pointer(node + 4)))
    require(fn == 0x10699 and rom.half(fn - 1) == 0x4770, "unrecognized encounter handler")
    return "return only", []


def inspect(rom, steps):
    """Match every ALFE object separately, even for identical actor positions."""
    areas = rom.records(legacy2.AREAS, 327, 56)
    zones = {(rom.byte(a), rom.byte(a + 1)): i for i, a in enumerate(areas)}
    require(len(zones) == len(areas), "ambiguous Legacy II area")
    rows = {}
    triggers = {}
    first = {}
    for label, rooms, classes in GROUPS:
        for room in rooms:
            triggers[room] = list(_triggers(rom, areas[room]))
            for i, obj, kind in _objects(rom, areas[room]):
                if kind != "enemy" or (cls := rom.word(obj + 8)) not in classes:
                    continue
                handler, calls = _death(rom, obj)
                first.setdefault((room, cls), (room, i))
                rows[room, i] = dict(group=label, cls=cls, actor=rom.word(obj + 16),
                                     condition=rom.word(obj + 4), handler=handler, death=calls,
                                     bindings=[], activations=[])
    for step in steps:
        if step["level"] and step["anchor"] == "Enemy":
            key = first.get((step["room"], step["args"][0]))
            require(key, "unknown fight anchor")
            rows[key]["bindings"].append(step)
    for step in rounds(steps):
        row = rows.get((step["room"], step["args"][0]))
        require(row and not row["bindings"] and row["cls"] == step["cls"]
                and 700 + row["actor"] == step["icon"],
                "round object differs from the source")
        row["bindings"].append(step)

    def activate(area, origin, calls):
        for op, *args in calls:
            if op == "warp":
                require(tuple(args[:2]) in zones, "unknown encounter warp")
                area = zones[tuple(args[:2])]
            elif op in ("spawn", "replace"):
                target = rows.get((area, args[-1]))
                if target:
                    target["activations"].append(origin)

    for room, sources in triggers.items():
        for label, condition, _, calls in sources:
            activate(room, (label, room, condition), calls)
    for (room, i), row in rows.items():
        activate(room, ("defeat", room, i), row["death"])

    # The first defeat lands inside the unconditional trigger. Its warp
    # and replacement belong to the next area, not to 297's idle enemy.
    transit = rows[297, 0]
    (origin, condition, (left, top, right, bottom), calls), = triggers[297]
    landing, = (c for c in rows[296, 1]["death"] if c[0] == "warp")
    require(not condition and zones[landing[1:3]] == 297 and left <= landing[4] < right
            and top <= landing[5] < bottom and transit["handler"] == "return only"
            and transit["condition"] == 0 and calls[-1] == ("replace", 9, 0)
            and (origin, 297, condition) in rows[298, 0]["activations"],
            "review island crossing and activation")
    return rows


def describe(row):
    cond = row["condition"]
    sources = [f"defeat {room}.{arg}" if kind == "defeat" else f"{room} {kind} (condition {arg:#x})"
               for kind, room, arg in row["activations"]]
    entry = " / ".join(sources) or ("map load" if cond == 0 else f"condition {cond:#x}")
    links = [f'{s["id"]} round {s.get("stage", 1)}' for s in row["bindings"]]
    calls = []
    for op, *values in row["death"]:
        if op == "leader":
            values = [FIGHTERS[values[0]]]
        if op == "warp":
            values = values[:2]
        calls.append(" ".join(map(str, [op, *values])))
    return (f'{row["group"]} · class {row["cls"]} actor {row["actor"]} · activation {entry}'
            f' · {row["handler"]} · {", ".join(calls) or "no tracked calls"}'
            f' · {", ".join(links) or "transit, no guided fight"}')


def verify(rows):
    """Check phase bindings and selected native call ordering independently."""
    require(len(rows) == 30 and {k for k, r in rows.items() if not r["bindings"]} == {(297, 0)},
            "review encounter coverage")
    for key, row in rows.items():
        require(row["condition"] != 1 or row["activations"], f"missing activation for {key}")
    for key, previous, fighter in [
        ((298, 4), (298, 0), "Piccolo"), ((304, 1), (304, 4), "FutureTrunks"),
        ((325, 8), (325, 5), "Piccolo"), ((325, 9), (325, 8), "Vegeta"),
        ((325, 10), (325, 9), "FutureTrunks"),
    ]:
        a, = rows[previous]["bindings"]
        b, = rows[key]["bindings"]
        require(rows[key]["activations"] == [("defeat", *previous)] and a["id"] == b["id"]
                and b.get("stage") == a.get("stage", 1) + 1 and b.get("leader") == fighter,
                "wrong guided phase order or fighter")

    def ordered(key, *expected):
        calls = iter(rows[key]["death"])
        require(all(c in calls for c in expected), f"review defeat effects for {key}")

    ordered((191, 2), ("xp", 3500), ("leader", 1), ("set", 85))
    ordered((229, 3), ("read", 88), ("xp", 7000), ("set", 89))
    ordered((242, 1), ("read", 89), ("xp", 7000), ("set", 88))
    ordered((298, 4), ("xp", 15000), ("set", 147), ("clear", 147), ("set", 148))
    ordered((302, 1), ("leader", 3), ("refill HP",), ("refill ki",), ("replace", 30, 4))
    ordered((304, 1), ("xp", 40000), ("set", 151))
    require(rows[325, 0]["condition"] == 0 and rows[325, 0]["bindings"][0]["leader"] == "Goku"
            and rows[324, 1]["bindings"][0]["id"] == rows[325, 0]["bindings"][0]["id"]
            and any(c[:3] == ("warp", 14, 3) for c in rows[324, 1]["death"]),
            "review arena crossing")
    ordered((325, 0), ("spawn", 5), ("leader", 0), ("set", 192))
    ordered((325, 5), ("set", 194), ("leader", 1), ("spawn", 8))
    for index, fighter in [(8, 2), (9, 3), (10, 0)]:
        ordered((325, index), ("xp", 50000), ("leader", fighter), ("spawn", index + 1))
    ordered((325, 10), ("refill ki",), ("refill HP",), ("form", 0, 58))
    ordered((325, 11), ("spawn", 12))
    ordered((325, 12), ("xp", 500000), ("form", 0, 56), ("leader", 1), ("set", 195))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    args = parser.parse_args()
    try:
        game, _, rom = read_image(args.image)
        require(game == "legacy2", "provide the standalone US Legacy II image")
        rows = inspect(rom, route.read_routes()["legacy2"])
        verify(rows)
    except Invalid as exc:
        parser.error(str(exc))
    print("Static ALFE evidence in placement order. Original XP values precede any Trilogy scaling.")
    for (area, slot), row in rows.items():
        print(f"{area}.{slot} {describe(row)}")
    print(f"PASS {len(GROUPS)} groups, 29 linked placements and one transit placement.")


if __name__ == "__main__":
    main()
