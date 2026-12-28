"""Verify optional Legacy II rewards from one local standalone US revision.

This reads static evidence, never runs a script or exports dialogue. Offsets
and native call meanings use the format references in docs/INVENTORY.md.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import tempfile

from tools.inventory import legacy2
from tools.inventory.rom import BUS, Invalid, read_image, require
from . import route
from .encounters import _objects, effects
from .second import _level_condition
from .story_second import (_arguments, _bonus, _enemies, _games, _instructions,
                           _pickup_sources, _witness, instructions_at, journal)

ROOT = Path(__file__).resolve().parents[2]
FLAG, CLEAR, COUNT, GIVE, SET = 19, 20, 21, 26, 27


def _single(records, label):
    rows = list(records)
    require(len(rows) == 1, f"ambiguous {label}")
    return rows[0]


def _area(index):
    return legacy2.AREAS + 56 * index


def _npc(rom, index, actor):
    rows = [obj for _, obj, kind in _objects(rom, _area(index))
            if kind == "npc" and rom.word(obj + 16) == actor]
    events = {rom.pointer(o + 12) for o in rows}
    require(len(events) == 1, f"expected a single interaction in area {index}")
    return dict(area=index, actor=actor, event=events.pop(),
                positions=[[rom.half(o + 8), rom.half(o + 10)] for o in rows])


def _triggers(rom, index, factory):
    a = _area(index)
    for ref in rom.indirect(a + 16, rom.byte(a + 3), 8):
        obj = rom.pointer(ref + 4)
        if rom.pointer(obj) == factory:
            yield ref, obj, rom.pointer(obj + 16)


def _condition(rom, address, *flags):
    # Negative entries require a clear flag. Check the full conjunction.
    code = []
    for i, flag in enumerate(flags):
        code.extend([(0, abs(flag)), (2, FLAG if flag > 0 else CLEAR)])
        if i:
            code.append((4, None))
    return list(instructions_at(rom, address)) == [*code, (17, None)]


def _placements(rom, item):
    for area, a in enumerate(rom.records(legacy2.AREAS, 327, 56)):
        for ref in rom.indirect(a + 28, rom.byte(a + 6), 4):
            obj = rom.pointer(ref)
            if rom.word(obj + 4) != item:
                continue
            tag = rom.word(obj)
            require(tag >> 16 == 2, "unexpected collectible condition")
            flag = tag & 0xffff
            callback = rom.pointer(obj + 16)
            if callback == 0xFFE7:
                event = rom.pointer(obj + 20)
                require(_arguments(rom, event, 2, SET) == [(flag,)], "pickup does not set its own flag")
            else:
                # The four alternate records point to a bare Thumb return.
                # +20 is not an event pointer for this handler.
                require(callback == 0xFFC1 and rom.half(callback - 1) == 0x4770,
                        "unknown pickup handler")
                event = None
            yield dict(area=area, flag=flag, event=event, xy=[rom.word(obj + 8), rom.word(obj + 12)])


def _identities(placements, grants, capacity):
    """A return-only label may share a flag with a verified event source."""
    groups = defaultdict(list)
    for row in placements:
        groups[row["flag"]].append(row)
    result = {}
    for flag, rows in groups.items():
        real = [row for row in rows if row["event"] is not None]
        require(len(real) == 1, "ambiguous field award")
        result[flag] = dict(**real[0], kind="field",
                            alternatives=[r for r in rows if r["event"] is None])
    for row in grants:
        require(row["flag"] not in result, "repeated scripted award")
        result[row["flag"]] = dict(**row, kind="npc")
    require(len(result) == capacity, "capacity does not match distinct awards")
    return [result[k] for k in sorted(result)]


def _capsules(rom):
    fields = list(_placements(rom, 17))
    require(len(fields) == 26, "unexpected capsule placement count")
    grants = []
    for area, actor, give_step, set_step, flag in [(65, 22, 13, 15, 218), (279, 99, 9, 9, 219),
                                                  (120, 86, 4, 6, 221)]:
        npc = _npc(rom, area, actor)
        event = npc["event"]
        _witness(rom, event, give_step, (GIVE, (17,)))
        _witness(rom, event, set_step, (SET, (flag,)))
        if flag in (218, 219):
            item, source, who, steps, obtained = (
                (42, 65, 72, (8, 20), 33) if flag == 218 else (44, 80, 101, (7,), 56)
            )
            _witness(rom, event, 1, (COUNT, (item,)))
            _witness(rom, event, give_step, (76, (item,)))
            giver = _npc(rom, source, who)
            for step in steps:
                _witness(rom, giver["event"], step, (GIVE, (item,)), (SET, (obtained,)))
            if flag == 219:
                _witness(rom, event, 5, (SET, (134,)))
                _witness(rom, giver["event"], 1, (FLAG, (134,)), (CLEAR, (56,)))
                giver["request_flag"] = 134
            npc["trade"] = dict(item=item, obtained=obtained, **giver)
        else:
            obj = _single((o for _, o, k in _objects(rom, _area(area))
                           if k == "npc" and rom.word(o + 16) == actor), "late capsule giver")
            require(_condition(rom, rom.pointer(obj + 4), -221, -196), "late capsule availability changed")
            npc["requires_clear"] = [221, 196]
        grants.append(dict(flag=flag, **npc))

    capacity = rom.byte(0x6ADE24 + 56 * 17 + 3)
    awards = _identities(fields, grants, capacity)
    require([r["flag"] for r in awards] == list(range(218, 243)), "capsule flag set changed")
    contact = _npc(rom, 149, 41)
    event = contact["event"]
    _witness(rom, event, 6, (SET, (206,)))
    _witness(rom, event, 8, (COUNT, (1,)), (COUNT, (17,)))
    branch = list(_instructions(rom, event, 8))
    i = _single((k for k, term in enumerate(branch) if term == (0, 17)), "capsule check")
    require(branch[i:i + 4] == [(0, 17), (2, COUNT), (0, capacity), (11, None)],
            "turn-in no longer checks the exact capsule count")
    _witness(rom, event, 12, (77, (17, capacity)), (GIVE, (1,)))
    return dict(item=17, capacity=capacity, placements=len(fields), awards=awards, contact=contact,
                start_flag=206, reward_item=1)


def _rescues(rom):
    contact = _npc(rom, 145, 111)
    review = _npc(rom, 166, 111)
    event = contact["event"]
    require(review["event"] == event, "different rescue contacts")
    _witness(rom, event, 7, (SET, (211,)))
    _witness(rom, event, 17, (SET, (298,)))
    count = list(_instructions(rom, event, 9))
    flags = list(range(291, 298))
    total = []
    for i, flag in enumerate(flags):
        total.extend([(0, flag), (2, FLAG)])
        if i:
            total.append((7, None))
    require(count[:len(total) + 1] == total + [(3, 4)], "rescue tally changed")
    branches = [count[i + 1] for i, pair in enumerate(count[:-3])
                if pair == (2, 4) and count[i + 2] == (11, None) and count[i + 3][0] == 19]
    require(branches == [(0, 6), (0, 7)], "rescue count branches changed")
    rescues = []
    for flag, area in zip(flags, (261, 89, 96, 55, 311, 213, 30)):
        npc = _npc(rom, area, 95)
        _witness(rom, npc["event"], 3 if area == 30 else 2, (SET, (flag,)))
        if area == 30:
            _witness(rom, npc["event"], 7, (SET, (flag,)))
        rescues.append(dict(flag=flag, **npc))
    ref, _, code = _single(_triggers(rom, 169, 0xC2C3), "ship trigger")
    require(_condition(rom, rom.pointer(ref), 298, -300), "ship departure gate changed")
    require([t for t in effects(rom, code) if t[0] == "set"] == [("set", 299), ("set", 300)],
            "ship flag order changed")
    return dict(contact=contact, review=review, start_flag=211, rescues=rescues,
                complete_flag=298, ship=dict(area=169, requires_clear=300, sets=[299, 300]))


def _activation(rom, area, enemy):
    index = _single((i for i, obj, kind in _objects(rom, _area(area))
                     if kind == "enemy" and rom.word(obj + 8) == enemy["class"]), "opponent")
    return 104, (enemy["actor"], index)


def _fights(rom):
    cooler = _single(_enemies(rom, 172), "Cooler")
    require(cooler["class"] == 29 and cooler["handler"] == "script", "unexpected Cooler handler")
    ref, _, intro = _single(_triggers(rom, 172, 0xD7E1), "Cooler introduction")
    require(rom.word(ref) == 0x20000 + 301, "Cooler revisit flag changed")
    for step in (5, 10, 15):
        _witness(rom, intro, step, _activation(rom, 172, cooler))
    rewards = [op for op in effects(rom, cooler["target"]) if op[0] in ("set", "xp")]
    require(rewards == [("xp", 600000), ("set", 301)], "Cooler award changed")
    sparring = []
    enemies = _enemies(rom, 175)
    triggers = list(_triggers(rom, 175, 0xD7E1))
    require(len(enemies) == len(triggers) == 3, "unexpected sparring roster")
    require([e["class"] for e in enemies] == [106, 64, 98], "sparring opponents changed")
    for enemy, (ref, _, intro), flag, item, conditions in zip(
            enemies, triggers, (212, 213, 214), (6, 3, 9), [(-212,), (212, -213), (213, -214)]):
        require(enemy["handler"] == "sequence" and _condition(rom, rom.pointer(ref), *conditions),
                "sparring order changed")
        _witness(rom, intro, 3, _activation(rom, 175, enemy))
        _witness(rom, enemy["target"], 3, (GIVE, (item,)))
        _witness(rom, enemy["target"], 5, (SET, (flag,)))
        sparring.append(dict(area=175, enemy=enemy["class"], item=item, sets=flag,
                             requires=flag - 1 if flag > 212 else None, requires_clear=flag))
    return dict(cooler=dict(area=172, enemy=29, sets=301, xp=600000), sparring=sparring)


def _route(rom, path, slot, clear):
    # Verify source gate and directed exits. Some connectors remain
    # unmounted in the guided world. Walkability needs separate checks.
    a = _area(path[0])
    gates = [_level_condition(rom, rom.pointer(rom.pointer(obj)))
             for obj in rom.indirect(a + 24, rom.byte(a + 5), 4)
             if rom.word(rom.pointer(obj)) >= BUS]
    require((slot, 50, clear) in gates, "unexpected trophy requirement")
    for source, target in zip(path, path[1:]):
        layout, _, _ = legacy2.room(rom, source, _area(source))
        require(any(rom.half(rom.pointer(ref) + 17) == rom.half(_area(target))
                    for ref in rom.indirect(layout + 72, rom.word(layout + 68), 4)),
                "missing trophy path")
    return dict(path=path, slot=slot, minimum=50, clear=clear)


def _ending(rom):
    # The display in 67 does not bind to a +24 object. Its matching
    # fighter/level check is in the separate conditional trigger table.
    matches = [(obj, code) for ref, obj, code in _triggers(rom, 67, 0xC2C3)
               if rom.word(ref) and _level_condition(rom, rom.pointer(ref)) == (5, 50, None)]
    _, code = _single(matches, "bonus gate")
    opened = list(instructions_at(rom, code))
    require(len(opened) >= 6 and opened[-2:] == [(2, 71), (17, None)]
            and all(op == 0 for op, _ in opened[-6:-2]),
            "missing bonus gate opening")
    x, y, right, bottom = (n for _, n in opened[-6:-2])
    a = _area(67)
    label = _single(rom.indirect(a + 32, rom.byte(a + 7), 8), "bonus display")
    require(rom.byte(label + 6) == 50 and rom.byte(label + 7) == 5
            and x <= rom.half(label) < right and y <= rom.half(label + 2) < bottom,
            "bonus display does not match the gate")
    ending = []
    for ref, zone, event in _triggers(rom, 67, 0xD7E1):
        if rom.word(ref):  # Exclude the other leads' overlapping interactions.
            continue
        l, t, r, b = [rom.half(zone + off) for off in (8, 10, 12, 14)]
        if max(x, l) < min(right, r) and max(y, t) < min(bottom, b):
            ending.append(event)
    event = _single(ending, "bonus ending")
    _witness(rom, event, 29, (125, ()), (SET, (196,)))
    _witness(rom, 0x3DD044, 88, (125, ()))
    return dict(area=67, slot=5, minimum=50, trigger=event, completion=196, shared_native=125)


def _trophies(rom):
    sources = _bonus(rom, _pickup_sources(rom), _games(rom)["finale"])["sources"]
    routes = {46: [(0, None, [272, 289, 290, 291, 292]), (0, 282, [288, 289, 290, 291, 292])],
              47: [(1, None, [173, 174])], 48: [(3, None, [98, 107, 108, 110])],
              49: [(2, None, [230, 232])]}
    for source in sources:
        item = source["item"]
        source["level_call"] = _arguments(rom, source["event"], source["join_step"], 98)
        require(source["level_call"] == ([] if item == 48 else [(5, 40)]), "bonus join call changed")
        if item is None:
            continue
        row = _single(_placements(rom, item), "trophy")
        require(row["event"] == source["event"] and row["flag"] == source["flag"], "trophy mismatch")
        source["xy"] = row["xy"]
        source["routes"] = [_route(rom, path, slot, clear) for slot, clear, path in routes[item]]
        require(all(path[-1] == row["area"] for _, _, path in routes[item]), "wrong trophy destination")
    return dict(join_slot=5, sources=sources, ending=_ending(rom))


def inspect(rom):
    rows = journal(rom, [])[37:39]
    require([(r["condition_a"], r["condition_b"]) for r in rows] ==
            [({"item_count": 1}, {"flag": 206}), ({"flag": 298}, {"flag": 211})],
            "optional journal conditions changed")
    return dict(journal=[{k: r[k] for k in ("index", "topic", "condition_a", "condition_b")} for r in rows],
                capsules=_capsules(rom), namekians=_rescues(rom), trophies=_trophies(rom),
                **_fights(rom),
                limits=["Conditional paths are static witnesses. No source events were executed.",
                        "Alternate positions share a flag. Only the event-bearing position is a verified award.",
                        "Native 98 is tentative. One trophy join path omits the (5, 40) call.",
                        "Trophy paths are source references. Confirm actual travel in the configured campaign."])


STOP = re.compile(
    r'Stop\(\s*(\d+)\s*,\s*(\d+)\s*,\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)\s*,\s*'
    + route.STRING + r'\s*,?\s*\),\s*'
)


def _stops(source):
    table = re.search(r"\bconst\s+STOPS\s*:[^=]+=\s*&\[(.*?)\]\s*;", source, re.S)
    require(table, "missing journal stops")
    stops = {}
    for match in route.sequence(STOP, re.sub(r"//[^\n]*", "", table[1]).strip()):
        key, area, x, y = map(int, match.groups())
        require(key not in stops, "duplicate journal stop")
        stops[key] = dict(area=area, xy=[x, y])
    return stops


def _compare(stops, sources, adapted):
    require(stops.keys() == sources.keys() | adapted.keys(), "missing or unexpected journal stop")
    for key, row in stops.items():
        if key in adapted:
            require(row["area"] == adapted[key], f"review adapted area {key}")
            continue
        entry = sources[key]
        points = entry["positions"] if "positions" in entry else [entry["xy"]]
        require(entry["area"] == row["area"] and row["xy"] in points, f"review journal location {key}")
    return dict(matching_anchors=sorted(sources), adapted_anchors=sorted(adapted))


def _guided(report):
    """Compare declared anchors before collision adjustment at installation."""
    caps, rescues = report["capsules"], report["namekians"]
    sources = {caps["start_flag"]: caps["contact"], caps["reward_item"]: caps["contact"],
               rescues["start_flag"]: rescues["contact"], rescues["complete_flag"]: rescues["review"]}
    for row in caps["awards"] + rescues["rescues"]:
        sources[row["flag"]] = row
        if trade := row.get("trade"):
            sources[trade["obtained"]] = trade
            if "request_flag" in trade:
                sources[trade["request_flag"]] = row
    for trophy in report["trophies"]["sources"]:
        if trophy["item"] is not None:
            sources[trophy["flag"]] = trophy
    adapted = {s["sets"]: s["area"] for s in report["sparring"]}
    ending = report["trophies"]["ending"]
    adapted[ending["completion"]] = ending["area"]
    adapted.update(dict.fromkeys(range(400, 405), 175))
    src = (route.SOURCE / "optional.rs").read_text(encoding="utf8")
    return _compare(_stops(src), sources, adapted)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    args = parser.parse_args()
    try:
        title, _, rom = read_image(args.game)
        require(title == "legacy2", "select Legacy II")
        report = inspect(rom)
        report["guided"] = _guided(report)
        folder = ROOT / "checks"
        folder.mkdir(exist_ok=True)
        dest = Path(tempfile.mkdtemp(prefix="optional-", dir=folder)) / "optional.json"
        dest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
        print("Verified 25 capsule flags, seven rescues, four trophies, bonus gate, Cooler and three sparring events.")
        print("Guided anchors matching source", len(report["guided"]["matching_anchors"]),
              "and adapted", len(report["guided"]["adapted_anchors"]))
        print(dest.relative_to(ROOT))
    except Invalid as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
