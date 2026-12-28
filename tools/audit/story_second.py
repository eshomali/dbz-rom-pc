"""Reconcile ALFE journal and party evidence without exporting dialogue.

Journal predicates are small enough to read completely. Script checks use
selected call sites and never execute bytecode. See docs/INVENTORY.md.
"""
from collections import Counter

from tools.audit.second import _level_condition
from tools.inventory import events, legacy2
from tools.inventory.rom import Image, require


def _number(rom, pos):
    n = 0
    for _ in range(5):
        digit = rom.byte(pos)
        pos += 1
        n = n * 128 + (digit & 127)
        if digit < 128:
            return -(n >> 1) if n & 1 else n >> 1, pos
    raise ValueError("oversized Legacy II literal")


def predicate(rom, start):
    """Read one side of a journal record as a tree, retaining flag vs. item."""
    stack = []
    pos = start
    while pos - start < 256:
        op = rom.byte(pos)
        pos += 1
        if op == 0:
            stack.append({"constant": rom.byte(pos)})
            pos += 1
        elif op == 1:
            value, pos = _number(rom, pos)
            stack.append({"constant": value})
        elif op == 2:
            call = rom.byte(pos)
            pos += 1
            require(call in (19, 21) and stack and "constant" in stack[-1], "unrecognized journal read")
            index = stack.pop()["constant"]
            require(index >= 0, "negative journal reference")
            stack.append({"flag" if call == 19 else "item_count": index})
        elif op in (4, 5):
            require(len(stack) >= 2, "missing journal operand")
            kind = "all" if op == 4 else "any"
            values = []
            for expr in stack[-2:]:
                values.extend(expr.get(kind, [expr]))
            stack[-2:] = [{kind: values}]
        elif op == 17:
            require(len(stack) == 1, "unexpected journal stack")
            return stack[0]
        else:
            raise ValueError("unknown journal predicate")
    raise ValueError("unterminated journal predicate")


# Manually reviewed topics. A thematic overlap never implies that the
# guided quest evaluates the original flags or grants the original reward.
TOPICS = (
    ("Dende at the Lookout", "dende"), ("Games entrance", "games"),
    ("Deliver seven balls", "wishes"),
    ("Gather seven balls", "ball.1 ball.2 ball.3 ball.4 ball.5 ball.6 ball.7"),
    ("Broadcast at the Briefs residence", "broadcast"), ("Bulma in the workshop", ""),
    ("Roshi at Capsule Corp", ""), ("Protect 18 from Cell", "absorb18"),
    ("Chamber rendezvous", "first.chamber"), ("Island defense", "seventeen absorb17"),
    ("Lookout rendezvous", ""), ("Recovery visit", "cure"),
    ("Lab computer", "blueprints"), ("Second Gingertown visit", "imperfect"),
    ("Emergence from the machine", "shell"), ("Machine investigation", "shell"),
    ("Piccolo visits Kami", "union"), ("Android pursuit", "eighteen"),
    ("Northern lab search", "track cliff trail wake pod"), ("Southern rendezvous", "south"),
    ("Amenbo defense", "evacuate virus nineteen gero"), ("East district meeting", "training.end"),
    ("Mayor's city key", ""), ("Village rescue", ""),
    ("Mayor and Piccolo", "mayor"), ("Parade access", ""), ("West City visit", "city"),
    ("Northern rendezvous", "scout"), ("School book", ""), ("Radar", ""),
    ("Barrier generators", "track trail"), ("Music for the parade", "record sleeve music"),
    ("Food for the parade", "jungle egg dino meal"), ("Highway rescues", "highway"),
    ("Scanner part", "parts"), ("Electronics errand", "parts"),
    ("Capsule Corp visit", "cargo"), ("Capsule collection", ""),
    ("Namekian rescues", ""), ("Roshi's training", ""),
    ("Warlord's captives", "camp"), ("Industrial espionage", ""),
    ("Fishing errand", ""),
)

# This list records which events have no corresponding journal row. Keep
# unreviewed new steps distinct so route additions cannot silently pass.
NON_JOURNAL = set("""
training spar pepper loss depart.future frieza return home dream road gravity shelter
second.form perfect second.chamber mastery duel pass juniors awaken fall sacrifice victory
farewell future.18 future.17 future.cell report depart yamcha tien chip repair ship cooler
tracks rescue
""".split())


def journal(rom, ids):
    expected = legacy2.journal(rom)
    require(len(TOPICS) == expected["entries"], "journal table changed")
    groups = ("main", "support", "optional")
    rows = []
    for i, (topic, keys) in enumerate(TOPICS):
        row = rom.pointer(0x4C80) + 16 * i
        group = rom.word(row)
        links = ["ii." + key for key in keys.split() if "ii." + key in ids]
        rows.append(dict(id=f"journal.{i:02}", index=i, group=group, category=groups[group], topic=topic,
                         condition_a=predicate(rom, rom.pointer(row + 4)),
                         condition_b=predicate(rom, rom.pointer(row + 8)),
                         links=links, classification="adapted" if links else "unmatched"))
    return rows


def _code(rom, event, number):
    # Indexed entry access also covers lists with unused/null intermediary
    # slots, which the original linear event-list scan intentionally omits.
    header = rom.pointer(event + 4 * (number - 1), 4)
    require(rom.half(header) == number and rom.byte(header + 2) == 0, "unexpected event entry")
    pos = header + 3
    events.code_calls(rom, pos)
    return pos


def _instructions(rom, event, number):
    """Normalize all literal pushes into individual (0, value) instructions."""
    pos = _code(rom, event, number)
    end = pos
    while True:
        op = rom.byte(pos)
        pos += 1
        if op == 0:
            yield 0, rom.byte(pos)
            pos += 1
        elif op in (1, 29):
            n = rom.byte(pos) if op == 29 else 1
            pos += int(op == 29)
            for _ in range(n):
                value, pos = _number(rom, pos)
                yield 0, value
        else:
            operand = None
            if op in (2, 3, 18, 19, 28) or 21 <= op <= 26:
                operand = rom.byte(pos)
                if op in (18, 19):
                    end = max(end, pos + 1 + operand)
                pos += 1
            yield op, operand
            if op == 17 and pos > end:
                return


def _calls(rom, event, number):
    """Static native IDs with just the immediately preceding literal pushes."""
    args = []
    for op, value in _instructions(rom, event, number):
        if op == 0:
            args.append(value)
        else:
            if op == 2:
                yield value, tuple(args)
            args.clear()


def _flag_gate(rom, event, number):
    """Require a branch on a conjunction, not just nearby flag reads."""
    code = list(_instructions(rom, event, number))
    reads = [code[i - 1][1] for i, op in enumerate(code) if op == (2, 19) and i]
    require(reads and any(op == 19 for op, _ in code), "missing flag branch")
    branch = next(i for i, (op, _) in enumerate(code) if op == 19)
    terms = []
    for i, flag in enumerate(reads):
        terms.extend([(0, flag), (2, 19)])
        if i:
            terms.append((4, None))
    require(code[branch - len(terms):branch] == terms, "expected conjunction of flags")
    return reads


def _arguments(rom, event, step, native):
    return [args for call, args in _calls(rom, event, step) if call == native]


def _pickup_sources(rom):
    pickups = {}
    for area, a in enumerate(rom.records(legacy2.AREAS, 327, 56)):
        for ref in rom.indirect(a + 28, rom.byte(a + 6), 4):
            obj = rom.pointer(ref)
            item = rom.word(obj + 4)
            if item in (29, 30, 31, 33, 34, 35, 46, 47, 48, 49):
                require(item not in pickups and rom.pointer(obj + 16) == 0xFFE7, "ambiguous quest pickup")
                pickups[item] = dict(area=area, item=item, event=rom.pointer(obj + 20))
    return pickups


def _enemies(rom, index):
    return legacy2.room(rom, index, legacy2.AREAS + 56 * index)[2]


def _balls(rom, pickups):
    enemy, = _enemies(rom, 46)
    require(enemy["class"] == 44 and enemy["handler"] == "sequence", "missing forest encounter")
    fourth = dict(area=46, item=32, event=enemy["target"], enemy_class=44)
    require((32,) in _arguments(rom, fourth["event"], 1, 0x1A), "missing fourth scripted item")
    rows = []
    for index in range(1, 8):
        source = fourth if index == 4 else pickups.get(index + 28)
        require(source, "missing ball pickup")
        (flag,), = _arguments(rom, source["event"], 1, 0x1B)
        rows.append(dict(id=f"ball.{index}", flag=flag, **source))
    require(len({b["flag"] for b in rows}) == 7, "repeated pickup flag")
    for row in rows:
        reads = _flag_gate(rom, row["event"], 3)
        require(reads == [b["flag"] for b in rows], "pickup set differs")
    return rows


def _witness(rom, event, step, *expected):
    calls = list(_calls(rom, event, step))
    pos = 0
    for op in expected:
        require(op in calls[pos:], "missing Legacy II party or form instruction")
        pos = calls.index(op, pos) + 1
    return dict(event=event, step=step)


def _games(rom):
    # The incoming gate checks current fighter, threshold and a clear
    # completion bit together. The temporary switches are callback-local.
    area = legacy2.AREAS + 323 * 56
    obj, = rom.indirect(area + 24, rom.byte(area + 5), 4)
    gate = _level_condition(rom, rom.pointer(rom.pointer(obj)))
    require(gate == (4, 40, 195), "Games gate changed")
    placements = _enemies(rom, 324) + _enemies(rom, 325)
    require([p["class"] for p in placements] == [21, 22, 23, 26, 26, 26, 24, 25],
            "changed Games placements")
    require(all(p["handler"] == "sequence" for p in placements), "unresolved Games sequence")
    require(len(set(p["target"] for p in placements)) == 8, "merged Games callbacks")
    events_by_class = [p["target"] for p in placements]
    jumps = []
    for ordinal, step, next_slot in ((1, 21, 0), (2, 31, 1), (3, 1, 2), (4, 1, 3), (5, 1, 0)):
        source = _witness(rom, events_by_class[ordinal], step, (0x46, (next_slot,)))
        jumps.append(dict(enemy_class=placements[ordinal]["class"], next_slot=next_slot, **source))
    party = {
        "trunks_to_gohan": _witness(rom, 0x3B7ADC, 9, (0x5B, (3,)), (0x4F, (0,)), (0x46, (0,))),
        "piccolo_join": _witness(rom, 0x3C33F8, 4, (0x4F, (1,))),
        "vegeta_join": _witness(rom, 0x3CCAA4, 31, (0x4F, (2,)), (0x46, (2,))),
        "trunks_rejoin": _witness(rom, 0x3DF720, 18, (0x4F, (3,)), (0x46, (3,))),
        "goku_join": _witness(rom, 0x3DBDD4, 27, (0x4F, (4,)), (0x62, (4, 35)), (0x46, (4,))),
        "gohan_breakthrough": _witness(rom, events_by_class[5], 27, (0x49, (0, 58))),
        "goku_leave": _witness(rom, events_by_class[-1], 54, (0x5B, (4,))),
    }
    return dict(gate=dict(area=323, slot=gate[0], minimum=gate[1], clear_flag=gate[2]),
                party=party, switches=jumps, finale=events_by_class[-1])


def _bonus(rom, pickups, finale):
    # Trophy callbacks have a gap before entry 4. Read the checked step
    # by its explicit number, never stop at the first null slot.
    evidence = []
    flags = set()
    for item in (46, 47, 48, 49, None):
        source = pickups.get(item) if item else dict(area=325, item=None, event=finale)
        require(source, "missing bonus source")
        event = source["event"]
        check, join = (2, 4) if item else (50, 51)
        (flag,), = _arguments(rom, event, check, 0x1B)
        reads = _flag_gate(rom, event, check)
        require(len(set(reads)) == 4 and flag not in reads, "unknown bonus condition")
        _witness(rom, event, join, (0x4F, (5,)))
        evidence.append(dict(**source, flag=flag, checks=reads, check_step=check, join_step=join))
        flags.add(flag)
    require(flags == {195, 302, 303, 305, 306}, "bonus flag set changed")
    require(all(set(e["checks"]) == flags - {e["flag"]} for e in evidence), "inconsistent bonus paths")
    return dict(slot=5, classification="bonus", sources=evidence)


def reconcile(data, steps):
    """Read the supported ALFE revision selected by inventory.rom.read_image."""
    rom = data if isinstance(data, Image) else Image(data)
    ids = {s["id"] for s in steps}
    require(len(ids) == len(steps) and all(k.startswith("ii.") for k in ids), "bad second step IDs")
    rows = journal(rom, ids)
    pickups = _pickup_sources(rom)
    balls = _balls(rom, pickups)
    all_seven = {"all": [{"flag": b["flag"]} for b in balls]}
    require(rows[2]["condition_b"] == rows[3]["condition_a"] == all_seven, "seven-ball journal mismatch")
    games = _games(rom)
    bonus = _bonus(rom, pickups, games["finale"])
    mapped = []
    for s in steps:
        key = s["id"]
        links = [row["id"] for row in rows if key in row["links"]]
        classification = "adapted" if links else "outside_journal" if key[3:] in NON_JOURNAL else "review"
        if key.startswith("ii.ball."):
            source = next((b for b in balls if key == "ii." + b["id"]), None)
            require(source, "unexpected Dragon Ball step")
            links.append(source["id"])
            if source["area"] == s["room"]:
                classification = "source_area"
        mapped.append(dict(id=key, area=s["room"], after=s["after"], classification=classification,
                           links=links))
    return dict(steps=mapped, journal=rows, balls=balls, games=games, bonus=bonus,
                counts=dict(Counter(row["classification"] for row in mapped)),
                unknowns=[
                    "Topic links document adaptations. Original conditions are not executed by this report.",
                    "The two journal predicates are retained in table order. Menu display polarity is unverified.",
                    "Event call sites establish static dependencies. Timing and branch reachability need live tests.",
                    "The sixth slot has five bonus unlock witnesses. Its playable ending still needs verification.",
                ])
