"""Compare primary-only historical rows to the complete US scene selector tables."""
from collections import Counter
import json
import re
import struct

from tools.inventory.events import code_calls
from tools.inventory.legacy2 import AREAS, maps, scene_layouts
from tools.inventory.rom import require
from . import r2_layers, route, story_second
from .readiness_cases import ADAPTED, ALT, OPEN
from .readiness_layers import CITY, ISLANDS, Layers

LATE = {7, 8, 9, 11, 12, 13, 15, 19, 103}

# Destination, tested approach, current objective, original selector and
# campaign objective that retires the earlier route.
WINDOWS = {
    131: (67, "ii.gravity", 129, "ii.union"),
    135: (134, "ii.gravity", 129, "ii.union"),
    136: (135, "ii.gravity", 129, "ii.union"),
    164: (145, "ii.gravity", 77, "ii.gero"),
    245: (243, "ii.trail", 113, "ii.trail"),
    247: (246, "ii.trail", 113, "ii.trail"),
    248: (218, "ii.wake", 126, "ii.pod"),
    257: (258, "ii.blueprints", 140, "ii.blueprints"),
    272: (271, "ii.imperfect", 136, "ii.imperfect"),
    284: (285, "ii.imperfect", 136, "ii.imperfect"),
}

# Anchors inside the pinned source's scene/warp bytecode. Verify all five
# operands and the call type before associating a scene with an area.
SCRIPT = {
    2: (0x3B827B, 35), 3: (0x3BFBFF, 35), 5: (0x3B79E5, 39), 6: (0x3B6123, 39),
    21: (0x3BB6AD, 39), 53: (0x3BD811, 35), 69: (0x3F2F20, 36), 70: (0x3F2F54, 36),
    71: (0x3F328C, 36), 72: (0x3F3704, 36), 73: (0x3F3A14, 36), 74: (0x3F3D5C, 36),
    75: (0x3F3D90, 36), 76: (0x3F40C8, 36), 168: (0x3CCA31, 35),
    297: (0x3E496A, 39), 303: (0x3E6BBF, 38),
}


def scripted_scenes(image):
    for n, (site, native) in SCRIPT.items():
        code = list(story_second.instructions_at(image, site))
        area = AREAS + n * 56
        require(len(code) >= 6 and [op for op, _ in code[:5]] == [0] * 5 and code[5] == (2, native)
                and code[:3] == [(0, image.byte(area)), (0, image.byte(area + 1)), (0, 1)],
                f"unexpected scene reference to II area {n}")
    flight = AREAS + 176 * 56
    factories = Counter(image.pointer(image.pointer(p + 4))
                        for p in image.indirect(flight + 16, image.byte(flight + 3), 8))
    require(factories == {0x1A6B3: 14, 0xC2C3: 13}, "changed II flight controls")
    for n, step, setters in ((256, 7, [(138,)]), (257, 6, [(139,), (140,)])):
        first = image.pointer(AREAS + n * 56 + 16)
        event = image.pointer(first + 4)
        require(image.pointer(event) == 0xD7E1 and
                story_second._arguments(image, image.pointer(event + 16), step, 27) == setters,
                f"unexpected II basement flag setter in {n}")


def island_scripts(image):
    """Follow the last movement after the transfer, including offscreen takeoffs."""
    targets = {}
    starts = {}
    for n in {i for pair in ISLANDS for i in pair}:
        area = AREAS + n * 56
        for p in image.indirect(area + 16, image.byte(area + 3), 8):
            obj = image.pointer(p + 4)
            if image.pointer(obj) != 0xC2C3:
                continue
            code = list(story_second.instructions_at(image, image.pointer(obj + 16)))
            if [value for op, value in code if op == 2] != [46, 54, 38, 54]:
                continue
            require(image.word(p) == 0 and image.pointer(obj + 4) == 0xD839,
                    "unexpected II island flight prerequisite")
            dest = code[code.index((2, 54)) + 1:code.index((2, 38))]
            landing = code[code.index((2, 38)) + 1:]
            require(len(dest) in (5, 6) and dest[0] == (0, 12) and dest[1][0] == 0 and dest[2] == (0, 1)
                    and [op for op, _ in landing] == [0, 0, 0, 2, 17] and landing[0] == (0, 0),
                    "unexpected II island transfer")
            other = next((i for pair in ISLANDS for i in pair
                          if image.byte(AREAS + i * 56 + 1) == dest[1][1]), None)
            require(other is not None and (n, other) not in targets, "ambiguous II island flight")
            starts[n, other] = struct.unpack_from("<4h", image.data, obj + 8)
            targets[n, other] = [landing[1][1], landing[2][1]]
    require(set(targets) == set(ISLANDS) | {(b, a) for a, b in ISLANDS}, "missing II island flight")
    for (a, b), (u, v) in targets.items():
        x, y, r, d = starts[b, a]
        require(x <= u < r and y <= v < d, "II island landing misses return pad")
    return targets


def island_walks(targets, walks):
    for (a, b), point in targets.items():
        matches = [w for w in walks if (w["room"], w["destination"]) == (a + 102, b + 102)]
        require(len(matches) == 1 and all(abs(p - q) <= 1 for p, q in zip(point, matches[0]["arrival"])),
                f"missing II island landing {a} to {b}")


def basement(lines, pad):
    """The same legal pad and each previous arrival must account for the whole loop."""
    route_ids = (256, 255, 256, 257, 258, 257, 258, 255)
    visits = sum(s.startswith("Party ii.blueprints ") for s in lines)
    records = [s for s in lines if s.startswith("R2 basementII ")]
    require(visits > 0 and len(records) == 9 * visits
            and lines.count("R2 dreamII 8->14") == visits, "incomplete II route observations")
    runs = []
    for i in range(0, len(records), 9):
        require(records[i] == "R2 basementII before locked"
                and records[i + 8] == "R2 basementII after 258 259", "missing basement selector check")
        start, run = pad, []
        for j, (a, b) in enumerate(zip(route_ids, route_ids[1:]), 1):
            words = records[i + j].split()
            require(len(words) == 7 and words[2] == f"{a}->{b}" and all(x.isdecimal() for x in words[3:]),
                    "unexpected basement crossing")
            x, y, u, v = map(int, words[3:])
            require([x, y] == start and max(u, v) < 2048, "disconnected basement walk")
            start = [u, v]
            run.append(dict(room=a, destination=b, arrival=start))
        runs.append(run)
    return runs


def story_windows(lines, links):
    """Check the earned-state doorway walks and the original inbound conditions."""
    runs = {n: [] for n in WINDOWS}
    for line in lines:
        if not line.startswith("R2 windowII "):
            continue
        match = re.fullmatch(r"R2 windowII (\d+)->(\d+) (ii\.[\w.]+) "
                             r"start=\((\d+), (\d+)\) feet=\((\d+), (\d+)\)", line)
        require(match, "malformed II window test")
        a, b = int(match[1]), int(match[2])
        require(b in WINDOWS and (a, match[3]) == WINDOWS[b][:2], "unexpected II window test")
        x, y, u, v = map(int, match.groups()[3:])
        require((x, y) != (u, v) and max(x, y, u, v) < 2048, "invalid II window approach")
        runs[b].append(dict(room=a, objective=match[3], start=[x, y], feet=[u, v]))
    for n, (origin, when, flag, until) in WINDOWS.items():
        count = sum(s.startswith(f"Party {when} ") for s in lines)
        require(len(runs[n]) == count > 0 and any(s.startswith(f"Party {until} ") for s in lines),
                f"incomplete II window at {n}")
        require(any(row["mounted"] and (row["from"], row["to"]) == (origin, n) for row in links),
                "missing II branch")
        # 135 and 136 are both behind the same two guarded entrances.
        group = {135, 136} if n in (135, 136) else {n}
        entries = [row for row in links if row["mounted"] and row["to"] in group
                   and row["from"] not in group]
        require(entries and any(row["condition"] == (2 << 16 | flag) for row in entries)
                and all(row["condition"] == (2 << 16 | flag)
                        or (n == 272 and row["from"] == 289 and any(
                            v["to"] == 288 and v["after"] == until for v in row["additional"]))
                        for row in entries), f"unaccounted II postgame entrance to {n}")
    return runs


def story_rooms(lines, active):
    """Tie each logged guided room to its own objective on the measured routes."""
    src = (route.SOURCE / "second.rs").read_text(encoding="utf8")
    guided = [0, *(int(n) for n in re.findall(r'\((\d+),\s*"', route.table(src, "AREAS")))]
    require(len(set(guided)) == len(guided) == 60, "II campaign room IDs changed")
    visits = {n: set() for n in guided}
    goals = {r["id"]: r for r in active if r["game"] == "legacy2" and r["category"] == "objective"}
    for line in lines:
        m = re.match(r"step \d+ (ii\.[\w.]+) room (\d+) ", line)
        if not m:
            continue
        key, room = m[1], int(m[2])
        require(key in goals and 42 <= room < 102, "unknown guided II room")
        n = guided[room - 42]
        goal = goals[key]
        # A detour may leave a goal active. Only the matching visit counts.
        if f"(area {n})" not in goal["source"]:
            continue
        require(len(goal.get("visits", [])) == 2
                and {v["Route"] for v in goal["visits"]} in ({"Full", "Main"}, {"Full", "Postgame"}),
                f"mismatched II guided visit {key}")
        visits[n].add(key)
    require(all(visits.values()) and set.union(*visits.values()) == set(goals), "missing II guided visits")
    return guided, visits


def primary(image, content, lines, active, measured, travel, overridden):
    """Record exactly which proof applies to each primary area and layout."""
    scripted_scenes(image)
    island_walks(island_scripts(image), measured["walks"])
    windows = story_windows(lines, travel["second"])
    guided, visits = story_rooms(lines, active)
    report = r2_layers.audit(Layers(content), image, None, [])
    if not overridden:
        r2_layers.require_wrap(report)
    fields = {f["area"]: f for f in report["fields"]}
    require(set(fields) == set(range(327)) - {176}, "missing II field layer")
    connectors = {n for n, info in travel["rooms"].items() if "connector" in info["roles"]}
    require(len(connectors) == measured["connecting_rooms"] == 250 and connectors & set(guided) == {7}
            and (set(range(327)) - connectors - set(guided) - {176}) == set(SCRIPT),
            "II room usage changed")
    all_walks = Counter(w[key] for w in measured["walks"] for key in ("room", "destination"))
    pairs = {(w["room"], w["destination"]) for w in measured["walks"]}
    require({(112, 113), (113, 112)} <= pairs, "missing II stair round trip")
    require(set(all_walks) <= set(range(46, 102)) | {n + 102 for n in connectors},
            "walk references an unbound room")
    areas = {int(r["id"]): r for r in active if r["game"] == "legacy2" and r["category"] == "area"}
    maps_by_id = {r["id"]: r for r in active if r["game"] == "legacy2" and r["category"] == "map"}
    counts = Counter()
    for n, area in areas.items():
        key = f"{scene_layouts(image, AREAS + n * 56)[0]:06x}"
        require(key in maps_by_id and f"layout={key}" in area["source"]
                and maps_by_id[key]["source"] == f"areas=[{n}]", "wrong II primary scene")
        proof = dict(area=n, header=key)
        status = ADAPTED
        if n == 176:
            kind = "flight"
            evidence = ("The source has 14 flight objects and 13 script controls. The campaign uses Flight. "
                        "The Windows check returned to a save pad from every temporary room.")
        elif n in SCRIPT:
            require(not any(n in (row["from"], row["to"]) for row in travel["second"]),
                    "script scene unexpectedly has a door")
            kind, status = "script", ALT
            proof["call"] = SCRIPT[n][1]
            evidence = (f"Source scene call {SCRIPT[n][1]} targets this layout. No walking edge or guided room. "
                        "The map is installed. Campaign script dispatch and actor behavior remain separate checks.")
        elif n in visits:
            kind = "guided"
            proof.update(room=42 + guided.index(n), goals=sorted(visits[n]))
            evidence = f"Windows room {proof['room']} and measured objectives {', '.join(proof['goals'])}."
        else:
            room = n + 102
            proof.update(room=room, contacts=all_walks[room])
            if all_walks[room]:
                kind = "walked"
                evidence = f"Windows walks used temporary room {room} as an origin or destination."
            else:
                require(n in windows, f"no II field walk or story branch for area {n}")
                kind = "story_window"
                origin, goal, flag, until = WINDOWS[n]
                proof.update(runs=windows[n], before=until, selector=flag)
                evidence = (f"Walked the last approach from {origin} during {goal} on cloned story states. "
                            f"Checked arrival and the return marker. The branch retires after {until}. "
                            "A separate staged check used Flight to return to a save pad.")
        if "room" in proof:
            proof["first_visits"] = {
                name: campaign["maps"]["first"][proof["room"]]
                for name, campaign in measured["first_visits"].items()
            }
            if n == 7:
                proof["present_street"] = {
                    name: campaign["maps"]["first"][109]
                    for name, campaign in measured["first_visits"].items()
                }
            evidence += " Full and Main area arrivals are recorded under first_visits."
            if n == 103:
                evidence += " Full visits the primary map. Main first reaches the later map after the credits."
        proof["kind"] = kind
        if n != 176:
            field = fields[n]
            proof["size"] = field["size"]
            if field["map_matches"] and not field["edited"] and not field["reimport"]:
                evidence += " Installed layers and collision bounds checked against the primary layout."
            else:
                status = OPEN
                evidence += " Recheck the edited or outdated primary field."
        for row in (area, maps_by_id[key]):
            row.update(status=OPEN if overridden else status, field_proof=proof, evidence=evidence,
                       state=f"area {n} / primary scene / {kind}")
            if kind in ("flight", "script"):
                row.update(trace="Trace the source scene call and compare the campaign event or Flight response.")
        counts[kind] += 1
    require(sum(counts.values()) == 327 and counts["story_window"] == len(windows),
            "incomplete II primary coverage")
    return dict(counts)


def direct(image, header):
    return [image.pointer(slot, 24) for slot in image.indirect(header + 72, image.word(header + 68), 4)]


def inspect(image):
    areas = list(image.records(AREAS, 327, 56))
    zones = {(image.byte(a), image.byte(a + 1)): n for n, a in enumerate(areas)}
    scenes = [scene_layouts(image, area) for area in areas]
    headers = [h for slots in scenes for h in slots]
    require(len(headers) == len(set(headers)) == 336 and set(headers) == maps(image),
            "II scene table does not cover every map exactly once")
    variants = {n: f"{slots[1]:06x}" for n, slots in enumerate(scenes) if len(slots) == 2}
    require(set(variants) == LATE, "unexpected II secondary scene")
    selectors = {image.pointer(areas[n] + 40) for n in variants}
    require(len(selectors) == 1, "II scene selectors diverged")
    selector = next(iter(selectors))
    require(code_calls(image, selector) == {0x13: 1} and image.byte(selector + 1) == 68
            and (image.byte(selector + 7), image.byte(selector + 10)) == (2, 1),
            "unexpected II scene selection predicate")
    # The area 7 training event tests flags 66 and 68. Its eighth step sets 68.
    objects = [list(image.indirect(a + 16, image.byte(a + 3), 8)) for a in areas]
    require(len(objects[7]) > 11, "missing II training event")
    pair = objects[7][11]
    predicate, event = image.pointer(pair), image.pointer(pair + 4)
    require(code_calls(image, predicate) == {0x13: 1, 0x14: 1}
            and (image.byte(predicate + 1), image.byte(predicate + 5)) == (66, 68)
            and image.pointer(event) == 0xD7E1
            and story_second._arguments(image, image.pointer(event + 16), 8, 27) == [(68,)],
            "II training flag handoff changed")

    def destination(obj):
        return zones.get((image.byte(obj + 17), image.byte(obj + 18)))

    def signature(obj):
        return image.data[obj:obj + 24]

    first = [direct(image, slots[0]) for slots in scenes]
    second = {n: direct(image, scenes[n][1]) for n in variants}
    require(sum(map(len, first)) == 586 and sum(map(len, second.values())) == 20,
            "II direct exit count changed")
    added = set()
    for n, rows in second.items():
        remaining = Counter(map(signature, rows))
        remaining.subtract(map(signature, first[n]))
        require(all(value >= 0 for value in remaining.values()), "late map lost a primary exit")
        for obj in rows:
            if remaining[signature(obj)]:
                require(n == 7 and image.pointer(obj) == 0xC233 and image.pointer(obj + 4) == 0xD8AF,
                        "unexpected alternate door")
                added.add((destination(obj), struct.unpack_from("<4h", image.data, obj + 8),
                           struct.unpack_from("<2h", image.data, obj + 20)))
    require(added == {(8, (1000, 136, 1009, 257), (0, 404)), (16, (240, 448, 257, 473), (112, 172))},
            "unexpected II late exits")

    # The native condition dispatcher accepts zero. Restrict the adaptation
    # to the checked door factories, matching script bounds and return exits.
    confirmed = []
    for n, pairs in enumerate(objects):
        for i, pair in enumerate(pairs):
            obj = image.pointer(pair + 4)
            if (image.word(pair) or image.pointer(obj) not in (0xC233, 0xD9C3)
                    or image.pointer(obj + 4) != 0xD8AF):
                continue
            dest = destination(obj)
            if (n, dest) == (103, 102):
                require(all(list(map(signature, records)).count(signature(obj)) == 1
                            for records in (first[103], second[103])), "II duplicate exit mismatch")
            else:
                require((n, dest) in CITY and i + 1 < len(pairs), "unknown II zero condition")
                x, y, height = CITY[n, dest]
                script = image.pointer(pairs[i + 1] + 4)
                require(image.pointer(obj) == 0xC233
                        and struct.unpack_from("<4h", image.data, obj + 8) == (x, y, x + 9, y + 29)
                        and struct.unpack_from("<2h", image.data, obj + 20) == (112, height)
                        and image.pointer(script) == 0xC2C3 and image.pointer(script + 4) == 0x1087B
                        and struct.unpack_from("<4h", image.data, script + 8) == (x - 15, y - 7, x + 24, y + 36)
                        and code_calls(image, image.pointer(script + 16)) == {0x1E: 1, 0x2E: 1}
                        and any(destination(o) == n and struct.unpack_from("<2h", image.data, o + 20)
                                == (x + 4, y + 28) for o in first[dest]), "unmatched II city entrance")
            confirmed.append((n, dest))
    require(Counter(confirmed) == Counter([*CITY, (103, 102)]), "missing II zero condition")
    return variants


def observations(lines, walks):
    events = Counter(line for line in lines if line.startswith("R2 layoutsII "))
    visits = events["R2 layoutsII ii.training.end 9"]
    require(visits > 0 and events == {"R2 layoutsII ii.training.end 9": visits,
                                      "R2 layoutsII ii.south 9": visits}, "missing II layout change")
    pairs = Counter((w["room"], w["destination"]) for w in walks)
    for u, v in CITY:
        a, b = (51 if u == 64 else 170), v + 102
        require(pairs[a, b] == pairs[b, a] == 1, "missing II city round trip")
    require(pairs[109, 110] == 2 and pairs[109, 118] == pairs[118, 109] == 1
            and pairs[205, 204] == pairs[205, 206] == pairs[206, 205] == 1,
            "missing II late passage or duplicate threshold")
    require(any(w["room"] == 206 and w["destination"] == 205 and w["arrival"][1] == 824
                for w in walks), "missing II late southern arrival")
    return visits


def follow_up(lines, walks, links):
    """Match the original 32 follow-ups to the installed graph and the run."""
    original = (0, 22, 120, 127, 147, 148, 149, *range(168, 176), 177, 178, 180,
                *range(181, 188), 192, 220, 308, 309, 310, 359, 360)
    # The other rooms involved in these follow-ups are all connecting fields.
    guided = {54: 50, 64: 51, 141: 63, 145: 64}
    pairs = Counter((w["room"], w["destination"]) for w in walks)
    require(len(links) == 655 and {i for i, row in enumerate(links) if not row["mounted"]} == {0, 220},
            "unexpected Legacy II omission")
    require(links[0]["reason"] == "timeline restricted"
            and (links[0]["from"], links[0]["to"]) == (1, 19)
            and all(any(line.startswith(f"Party {goal} ") for line in lines)
                    for goal in ("ii.pepper", "ii.future.18")), "missing future timeline guard")
    require(links[220]["duplicate_of"] == "travel.218" and links[218]["mounted"],
            "unmatched II duplicate")
    walked = []
    for i in original:
        row = links[i]
        if row["mounted"]:
            a, b = (guided.get(n, n + 102) for n in (row["from"], row["to"]))
            require(pairs[a, b] == 1, f"missing or repeated walk for {row['id']}")
            walked.append(row["id"])
    require(len(walked) == 30, "incomplete Legacy II follow-up")
    return dict(walked=walked, guarded=links[0]["id"], duplicate=links[220]["id"])


def integrate(image, content, run, active, measured, custom, travel):
    variants = inspect(image)
    require(sorted(variants.values()) == measured["layouts"]["secondary_candidates"],
            "historical II map IDs disagree with scene slots")
    lines = run.read_text(encoding="utf-8-sig").splitlines()
    visits = observations(lines, measured["walks"])
    checked = follow_up(lines, measured["walks"], travel["second"])
    rows = {row["id"]: row for row in active if row["game"] == "legacy2" and row["category"] == "map"}
    overridden = bool(set(custom) & {"legacy-two-overrides", "legacy-travel-overrides"})
    coverage = primary(image, content, lines, active, measured, travel, overridden)
    basement_walks = basement(lines, measured["pads"][78])
    for n, key in variants.items():
        name = f"l2_{n:03}"
        base = content / "legacy-two" / "maps" / name
        late = content / "legacy-travel" / "maps" / (name + "_late")
        for path in (base, late):
            meta = json.loads((path / "source.json").read_bytes())
            require(meta["game"] == 2 and meta["index"] == n, "incorrect II variant identity")
        require((base / "tiles.png").read_bytes() != (late / "tiles.png").read_bytes()
                and json.loads((base / "map.json").read_bytes())["layers"]
                != json.loads((late / "map.json").read_bytes())["layers"], "II variant repeats primary art")
        old, new = (json.loads((p / "collision.json").read_bytes()) for p in (base, late))
        require(all((new[k] != old[k]) == (n == 103) for k in ("walk", "shot")),
                "II variant collision mismatch")
        row = rows[key]
        row.update(status=OPEN if overridden else ADAPTED, variant=name + "_late",
                   first_visits={label: run["maps"]["layout_visits"][name + "_late"]
                                 for label, run in measured["first_visits"].items()},
                   source=f"area {n}, scene slot 2, predicate flag 68", state="after ii.training.end",
                   evidence=f"Checked both source slots and both loaded maps for area {n}. "
                            "The private walk and shot masks change only in area 103.",
                   trace=f"Compare {name} before the time skip to {name}_late at ii.south.")
    return dict(secondary=variants, primary=coverage, linked=336, unlinked=0, visits=visits, flag=68,
                alternate_direct=20, additional_doors=2, city_round_trips=7, duplicate_edges=1,
                collision_changes=[103], follow_up=checked, basement_walks=basement_walks)
