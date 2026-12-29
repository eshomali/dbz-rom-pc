"""Join Legacy I live movement evidence to the source keys, never the historical rows."""
import base64
from collections import Counter, defaultdict

from tools.inventory.rom import Invalid, require
from .readiness_cases import ADAPTED, ALT, OPEN, PLAY, UNUSED
from .readiness_layers import Layers, first
from .r2_readings import validate as field_pages


def destinations(bindings):
    """Reconstruct the per-room order used by the native travel network."""
    links = defaultdict(list)
    for key, edge in bindings.items():
        room, kind = edge["room"], edge["kind"]
        if kind == "zone":
            links[room].append((key, edge["to"][0]))
        elif kind == "warp":
            links[room].append((key, edge["args"][0]))
        elif kind == "exit":
            links[room].append((key, edge["args"]["to"][0]))
        elif kind == "hop":
            links[room].extend([(key + ".out", room), (key + ".back", room)])
        else:
            require(kind in ("open", "inverted"), f"Unknown Legacy I binding {key}")
    return {(room, i): pair for room, edges in links.items() for i, pair in enumerate(edges)}


def walks(lines, expected, rooms):
    pads, crossed, traces = {}, set(), {}
    reached = defaultdict(set)

    def in_grid(x, y):
        return 0 <= x <= 2048 - 16 and 0 <= y <= 2048 - 8

    for text in lines:
        if not text.startswith(("R2 padI ", "R2 walkI ")):
            continue
        try:
            values = list(map(int, text.split()[2:]))
        except ValueError as exc:
            raise Invalid("Malformed Legacy I walk record") from exc
        if text.startswith("R2 padI "):
            require(len(values) == 3, "Malformed Legacy I pad")
            room, x, y = values
            require(room in rooms and room not in pads, f"Invalid Legacy I pad {room}")
            require(in_grid(x, y), f"Invalid pad position in {room}")
            pads[room] = (x, y)
            reached[room].add((x, y))
            continue
        require(len(values) == 12, "Malformed Legacy I walk")
        room, i, x, y, tx, ty, target, u, v, facing, leader, form = values
        require((room, i) in expected and (room, i) not in crossed, f"Invalid exit {room}/{i}")
        key, destination = expected[room, i]
        require(target == destination and target in rooms, f"Wrong destination for {key}")
        require(in_grid(tx, ty) and in_grid(u, v), f"Out-of-bounds walk for {key}")
        require(room in pads and (x, y) in reached[room], f"Unverified approach for {key}")
        traces[key] = dict(room=room, start=[x, y], trigger=[tx, ty], destination=target,
                           arrival=[u, v], facing=facing, leader=leader, form=form)
        reached[target].add((u, v))
        crossed.add((room, i))
    require(set(pads) == set(rooms) and crossed == set(expected), "Incomplete Legacy I walks")
    return pads, traces


def inspections(lines):
    result = {}
    for line in lines:
        if not line.startswith("R2 noteI "):
            continue
        fields = line.split()[2:]
        require(len(fields) == 7 and all(s.isdecimal() for s in fields), "Malformed Legacy I reading")
        room, zone, x, y, pages, rows, imported = map(int, fields)
        key = f"a{room:02}.zone{zone:03}"
        require(key not in result and room < 42 and x <= 2032 and y <= 2040
                and pages >= rows > 0 and imported in (0, 1), f"Invalid Legacy I reading {key}")
        result[key] = dict(feet=[x, y], pages=pages, rows=rows, imported=bool(imported))
    return result


def check_reading(key, z, sample, story, payload=None):
    """The first silent boundary ends this call, even with a forward continuation."""
    x, y, right, bottom = z["rect"]
    u, v = sample["feet"]
    require(x <= u and u+16 <= right and y <= v and v+8 <= bottom, f"Reading outside field call {key}")
    require(z["mode"] in (1, 3) or z["mode"] == 2 and key == "a31.zone004" and (u, v) == (680, 200),
            f"Unexpected field movement mode {key}")
    require(sample["imported"] == (payload is not None), f"Field pack changed for {key}")
    if payload is not None:
        require(payload["source"] == z and sample["rows"] == payload["rows"]
                and sample["pages"] == len(payload["pages"]), f"Incorrect page binding {key}")
    if "talk" not in z:
        require(z.get("message") is True and sample["rows"] == 1, f"Unexpected notice {key}")
        return dict(callback="message") if payload else None
    conversation, entry = z["talk"]
    if story is None:
        return None
    script = next((s for s in story["conversations"] if s["id"] == f"set{conversation:02}"), None)
    require(script and any(r["entry"] == entry and key in r["sources"] for r in script["calls"]),
            f"Missing field reference {key}")
    branch = next((b for b in script["branches"] if b["boundary"] >= entry), None)
    require(branch and branch["boundary"] - entry == sample["rows"], f"Incorrect field continuation {key}")
    require(not any(t["kind"] == "after_talk" and (t["conversation"], t["entry"]) == (conversation, entry)
                    for q in story["quests"] for t in q["tasks"]), f"Review quest dependency {key}")
    return dict(conversation=conversation, entry=entry,
                boundary=branch["boundary"], continuation=branch["next"])


def field_rows(lines):
    """Retain the full source geometry even for rows with no legal contact."""
    records = {}
    for line in lines:
        if not line.startswith(("R2 hpI ", "R2 smashI ")):
            continue
        hp = line.startswith("R2 hpI ")
        try:
            parts = list(map(int, line.split()[2:]))
        except ValueError as exc:
            raise Invalid("Malformed Legacy I terrain result") from exc
        require(len(parts) == (11 if hp else 7), "Wrong terrain field count")
        room, index, value, *data = parts
        require(room in range(42) and index >= 0, "Invalid Legacy I terrain index")
        key = f"a{room:02}.{'zone' if hp else 'object'}{index:03}"
        require(key not in records, f"Duplicate terrain record {key}")

        def position(pair):
            if pair == [-1, -1]:
                return None
            require(0 <= pair[0] <= 2032 and 0 <= pair[1] <= 2040, f"Invalid terrain feet {key}")
            return pair

        if hp:
            x, y, r, b = data[:4]
            active, safe = position(data[4:6]), position(data[6:])
            require(value < 0 or safe is None, f"Protected recovery row {key}")
            for pos in (active, safe):
                if pos:
                    require(x <= pos[0] + 8 < r and y <= pos[1] + 4 < b, f"Outside health patch {key}")
            require(not active or active != safe, f"Ambiguous health contact {key}")
            records[key] = dict(hp=value, rect=data[:4], active=active, protected=safe)
        else:
            at, strike = data[:2], position(data[2:])
            if strike:
                require(max(abs(at[0] - strike[0]), abs(at[1] + 4 - strike[1])) <= 22,
                        f"Outside strike range {key}")
            records[key] = dict(kind=value, at=at, strike=strike)
    return records


def check_terrain(records, key, source, prior=()):
    require(key in records, f"Missing terrain result {key}")
    row = records[key]
    for field in (("hp", "rect") if "hp" in source else ("kind", "at")):
        require(row.get(field) == source[field], f"Terrain source mismatch {key}")
    if row.get("active"):
        x, y = row["active"]
        for previous in prior:
            if "hp" in previous:
                left, top, right, bottom = previous["rect"]
                require(not (left <= x + 8 < right and top <= y + 4 < bottom),
                        f"Earlier health patch would intercept {key}")
    return row


def flight_strip(grid, a, b):
    """Test the full 16 x 8 swept footprint, including both landings."""
    width, height = grid["width"], grid["height"]
    require(0 < width <= 256 and 0 < height <= 256, "Bad Legacy I flight dimensions")
    tiles = bytearray()
    count = shift = value = 0
    for byte in base64.b64decode(grid["flight"], validate=True):
        count |= (byte & 127) << shift
        require(shift <= 14 and count <= width * height - len(tiles), "Invalid Legacy I flight run")
        if byte & 128:
            shift += 7
        else:
            tiles.extend(bytes([value]) * count)
            value ^= 1
            count = shift = 0
    require(len(tiles) == width * height and not shift, "Incomplete Legacy I flight mask")
    x, r = sorted((a[0], b[0]))
    y, bottom = sorted((a[1], b[1]))
    require((x == r) != (y == bottom) and min(x, y) >= 0
            and r + 16 <= width * 8 and bottom + 8 <= height * 8, "Invalid flight endpoints")
    require(all(tiles[row * width + col] for row in range(y // 8, (bottom + 7) // 8 + 1)
                for col in range(x // 8, (r + 15) // 8 + 1)), "Flight crosses a blocked tile")


def contact_paths(lines, pads, walks, terrain, notes):
    """Bind every live connectivity result to a walked origin and replayed contact."""
    starts = {room: {tuple(p)} for room, p in pads.items()}
    for walk in walks.values():
        starts[walk["destination"]].add(tuple(walk["arrival"]))
    expected = {("read", key): r["feet"] for key, r in notes.items()}
    for key, row in terrain.items():
        for kind, field in (("strike", "strike"), ("hp", "active"), ("safe", "protected")):
            if row.get(field):
                expected[kind, key] = row[field]
    totals = Counter()
    for line in lines:
        if not line.startswith("R2 reachI "):
            continue
        fields = line.split()[2:]
        require(len(fields) == 8 and all(v.isdecimal() for v in fields[1:]),
                "Invalid Legacy I contact route")
        kind = fields[0]
        room, index, x, y, u, v, steps = map(int, fields[1:])
        name = f"a{room:02}.{'object' if kind == 'strike' else 'zone'}{index:03}"
        require(expected.pop((kind, name), None) == [u, v], f"Wrong or duplicate {kind} contact {name}")
        require((x, y) in starts.get(room, ()), f"Unverified field origin {name}")
        distance = abs(u // 8 - x // 8) + abs(v // 8 - y // 8)
        require(distance <= steps < 65536 and (steps - distance) % 2 == 0,
                f"Impossible cardinal route {name}")
        source = notes[name] if kind == "read" else terrain[name]
        source.setdefault("routes", {})[kind] = dict(anchor=[x, y], tile_steps=steps)
        totals[kind] += 1
    require(not expected, "Missing field reachability evidence")
    return totals


def integrate(rows, content, lines, story=None):
    layers = Layers(content)
    links = first(layers)
    expected = destinations(links)
    require(len(expected) == 143 and "q33.action01" in links, "Legacy I travel binding drift")
    require("R2 Legacy I: 42 pads, 143/143 walked, missing {}" in lines and
            "R2 Legacy I: 112 obstacles, break and reload, six health contacts twice" in lines and
            [x for x in lines if x.startswith("R2 riverbankI ")] == ["R2 riverbankI 3 5 7 17"],
            "Incomplete Legacy I probe")
    pads, traces = walks(lines, expected, range(42))
    notes = inspections(lines)
    terrain = field_rows(lines)
    require(len(terrain) == 320, "Expected all 320 Legacy I terrain results")
    file = content / "legacy-one" / "field-notes.json"
    payloads = field_pages(file.read_bytes()) if file.is_file() else {}
    connected = contact_paths(lines, pads, traces, terrain, notes)
    if not layers.edits:
        require(connected == dict(strike=112, hp=204, safe=8, read=59),
                f"Unreached Legacy I interactions {connected}")
    source_checked = 0
    current = {(r["category"], r["id"]): r for r in rows if r["game"] == "legacy1"}
    counts = Counter()
    custom = bool(layers.edits)

    def record(kind, key, status, evidence, **fields):
        require((kind, key) in current, f"Missing Legacy I source {kind} {key}")
        if custom:
            status, evidence = OPEN, "Custom stack. Recheck source correspondence. " + evidence
        current[kind, key].update(status=status, evidence=evidence, owner="R2", **fields)
        counts[kind] += 1

    for key, binding in links.items():
        kind = binding["kind"]
        if kind == "hop":
            room = binding["room"]
            grid, _ = layers.lab("legacy-one", f"maps/l1_{room:02}/collision.json")
            a, b = binding["ends"]
            flight_strip(grid, a, b)
            if room == 5:
                require(traces[key + ".out"]["start"] == list(pads[room])
                        and traces[key + ".back"]["start"] == b, "Riverbank must start from the pad and return")
            for suffix, origin, end in ((".out", a, b), (".back", b, a)):
                t = traces[key + suffix]
                require(t["arrival"] == end and
                        all(abs(i - j) <= 1 for i, j in zip(t["trigger"], origin)),
                        f"Incorrect landing or approach {key}{suffix}")
            continue
        if kind == "inverted":
            record("action", key, ALT, "Reversed rectangle has no interior. Same target as the "
                   "walked q33.action03. Rechecked at install.")
        elif kind == "open":
            record("action", key, ADAPTED, f"Walk mask {binding['args']['rect']} checked before "
                   f"and after {binding['after']} in cloned campaign states.")
        else:
            t = traces[key]
            category = "warp" if kind == "zone" else "action"
            record(category, key, PLAY if category == "warp" else ADAPTED,
                   f"Revisit walk from {t['start']} to {t['trigger']}, landed in {t['destination']} "
                   f"at {t['arrival']}. Facing {t['facing']} retained. Feet, camera, adjacent step "
                   "and quest ledger checked.", walk=t)

    for room, at in sorted(pads.items()):
        name = f"a{room:02}"
        area, layer = layers.lab("legacy-one", f"maps/l1_{room:02}/source.json")
        record("area", name, PLAY, f"Revisit pad {at} passed foot and camera checks. Walked outward and back.",
               state="postgame Revisit")
        for j, obj in enumerate(area["obstacles"]):
            key = f"{name}.object{j:03}"
            result = check_terrain(terrain, key, obj)
            at = result["strike"]
            detail = (f"Staged strike from {at}, XP unchanged. Original four walk tiles checked "
                      "on break and on map reload." if at else
                      "No legal strike position found on the mounted map. Review required.")
            record("obstacle", key, ADAPTED if at else OPEN,
                   f"Type {obj['kind']}, group {obj['group']} at {obj['at']}. " + detail,
                   variant=layer, terrain=result, state="cleared slot, staged field inspection")
        for j, z in enumerate(area["zones"]):
            if "to" in z:
                continue
            key = f"{name}.zone{j:03}"
            rect = z["rect"]
            if "hp" in z:
                result = check_terrain(terrain, key, z, area["zones"][:j])
                if rect[1] > rect[3]:
                    require(room in (3, 11) and rect in ([161, 1481, 247, 1415], [281, 593, 319, 503]),
                            f"Unknown reversed HP rectangle {key}")
                    record("hp_zone", key, UNUSED, f"Reversed vertical span {rect}. No interior.",
                           terrain=result, variant=layer)
                    counts["reversed"] += 1
                else:
                    at, safe = result["active"], result["protected"]
                    detail = []
                    if at:
                        detail.append(f"Staged contact at {at}, clamped HP and no repeat checked.")
                    if safe:
                        detail.append(f"HP unchanged on protected ground at {safe}.")
                    record("hp_zone", key, ADAPTED if detail else OPEN,
                           f"HP {z['hp']:+d} on {rect}. " + (" ".join(detail) or
                           "No walkable contact found. Review required."), variant=layer, terrain=result,
                           state="cleared slot, staged field inspection")
            else:
                event = z.get("talk")
                require(event is not None or z.get("message") is True, f"Unknown zone {key}")
                require(key in notes, f"Missing field inspection {key}")
                sample = notes[key]
                original = check_reading(key, z, sample, story, payloads.get(key))
                if original:
                    source_checked += int(sample["imported"])
                    sample["reference"] = original
                verified = original is not None and sample["imported"]
                detail = ("US source pages checked. Preview on entry, manual advance." if verified
                          else "Needs source pages and branch comparison.")
                record("event" if event is not None else "message", key, ADAPTED if verified else OPEN,
                       f"Mode {z['mode']} at {rect}, call {event or 'notice'}. "
                       f"Staged feet {sample['feet']}. Cancel, {sample['pages']} pages, "
                       "consumption, snapshot restore and re-entry tested. "
                       + detail, variant=layer, reading=sample, state="cleared slot, staged field inspection")
    require(len(notes) == 59 and sum(n["rows"] for n in notes.values()) == 83
            and sum(n["pages"] for n in notes.values()) == (100 if payloads else 83),
            "Legacy I inspection inventory changed")
    require(counts == dict(area=42, warp=95, action=20, obstacle=112, hp_zone=208, reversed=4,
                           event=47, message=12), f"Legacy I source join drift {counts}")
    return dict(counts=counts, connected=dict(connected), custom=custom, pads=pads, walked=len(traces), walks=traces,
                hp_examples=6, obstacle_reloads=1, inspections=notes, source_checked=source_checked,
                terrain=terrain, strikes=sum(bool(r.get("strike")) for r in terrain.values()),
                contacts=sum(bool(r.get("active")) for r in terrain.values()),
                protected=sum(bool(r.get("protected")) for r in terrain.values()))
