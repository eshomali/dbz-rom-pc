"""Validate the installed US item tables and enumerate economic paths. Write numeric evidence privately."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import struct

from tools.inventory.rom import BUS, read_image, require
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


def sources(base, scripts, ledger):
    areas = third.read(base, "world/areas.json")["areas"]
    layouts = {m["id"] for m in third.read(base, "maps/index.json")["maps"]}
    shops, types, roots, levels = {}, set(), set(), set()
    for area in areas:
        for obj in third.objects(base, area, layouts):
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
    dynamic = {(key, expr) for key in roots
               for expr in re.findall(r"(?:give|drop)_(?:item|equipment)\([gp]\(\d+\)\)", scripts[key])}
    require(dynamic == {("s510", "give_item(p(3))"), ("s510", "give_equipment(p(3))"),
                        ("s497", "drop_equipment(p(1))"), ("s499", "drop_item(g(3))"),
                        ("s505", "give_item(g(3))")}, "dynamic grant changed")
    for key in ("s499", "s505"):
        # The fallback register only selects one of the same food and drink IDs.
        require({int(n) for n in re.findall(r"set_g\(3, (\d+)\);", scripts[key])} <= set(range(20)),
                "unreviewed dynamic fallback")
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
    require(missing == {(1, i) for i in EMPTY} | {(0, 22), (0, 38), (1, 66), (1, 135)},
            "unreviewed native acquisition gap")
    for pair, row in ledger.items():
        row["availability"] = ("slot" if pair[0] and pair[1] in EMPTY else
                               "no_link" if pair in missing else "source_link")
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
    return dict(summary=summary, items=[ledger[k] for k in sorted(ledger)],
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
