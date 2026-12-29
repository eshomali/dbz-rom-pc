"""Compare the original ALFE actor lists with the local source inventory.

Disposable mGBA branches. The flight is earned once, then the destination
and selected predicates are staged in volatile RAM. No writes to the image,
battery saves or native profiles. These are not earned visits.
"""
from collections import Counter
import ctypes
from itertools import product
from pathlib import Path
import struct

from tools.audit.cartridge import Game, DEFAULT
from tools.audit import r2_variants, r3_events, story_second
from tools.inventory import legacy2
from tools.inventory.rom import BUS, require, read_image

ROOT = Path(__file__).resolve().parents[1]
CONTROLS = {"sequence": 0x23E44, "inline": 0x23BC0, "save_control": 0x23BCC,
            "door": 0x240E4, "edge": 0x23E38, "flight": 0x24B50, "modal_control": 0x2517C}


def expected(image, obj):
    kind, address = obj["kind"], obj["at_source"]
    if kind == "auxiliary":
        return 0x25720, BUS + address
    if kind == "npc":
        return 0x255CC, BUS + address + 20
    if kind == "walking_npc":
        return 0x257D0, BUS + address + 16
    if kind == "enemy":
        return 0x252A4, image.word(address + 20)
    key = tuple(obj["rect"])
    if obj["role"] in ("door", "edge"):
        key = (key, address + BUS)
    if obj["role"] in ("sequence", "inline", "flight"):
        key = (key, image.word(address + 16))
    return CONTROLS[obj["role"]], key


def observe(g):
    live = Counter()
    for base, limit in ((0x3001124, 256), (0x3001FE0, 39)):
        n = g.u32(base)
        require(n <= limit, "invalid field population")
        for i in range(n):
            a = g.u32(base + 4 + 4 * i)
            t = g.u32(a) - BUS
            if base == 0x3001FE0:
                value = struct.unpack("<4h", g.read(a + 4, 8))
                if t in (0x240E4, 0x23E38, 0x23E44):
                    value = value, g.u32(a + 20)
                if t in (0x23BC0, 0x24B50):
                    value = value, g.u32(a + 16)
            elif t in (0x25720, 0x255CC, 0x257D0, 0x252A4):
                value = g.u32(a + {0x25720: 36, 0x255CC: 360, 0x257D0: 360, 0x252A4: 388}[t])
            else:
                continue
            live[t, value] += 1
    return live


def set_ram(g, address, data):
    pointer, size = g.regions[0x3000000]
    offset = address - 0x3000000
    require(0 <= offset <= size - len(data), "invalid disposable stage")
    ctypes.memmove(pointer + offset, data, len(data))


def arrival(g, image, snap, index, flags, leader=3, level=6, items=(), ticks=110):
    g.restore(snap)
    area = legacy2.AREAS + 56 * index
    require(0 <= leader <= 5, "invalid roster slot")
    set_ram(g, 0x3000E90, bytes([leader]))
    require(type(level) is int and 1 <= level <= 50, "bad test level")
    if leader != 3 or level != 6:
        set_ram(g, 0x3000E9C + 28 * leader + 20, struct.pack("<I", 0x41))
        xp = image.word(0x1D9834 + (level - 1) * 4)
        set_ram(g, 0x3000E9C + 28 * leader + 16, struct.pack("<I", xp))
    for item in items:
        require(item in (22, 26, 27, 36, 45), "unexpected required item")
        set_ram(g, 0x3000FBB + item, b"\x01")
    for flag, value in flags.items():
        require(0 <= flag < 320, "invalid branch flag")
        byte = 0x3000F44 + flag // 8
        mask = 1 << (flag % 8)
        set_ram(g, byte, bytes([(g.u8(byte) & ~mask) | (mask if value else 0)]))
    for address, value in [(0x3007CC8, image.byte(area)), (0x3007CC4, image.byte(area + 1)),
                           (0x3007CDC, 144 + (148 << 16)), (0x3007D3C, 144), (0x3007D40, 148)]:
        set_ram(g, address, struct.pack("<I", value))
    g.step("", ticks)
    require(g.u32(0x3002084) == BUS + area, f"wrong stage {index}")
    return observe(g)


def direct(row, bits):
    c = row["condition"]
    if "constant" in c:
        return c["constant"]
    if "script" in c:
        return None
    op, = c
    require(op in ("clear", "set"), "unknown entry predicate")
    return bool(bits & (1 << c[op])) == (op == "set")


def objects(area):
    return [o for o in area["objects"] if o["kind"] != "pickup"]


def evaluate(program, flags, leader, level, items):
    stack = []
    for op, arg in program:
        if op == 0:
            stack.append(arg)
        elif op == 2:
            if arg == 11:
                stack.append(leader)
            elif arg in (19, 20):
                stack.append(flags.get(stack.pop(), 0) == (arg == 19))
            elif arg == 21:
                stack.append(int(stack.pop() in items))
            elif arg == 22:
                i = stack.pop()
                stack.append(level if i == leader else 1)
            else:
                raise ValueError("unknown source condition")
        elif op == 17:
            require(len(stack) == 1, "invalid condition result")
            return bool(stack[0])
        else:
            b, a = stack.pop(), stack.pop()
            stack.append({4: a and b, 5: a or b, 11: a == b, 12: a != b,
                          13: a > b, 14: a >= b}[op])
    raise ValueError("unterminated condition")


def scenarios(program):
    keys = sorted({program[i-1][1] for i, (k, n) in enumerate(program) if k == 2 and n in (19, 20)})
    items = tuple(program[i-1][1] for i, k in enumerate(program) if k == (2, 21))
    unknown = {True, False}
    for values in product((0, 1), repeat=len(keys)):
        flags = dict(zip(keys, values))
        for slot in ([3, 0, 1, 2, 4, 5] if (2, 11) in program else [3]):
            for level in ([1, 50] if (2, 22) in program else [6]):
                for owned in ([(), items] if items else [()]):
                    result = evaluate(program, flags, slot, level, owned)
                    if result in unknown:
                        yield tuple(flags.items()), slot, level, owned
                        unknown.remove(result)
                    if not unknown:
                        return
    require(not unknown, "unable to toggle scripted condition")


def trials(image, areas):
    for area in areas:
        index, rows = area["index"], objects(area)
        flags = {v for o in rows for k, v in o["condition"].items() if k in ("set", "clear")}
        for phase in range(2):
            yield index, {k: phase for k in sorted(flags)}, 3, 6, ()
        extra = set()
        for obj in rows:
            if "script" in obj["condition"]:
                code = list(story_second.instructions_at(image, obj["condition"]["script"]))
                extra.update(scenarios(code))
        for pairs, leader, level, items in sorted(extra):
            yield index, dict(pairs), leader, level, items
        for label in area["labels"]:
            if "auxiliary" not in label:
                continue
            minimum = label["level"]
            for n in range(minimum - 1, min(minimum + 1, 50) + 1):
                yield index, {}, label["actor"], n, ()


def run(g, image, snap, areas):
    cases = []
    for index, flags, leader, level, items in trials(image, areas):
        live = arrival(g, image, snap, index, flags, leader, level, items)
        cases.append((index, flags, leader, level, items, live))
    return cases


def compare(image, areas, cases):
    visible, rows, counts = {}, [], Counter()
    require(len(cases) == 1024, "partial field matrix")
    for index, flags, leader, lvl, items, live in cases:
        # Only bits 0 and 1 are on at the end of the controller approach.
        bits = {0: 1, 1: 1, **flags}
        references = [expected(image, obj) for obj in objects(areas[index])]
        require(len(set(references)) == len(references), "ambiguous runtime identities")
        active = []
        for obj, ref in zip(objects(areas[index]), references):
            key = (index, obj["kind"], obj["index"])
            if "script" in obj["condition"]:
                code = list(story_second.instructions_at(image, obj["condition"]["script"]))
                present = evaluate(code, bits, leader, lvl, items)
            else:
                present = direct(obj, sum(v << k for k, v in bits.items()))
            require(live[ref] == int(present), f"wrong population {key} at slot {leader}, level {lvl}")
            visible.setdefault(key, set()).add(present)
            counts["active" if present else "absent"] += 1
            if present:
                active.append([obj["kind"], obj["index"]])
        rows.append(dict(area=index, flags=flags, slot=leader, level=lvl, items=items, active=active))
    for area in areas:
        for obj in objects(area):
            key = (area["index"], obj["kind"], obj["index"])
            condition = obj["condition"]
            required = {condition["constant"]} if "constant" in condition else {True, False}
            require(visible.get(key) == required, f"incomplete presence trial {key}")
    require(len(visible) == 1903, "incomplete ALFE field survey")
    return dict(summary=dict(areas=len(areas), staged_loads=len(cases), placements=len(visible),
                             toggled=sum(len(v) == 2 for v in visible.values()),
                             always=sum(v == {True} for v in visible.values()),
                             disabled=sum(v == {False} for v in visible.values()), **counts),
                runs=rows)


def variants(game, image, areas, snap):
    # The training flight explicitly requests layout 1. Request automatic
    # selection instead, leaving the actual choice to the original dispatch.
    game.restore(snap)
    set_ram(game, 0x3007CC0, bytes(4))
    auto = game.save()
    rows = []
    for index in sorted(r2_variants.LATE):
        sources = [set(r2_variants.direct(image, h)) for h in areas[index]["layouts"]]
        for after in (0, 1):
            live = arrival(game, image, auto, index, {68: after})
            choice = game.u8(0x3002082)
            actual = {key[1] - BUS for handler, key in live if handler in (0x240E4, 0x23E38)}
            require(choice == after + 1 and actual & (sources[0] | sources[1]) == sources[after],
                    f"wrong exit set in area {index}, flag 68 = {after}")
            rows.append(dict(area=index, flag68=after, selected=choice, exits=len(sources[after])))
    require(len(rows) == 18 and sum(row["exits"] for row in rows) == 38, "missing variant trials")
    return rows


def audit(image, core=DEFAULT, content=ROOT / "userdata/content"):
    from tests.source_two import flight
    areas, _ = r3_events._areas(image, content, [])
    with Game(image, core) as game:
        flight(game)
        require(int.from_bytes(game.read(0x3000F44, 40), "little") == 3, "wrong approach flags")
        require(not any(game.u8(0x3000FBB + k) for k in (22, 26, 27, 36, 45)), "unexpected inventory")
        snap = game.save()
        result = compare(image, areas, run(game, image, snap, areas))
        result["variants"] = variants(game, image, areas, snap)
        result["summary"]["variant_trials"] = len(result["variants"])
        return dict(image=game.source, core=game.digest, **result)


def main():
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--content", type=Path, default=ROOT / "userdata/content")
    parser.add_argument("--core", type=Path, default=DEFAULT)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    title, _, image = read_image(args.image)
    require(title == "legacy2", "use a verified standalone US Legacy II image")
    result = audit(image, args.core, args.content)
    print(json.dumps(result if args.details else result["summary"]))


if __name__ == "__main__":
    main()
