"""Join the installed Legacy I tables, source dispatchers and private Windows observations.

Return structural records only. A related objective does not assert that every
source operation ran or that any particular NPC survived a scene.
"""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

from tools.inventory.rom import Image, require
from . import balance, first, r2_first, r3_dialogue as dialogue, r3_first_dispatch as dispatch, route, story_first


MEETINGS = {
    "i.tien": "q12", "i.chiaotzu": "q13", "i.yamcha": "q14", "i.puar": "q15",
    "i.solar": "q71", "i.river.warning": "q74",
}


# Number of unclaimed optional conversations before each Full route beat.
EARLY = {
    "i.landing": 0, "i.bridge.first": 3, "i.bridge.cross": 3, "i.rescue.girl": 5,
    "i.detour.cat": 5, "i.detour.pet": 5, "i.crater": 6, "i.raditz": 6, "i.yemma": 0, "i.revive": 0,
}


def _bl_targets(rom):
    """Check direct Thumb BL sites in the US low code region, not arbitrary data flow."""
    targets = {0x28C4: [0x6910, 0xB48A, 0xB4DE, 0xB6EE, 0xBDD0, 0xC2FE, 0xD1E0, 0xD204],
               0x51D0: [0x537A, 0x5824, 0x58BA, 0x61C0, 0xCC6C],
               0x536C: [0x4A5A, 0x4BF0, 0x55FC, 0x5A0A, 0x5A5C, 0x650C],
               0xC42E: [0x6238, 0xDCE4], 0x58D6: [0x2052, 0xCAD0, 0xCDFE], 0x5AE4: [0x4BC4],
               0x5478: [0x2958, 0x5228, 0x580E, 0x58A6, 0x5E1E]}
    actual = defaultdict(list)
    for at in range(0, 0x10800, 2):
        hi, lo = rom.half(at), rom.half(at + 2)
        if hi & 0xF800 != 0xF000 or lo & 0xF800 != 0xF800:
            continue
        dest = at + 4 + ((((hi & 2047) ^ 1024) - 1024) << 12) + (lo & 2047) * 2
        if dest in targets:
            actual[dest].append(at)
    require(actual == targets, "Legacy I dispatcher call sites changed")
    return {f"{k:x}": [f"{v:x}" for v in values] for k, values in actual.items()}


def _installed(rom, pack):
    payload = dialogue.encode(rom)
    groups = dialogue.validate(payload)
    index = dialogue.index_bytes(rom, groups)
    require(hashlib.sha1(index, usedforsecurity=False).hexdigest() == dialogue.INDEX_DIGEST,
            "Unexpected objective index")
    found = []
    for key, data in [("dialogue.json", payload), ("dialogue-index.json", index)]:
        file = pack / key
        found.append(file.exists())
        if found[-1]:
            require(file.read_bytes() == data, "Installed Legacy I dialogue changed")
    ending = pack / "dialogue-ending.json"
    expected = dialogue.ending_bytes(rom)
    if ending.exists():
        require(all(found) and ending.read_bytes() == expected, "Missing or inconsistent Legacy I dialogue set")
    return groups, json.loads(index), all(found), len(json.loads(expected)) if ending.exists() else 0


def ledger_routes(lines, steps):
    """Join active/completed receipts to the independent Progress deltas and save probes."""
    labels = {"full": "Full", "direct": "Main", "deferred": "Postgame"}
    known = {s["id"]: s for s in steps}
    plays = {"Full": {}, "Main": {}}
    snapshots = defaultdict(dict)
    progress = defaultdict(list)
    resumes = Counter()
    for line in lines:
        if line.startswith("Progress i."):
            _, key, phase, _, cash, xp = line.split(maxsplit=5)
            progress[key].append((phase, int(cash), json.loads(xp)[0]))
        elif line.startswith("R3 resume i."):
            m = re.fullmatch(r"R3 resume (i\.\S+) before after", line)
            require(m, "Invalid Legacy I resume evidence")
            resumes[m[1]] += 1
        elif line.startswith("R3 step "):
            frame = json.loads(line[8:])
            key, run = frame["id"], frame["route"]
            if not key.startswith("i."):
                continue
            require(key in known and (run in labels or run == "escape") and key not in snapshots[run],
                    "Unexpected Legacy I story visit")
            goal = known[key]
            before, after = frame["before"], frame["after"]
            prior, post = set(before["completed"]), set(after["completed"])
            require(len(prior) == len(before["completed"]) and len(post) == len(after["completed"])
                    and key in before["active"] and key not in after["active"] and key not in prior
                    and post == prior | {key} and (not goal["after"] or goal["after"] in prior)
                    and frame["room"] == goal["room"] and frame["icon"] == goal["icon"],
                    "Invalid Legacy I receipt or source objective")
            if snapshots[run]:
                prev = next(reversed(snapshots[run].values()))["after"]
                require(prev["completed"] == before["completed"] and prev["goku_xp"] == before["goku_xp"],
                        "Broken Legacy I journey")
            snapshots[run][key] = frame
            if run == "escape":
                continue
            label = labels[run]
            bucket = plays["Full" if label == "Full" else "Main"]
            require(key not in bucket, "Duplicate Legacy I reward")
            bucket[key] = dict(order=len(post), route=label, xp=after["goku_xp"] - before["goku_xp"])
    require(resumes == Counter(known.keys()) and set(progress) == known.keys()
            and all(set(p) == known.keys() for p in plays.values()), "Incomplete Legacy I story receipts")
    for key, values in progress.items():
        require([v[0] for v in values] == ["in", "out", "in", "out"], "Missing Legacy I reward boundaries")
        for n, label in enumerate(["Full", "Main"]):
            row = plays[label][key]
            run = "full" if n == 0 else "deferred" if row["route"] == "Postgame" else "direct"
            frame = snapshots[run][key]
            enter, leave = values[2*n:2*n+2]
            require((enter[2], leave[2]) == (frame["before"]["goku_xp"], frame["after"]["goku_xp"]),
                    "Legacy I reward differs from ledger")
            row["cash"] = leave[1] - enter[1]
    if "escape" in snapshots:
        validate_escape(snapshots["full"], snapshots["escape"])
    require(("escape" in snapshots) == any(line.startswith("R3 escape i.") for line in lines),
            "Legacy I escape and ledger disagree")
    return plays


def validate_escape(full, escape):
    route = ["i.spirit.east", "i.spirit.south", "i.spirit.west", "i.spirit.guide", "i.fruit"]
    require(list(escape) == route, "Incomplete Legacy I noncombat branch")
    fight = full["i.princess"]
    start = escape[route[0]]["before"]
    require("i.palace.escape" in start["events"] and "i.palace.escape" not in fight["after"]["events"]
            and start["goku_xp"] == fight["before"]["goku_xp"] == fight["after"]["goku_xp"] - 50
            and start["completed"] == fight["after"]["completed"],
            "Legacy I escape paid the fight reward")
    for phase, expected in (("before", 50), ("after", 0)):
        trained = escape["i.fruit"][phase]
        require("i.palace.escape" in trained["events"]
                and full["i.fruit"][phase]["goku_xp"] - trained["goku_xp"] == expected,
                "Legacy I alternate training diverged")


def campaign_lines(lines):
    """Build-Windows runs a separate standalone I playthrough before the two campaigns."""
    end = [i for i, line in enumerate(lines) if line == "test legacy_test::play_legacy_one ... ok"]
    require(len(end) <= 1 and not any(line.startswith("test result: FAILED") for line in lines),
            "Inconsistent Windows test run")
    if not end:
        return lines
    require(not any(line in {"test legacy_test::play_legacy_two ... ok", "test third_test::play_third ... ok"}
                    for line in lines[:end[0]]), "Unexpected Windows campaign order")
    return lines[end[0]+1:]


def _routes(lines, steps):
    if any(line.startswith("R3 step ") for line in lines):
        require(not any(line.startswith("test result: FAILED") for line in lines)
                and all(any(line.startswith(f"test {test} ... ok") for line in lines)
                        for test in ("legacy_test::play_legacy_two", "third_test::play_third")),
                "Use passing Windows Legacy II and III tests")
        return ledger_routes(campaign_lines(lines), steps)

    plays = {"Full": {}, "Main": {}}
    traces = balance.measurements(lines)
    for step in traces["progress"]:
        if not step["Objective"].startswith("i."):
            continue
        label = step["Route"]
        bucket = plays["Main" if label == "Postgame" else label]
        key = step["Objective"]
        require(key not in bucket, "Duplicate Legacy I objective")
        bucket[key] = dict(order=step["Step"], route=label,
                           xp=step["Goku XP after"] - step["Goku XP before"],
                           cash=step["Z after"] - step["Z before"])
    return plays


def dependencies(links, plays):
    """Compare the *last* receipt, including deliveries after earlier pickups."""
    result = []
    for link in links:
        runs = {}
        for route_id, steps in plays.items():
            require(link["step"] in steps and link["sources"] and all(k in steps for k in link["sources"]),
                    "Missing Legacy I dependency observation")
            order = steps[link["step"]]["order"]
            parent = max(link["sources"], key=lambda k: steps[k]["order"])
            last = steps[parent]["order"]
            require(last <= order, "Legacy I prerequisite finished after its reward")
            runs[route_id] = dict(parent=parent, last=last, target=order, merged=order == last)
        result.append(dict(**link, receipts=runs))
    return result


def _quests(rom, original, mounted, plays):
    bits = []
    for pos, (q, source) in enumerate(zip(original, mounted, strict=True)):
        record = rom.pointer(0x5439E0 + 4 * pos, 20)
        q["windows"] = {s: {label: trace[s] for label, trace in plays.items()} for s in q["steps"]}
        q["dependent_quests"] = [d["id"] for d in original if q["id"] in d["prerequisites"]]
        for field in ("tasks", "actions"):
            records = first._operations(rom, record, source, field == "tasks")
            for event, (idx, op, row, obj) in zip(q[field], records, strict=True):
                require(op == event["kind"] and event["id"] == f"{q['id']}.{field[:-1]}{idx:02}",
                        "Legacy I event order changed")
                event["args"] = row["args"]
                if field == "tasks":
                    bits.append(row["id"])
                    event["bit"] = row["id"]
                if op == "escort":
                    event["handoff"] = [rom.byte(obj + 8), rom.byte(obj + 9)]
                    event["return_set"] = rom.byte(obj + 10)
                elif op == "activate":
                    event["event"] = "defeat-start"
                elif op == "defeat":
                    event["event"] = "defeat-finish"
                elif op == "after_talk":
                    event["event"] = "conversation-finish"
    require(sorted(bits) == list(range(115)), "Duplicate or missing Legacy I task bit")
    return original


def _actors(areas, flags, quests, rows):
    tasks, changes, listeners = defaultdict(list), defaultdict(list), defaultdict(list)
    hostile = defaultdict(list)
    for q in quests:
        for t in q["tasks"]:
            if "actor" in t:
                tasks[t["room"], t["actor"]].append(t["id"])
            if t["kind"] == "after_talk":
                listeners[t["room"], t["conversation"], t["entry"]].append(t["id"])
        for a in q["actions"]:
            if a["kind"] in {"remove_actor", "change_actor"}:
                changes[tuple(a["args"][:2])].append(a["id"])
                # Keep the original importer tag ("leave") for pack identity.
                # 0x166B30 retains the actor and attaches a hostile template.
                if a["kind"] == "remove_actor":
                    a["effect"] = "become_hostile"
                    hostile[tuple(a["args"][:2])].append(a["id"])
    original = {key: links.split() for kind, key, _, _, links in rows if kind in {"npc", "enemy"}}
    actors = []
    for room, area in enumerate(areas):
        for i, actor in enumerate(area["actors"]):
            key = f"a{room:02}.actor{i:03}"
            cond, sprite = actor["condition"], actor["sprite"]
            enemy = actor["kind"] == 2
            require(cond in (0, 1, 2) and key in original, "Bad Legacy I actor record")
            watching = [] if enemy else listeners[room, actor["conversation"], actor["entry"]]
            actors.append(dict(id=key, room=room, at=actor["at"], sprite=sprite, enemy=enemy,
                               visibility=("always", "before", "after")[cond],
                               quest=f"q{flags[actor['flag']]:02}" if cond else None,
                               initial=None if enemy else [actor["conversation"], actor["entry"]],
                               tasks=tasks[room, sprite] + watching, changes=changes[room, sprite],
                               become_hostile=hostile[room, sprite],
                               anchors=original[key]))
    return actors


def branch(group, entry):
    """Reach one silent boundary. Its next byte is for another interaction."""
    start = entry
    pages = 0
    speakers = []
    while 0 <= entry < len(group):
        row = group[entry]
        if row["speaker"] == 255:
            require(0 <= row["next"] < len(group), "Legacy I replay entry out of range")
            return dict(start=start, boundary=entry, resume=row["next"], speakers=speakers, pages=pages)
        require(row["next"] == entry + 1 and row["pages"], "Broken Legacy I conversation")
        speakers.append(row["speaker"])
        pages += len(row["pages"])
        entry += 1
    require(False, "Missing Legacy I conversation boundary")


def conversation(group, callers, selectors, consumers):
    """Distinguish dispatch, selector writes, repeats and listeners."""
    pairs = [(row["speaker"], row["next"]) for row in group]
    starts = set(callers) | set(selectors)
    reached = story_first._trace(pairs, starts)
    direct = set()
    records = []
    for entry in sorted(starts | set(consumers)):
        span = branch(group, entry)
        if entry in callers:
            direct.update(range(entry, span["boundary"] + 1))
        records.append(dict(**span, callers=callers.get(entry, []), selectors=selectors.get(entry, []),
                            listeners=consumers.get(entry, [])))
    return dict(starts=records, direct=sorted(direct), indirect=sorted(reached - direct),
                untraced=sorted(set(range(len(group))) - reached))


def _conversations(rom, groups, original, quests, actors):
    refs = dialogue.callers(rom)
    kinds = {r["id"]: r["kind"] for q in quests for r in q["tasks"] + q["actions"]}
    placements = defaultdict(list)
    for actor in actors:
        placements[actor["sprite"]].append(actor["id"])
    result = []
    for i, (group, old) in enumerate(zip(groups, original, strict=True)):
        calls, selectors, listeners = [defaultdict(list) for _ in range(3)]
        for key, pairs in refs.items():
            # A scene action references its opcodes. Only count each talk opcode once.
            if kinds.get(key) in ("scene", "add_scene_zone"):
                continue
            target = {"set_entry": selectors, "after_talk": listeners}.get(kinds.get(key), calls)
            for g, e in pairs:
                if g == i:
                    target[e].append(key)
        trace = conversation(group, calls, selectors, listeners)
        missing = set(old["untraced"])
        require(missing.issuperset(trace["untraced"]), "Lost a Legacy I dialogue source")
        speakers = {r["speaker"] for r in group if r["speaker"] != 255}
        result.append(dict(id=old["id"], entries=len(group), **trace,
                           recovered=sorted(missing - set(trace["untraced"])),
                           speaking_sprites={str(k): placements[k] for k in sorted(speakers)},
                           boundaries=[dict(at=n, resume=r["next"]) for n, r in enumerate(group)
                                       if r["speaker"] == 255]))
    return result


def _scenes(rom, original):
    """Trace command families. Leave the less certain commands opaque."""
    actor_ops = {0xCA75: "actor-animation", 0xCB25: "actor-position", 0xCC03: "actor-dismissal",
                 0xDC0D: "actor-change", 0xDC49: "actor-animation", 0xDC8B: "actor-facing"}
    for i, scene in enumerate(original):
        slot = 0x15A778 + 8 * i
        events = []
        for j, link in enumerate(rom.indirect(slot + 4, rom.word(slot), 4)):
            obj = rom.pointer(link)
            op = rom.pointer(obj)
            event = dict(index=j, handler=f"{op:x}", kind="unclassified")
            if op == 0xCC61:
                event.update(kind="dialogue", group=rom.byte(obj + 4), entry=rom.byte(obj + 5))
            elif op in actor_ops:
                event.update(kind=actor_ops[op], sprite=rom.byte(obj + 4))
                if op in (0xCA75, 0xDC0D, 0xDC49, 0xDC8B):
                    event["value"] = rom.byte(obj + 5)
            elif op == 0xD9C5:
                event.update(kind="actor-pair", sprites=[rom.half(obj + j) for j in (4, 6)])
            elif op == 0xD26D:
                event.update(kind="audio-cue", cue=rom.word(obj + 4))
            elif op in (0xCAC9, 0xCDF5):
                # Both constructors pass an embedded 12-byte actor to 0x58d6.
                # A kind-1 actor reads its current global set on interaction.
                require(rom.byte(obj + 12) == 1, "Legacy I scene actor changed")
                event.update(kind="spawn-and-focus", sprite=rom.byte(obj + 8), group=rom.byte(obj + 13))
                if op == 0xCAC9:
                    event["at"] = [rom.half(obj + k) for k in (4, 6)]
                else:
                    event["relative_to"] = rom.word(obj + 16)
            elif op == 0xCD29:
                event.update(kind="palette-fade", counter=64)
            elif op == 0xCDAF:
                event.update(kind="palette-flash", counter=30)
            elif op == 0xCC75:
                event.update(kind="still", image=rom.byte(obj + 4))
            elif op == 0xCA69:
                # 0xcf92 dispatches the sequence through 0x494a. Validate
                # the FLI header, never extract or render scene frames.
                chain = rom.pointer(obj + 4, 12)
                fli = rom.pointer(chain + 4, 128)
                require(rom.pointer(chain) == 0xCF93 and rom.half(fli + 4) == 0xAF11
                        and rom.half(fli + 6) > 0 and rom.half(fli + 12) == 8,
                        "Unexpected Legacy I animation header")
                event.update(kind="movie", frames=rom.half(fli + 6))
            elif op == 0xE065:
                event.update(kind="display-setup")
            elif op == 0xE079:
                event.update(kind="music-cue", cue=rom.byte(obj + 4))
            elif op == 0xDF15:
                rom.text_ref(obj + 4)
                event.update(kind="standalone-message")
            events.append(event)
        require(len(events) == scene["operations"], "Missing Legacy I scene operation")
        scene.update(events=events, unclassified_operations=sum(e["kind"] == "unclassified" for e in events))
    return original


def pending(groups, conversations, scenes):
    """Distinguish scene-only candidates and repeated lines from proved selectors."""
    placed = defaultdict(list)
    for scene in scenes:
        for op in scene["events"]:
            if op["kind"] == "spawn-and-focus":
                placed[op["group"]].append(f"{scene['id']}.op{op['index']:02}")

    def signature(row):
        return row["speaker"], tuple(row["pages"])

    known = {signature(groups[g][i]) for g, c in enumerate(conversations)
             for i in c["direct"] + c["indirect"]}
    for g, (rows, c) in enumerate(zip(groups, conversations, strict=True)):
        unknown = set(c["untraced"])
        if not unknown:
            continue
        candidate = set()
        if g in placed:
            candidate = story_first._trace([(r["speaker"], r["next"]) for r in rows], [0])
        c["review"] = dict(scene_candidates=placed[g], possible_if_global_zero=sorted(candidate & unknown),
                           starts=[i for i in sorted(unknown) if not i or rows[i-1]["speaker"] == 255],
                           same_lines=[i for i in sorted(unknown) if rows[i]["speaker"] != 255
                                       and signature(rows[i]) in known])


def _pages(groups, pairs):
    return sum(branch(groups[g], e)["pages"] for g, e in pairs)


def runtime(lines, meetings, expected):
    """Require complete, exact records once a probe is enabled. Older logs get zero credit."""
    observed = Counter()
    shown = Counter()
    escaped = 0
    flares = {}
    access = {}
    flash = {"i.landing": False, "i.raditz": True, "i.restore": False, "i.frieza.first": True, "ii.spar": False}
    for line in lines:
        if line.startswith("R3 meeting"):
            m = re.fullmatch(r"R3 meeting (\S+) room (\d+) pages (\d+) xp (\d+) saved once", line)
            require(m and meetings.get(m[1]) == tuple(map(int, m.groups()[1:])),
                    "Incorrect Legacy I visit, pages or reward")
            observed[m[1]] += 1
        elif line.startswith("R3 dialogue i."):
            m = re.fullmatch(r"R3 dialogue (i\.\S+) (approach|complete) pages (\d+)", line)
            require(m and expected.get((m[1], m[2])) == int(m[3]), "Legacy I objective dialogue mismatch")
            shown[m[1], m[2]] += 1
        elif line.startswith("R3 early "):
            m = re.fullmatch(r"R3 early (i\.\S+) visits (\d+)", line)
            require(m and m[1] not in access and EARLY.get(m[1]) == int(m[2]), "Wrong early Legacy I visit count")
            access[m[1]] = int(m[2])
        elif line.startswith("R3 flare "):
            m = re.fullmatch(r"R3 flare (\S+) usable (true|false)", line)
            require(m and flash.get(m[1]) == (m[2] == "true"), "Legacy I skill lockout changed")
            flares[m[1]] = flash[m[1]]
        elif line.startswith("R3 escape i."):
            require(not escaped and line == "R3 escape i.princess xp 0 saved", "Incorrect Legacy I escape reward")
            escaped += 1
    require(not observed or observed == Counter(meetings.keys()),
            "Incomplete Legacy I visits")
    require(not shown or shown == Counter(expected.keys()), "Incomplete Legacy I objective dialogue")
    require(not flares or flares == flash, "Incomplete Legacy I skill observations")
    if access or any(line.startswith("R3 actors ") for line in lines):
        require(access == EARLY, "Incomplete early Legacy I visits")
    return dict(meetings=dict(observed), escapes=escaped, flares=flares, early=access,
                dialogue=[dict(id=k, phase=p, pages=expected[k, p], observations=n)
                          for (k, p), n in sorted(shown.items())])


def _escape(rom, pack, quests, areas):
    """Check the west route past sprite 91. This is geometry, not an input replay."""
    q26, q73 = quests[26], quests[73]
    require(q26["tasks"][0]["actor"] == 91 and q26["tasks"][0]["room"] == 11
            and q73["tasks"][0]["room"] == 11 and not q73["prerequisites"],
            "Different Legacy I Snake Way trigger")
    zone = q73["tasks"][0]["args"]
    left, top, right, bottom = zone["rect"]
    grid = first._load(pack / "maps/l1_11/collision.json")
    x, y = areas[11]["actors"][0]["at"]
    require(areas[11]["actors"][0]["sprite"] == 91 and x - 176 >= 64 and 848 <= y <= 952
            and left <= 176 < right and top <= 568 < bottom and zone["mode"] == 3,
            "Missing Legacy I alternate corridor")
    hops = [(952, 848), (832, 776), (760, 704), (688, 632), (616, 568)]
    for start, end in hops:
        r2_first.flight_strip(grid, (176, start), (176, end))
    ground = {952, 568}
    for a, b in zip(hops, hops[1:]):
        r2_first.flight_strip({**grid, "flight": grid["walk"]}, (176, a[1]), (176, b[0]))
        ground.update(range(b[0], a[1] + 1, 8))
    table = rom.pointer(0x1CA09C + 11 * 4)
    require([grid["width"], grid["height"]] == [rom.half(table + 4), rom.half(table + 6)],
            "Different Legacy I Snake Way dimensions")
    for row in range(568, 953, 8):
        offset = rom.pointer(table + (8 if row in ground else 12))
        for col in (22, 23):
            bit = row // 8 * grid["width"] + col
            require(rom.byte(offset + bit // 8) & (1 << (bit % 8)), "Blocked Legacy I alternate corridor")
        if row in ground:
            for hp in areas[11]["zones"]:
                l, t, r, b = hp["rect"]
                require("hp" not in hp or r <= 176 or l >= 192 or b <= row or t >= row + 8,
                        "Unsafe Legacy I alternate landing")
    return dict(x=176, hops=hops, separate_exit=q73["id"], max_air_strip=104)


def audit(image, content: Path, lines: list[str]):
    rom = image if isinstance(image, Image) else Image(image)
    pack = Path(content) / "legacy-one"
    steps = route.read_routes()["legacy1"]
    records = list(first.rows(rom, Path(content), steps))
    installed = first._load(pack / "objectives.json")
    areas = [first._load(pack / f"maps/l1_{i:02}/source.json") for i in range(42)]
    plays = _routes(lines, steps)
    source = story_first.reconcile(rom, steps)
    quests = _quests(rom, source["quests"], installed["quests"], plays)
    deps = dependencies(source["dependencies"], plays)
    groups, index, loaded, ending = _installed(rom, pack)
    actors = _actors(areas, installed["actor_flags"], quests, records)
    require(sum(a.get("effect") == "become_hostile" for q in quests for a in q["actions"]) == 12,
            "Legacy I hostile transitions differ")
    sets = _conversations(rom, groups, source["conversations"], quests, actors)
    scenes = _scenes(rom, source["scenes"])
    pending(groups, sets, scenes)
    targets = _bl_targets(rom)
    dispatch.removal(rom)
    search = {**dispatch.inventory(rom, targets), **dispatch.classify(sets, scenes)}
    escapes = _escape(rom, pack, quests, areas)

    visits = {}
    for key, qid in MEETINGS.items():
        q = quests[int(qid[1:])]
        task = q["tasks"][0]
        q["meeting"] = key
        require(len(q["tasks"]) == 1 and q["id"] == qid, "Legacy I field visit changed")
        award = sum(a["value"] for a in q["actions"] if a["kind"] == "award_xp")
        # Each optional meeting adds one native confirmation after the source pages.
        visits[key] = task["room"], _pages(groups, index[key]["approach"]) + 1, round(award / 70)
        if task["kind"] == "after_talk":
            matches = [a for a in actors if a["room"] == task["room"] and a["initial"] == task["args"]["talk"]]
            require(len(matches) == 1, "Ambiguous Legacy I field speaker")
            q["owner"] = matches[0]["id"]
        else:
            require(task["kind"] == "enter_zone", "Legacy I field visit lost trigger")
    expected = {(k, phase): _pages(groups, pairs) for k, phases in index.items()
                for phase, pairs in phases.items() if pairs and k not in MEETINGS}
    expected["i.frieza.final", "complete"] += ending
    proof = runtime(campaign_lines(lines), visits, expected)
    require(loaded or not (proof["meetings"] or proof["dialogue"]),
            "Windows dialogue evidence needs both installed sidecars")
    for qid, key in ((6, "i.detour.nest"), (26, "i.princess")):
        q = quests[qid]
        require(not q["dependent_quests"] and [a["kind"] for a in q["actions"]] == ["award_xp"],
                "Legacy I XP quest changed")
        award = q["actions"][0]["value"]
        q["scaled_award"] = award // 70
        q["xp_match"] = all(play["xp"] == q["scaled_award"] for play in q["windows"][key].values())
    require(plays["Main"]["i.detour.nest"]["route"] == "Postgame"
            and plays["Full"]["i.detour.nest"]["route"] == "Full",
            "Missing Legacy I deferred egg return")
    merged = {label: sum(row["receipts"][label]["merged"] for row in deps) for label in plays}
    require(len(set(merged.values())) == 1, "Different Legacy I merge counts")
    if any(line.startswith("R3 step ") for line in lines):
        require(quests[6]["xp_match"] and quests[26]["xp_match"], "Wrong Legacy I normalized XP")
        require(len(proof["meetings"]) == len(visits) and proof["escapes"] and proof["flares"]
                and len(proof["dialogue"]) == len(expected), "Missing Legacy I R3 probes")
    summary = dict(quests=len(quests), tasks=sum(len(q["tasks"]) for q in quests),
                   actions=sum(len(q["actions"]) for q in quests), dependencies=len(deps),
                   merged=merged["Full"], actors=len(actors), npcs=sum(not a["enemy"] for a in actors),
                   enemies=sum(a["enemy"] for a in actors), scenes=len(scenes),
                   scene_operations=sum(s["operations"] for s in scenes),
                   unclassified_operations=sum(s["unclassified_operations"] for s in scenes),
                   dialogue_sets=len(sets), entries=sum(s["entries"] for s in sets),
                   recovered_entries=sum(len(s["recovered"]) for s in sets),
                   candidate_entries=sum(len(s["review"]["possible_if_global_zero"]) for s in sets if "review" in s),
                   untraced_entries=sum(len(s["untraced"]) for s in sets),
                   indexed_objectives=len(index), meetings=len(proof["meetings"]), escapes=proof["escapes"],
                   dialogue_installed=loaded, ending_pages=ending,
                   xp_only_matches=sum(q.get("xp_match", False) for q in quests),
                   dialogue_phases=len(proof["dialogue"]), expected_phases=len(expected),
                   flare_checks=len(proof["flares"]), early_visits=len(proof["early"]))
    require((summary["quests"], summary["tasks"], summary["actions"], len(deps), summary["npcs"],
             summary["enemies"], summary["scene_operations"], summary["entries"]) ==
            (75, 115, 160, 24, 75, 208, 204, 988), "Incomplete Legacy I reconciliation")
    return dict(summary=summary, quests=quests, dependencies=deps, conversations=sets, scenes=scenes,
                actors=actors, windows=proof, dialogue_index=index, escape=escapes, dispatchers=targets, source_search=search,
                limits=[
                    "Source calls and possible re-entry selectors are static. Missing callers may exist elsewhere.",
                    "Scene command and actor links do not prove camera playback or visibility on all four visits.",
                    "A shared Windows confirmation does not independently exercise each source task and reward.",
                    "The west flight corridor tests geometry only. The Windows escape is a separate adaptation.",
                ])
