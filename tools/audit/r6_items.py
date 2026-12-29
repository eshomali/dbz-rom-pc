"""Validate the installed US item tables and enumerate economic paths. Write numeric evidence privately."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import struct

from tools.inventory.rom import BUS, Invalid, read_image, require
from . import third

ROOT = Path(__file__).resolve().parents[2]
SLOTS = ("body", "hands", "feet", "accessory")
EMPTY = {0, 44, 77, 112}
STATS = ("STR", "POW", "END", "END_energy", "SPD")
OFFER = re.compile(r"shop_add_item\(([01]), (\d+), (\d+)( \* g\(0\) / 100)?, (\d+)\);")
ROLL = re.compile(
    r"(?:if (\d+) >= g\(0\) && (\d+) <= g\(0\) \{\s+)?"
    r"(?:if equipment_count\((\d+)\) < 2 \{\s+)?"
    r"set_g\(3, g\(1\) / (\d+)\);\s+if g\(2\) <= g\(3\) \{\s+"
    r"(?:if equipment_count\((\d+)\) == 0 \{\s+)?drop_equipment\((\d+)\);")


def resale(price):
    require(-2**31 < price < 2**31, "invalid definition price")
    return None if not price else -price if price < 0 else price // 2


def offers(code):
    rows = OFFER.findall(code)
    require(len(rows) == code.count("shop_add_item("), "unreviewed shop expression")
    if any(rate for _, _, _, rate, _ in rows):
        discounts = re.findall(r"if is_equipped\((\d+)\) != 0 \{\s+set_p\(0, p\(0\) - (\d+)\);", code)
        require(discounts == [("27", "10"), ("129", "10")] and "set_p(0, 100);" in code
                and "set_g(0, p(0));" in code, "unreviewed discount")
    for k, item, price, rate, limit in rows:
        prices = [int(price) * percentage // 100 for percentage in ((100, 90, 80) if rate else (100,))]
        require(0 < min(prices) <= max(prices) < 2**31 and int(limit) in (0, 1), "invalid offer")
        yield (int(k), int(item)), prices, int(limit)


def loot_windows(code, levels):
    """Try every legal roll for a first copy. No probabilities or guaranteed drops inferred."""
    rules = ROLL.findall(code)
    require(len(rules) == code.count("drop_equipment("), "unreviewed loot condition")
    windows = defaultdict(set)
    for level in levels:
        require(50 <= level <= 200, "invalid loot level")
        g = 170 if level - 15 > 170 else level
        numerator = g * 100
        for roll in range(numerator // (g + 5) - 1, numerator // (g - 15) + 1):
            for high, low, pair, divisor, unique, item in rules:
                require((pair or unique or item) == item, "loot ownership check does not match")
                if high and not int(low) <= g <= int(high):
                    continue
                if roll <= numerator // int(divisor):
                    windows[int(item)].add(level)
                    break
    require(set(windows) == {int(row[-1]) for row in rules}, "unreachable first equipment roll")
    return {item: sorted(values) for item, values in sorted(windows.items())}


def verify_effects(item, code, effects):
    """Check the numeric modifiers consumed by progression against the installed handlers."""
    scalar = {"str": "STR", "end": "END_and_END_energy", "pow": "POW", "spd": "SPD",
              "crit": "crit_chance_percent", "thorns": "thorns_damage",
              "hp_regen": "hp_regen_per_frame_256ths"}
    factors = {"halve_block_damage": ("block_damage_factor", "x1/2"),
               "halve_energy_cost": ("energy_attack_cost", "x1/2"),
               "halve_energy_block_cost": ("energy_block_cost", "x1/2"),
               "scale_ss_cooldown": ("ss_cooldown_rate", "x7/8")}
    entries = re.findall(r"\beq_(\w+)\((\d*)\);", code)
    require(len(entries) == code.count("eq_"), "unrecognized scripted modifier")
    rules = effects
    if item in (40, 153):
        condition = ("is_equipped(73) != 0 && is_equipped(107) != 0" if item == 40
                     else "get_hp() * 20 <= get_max_hp()")
        require(condition in code and len(effects) == 1 and effects[0].get("conditional"),
                "missing set or health condition")
        rules = effects[0]["natives"]
    require(len(entries) == len(rules), "scripted effect count mismatch")
    for (op, arg), rule in zip(entries, rules):
        if op.startswith("add_"):
            name = op[4:]
            require(name in scalar and arg, "unknown additive rule")
            amount = int(arg)
            if name == "thorns":
                amount = amount * 0xA4 >> 6
            if name == "hp_regen":
                amount = amount * 0x445 >> 8
            require(rule == {scalar[name]: amount}, "wrong scripted bonus")
        else:
            require(op in factors and not arg, "unknown multiplier")
            key, factor = factors[op]
            require(rule.get(key, "").split(" ")[0] == factor, "wrong scripted multiplier")


def equipment(row, data):
    require(bytes.fromhex(row["raw"]) == data, "equipment bytes disagree")
    slot, level, *stats = struct.unpack_from("<BB5b", data, 20)
    require(slot < len(SLOTS) and SLOTS[slot] == row["slot"], "wrong slot")
    require(50 <= level <= 200 and level == row["required_level"], "wrong level")
    require(stats == [row[key] for key in STATS], "wrong equipment stats")
    xp, _, flags = struct.unpack_from("<IiI", data, 28)
    require(xp == row["exp_bonus_256ths"] and flags == row["flags_0x24"]
            and row["recalc_flag"] == bool(flags), "wrong gear modifier")
    require(row.get("exp_multiplier", 1) == (256 + xp) / 256, "wrong XP multiplier")
    effects = row["script_effects"]
    require(bool(effects) == bool(row["effect_script_disasm"]), "missing gear effect")
    return dict(slot=row["slot"], level=level, stats=dict(zip(STATS, stats)), xp_bonus_256=xp,
                recalc=bool(flags), effects=effects, extra_rule=bool(row["other_effects"]))


def supply(row, data, code):
    item = row["item"]
    story = bool(struct.unpack_from("<H", data)[0])
    require(story == row["story_item"] == (row["price"] == 0), "wrong story flag or resale")
    effect = row["effect"] or {}
    require(bool(code) == bool(effect) == bool(row["use_script_disasm"]), "missing use script")
    require(code.count(f"take_item({item});") == int(bool(code)), "wrong item consumption")
    if not effect:
        return dict(kind="story" if story else "no_use")
    for resource, setter, gear, bonus in [("hp", "hp", 119, "chopsticks"), ("ep", "energy", 118, "straw")]:
        if "restore_" + resource not in effect:
            continue
        normal, extra = effect["restore_" + resource], effect[f"restore_{resource}_with_{bonus}"]
        require(0 < normal < extra and f"if is_equipped({gear}) != 0 {{" in code
                and f"set_{setter}(get_{setter}() + {normal});" in code
                and f"set_hp(get_{setter}() + {extra});" in code, "wrong food or drink branch")
        return dict(kind=resource, normal=normal, enhanced=extra, gear=gear, classic_bonus_target="hp")
    if effect.get("holy_water"):
        require(effect["duration_seconds"] == 30 and all(effect[s] == 25 for s in ("STR", "POW", "END", "SPD")),
                "wrong timed boost")
        return dict(kind="timed", frames=1800, bonus=25)
    require(effect.get("full_restore_hp_ep"), "unknown item action")
    return dict(kind="full_restore")


def records(base, rom, scripts):
    result = {}
    inline = third.read(base, "scripts/bytecode.json")["inline"]
    for k, folder, field, start, width, count in [(0, "items", "supplies", 0x3BD2F8, 52, 83),
                                                  (1, "equipment", "equipment", 0x6F82EC, 44, 162)]:
        rows = list(third.catalog(base, folder, "item", field))
        require(sorted(i for i, _ in rows) == list(range(count)), "missing or repeated definition")
        for item, row in rows:
            require(not row.get("sold_at"), "stock definition has additional shop links")
            pos = start + item * width
            data = rom.data[rom.span(pos, width):pos + width]
            price = struct.unpack_from("<i", data, width - (12 if k else 8))[0]
            script = rom.word(pos + width - 4)
            require(int(row["address"], 16) == BUS + pos and price == row["price"], "wrong address or price")
            require(int(row["icon_rom"], 16) == rom.word(pos + (16 if k else 24)), "wrong icon reference")
            require(int(row["effect_script" if k else "use_script"], 16) == script, "wrong script address")
            key = f"inline_0x{script:08X}"
            require(not script or key in scripts, "missing item handler")
            if script:
                raw = bytes.fromhex(inline[key]["code"])
                offset = rom.span(script - BUS, len(raw))
                require(raw and raw == rom.data[offset:offset + len(raw)], "wrong item bytecode")
            effect = equipment(row, data) if k else supply(row, data, scripts.get(key, ""))
            if k:
                verify_effects(item, scripts.get(key, ""), effect["effects"])
            result[k, item] = dict(category=k, item=item, price=price, resale=resale(price), details=effect,
                                   icon_present=(base / row["icon"]).is_file(), sources=[], purchases=[])
    return result


def inflate_event(rom, offset):
    """The event-specific headerless Webfoot stream uses type 1 and a 2 KiB buffer."""
    bits_left = word = 0

    def read(n=1):
        nonlocal bits_left, word, offset
        value = 0
        for _ in range(n):
            if not bits_left:
                word, bits_left = rom.word(offset), 32
                offset += 4
            bits_left -= 1
            value = (value << 1) | ((word >> bits_left) & 1)
        return value

    def gamma():
        value = 1
        while True:
            value = value * 2 + read()
            require(value <= 2048, "invalid event code length")
            if not read():
                return value

    out = bytearray()
    width, start, index_bits, distance = 1, 0, 8, 1
    while len(out) <= 2048:
        if read():
            out.append((start + read(width)) & 255)
            continue
        if read():
            group = gamma()
            if group == 2:
                length = gamma()
            else:
                distance = ((group - 3) << index_bits) + read(index_bits)
                length = gamma() + (4 if distance <= 127 else int(distance >= 639))
            back = distance
        elif not read():
            back = read(7)
            if not back:
                size = read(2)
                if not size:
                    return bytes(out)
                index_bits = read(size + 3)
                continue
            distance, length = back, read(2) + 2
        else:
            back, length = read(4) - 1, 1
            if not back:
                out.append(0)
                continue
            if back < 0:
                if read():
                    while True:
                        require(len(out) <= 2048 - 256, "event literal overflow")
                        out.extend(read(8) for _ in range(256))
                        if not read():
                            break
                else:
                    width = 7 + read()
                    start = 0 if width == 8 else read(8)
                continue
        require(0 < back <= len(out), "invalid event back-reference")
        for _ in range(length):
            out.append(out[-back])
    raise Invalid("event code overflow")


def raw_units(base, rom):
    table = third.read(base, "scripts/bytecode.json")
    require(len(table["events"]) == 522 and len(table["inline"]) == 774, "script coverage drift")
    for number in range(522):
        key = f"s{number:03}"
        event = table["events"][key]
        header = rom.pointer(0x79B704 + number * 4)
        require(int(event["header"], 16) == BUS + header, "wrong event header")
        if number == 36:
            require(rom.data.count(struct.pack("<I", BUS + header)) == 1, "another shop header reference")
        for node in event["nodes"]:
            if "kind" not in node:
                continue
            addr = rom.pointer(header + 4 * node["node"])
            kind = rom.byte(addr + 2)
            require(kind == node["kind"] and addr + BUS == int(node["addr"], 16), "wrong event node")
            if kind not in (0, 4, 6):
                require("code" not in node, "unexpected event code")
                continue
            code = bytes.fromhex(node["code"]["code"])
            offset = addr + {0: 3, 4: 4, 6: 8}[kind]
            raw = inflate_event(rom, offset) if kind == 4 else rom.data[offset:offset + len(code)]
            require(code and raw == code, "event differs from cartridge")
            yield key, code
    for key, value in table["inline"].items():
        code = bytes.fromhex(value["code"])
        start = int(value["code_addr"], 16) - BUS
        require(code and rom.data[rom.span(start, len(code)):start + len(code)] == code, "wrong inline code")
        yield key, code


def calls(code):
    """Read complete instruction boundaries, retaining only straight-line literal arguments."""
    i = 0
    pending = []
    while i < len(code):
        op = code[i]
        i += 1
        require(op <= 0x1E, "unknown event opcode")
        if op in (0, 2, 3, 0x1D) or 0x15 <= op <= 0x1A:
            require(i < len(code), "truncated bytecode operand")
            operand = code[i]
            i += 1
        if op == 0:
            pending.append(operand)
        elif op in (1, 0x1D):
            for _ in range(operand if op == 0x1D else 1):
                value = 0
                while True:
                    require(i < len(code), "truncated varint")
                    b = code[i]
                    i += 1
                    value = ((value << 7) + (b & 127)) & 0xFFFFFFFF
                    if b < 128:
                        break
                if value >= 2**31:
                    value -= 2**32
                pending.append(-(value >> 1) if value & 1 else value >> 1)
        elif op == 2 and (operand < 8 or operand == 0xC8):
            pending.append(f"g({operand})" if operand < 4 else "level" if operand == 0xC8 else f"p({operand-4})")
        elif op == 2 and operand == 0x9C and pending:
            pending[-1] = "sprite"
        elif op in (9, 10) and len(pending) >= 2:
            pending[-2:] = ["formula"]
        else:
            if op == 2:
                yield operand, tuple(pending)
            if op in (0x12, 0x13, 0x1C):
                i += 2
                require(i <= len(code), "truncated branch")
            pending.clear()


# Native operands are category-sensitive. Equipment 22 and supply 22 are unrelated.
EXCLUDED = {(0, 22): "definition_only", (0, 38): "definition_only",
            (1, 66): "unlinked_shop", (1, 135): "definition_only"}
INVENTORY = {
    0x7F: "item_count", 0x80: "give_item", 0x82: "take_item", 0x85: "drop_item",
    0x86: "drop_equipment", 0x92: "equipment_count", 0x93: "give_equipment",
    0x94: "take_equipment", 0xD5: "is_equipped",
}


def inventory_refs(units):
    refs, targets, forced, containers = Counter(), Counter(), Counter(), Counter()
    for key, code in units:
        for native, args in calls(code):
            require(native not in (0x81, 0x83), "unexpected bulk item change")
            if native in INVENTORY:
                require(len(args) == 1, "unreviewed inventory expression")
                refs[key, INVENTORY[native], args[0]] += 1
            elif native == 0xCD:
                require(len(args) == 4 and args[0] in (0, 1) and isinstance(args[1], int),
                        "unreviewed shop operands")
                if args[:2] == (1, 66):
                    require(key == "s036" and args[2:] == (6950, 0), "unlinked glove offer changed")
                refs[key, "sell_gear" if args[0] else "sell_supply", args[1]] += 1
            elif 0xB5 <= native <= 0xB9 or 0xD6 <= native <= 0xD8:
                arity = native - (0xB4 if native <= 0xB9 else 0xD5)
                require(len(args) == arity and isinstance(args[0], int), "unresolved call target")
                target = args[0]
                require(target != 36, "unlinked store is now called")
                targets[key, target] += 1
                if target == 497:
                    require(arity == 3 and isinstance(args[2], int), "unresolved enemy drop")
                    forced[args[2]] += 1
                if target == 510:
                    require(arity == 5, "unresolved container")
                    containers[args[3:]] += 1
    return refs, targets, forced, containers


def exclusions(base, rom, scripts, roots):
    """Check the four remaining records against all script units, including unlinked scripts."""
    units = list(raw_units(base, rom))
    require(len(units) == 2540, "unexpected script count")
    refs, targets, forced, containers = inventory_refs(units)
    known, links = Counter(), Counter()
    expression = re.compile(r"\b(" + "|".join(INVENTORY.values()) + r")\((\d+|[gp]\(\d\))\)")
    for key, code in scripts.items():
        for name, item in expression.findall(code):
            known[key, name, int(item) if item.isdigit() else item] += 1
        for kind, item in third.SHOP.findall(code):
            known[key, "sell_gear" if int(kind) else "sell_supply", int(item)] += 1
        for target in re.findall(r"run_(?:event|script)\((\d+)\b", code):
            links[key, int(target)] += 1
    require(known == refs and targets == links and targets.total() == 309, "inventory or calls differ from cartridge")
    require(forced == {-1: 77, -2: 2, 116: 2, 123: 1, 132: 1, 137: 1, 155: 1, 157: 1},
            "unreviewed forced equipment argument")
    require(containers == {(-1, 23): 6, (-3, "level"): 6}, "unreviewed container argument")
    require("s036" not in roots and not any("36" in third.TARGET.findall(s) for s in scripts.values()),
            "shop reference found")
    require(re.findall(r"if p\(2\) == \(-([12])\) \{\s+give_(item|equipment)\(p\(3\)\);", scripts["s510"])
            == [("1", "item"), ("2", "equipment")] and "run_script(505, p(3));" in scripts["s510"],
            "container dispatch changed")
    for key, action in (("s499", "drop_item"), ("s505", "give_item")):
        fallback(scripts[key], action)
    verify_exclusions(refs)
    # List 3 is the physical map pickup table. A negative ID represents equipment.
    pickups = []
    areas = third.read(base, "world/areas.json")["areas"]
    for area in areas:
        offset = int(area["rom"], 16) - BUS
        for i in range(rom.byte(offset + 6)):
            obj = rom.pointer(rom.pointer(offset + 0x1C) + i * 4)
            pickups.append(rom.word(obj + 4))
    require(len(areas) == 452 and sorted(pickups) == [25, 28, 30, 31, 32, 37, 37, 37, 39, 41, 77, 79, 82],
            "map pickup changes exclusions")
    for i in range(150):
        addr = rom.word(0x711274 + 28 * i + 24)
        require(not addr or f"inline_0x{addr:08X}" in scripts, "unchecked enemy drop")
    starts = list(third.catalog(base, "characters", "index"))
    require(len(starts) == 9 and all(not c["new_game"].get("equip") for _, c in starts), "new starting gear")
    return dict(script_units=len(units), event_calls=targets.total(), inventory_calls=refs.total(),
                loot_calls=forced.total(), containers=containers.total(), physical_pickups=len(pickups))


def verify_exclusions(refs):
    indirect = {key: count for key, count in refs.items() if not isinstance(key[2], int)}
    require(indirect == {
        ("s497", "equipment_count", "p(1)"): 1, ("s497", "drop_equipment", "p(1)"): 1,
        ("s510", "give_equipment", "p(3)"): 1, ("s510", "give_item", "p(3)"): 1,
        ("s499", "drop_item", "g(3)"): 1, ("s505", "give_item", "g(3)"): 1},
        "unreviewed indirect reference")
    exceptions = {(key, name, item): count for (key, name, item), count in refs.items()
                  if (int("equip" in name or name == "sell_gear"), item) in EXCLUDED}
    require(exceptions == {("s036", "sell_gear", 66): 1}, "excluded item acquired or consulted")


def fallback(code, action):
    """Each numeric threshold is consumed immediately, then replaced with the band's item ID."""
    branch = re.compile(
        r"set_g\(3, g\(1\) / \d+\);\s+if g\(2\) <= g\(3\) \{\s+"
        + action + r"\((\d+)\);\s+return;\s+\}\s+set_g\(3, (\d+)\);")
    rows = branch.findall(code)
    require(len(rows) == 19 and sorted(int(a) for a, _ in rows) == list(range(1, 20))
            and all(a == b for a, b in rows), "unreviewed food band")
    tail = branch.sub("", code).split("set_g(3, -1);")
    require(len(tail) == 2 and "set_g(3," not in tail[1] and f"{action}(g(3));" in tail[1],
            "unreviewed dynamic food fallback")


def sources(base, scripts, ledger):
    areas = third.read(base, "world/areas.json")["areas"]
    layouts = {m["id"] for m in third.read(base, "maps/index.json")["maps"]}
    shops, types, roots, levels = {}, set(), set(), set()
    for area in areas:
        roots.update(hook["script"] for hook in (area["on_enter"], area["on_leave"]) if hook)
        for obj in third.objects(base, area, layouts):
            if obj.get("condition", {}).get("script"):
                roots.add(obj["condition"]["script"])
            roots.update(third.actions(obj))
            if obj["type"] == "enemy":
                types.add(obj["enemy_type"])
            if obj["type"] == "item":
                require(obj["item_kind"] == "supply", "unexpected map pickup")
                ledger[0, obj["item"]]["sources"].append(["map", area["key"]])
            if "shop" in obj:
                require(obj["event"] not in shops, "duplicate shop")
                shops[obj["event"]] = obj["shop"]
    for cls, enemy in third.catalog(base, "enemies", "type"):
        if cls not in types or not int(enemy["drop_script"], 16):
            continue
        key = f'inline_0x{int(enemy["drop_script"], 16):08X}'
        roots.add(key)
        drop = enemy.get("drops") or {}
        if drop.get("loot_level") and ", -2)" not in scripts[key]:
            levels.add(drop["loot_level"])
        if drop.get("forced_item") is not None:
            gear = drop["forced_item"]
            require(re.search(rf"run_script\(497, [^,]+, {gear}\);", scripts[key]), "wrong enemy loot argument")
            ledger[1, gear]["sources"].append(["chance", cls])
    todo = list(roots)
    while todo:
        for n in third.TARGET.findall(scripts[todo.pop()]):
            key = f"s{int(n):03}"
            if key not in roots:
                roots.add(key)
                todo.append(key)
    for key in sorted(roots):
        for action, category, item in third.GRANT.findall(scripts[key]):
            if key != "s179":  # a scripted purchase, never a free gift
                ledger[int(category == "equipment"), int(item)]["sources"].append([action, key])
    windows = loot_windows(scripts["s496"], levels)
    require(len(windows) == 71 and {"s496", "s497", "s499", "s505", "s510"} <= roots, "missing loot paths")
    for key in roots:
        for kind, item in re.findall(r"run_event\(510, \d+, \d+, -([12]), (\d+)\);", scripts[key]):
            ledger[int(kind) - 1, int(item)]["sources"].append(["container", key])
    return shops, roots, windows


def add_sale(row, key, prices, stock=0):
    require(row["resale"] is None or min(prices) >= row["resale"], "profitable buy and sell loop")
    row["sources"].append(["buy", key])
    row["purchases"].append(dict(event=key, prices=prices, stock=stock or None))


def merchants(scripts, shops, roots, ledger):
    orphan = []
    count = 0
    for key, code in sorted(scripts.items()):
        rows = list(offers(code))
        if not rows:
            continue
        if key not in roots:
            require(key == "s036", "unknown unlinked store")
            for pair, prices, _ in rows:
                if (ledger[pair]["resale"] or 0) > min(prices):
                    orphan.append(pair)
            continue
        require(key in shops, "linked shop lacks map reference")
        expected = [((int(r["category"] == "equipment"), r["item"]), r["base_price"], r["flag"])
                    for r in shops[key]["items"]]
        require([(p, costs[0], stock) for p, costs, stock in rows] == expected, "map and shop disagree")
        for pair, prices, stock in rows:
            add_sale(ledger[pair], key, prices, stock)
            count += 1
    selling = {key for key in roots if "open_shop_sell(" in scripts[key]}
    require(selling == {key for key, shop in shops.items() if shop["sell_price_percent"] == 50}
            and all("open_shop_sell(50);" in scripts[key] for key in selling), "wrong resale rate")
    require((len(shops), len(selling), count, len(orphan)) == (8, 5, 179, 13), "shop count drift")
    require("s179" in roots and "give_item(23);" in scripts["s179"]
            and "set_zenie(get_zenie() - 5500);" in scripts["s179"], "scripted sale changed")
    add_sale(ledger[0, 23], "s179", [5500])
    return orphan


def audit(base, rom):
    scripts = {k: s for k, _, s in third.scripts(base)}
    ledger = records(base, rom, scripts)
    shops, roots, windows = sources(base, scripts, ledger)
    orphan = merchants(scripts, shops, roots, ledger)
    missing = {k for k, r in ledger.items() if not r["sources"]}
    evidence = exclusions(base, rom, scripts, roots)
    require(missing == {(1, i) for i in EMPTY} | set(EXCLUDED),
            "unreviewed native acquisition gap")
    for pair, row in ledger.items():
        row["availability"] = EXCLUDED.get(pair, "slot" if pair in missing else "source_link")
    ledger[1, 66]["unlinked_shop"] = dict(event="s036", price=6950)
    for item, price in ((1, 125), (3, 350), (7, 1550)):
        add_sale(ledger[0, item], "II", [price])
    for item, slot in ((1, "body"), (48, "hands"), (82, "feet")):
        gear = ledger[1, item]
        require(gear["details"]["slot"] == slot, "wrong early equipment slot")
        gear.update(earliest_level=1)
        gear["sources"].append(["starter" if item == 1 else "training_choice", "I"])
        if item != 1:
            add_sale(gear, "II", [100], stock=1)
    summary = dict(supplies=Counter(r["details"]["kind"] for (k, _), r in ledger.items() if not k),
                   slots=Counter(r["details"]["slot"] for (k, _), r in ledger.items() if k),
                   availability=Counter(r["availability"] for r in ledger.values()),
                   script_effects=sum(bool(r["details"].get("effects")) for r in ledger.values()),
                   xp_gear=sum(bool(r["details"].get("xp_bonus_256")) for r in ledger.values()),
                   missing_icons=[pair for pair, r in sorted(ledger.items()) if not r["icon_present"]],
                   map_shops=len(shops), map_offers=sum(len(r["items"]) for r in shops.values()),
                   unlinked_profitable=len(orphan), first_copy_loot=len(windows))
    require(set(summary["missing_icons"]) in (set(), {(0, 9), (0, 35), (0, 36)}),
            "unreviewed missing icon")
    return dict(summary=summary, exclusion_checks=evidence, items=[ledger[k] for k in sorted(ledger)],
                first_copy_levels=windows, unlinked_profitable=orphan)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("--base", type=Path, default=ROOT / "userdata/content/base")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    dest = args.out.resolve()
    require(dest.is_relative_to(ROOT / "checks"), "use a private checks path")
    title, _, image = read_image(args.rom)
    require(title == "buu", "expected US Buu's Fury")
    result = audit(args.base, image)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("x", encoding="utf8") as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps(result["summary"]))


if __name__ == "__main__":
    main()
