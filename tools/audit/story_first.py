"""Offline US Legacy I story comparison. Never export dialogue or script bytes.

An anchor proves the position used by the adaptation. The editorial links
below group related gameplay and deliberately make no claim of event parity.
"""
from collections import Counter, defaultdict

from tools.inventory import legacy1
from tools.inventory.rom import Image, require
from .first import _arguments


# Additional links beyond the position declared by the route. Grouped
# objectives deliberately share a quest. Actor locations can also point
# to a related quest without directly triggering it in the source.
RELATED = {
    "island.return": (0, 1, 2, 3),
    "bridge.cross": (8, 9, 10, 11),
    "rescue.home": (5,), "crater": (21,),
    "raditz": (22, 23), "yemma": (24,), "princess": (25, 26, 73),
    "spirit.guide": (30, 31, 32), "fruit": (33,), "summit": (34,),
    "kai": (35,), "bubbles": (36,), "gregory": (37,), "beam": (37,),
    "revive": (38, 39), "city.home": (41,), "city.north": (45,),
    "city.park": (46,), "city.last": (47, 48),
    "nappa": (49, 50, 72), "vegeta": (51, 52),
    "recoome": (56, 57), "burter": (58, 59), "jeice": (60, 61),
    "ginyu": (62, 63), "swap": (63,), "restore": (63,),
    "tank": (69, 70), "frieza.first": (64, 65), "frieza.second": (66,),
    "frieza.third": (67,), "rage": (67,), "frieza.final": (68,),
    "detour.nest": (6,), "detour.sail": (16,), "detour.sue": (18, 19),
    "detour.pet": (20,), "detour.lab": (42, 43, 44),
}
NOTES = {
    "island.return": "Three deliveries and the departure event share one confirmation.",
    "bridge.cross": "The source tests three placement slots before its reward.",
    "rescue.home": "The original crater exit also depends on the boat, bouquet and cat.",
    "detour.sue": "The boy receives the flowers. The subsequent entry change also requires the rescue.",
    "spirit.guide": "Three escort returns and a separate conversation precede the opening.",
    "gregory": "The source changes the player appearance during training.",
    "beam": "The source grants a move and changes area in the Gregory reward.",
    "vegeta": "The source changes the opponent before the final defeat.",
    "swap": "A separate guided interlude expands the source Ginyu resolution.",
    "restore": "The source uses one Ginyu defeat and a scene transition.",
    "rage": "Scene 20 supplies the turning point before the last fight.",
    "frieza.final": "The original end operation gives way to the Trilogy handoff.",
    "detour.lab": "Delivery depends on the rescue reward and the loose capsule.",
}
# These identify the intended source actors independently of the current
# authored anchors. The last two Frieza forms reuse an earlier position.
ACTORS = {"spirit.guide": 4, "city.north": 86, "city.park": 87, "city.last": 88, "detour.sue": 8}


def _conversation(rom, addr):
    """Eight-byte rows end at the first string. 255 marks a silent boundary."""
    first = rom.pointer(addr + 4)
    length, remainder = divmod(first - addr, 8)
    require(not remainder and 1 <= length <= 256, "Bad Legacy I conversation extent")
    rows = []
    for i, pos in enumerate(rom.records(addr, length, 8)):
        actor, nxt = rom.byte(pos), rom.byte(pos + 1)
        require(nxt < length and not rom.half(pos + 2), "Bad Legacy I continuation")
        if actor == 255:
            require(not rom.word(pos + 4), "Bad Legacy I dialogue boundary")
        else:
            require(actor < 109 and nxt == i + 1 and rom.pointer(pos + 4) >= first,
                    "Bad Legacy I dialogue row")
            rom.text_ref(pos + 4)
        rows.append((actor, nxt))
    return rows


def _trace(rows, references):
    """Follow next indices including replay targets until a repeat.

    The terminal byte describes a possible next entry, not evidence that
    another interaction will happen. Keep direct and inferred links separate.
    """
    seen = set()
    for start in references:
        require(0 <= start < len(rows), "Legacy I entry outside conversation")
        current = start
        while current not in seen:
            seen.add(current)
            current = rows[current][1]
    return seen


def _dialogue(rom, calls):
    for i, slot in enumerate(rom.records(0x15BF28, 80, 4)):
        rows = _conversation(rom, rom.pointer(slot, 8))
        starts = calls.get(i, {})
        seen = _trace(rows, starts)
        branches = []
        for pos, (actor, nxt) in enumerate(rows):
            if actor == 255:
                branches.append({"boundary": pos, "next": nxt, "referenced": pos in seen})
        yield dict(id=f"set{i:02}", entries=len(rows), spoken=len(rows) - len(branches),
                   calls=[dict(entry=e, speaker=rows[e][0] if rows[e][0] != 255 else None,
                               sources=starts[e]) for e in sorted(starts)],
                   branches=branches, untraced=sorted(set(range(len(rows))) - seen))


def _quests(rom, call, scenes):
    for q, slot in enumerate(rom.records(0x5439E0, 75, 4)):
        rec = rom.pointer(slot, 20)
        row = dict(id=f"q{q:02}", named=bool(rom.word(rec)), tasks=[], actions=[], prerequisites=[])
        if row["named"]:
            rom.text_ref(rec)
        for key, pos, kinds in (("tasks", rec + 4, legacy1.TASKS), ("actions", rec + 12, legacy1.ACTIONS)):
            for idx, link in enumerate(rom.indirect(pos + 4, rom.word(pos), 4)):
                obj = rom.pointer(link, 4)
                op = kinds.get(rom.pointer(obj) - 0x166000)
                require(op, "Unsupported Legacy I quest operation")
                args = _arguments(rom, obj, op)
                ident = f"q{q:02}.{key[:-1]}{idx:02}"
                event = {"id": ident, "kind": op}
                if key == "tasks":
                    event["room"] = rom.byte(obj + 5)
                    if op == "after_quest":
                        event["requires"] = f"q{args['quest']:02}"
                        row["prerequisites"].append(event["requires"])
                    if "talk" in args:
                        talk, entry, *alt = args["talk"]
                        event.update(conversation=talk, entry=entry)
                        call(talk, entry, ident)
                        if alt:
                            event["alternate"] = alt[0]
                            call(talk, alt[0], ident + ".alternate")
                    for field in ("actor", "follower", "item", "slot", "group"):
                        if field in args:
                            event[field] = args[field]
                elif op in ("talk", "set_entry"):
                    event.update(conversation=args[0], entry=args[1])
                    call(*args, ident)
                elif op in ("scene", "add_scene_zone"):
                    scene = args if op == "scene" else args["scene"]
                    require(scene < 22, "Bad Legacy I scene link")
                    scenes[scene].append(ident)
                    event["scene"] = scene
                elif op in ("learn", "award_xp", "give_item"):
                    event["value"] = args
                elif op == "change_actor":
                    event.update(room=args[0], actor=args[1], replacement=args[2])
                elif op in ("warp", "add_warp"):
                    event["destination"] = args[0] if op == "warp" else args["to"][0]
                row[key].append(event)
        yield row


def _scenes(rom, call, sources):
    for i, slot in enumerate(rom.records(0x15A778, 22, 8)):
        count = rom.word(slot)
        links = []
        for index, link in enumerate(rom.indirect(slot + 4, count, 4)):
            cmd = rom.pointer(link, 4)
            # The scene conversation operation carries the same byte pair
            # as a quest talk action. Leave other opcodes uninterpreted.
            if rom.pointer(cmd) == 0xCC61:
                group, entry = rom.byte(cmd + 4), rom.byte(cmd + 5)
                call(group, entry, f"scene{i:02}.op{index:02}")
                links.append(dict(index=index, conversation=group, entry=entry))
        yield dict(id=f"scene{i:02}", operations=count, quests=sources[i], calls=links,
                   unclassified_operations=count - len(links))


def _rooms(rom, call):
    actors = {}
    for room in range(42):
        content = rom.pointer(rom.pointer(0x1CA09C + 4 * room, 52) + 20, 44)
        for i, p in enumerate(rom.indirect(content + 12, rom.word(content + 8), 12)):
            npc = rom.byte(p + 8) != 2
            sprite, talk, entry = rom.byte(p + 4), rom.byte(p + 9), rom.byte(p + 10)
            actors[room, i] = sprite, talk if npc else None
            if npc:
                call(talk, entry, f"a{room:02}.actor{i:03}")
        for i, p in enumerate(rom.indirect(content + 28, rom.word(content + 24), 4)):
            obj = rom.pointer(p, 16)
            if legacy1.TRIGGERS.get(rom.pointer(obj)) == "event":
                call(rom.byte(obj + 13), rom.byte(obj + 14), f"a{room:02}.zone{i:03}")
    return actors


def _compare(step, actors, quests):
    ident, room, args = step["id"], step["room"], step["args"]
    short = ident.removeprefix("i.")
    note = NOTES.get(short, "")
    refs = set(RELATED.get(short, ()))
    links = []
    category = "adaptation"
    if step["anchor"] == "Task":
        q, index = args
        require(0 <= q < len(quests) and 0 <= index < len(quests[q]["tasks"]), "Missing Legacy I task")
        target = quests[q]["tasks"][index]
        require(target["room"] == room, "Legacy I task is in another room")
        refs.add(q)
        links.append(target["id"])
        category = "task-position"
    elif step["anchor"] == "Actor":
        require((room, args[0]) in actors, "Missing Legacy I actor")
        sprite, talk = actors[room, args[0]]
        links.append(f"a{room:02}.actor{args[0]:03}")
        if talk is not None:
            links.append(f"set{talk:02}")
        category = "actor-position"
        if short in ACTORS and sprite != ACTORS[short]:
            category = "actor-mismatch"
            note = f"Source actor {sprite}, expected {ACTORS[short]}."
    else:
        require(step["anchor"] == "Approach", "Unknown Legacy I story anchor")
        links.append(f"a{room:02}.spawn")
    if refs and category != "actor-mismatch" and short in RELATED:
        category = "grouped" if len(refs) > 1 else "adapted-quest"
    originals = [f"q{q:02}" for q in sorted(refs)]
    return dict(id=ident, path=step["path"], after=step["after"], room=room,
                classification=category, links=links + originals, quests=originals, note=note)


def _dependencies(quests, steps):
    """Compare explicit after_quest links to route-order ancestry.

    This cannot see extra runtime gates. A shared confirmation can also
    collapse a source dependency and its result into a single step.
    """
    prior = {}
    for row in steps:
        after = row["after"]
        require(not after or after in prior, "Missing Legacy I route predecessor")
        prior[row["id"]] = prior[after] | {after} if after else set()
    by_id = {q["id"]: set(q["steps"]) for q in quests}
    for q in quests:
        for target in q["steps"]:
            for need in q["prerequisites"]:
                matches = by_id[need]
                if matches & prior[target]:
                    status = "earlier-anchor"
                elif target in matches:
                    status = "same-confirmation"
                else:
                    status = "outside-predecessor-chain"
                yield dict(quest=q["id"], requires=need, step=target,
                           sources=sorted(matches), classification=status)


def reconcile(data: bytes | Image, steps: list[dict]) -> dict:
    """Compare route.read_routes()['legacy1'] to a verified local ALGE input."""
    rom = data if isinstance(data, Image) else Image(data)
    calls = defaultdict(lambda: defaultdict(list))
    sources = defaultdict(list)

    def call(group, entry, origin):
        require(0 <= group < 80, "Legacy I conversation outside index")
        calls[group][entry].append(origin)

    actors = _rooms(rom, call)
    quests = list(_quests(rom, call, sources))
    scenes = list(_scenes(rom, call, sources))
    dialogue = list(_dialogue(rom, calls))
    rows = [_compare(s, actors, quests) for s in steps]
    require(len({row["id"] for row in rows}) == len(rows), "Duplicate Legacy I objective")
    for q in quests:
        q["steps"] = [row["id"] for row in rows if q["id"] in row["quests"]]
        if q["steps"]:
            q["classification"] = "related"
        elif {action["kind"] for action in q["actions"]} == {"award_xp"}:
            q["classification"] = "unmapped-xp"
        else:
            q["classification"] = "unmapped"
    dependencies = list(_dependencies(quests, rows))
    for group in dialogue:
        group["classification"] = "referenced" if group["calls"] else "untraced"
    for scene in scenes:
        scene["classification"] = "quest-linked" if scene["quests"] else "external-or-untraced"
    summary = {
        "steps": len(rows), "classifications": dict(Counter(row["classification"] for row in rows)),
        "quests": len(quests), "named_quests": sum(q["named"] for q in quests),
        "tasks": sum(len(q["tasks"]) for q in quests), "actions": sum(len(q["actions"]) for q in quests),
        "related_quests": sum(bool(q["steps"]) for q in quests),
        "named_related": sum(q["named"] and bool(q["steps"]) for q in quests),
        "conversations": len(dialogue), "entries": sum(c["entries"] for c in dialogue),
        "spoken": sum(c["spoken"] for c in dialogue), "branches": sum(len(c["branches"]) for c in dialogue),
        "untraced_entries": sum(len(c["untraced"]) for c in dialogue),
        "scenes": len(scenes), "scene_operations": sum(s["operations"] for s in scenes),
        "scene_calls": sum(len(s["calls"]) for s in scenes),
        "dependencies": dict(Counter(ref["classification"] for ref in dependencies)),
    }
    unknowns = {
        "unmapped_quests": [q["id"] for q in quests if not q["steps"]],
        "untraced_sets": [c["id"] for c in dialogue if not c["calls"]],
        "unlinked_scenes": [s["id"] for s in scenes if not s["quests"]],
        "actor_mismatches": [row["id"] for row in rows if row["classification"] == "actor-mismatch"],
        "limits": [
            "Quest groupings are editorial. Task and actor references alone establish positions.",
            "A dialogue continuation is a possible next entry. Static references do not establish playback.",
            "Scene links include quest calls and conversation operations. Other commands are unclassified.",
            "Untraced records can have additional callers outside these tables.",
        ],
    }
    return dict(summary=summary, steps=rows, quests=quests, conversations=dialogue, scenes=scenes,
                dependencies=dependencies,
                unknowns=unknowns)
