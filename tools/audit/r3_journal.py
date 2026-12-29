"""Read ALFE Journal predicates, check their writers and match private Windows evidence.

Offsets are relative to the standalone US cartridge. Tab and charged-attack
labels are checked in memory. No game strings enter the report.
"""
from collections import Counter, defaultdict
from itertools import product
import json
import re

from tools.inventory import legacy2
from tools.inventory.rom import require
from . import optional, route, story_second as source
from .encounters import _objects
from .readiness_layers import Layers

# Windows consequence, supplementary visits, explicit differences. A guided
# scene and an optional return to its location are separate evidence.
LINKS = (
    ("victory", [195, 196], "Post-Games reminder, not the earlier hunt. ALFE never marks this row finished."),
    ("games duel", [], "Games arrival and first fight replace the arena introduction."),
    ("wishes", [], "Keep seven collection receipts as history after the hand-in."),
    ("dende " + " ".join(f"ball.{i}" for i in range(1, 8)), [], "Fixed hunt order with six pickups and Tao."),
    ("broadcast", [154, 157], "The guided announcement and the family's TV visit are separate."),
    ("perfect", [154, 156], "Roshi opens the workshop memory. No second scouter reward."),
    ("perfect", [154], "Roshi at Capsule Corp after Cell, separate from cargo."),
    ("absorb18 perfect", [], "Cell's transformation and the following fight share a story outcome."),
    ("first.chamber", [], "Training is advanced before island defense in the guided sequence."),
    ("seventeen absorb17", [], "Duel and absorption use separate objectives."),
    ("cure", [144], "The Lookout meeting is a return visit after recovery."),
    ("cure", [], "Recovery restores Goku through party progression."),
    ("blueprints", [], "The basement beat folds in the computer."),
    ("imperfect", [], "The Gingertown combat closes the encounter."),
    ("shell", [], "One investigation covers both parts of the discovery."),
    ("shell", [], "One investigation covers both parts of the discovery."),
    ("union", [], "Piccolo's union changes his stats and moves."),
    ("eighteen", [], "Pursuit ends in Vegeta's duel."),
    ("track cliff trail wake pod", [], "The chase and the lab encounter are staged objectives."),
    ("south", [], "Southern arrival follows training in this route."),
    ("evacuate virus nineteen gero", [], "Defense is split over four guided encounters."),
    ("training.end", [], "The time jump replaces a separate East District meeting."),
    ("dino", [65, 66], "Recover the key in the village and return it to the mayor. No travel bypass."),
    ("dino", [58, 62], "Report after protecting the nest, no repeat battle."),
    ("city mayor", [57, 58], "The convoy request and the recalled village request are separate."),
    ("city music meal", [48, 34, 57], "Both errands feed the parade. Piccolo is already on the roster."),
    ("city", [], "The city arrival enables Flight and pays the guided reward."),
    ("scout frieza return", [], "The landing and return are separate objectives."),
    ("home", [4], "A return to the book records study without blocking the forest road."),
    ("dende", [156, 45], "The hunt issues the radar event. Bulma checks it without granting another."),
    ("track trail", [91, 97, 112, 114, 117, 115, 118, 1116, 119, 123],
     "Three switch drills require three individual pickups and installations at the lab. The guided lab remains open."),
    ("record sleeve music", [48, 34], "The shop errand precedes the parade hand-in."),
    ("jungle egg dino meal", [48], "Deliver the plate separately, preserving the guided supply award."),
    ("highway", [], "Convoy rescue replaces the source highway headcount."),
    ("parts", [24, 22], "Trade the part for the scouter, retaining hand-in history."),
    ("parts", [23, 24], "Order and shop exchange are distinct visits."),
    ("cargo", [23], "Bulma issues an order after the crates arrive."),
    ("city", [206, 33, 134, 56, *range(218, 243), 1], "25 unique awards, short landing and 250 Z."),
    ("perfect", [211, *range(291, 299)], "Seven rescues and one send-off. The Cooler trip remains independent."),
    ("training.end", [215, 216, 217], "Three charged melee unlocks, separate from sparring. No extra XP."),
    ("camp", [221], "Captive's capsule is part of the 25, not a second reward."),
    ("gravity", [22, 208, 210], "The scouter leads to the spy. The card is a receipt. No duplicate XP."),
    ("imperfect", [134, 56, 219], "Bait earns a single capsule inside the larger collection."),
)
UNMATCHED = {5, 6, 10, 22, 23, 25, 28, 29, 37, 38, 39, 41, 42}


def _menu(rom):
    # 4A90/4AB8 load +4/+8. The first nonzero return appends at sp+5C
    # and skips the other test. Zero on both paths skips both appends.
    for pc, half in ((0x4A90, 0x6869), (0x4A9A, 0xD00B), (0x4A9C, 0x9A17),
                     (0x4AB2, 0xE015), (0x4AB8, 0x68A9), (0x4AC2, 0xD00D),
                     (0x4AC4, 0x9A18), (0x4AE2, 0x2E2B), (0x4AE4, 0xDBCF),
                     (0x4C5C, 0x232E), (0x4CA6, 0x232F)):
        require(rom.half(pc) == half, "review ALFE Journal dispatch")
    for pc in (0x4A92, 0x4ABA):
        offset = ((rom.half(pc) & 2047) << 12) + ((rom.half(pc + 2) & 2047) << 1)
        require(pc + 4 + offset == 0x92E4, "different Journal evaluator")
    start = rom.pointer(rom.pointer(0x4C98) + 4 * 0x2F)
    require(b"finished" in rom.data[start:start + 32].split(b"\0")[0].lower(), "review finished tab")


def _terms(expr):
    if "all" in expr or "any" in expr:
        for child in expr.get("all", expr.get("any")):
            yield from _terms(child)
    elif "flag" in expr:
        yield "flag", expr["flag"]
    elif "item_count" in expr:
        yield "item", expr["item_count"]
    else:
        require(expr == {"constant": 0}, "unexpected Journal constant")


def state(row, flags, items):
    """Classify one *source* row, without treating receipts as raw flags."""
    def test(expr):
        if "all" in expr:
            return all(map(test, expr["all"]))
        if "any" in expr:
            return any(map(test, expr["any"]))
        if "item_count" in expr:
            return items.get(expr["item_count"], 0) > 0
        if "flag" in expr:
            return expr["flag"] in flags
        return bool(expr["constant"])
    return "finished" if test(row["condition_a"]) else "active" if test(row["condition_b"]) else "hidden"


def _states(row):
    """Check local predicate combinations, without assuming story reachability."""
    terms = sorted({key for side in ("condition_a", "condition_b") for key in _terms(row[side])})
    require(len(terms) <= 8, "unexpected Journal predicate size")
    outcomes = Counter()
    for bits in product((0, 1), repeat=len(terms)):
        flags = {n for (kind, n), value in zip(terms, bits) if kind == "flag" and value}
        items = {n: value for (kind, n), value in zip(terms, bits) if kind == "item"}
        outcomes[state(row, flags, items)] += 1
    require(outcomes["hidden"] and outcomes["active"] and bool(outcomes["finished"]) == (row["index"] != 0),
            "unexpected Journal display states")
    return dict(outcomes)


def _sources(rom):
    """Yield actual placed callbacks, including direct switch code."""
    for area, a in enumerate(rom.records(legacy2.AREAS, 327, 56)):
        for _, obj, kind in _objects(rom, a):
            if kind == "npc" and rom.word(obj + 12):
                yield area, kind, rom.word(obj + 16), rom.pointer(obj + 12), False
            if kind == "enemy":
                link = rom.pointer(obj + 20)
                if rom.pointer(link) == 0x106B3:
                    yield area, kind, rom.word(obj + 8), rom.pointer(link + 4), False
        for ref in rom.indirect(a + 16, rom.byte(a + 3), 8):
            obj = rom.pointer(ref + 4)
            if rom.pointer(obj) in (0xD7E1, 0xC2C3):
                yield area, "trigger", None, rom.pointer(obj + 16), rom.pointer(obj) == 0xC2C3
        for ref in rom.indirect(a + 24, rom.byte(a + 5), 4):
            obj = rom.pointer(ref)
            if rom.pointer(obj + 8) in (0xF9A3, 0xF9C7):
                yield area, "switch", rom.byte(obj + 4), rom.pointer(obj + 12), rom.pointer(obj + 8) == 0xF9A3
        for ref in rom.indirect(a + 28, rom.byte(a + 6), 4):
            obj = rom.pointer(ref)
            if rom.pointer(obj + 16) == 0xFFE7:
                yield area, "pickup", rom.word(obj + 4), rom.pointer(obj + 20), False


def _writers(rom, rows):
    # Indexed entries are checked at their exact event addresses, never
    # gathered by scanning past arbitrary null gaps. Dynamic reachability
    # is deliberately not inferred from a literal write or redirect.
    flags = defaultdict(list)
    for area, kind, actor, event, inline in sorted(set(_sources(rom))):
        flags[event].append((area, kind, actor, inline))
    sites = defaultdict(list)
    for field, table in (("flag", FLAGS), ("item", ITEMS)):
        for number, (event, step) in table.items():
            require((number,) in source._arguments(rom, event, step, 27 if field == "flag" else 26),
                    f"changed {field} writer {number}")
            if number in (2, 158) and field == "flag":
                # Type 5 redirections from the future handoff and from either
                # ordering of the workshop and broadcast respectively.
                links = [0x3B7AD4] if number == 2 else [0x3CF7E0, 0x3D152C]
                for pos in links:
                    require(rom.byte(pos + 2) == 5 and rom.pointer(pos + 4) == event, "bad story redirect")
                contacts = [(None, "redirect", None, False)]
            else:
                contacts = flags[event]
                require(contacts, f"no placed caller for {field} {number}")
            for area, kind, actor, _ in sorted(contacts):
                sites[field, number].append(dict(area=area, kind=kind, actor_or_class=actor, event=event, step=step))
    for group, area, first in ((97, 219, 94), (112, 241, 109), (123, 252, 120)):
        for addr, contacts in flags.items():
            for origin, kind, local, inline in contacts:
                if not inline or origin != area or kind != "switch":
                    continue
                code = list(source.instructions_at(rom, addr))
                if (0, group) not in code:
                    continue
                current = first + local - (3 if group == 123 else 0)
                others = [f for f in range(first, first + 3) if f != current]
                require(code[:7] == [(0, current), (2, 27), (0, others[0]), (2, 19),
                                     (0, others[1]), (2, 19), (4, None)]
                        and code[7][0] == 19 and any(code[i:i+2] == [(0, group), (2, 27)]
                                                      for i in range(len(code) - 1)), "changed generator")
                sites["flag", group].append(dict(area=area, kind=kind, local=local, event=addr))
        require(len(sites["flag", group]) == 3, "missing generator switch")
    used = {term for row in rows for side in ("condition_a", "condition_b") for term in _terms(row[side])}
    require(used <= sites.keys(), "unresolved condition writer")
    return {f"{kind}.{key}": value for (kind, key), value in sites.items()}


# One witnessed writer per predicate input. Multiple placements that share
# the selected event stay separate. These are addresses and step IDs only.
FLAGS = {
    2: (0x3BB5F4, 8), 4: (0x3BB7A8, 2), 11: (0x3B9F9C, 10), 26: (0x3BFDDC, 88),
    29: (0x3B9070, 3), 30: (0x3C290C, 7), 33: (0x3C3C80, 8), 34: (0x3C3C80, 45),
    37: (0x3C3030, 16), 38: (0x3CB060, 7), 43: (0x3CB060, 21), 48: (0x3C3C80, 40),
    55: (0x3C2258, 5), 57: (0x3C33F8, 7), 58: (0x3C6D58, 32), 59: (0x3C6D58, 32),
    60: (0x3C9BF8, 5), 62: (0x3C6684, 14), 65: (0x3CAAD8, 1), 66: (0x3C6D58, 14),
    68: (0x3B88A0, 8), 69: (0x3B88A0, 19), 77: (0x3D21F0, 14), 86: (0x3D5524, 47),
    91: (0x3D60A8, 3), 126: (0x3DAE70, 65), 127: (0x3D98AC, 48), 129: (0x3DF720, 18),
    131: (0x3DFEB0, 19), 132: (0x3E0DBC, 49), 134: (0x3E0134, 5), 136: (0x3E24A0, 58),
    140: (0x3DB43C, 6), 141: (0x3D87AC, 3), 143: (0x3E42F4, 38), 144: (0x3DDE0C, 21),
    148: (0x3E6078, 89), 149: (0x3DE6F4, 33), 151: (0x3E77B0, 15), 154: (0x3CE79C, 4),
    156: (0x3CF7E8, 8), 157: (0x3D1534, 7), 158: (0x3DBDD4, 32), 162: (0x3C14A0, 1),
    163: (0x3CA00C, 1), 164: (0x3D6244, 1), 185: (0x3BBF6C, 1), 186: (0x3E7F20, 1),
    187: (0x3E01DC, 1), 188: (0x3E7AD4, 1), 191: (0x3DD380, 7), 193: (0x3E8D98, 28),
    195: (0x3EC758, 50), 205: (0x3C72CC, 8), 206: (0x3CF228, 6), 208: (0x3CD79C, 3),
    210: (0x3D0490, 9), 211: (0x3D1D30, 7), 215: (0x3E3A8C, 5), 216: (0x3E3A8C, 11),
    217: (0x3E3A8C, 17), 219: (0x3E0134, 9), 221: (0x3CAA7C, 6), 298: (0x3D1D30, 17),
}
ITEMS = {1: (0x3CF228, 12), 22: (0x3D0E0C, 13), 23: (0x3D0E0C, 3),
         24: (0x3C72CC, 8), 45: (0x3CF7E8, 13)}


def _condition(rom, ref, flags):
    raw = rom.word(ref)
    if not flags:
        return raw == 0
    if raw < 0x8000000:
        return len(flags) == 1 and raw == abs(flags[0]) + (0x10000 if flags[0] > 0 else 0x20000)
    return optional._condition(rom, rom.pointer(ref), *flags)


def _anchors(rom, stops):
    # These are positions before collision adjustment. Preserve the source
    # speaker's actual visibility window, including both Roshi placements.
    found = {}
    for keys, actor, flags in (
        ((48, 34), 72, (-34,)), ((57,), 103, (34, -57)),
        ((58,), 89, (-60,)), ((66,), 89, (65, -66)),
        ((23, 22), 23, (-68,)), ((24,), 82, ()), ((154,), 88, (151, -195)),
        ((156, 45), 23, (151,)), ((215, 216, 217), 88, (-130,)), ((195,), 36, (195,)),
    ):
        for key in keys:
            area, xy = stops[key]["area"], stops[key]["xy"]
            event = 0x3DD044 if key == 195 else (FLAGS if key in FLAGS else ITEMS)[key][0]
            obj = optional._single((o for _, o, kind in _objects(rom, optional._area(area))
                                    if kind == "npc" and rom.word(o + 16) == actor
                                    and [rom.half(o + 8), rom.half(o + 10)] == xy
                                    and rom.pointer(o + 12) == event and _condition(rom, o + 4, flags)),
                                   f"Journal speaker {key}")
            found[key] = dict(kind="npc", actor=actor, area=area, xy=xy, event=event,
                              flags=list(flags), object=obj)
    for key, flags in ((62, (60, -62)), (65, (-65,)), (144, (143, -144)),
                       (157, (151, -157)), (208, (-208,)), (91, (-91,)),
                       (117, ()), (118, ()), (119, ())):
        area = stops[key]["area"]
        x, y = stops[key]["xy"]
        event = 0x3D8528 if key in (117, 118, 119) else FLAGS[key][0]
        ref, obj, _ = optional._single((row for row in optional._triggers(rom, area, 0xD7E1)
                                       if row[2] == event), f"Journal trigger {key}")
        # Area 146 has a signed left and upper edge.
        left, top, right, bottom = (int.from_bytes(rom.data[obj+n:obj+n+2], "little", signed=True)
                                    for n in (8, 10, 12, 14))
        require(left <= x <= right and top <= y <= bottom, f"outside trigger {key}")
        if key == 208:
            require(list(source.instructions_at(rom, rom.pointer(ref))) ==
                    [(0, 22), (2, 21), (0, 208), (2, 20), (4, None), (17, None)], "spy requires scouter")
        else:
            require(_condition(rom, ref, flags), f"wrong trigger conditions {key}")
        found[key] = dict(kind="trigger", area=area, event=event, flags=list(flags),
                          items=[22] if key == 208 else [], bounds=[left, top, right, bottom])
    book = optional._single(optional._placements(rom, 37), "school book")
    require(book["flag"] == 4 and stops[4] == dict(area=book["area"], xy=book["xy"]), "wrong book")
    found[4] = dict(kind="pickup", item=37, **book)
    enemy = optional._single((o for _, o, k in _objects(rom, optional._area(155))
                              if k == "enemy" and rom.word(o + 8) == 74), "Newman's wolf")
    require(stops[210] == dict(area=155, xy=[rom.half(enemy + 12), rom.half(enemy + 14)])
            and rom.pointer(rom.pointer(enemy + 20) + 4) == FLAGS[210][0], "wrong spy")
    found[210] = dict(kind="enemy", area=155, enemy_class=74, item=41)
    for key, area in ((97, 219), (112, 241), (123, 252)):
        layout = legacy2.room(rom, area, optional._area(area))[0]
        require(stops[key] == dict(area=area, xy=[rom.half(layout + 52), rom.half(layout + 54)]),
                "wrong generator approach")
        found[key] = dict(kind="grouped switches", area=area, approach=stops[key]["xy"])
    # Each loose part blocks the other two until its own installation.
    # Old receipt 116 meant all three. The right-hand pickup uses 1116.
    for i in range(3):
        ref, obj, event = optional._single((row for row in optional._triggers(rom, 252, 0xC2C3)
                                            if row[2] == 0x4034D6 + 72*i), "generator part")
        code = list(source.instructions_at(rom, event))
        other = [n for n in range(114, 117) if n != 114 + i]
        require(_condition(rom, ref, (-114-i, -117-i))
                and code[:5] == [(0, other[0]), (2, 19), (0, other[1]), (2, 19), (5, None)]
                and code[5][0] == 19 and code[11:13] == [(0, 114+i), (2, 27)], "part availability")
        xy = [(rom.half(obj + n) + rom.half(obj + n + 4)) // 2 for n in (8, 10)]
        key = (114, 115, 1116)[i]
        require(stops[key] == dict(area=252, xy=xy), "wrong relay pickup")
        found[key] = dict(kind="loose part", area=252, xy=xy, flag=114+i, fitted=117+i)
        a = optional._area(252)
        switch = optional._single((rom.pointer(ref) for ref in rom.indirect(a + 24, rom.byte(a + 5), 4)
                                  if rom.byte(rom.pointer(ref) + 4) == 3+i), "lab switch")
        require(_condition(rom, switch, (-120-i, 117+i)), "lab switch requires corresponding part")
    source._witness(rom, 0x3D8528, 28, (27, (93,)))
    require(found.keys() == stops.keys(), "missing memory anchor")
    return found


def _consequences(rom):
    # Distinguish state, transfer and removal. Item 41 is not the Lost Plans chip.
    checks = [
        (0x3BB6C8, 3, 76, 37), (0x3CAAD8, 1, 26, 39), (0x3C6D58, 14, 76, 39),
        (0x3C3C80, 33, 76, 19), (0x3C3C80, 47, 76, 18),
        (0x3C72CC, 8, 76, 23), (0x3D0E0C, 13, 76, 24), (0x3D0490, 11, 26, 41),
        (0x3CF7E8, 3, 26, 22), (0x3CF7E8, 3, 76, 23), (0x3CF7E8, 3, 76, 24),
        (0x3CF7E8, 1, 19, 158), (0x3CF7E8, 1, 21, 45),
        (0x3E0134, 9, 76, 44), (0x3E0134, 9, 26, 17),
        *((0x3DD380, 7, 76, n) for n in range(29, 36)),
    ]
    for event, step, call, item in checks:
        require((item,) in source._arguments(rom, event, step, call), f"changed item or flag {item}")
    # Native 83 ORs (4 << argument 2) into the selected character record.
    # Its two Roshi callers here pass zero. Do not infer a III ability ID.
    require(rom.pointer(0x3B5D28 + 4 * 83) == 0xAA7D
            and [rom.half(pc) for pc in (0xAAA0, 0xAAA4, 0xAAA6, 0xAAAA)] ==
            [0x2304, 0x408B, 0x431A, 0x6141], "review lesson effect")
    # One slot array feeds the writer, the fighter menu and the end of
    # the ordinary attack animation. The menu selects the charged attack
    # title and instructions using the current fighter index.
    require(rom.word(0x3B5C78 + 32) == rom.word(0x1D94D0) == rom.word(0x3B50E8 + 20) == 0x03000E90,
            "different fighter record arrays")
    require(rom.pointer(0x23040) == 0x25D70 and (rom.word(0x25D84) + 0x25D70) & 0xffffffff == 0x85AD,
            "different strike completion controller")
    for pc, half in ((0x369C, 0x6A00), (0x369E, 0x2104), (0x36A0, 0x4008), (0x36F8, 0x9812),
                     (0x36FE, 0xD015), (0x3702, 0x309D), (0x3714, 0x34A2),
                     (0x85BE, 0x8A5B), (0x85C0, 0x07DB), (0x85C2, 0xD00E),
                     (0x85D0, 0x6A00), (0x85D2, 0x2304), (0x85D4, 0x4018),
                     (0x85D6, 0xD004), (0x85DA, 0x2127)):
        require(rom.half(pc) == half, "review charged strike dispatch")
    for slot in range(3):
        start = rom.pointer(rom.pointer(0x4C98) + (0xA2 + slot) * 4)
        description = rom.data[start:start + 256].split(b"\0")[0].lower()
        require(all(token in description for token in (b"hold", b"charge", (b"kick", b"spin", b"fist")[slot])),
                "different charged attack description")
        for event, dispatch, step in ((0x3E3A8C, 1, 5 + slot * 6), (0x3CE79C, 14, 18 + slot * 6)):
            code = list(source._instructions(rom, event, dispatch))
            test = [(2, 11), (0, slot), (11, None), (19, 3), (0, step - 4), (17, None)]
            require(any(code[i:i+6] == test for i in range(len(code))), "changed lesson fighter")
            source._witness(rom, event, step - 3, (19, (215 + slot,)))
            source._witness(rom, event, step, (83, (slot, 0)), (27, (215 + slot,)))
        source._witness(rom, 0x3D8528, 28, (19, (114 + slot,)), (28, (114 + slot,)),
                        (27, (117 + slot,)))
    return [dict(event=event, step=step, native=call, value=item) for event, step, call, item in checks]


def _bursts(rom):
    # 88BA resolves control 39 from the state table at 3B5268 + 16.
    # 22FE6 installs the charge controller immediately before the punches.
    require(rom.word(0x3B5278 + 39 * 4) == 0x03001F6C
            and rom.pointer(0x2303C) == 0x25E20
            and [(rom.word(0x25E20 + offset) + 0x25E20) & 0xffffffff for offset in (0, 8)]
            == [0x8391, 0x83C3], "changed charge controller")
    # Initialization, held input, early release, frame mask, multiplier,
    # animation length, initial pose and countdown.
    for pc, half in ((0x22FE6, 0x4815), (0x22FE8, 0x3114), (0x22FEA, 0x6008),
                     (0x839A, 0x2010), (0x839C, 0x60A0), (0x83F4, 0x8A40), (0x83F8, 0xD172),
                     (0x8406, 0x2800), (0x8408, 0xD008), (0x8476, 0x0881), (0x847A, 0x0780),
                     (0x847C, 0xD139), (0x8484, 0x7A28), (0x8486, 0x4093), (0x8488, 0x4018),
                     (0x849C, 0x0288), (0x84F4, 0x79A9), (0x850C, 0x79E9), (0x8528, 0x3801),
                     (0x852A, 0x60B0)):
        require(rom.half(pc) == half, "review charge timing")
    out = []
    for slot, forms, mask, speed in ((0, range(6), 20, 256), (1, range(6, 8), 30, 0),
                                     (2, range(8, 12), 24, 256)):
        require(rom.byte(0x1D9548 + 28 * slot + 8) in forms, "changed starting form")
        for form in forms:
            record = 0x1D967C + 20 * form
            require((rom.byte(record + 6), rom.byte(record + 7), rom.byte(record + 8),
                     rom.word(record + 12)) == (6, 0, mask, speed), "review lesson hit windows")
        out.append(dict(slot=slot, receipt=215 + slot, forms=list(forms), charge=16, duration=24,
                        hits=[4 * i for i in range(6) if mask & (1 << i)], step256=speed))
    return out


# The Windows ledger names consequences independently of ALFE bit numbers.
# Require exact deltas, including the absence of duplicate items and awards.
EVENTS = {
    **{f"ii.{name}": [f"ii.{name}"] for name in
       "loss gravity union cure absorb17 absorb18 mastery awaken farewell report".split()},
    "ii.return": ["ii.goku.return"], "ii.south": ["ii.future.revisit"],
    "ii.dende": ["ii.radar"], "ii.wishes": ["ii.balls.returned"], "ii.games": ["ii.cell.games"],
    "ii.sacrifice": ["ii.goku.sacrifice"], "ii.victory": ["ii.gohan.victory"],
    "ii.future.cell": ["ii.future.resolved"], "ii.depart": ["era.ii-to-iii", "iii.other_world"],
}
COLLECTIONS = {"ii.egg", "ii.sleeve", "ii.chip", "ii.rescue", *(f"ii.ball.{i}" for i in range(1, 8))}


def _check_step(row, step):
    key, before, after = row["id"], row["before"], row["after"]
    require((row["room"], row["icon"], row["leader"]) ==
            (step["room"], step["icon"], before["leader"]), f"wrong guided anchor for {key}")
    require(key in before["active"] and key not in after["active"]
            and key not in before["completed"] and set(before["completed"]) | {key} == set(after["completed"]),
            f"missing transition at {key}")
    require(not step["after"] or step["after"] in before["completed"], f"out-of-order {key}")
    changes = {}
    for field in ("events", "rewards"):
        old, new = set(before[field]), set(after[field])
        require(old <= new, f"lost {field} at {key}")
        changes[field] = sorted(new - old)
    require(changes["events"] == EVENTS.get(key, []), f"wrong events at {key}")
    awards = ["collect." + key] if key in COLLECTIONS else []
    if key == "ii.home":
        awards = ["catchup.ii.home.1", "catchup.ii.home.10", "catchup.ii.home.4"]
    require(changes["rewards"] == awards, f"wrong awards at {key}")
    if key in ("ii.gravity", "ii.union"):
        leader, form, move = (4, 28, 20) if key == "ii.gravity" else (10, 54, 8)
        require(before["leader"] == after["leader"] == leader and after["form"] == form
                and move not in before["skills"] and after["skills"] == before["skills"] + [move],
                f"wrong fighter or skill unlock {key}")
    if key == "ii.dende":
        require(not any(k.startswith("collect.ii.ball.") for k in before["rewards"]), "early ball")
    if key.startswith("ii.ball.") or key == "ii.wishes":
        count = int(key[-1]) - 1 if key != "ii.wishes" else 7
        previous = sorted(f"collect.ii.ball.{n}" for n in range(1, count + 1))
        require("ii.radar" in before["events"] and "ii.balls.returned" not in before["events"]
                and sorted(k for k in before["rewards"] if k.startswith("collect.ii.ball.")) == previous,
                "wrong hunt inventory")
    return dict(route=row["route"], area=row["room"], icon=row["icon"], leader=row["leader"],
                form=before["form"], next_leader=after["leader"], **changes)


def _routes(lines, steps):
    by_id = {s["id"]: s for s in steps}
    proof = {"full": {}, "direct": {}}
    for line in lines:
        if not line.startswith("R3 step "):
            continue
        row = json.loads(line[8:])
        key, branch = row["id"], row["route"]
        if not key.startswith("ii.") or branch == "main":
            continue
        require(key in by_id, f"unknown step {key}")
        path = "full" if branch == "full" else "direct"
        require(branch == "full" or branch == ("direct" if by_id[key]["path"] == "main" else "deferred"),
                f"wrong route for {key}")
        require(key not in proof[path], f"duplicate {path} {key}")
        proof[path][key] = _check_step(row, by_id[key])
    return proof


# A chain reflects receipt prerequisites, independent of the UI's row order.
CHAINS = (
    (48, 34, 57, 58, 62, 65, 66), (23, 24, 22, 208, 210), (154, 156, 45), (154, 157),
    (91, 97), (91, 112), (91, 114, 117, 123), (91, 115, 118, 123), (91, 1116, 119, 123),
    (206, 33, 218), (206, 134, 56, 219),
    (212, 213, 214), (400, 401, 402, 403, 404, 196),
    *((206, key, 1) for key in range(218, 243)), *((211, key, 298) for key in range(291, 298)),
    *((key, 400) for key in (302, 303, 305, 306)),
)


def _visits(lines, old, added):
    require(not old.keys() & added.keys(), "new visits overlap historical receipts")
    proof = {"full": {}, "direct": {}}
    held = {"full": None, "direct": None}
    for line in lines:
        if not line.startswith(("R3 visit ", "R3 outing ")):
            continue
        m = re.fullmatch(r"R3 (visit|outing) (\d+) map (\d+) postgame (true|false) "
                         r"(?:(?:slot (\d+) saved)|(?:paid (\d+))) once", line)
        require(m, "malformed Journal observation")
        kind, raw, area, post, leader, paid = m.groups()
        key = int(raw)
        path = "direct" if post == "true" else "full"
        stops = added if kind == "visit" else old
        require(key in stops and int(area) == stops[key]["area"] and key not in proof[path],
                f"wrong or duplicate {path} visit {key}")
        for chain in CHAINS:
            if key in chain:
                require(set(chain[:chain.index(key)]) <= proof[path].keys(), f"premature {path} visit {key}")
        if key in (114, 115, 1116):
            require(held[path] is None, "cannot carry two relay parts")
            held[path] = {114: 117, 115: 118, 1116: 119}[key]
        if key in (117, 118, 119):
            require(held[path] == key, "wrong relay part")
            held[path] = None
        if kind == "visit":
            require(leader is not None, "missing visit leader")
            if path == "full" and 215 <= key <= 217:
                require(int(leader) == {215: 1, 216: 10, 217: 4}[key], f"wrong lesson {key}")
        else:
            require(paid is not None and int(paid) == {1: 250, 298: 250, 196: 500}.get(key, 0),
                    f"wrong Journal payment {key}")
        proof[path][key] = dict(area=int(area), leader=int(leader) if leader else None,
                                paid=int(paid or 0), kind=kind)
    return proof


def _lessons(lines):
    expected = {215: ("ii.virus", 1), 216: ("ii.gero", 10), 217: ("ii.nineteen", 4)}
    proof = {"full": {}, "direct": {}}
    for line in lines:
        if not line.startswith("R3 lesson "):
            continue
        match = re.fullmatch(r"R3 lesson (full|direct) (\d+) (ii\.\w+) slot (\d+) saved charged damage (\d+)", line)
        require(match, "malformed lesson evidence")
        path, raw, goal, slot, damage = match.groups()
        key = int(raw)
        require(expected.get(key) == (goal, int(slot)) and int(damage) > 0 and key not in proof[path],
                f"wrong or duplicate charged attack {key}")
        proof[path][key] = dict(goal=goal, slot=int(slot), damage=int(damage))
    return proof


def _tables():
    text = (route.SOURCE / "optional.rs").read_text(encoding="utf8")
    original, boundary, visits = text.partition("const VISITS:")
    require(boundary, "missing Journal memories")
    old = optional._stops(original)
    added = optional._stops("const STOPS:" + visits)
    require(len(old) == 52 and len(added) == 32, "review Journal visit count")
    return old, added


def audit(image, content, lines):
    _menu(image)
    steps = route.read_routes()["legacy2"]
    data = source.reconcile(image, steps)
    rows = data["journal"]
    require(len(rows) == len(LINKS) == 43 and {r["index"] for r in rows if not r["links"]} == UNMATCHED,
            "changed Journal baseline")
    mounted, owner = Layers(content).lab("legacy-two", "journey.json")
    require(mounted["journal"] == [dict(id=r["index"], category=r["group"]) for r in rows],
            "installed Journal differs from the source")
    writers = _writers(image, rows)
    evidence = optional.inspect(image)
    original = optional._guided(evidence)
    old, added = _tables()
    anchors = _anchors(image, added)
    routes = _routes(lines, steps)
    visits = _visits(lines, old, added)
    lessons = _lessons(lines)
    # R2 progress pairs predate the R3 observations. They are a baseline,
    # never evidence for inventory, new visits or original quest parity.
    baseline = Counter(line.split()[1] for line in lines if line.startswith("Progress ii.") and " out " in line)
    passed = (not any("panicked at" in line or "test result: FAILED" in line for line in lines)
              and all(lines.count(f"test {test} ... ok") == 1
                      for test in ("legacy_test::play_legacy_two", "third_test::play_third")))
    ready = passed and all(len(lessons[p]) == 3 and set(routes[p]) == {s["id"] for s in steps}
                           and set(visits[p]) == old.keys() | added.keys() for p in routes)
    topics = []
    for row, (labels, receipts, reason) in zip(rows, LINKS):
        keys = ["ii." + k for k in labels.split()]
        require(set(keys) <= {s["id"] for s in steps} and set(receipts) <= old.keys() | added.keys(),
                f"unknown Journal outcome {row['index']}")
        refs = {f"{kind}.{n}" for side in ("condition_a", "condition_b") for kind, n in _terms(row[side])}
        observed = [path for path in routes if set(keys) <= routes[path].keys()
                    and set(receipts) <= visits[path].keys()]
        topics.append(dict(id=row["id"], index=row["index"], topic=row["topic"],
                           activation=row["condition_b"], completion=row["condition_a"], states=_states(row),
                           previously_unmatched=row["index"] in UNMATCHED, writers=sorted(refs),
                           objectives=keys, receipts=receipts, adaptation=reason, observed=observed,
                           verified=ready and len(observed) == 2))
    return dict(topics=topics, source=dict(pack=owner, writers=writers, transfers=_consequences(image),
                                           original=original, memories=anchors, charged_melee=_bursts(image),
                                           balls=data["balls"]), routes=routes, visits=visits, lessons=lessons,
                counts=dict(topics=len(topics), previously_unmatched=len(UNMATCHED),
                            verified_topics=sum(t["verified"] for t in topics),
                            predicate_cases=sum(sum(t["states"].values()) for t in topics),
                            total_visits=len(old) + len(added), added_visits=len(added),
                            charged_hits=sum(len(v) for v in lessons.values()),
                            routes=sum(len(v) == len(steps) for v in routes.values()),
                            baseline_pairs=sum(baseline[s["id"]] >= 2 for s in steps)))
