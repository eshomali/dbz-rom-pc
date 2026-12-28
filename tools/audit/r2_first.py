"""Join Legacy I live movement evidence to the source keys, never the historical rows."""
from collections import Counter, defaultdict

from tools.inventory.rom import Invalid, require
from .readiness_cases import ADAPTED, ALT, OPEN, PLAY, UNUSED
from .readiness_layers import Layers, first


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


def integrate(rows, content, lines):
    layers = Layers(content)
    links = first(layers)
    expected = destinations(links)
    require(len(expected) == 123 and "q33.action01" in links, "Legacy I travel binding drift")
    require("R2 Legacy I: 42 pads, 123/123 walked, missing {}" in lines and
            "R2 Legacy I: 112 obstacles, break and reload, six health contacts twice" in lines,
            "Incomplete Legacy I probe")
    pads, traces = walks(lines, expected, range(42))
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
            record("obstacle", f"{name}.object{j:03}", ADAPTED,
                   f"Type {obj['kind']}, group {obj['group']} at {obj['at']}. Break once, no XP. "
                   "Protected landings stay clear. One representative strike and save reload tested.",
                   variant=layer, state="outside combat, before the first strike")
        for j, z in enumerate(area["zones"]):
            if "to" in z:
                continue
            key = f"{name}.zone{j:03}"
            rect = z["rect"]
            if "hp" in z:
                if rect[1] > rect[3]:
                    require(room in (3, 11) and rect in ([161, 1481, 247, 1415], [281, 593, 319, 503]),
                            f"Unknown reversed HP rectangle {key}")
                    record("hp_zone", key, UNUSED, f"Reversed vertical span {rect}. No interior.", variant=layer)
                    counts["reversed"] += 1
                else:
                    record("hp_zone", key, ADAPTED,
                           f"HP {z['hp']:+d} on {rect}, limited to 1 through maximum. "
                           "Damage excludes protected landing and hand-in strips. "
                           "Six representative contacts tested twice.", variant=layer,
                           state="first contact until leaving the patch")
            else:
                event = z.get("talk")
                require(event is not None or z.get("message") is True, f"Unknown zone {key}")
                record("event" if event is not None else "message", key, OPEN,
                       f"Context hint at {rect}, mode {z['mode']}, reference {event or 'message'}. "
                       "Original dispatch and side effects unverified.", variant=layer,
                       state="field approach outside combat")
    require(counts == dict(area=42, warp=95, action=20, obstacle=112, hp_zone=208, reversed=4,
                           event=47, message=12), f"Legacy I source join drift {counts}")
    return dict(counts=counts, custom=custom, pads=pads, walked=len(traces), walks=traces,
                hp_examples=6, obstacle_reloads=1)
