"""Resolve the Trilogy launcher stack and the two distinct Legacy travel bindings."""
from collections import Counter, defaultdict, deque
import json
import re

from tools.inventory.rom import require
from . import optional, route


ORDER = ("base", "legacy-one", "legacy-one-overrides", "legacy-two",
         "legacy-travel", "legacy-travel-overrides", "legacy-two-overrides",
         "legacy-art", "legacy-art-overrides")


class Layers:
    """Map assets follow pack priority. Lab inputs use their own override pair."""

    def __init__(self, root):
        self.root = root
        self.packs = []
        self.winners = {}
        self.files = {}
        self.edits = []
        for name in ORDER:
            folder = root / name
            parent = name.removesuffix("-overrides")
            if parent in ("legacy-travel", "legacy-art") and (not folder.is_dir()
                    or not (root / parent).is_dir()):
                continue
            meta = json.loads((folder / "pack.json").read_bytes())
            require(meta["id"] == name, f"unexpected {name} manifest")
            if name in ("legacy-travel", "legacy-art"):
                source = "legacy-two" if name == "legacy-travel" else "legacy-one"
                inputs = json.loads((root / source / "pack.json").read_bytes())["inputs"]
                revisions = (1, 2, 3, 4, 5) if name == "legacy-art" else (1,)
                require(meta["revision"] in revisions and meta["inputs"] == inputs, f"incompatible {name}")
            files = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*")
                           if p.name != "pack.json" and p.is_file())
            self.files[name] = set(files)
            if name == "legacy-art-overrides":
                require(all(f.endswith(".png") and f in self.files[parent] for f in files),
                        "art overrides must replace known PNGs")
            replaced = {}
            for path in files:
                old = self.winners.get(path)
                if old or name.endswith("-overrides"):
                    replaced[path] = old
                if name.endswith("-overrides"):
                    self.edits.append((name, path))
                self.winners[path] = name
            self.packs.append(dict(name=name, revision=meta.get("revision"), files=len(files),
                                   shadows=replaced))
        for pack in self.packs:
            pack["effective"] = sum(v == pack["name"] for v in self.winners.values())

    def lab(self, name, path):
        custom = name + "-overrides"
        owner = custom if path in self.files.get(custom, ()) else name
        return json.loads((self.root / owner / path).read_bytes()), owner

    def winner(self, path):
        return self.root / self.winners[path] / path


ONE_WAY = {(8, 14), (188, 191), (288, 289), (323, 324), (256, 257), (256, 259),
           (143, 144), (144, 142), (165, 167), (167, 145), (167, 149)}
# Keep the extra approaches separate from the 655 original row identities.
APPROACHES = {(7, 16): "ii.training.end", (54, 52): "ii.return", (52, 54): "ii.return",
              (141, 142): "ii.evacuate", (142, 141): "ii.evacuate",
              (143, 144): "ii.evacuate", (165, 167): "ii.gero",
              (298, 299): "ii.absorb17", (299, 298): "ii.absorb17"}
ISLANDS = ((299, 300), (300, 301), (301, 305), (309, 312))
for a, b in ISLANDS:
    APPROACHES[a, b] = APPROACHES[b, a] = "ii.absorb17"
CITY = {(64, 85): (296, 592, 248), (64, 94): (248, 712, 248), (64, 83): (512, 712, 248),
        (68, 80): (272, 208, 248), (68, 82): (416, 240, 248),
        (68, 78): (160, 696, 312), (68, 86): (288, 648, 312)}
SELECTORS = {9, 11, 12, 60, 64, 77, 85, 113, 126, 129, 136, 138, 140, 201, 202, 203, 204}
CAVE = {138344384, 138344424, 138344464, 138344504}
INTERIORS = {8, 67, 97, 205, 211, 217, 230, 268, 310, 323}


def city_door(edge):
    spec = CITY.get((edge["from"], edge["to"]))
    if spec is None or edge["condition"] != 0:
        return False
    x, y, height = spec
    return (edge["kind"] == "door" and edge["gate"] is None and not edge["review"]
            and edge["rect"] == [x, y, x + 9, y + 29] and edge["at"] == [112, height])


def excluded(edge):
    """Mirror wf-core/legacy/travel/passages.rs. Keep exclusions as trace requests."""
    u, v = edge["from"], edge["to"]
    if min(u, v) < 7:
        return "timeline restricted"
    code = edge["condition"]
    if (code is not None and code not in CAVE and not city_door(edge)
            and not (code >> 16 in (1, 2) and code & 65535 in SELECTORS)):
        return "unresolved condition"
    if edge["review"] and u not in INTERIORS | {250}:
        return "review flag"
    gate = edge["gate"]
    if gate and (not gate["matched"] or (gate["clear"] is not None and
                                        (u, gate["clear"]) not in ((288, 282), (323, 195)))):
        return "unmatched or conditional gate"
    return ""


def passages(rows, seeds):
    pairs = {(e["from"], e["to"]) for e in rows if not excluded(e)}
    if (16, 7) in pairs:
        pairs.add((7, 16))
    if {(52, 57), (57, 52)} <= pairs:
        pairs.update(((52, 54), (54, 52)))
    if {(142, 143), (143, 142), (144, 142)} <= pairs:
        pairs.update(((141, 142), (142, 141), (143, 144)))
    if {(167, 145), (167, 149)} <= pairs:
        pairs.add((165, 167))
    for a, b in ((298, 299), *ISLANDS):
        u, v = (305, 306) if a < 309 else (308, 309)
        if {(u, v), (v, u)} <= pairs:
            pairs.update(((a, b), (b, a)))
    graph = defaultdict(set)
    for u, v in pairs:
        if (v, u) in pairs or (u, v) in ONE_WAY:
            graph[u].add(v)
            graph[v].add(u)
    queue = deque((u, u, 0) for u in seeds if u >= 8 and u in graph)
    distance, roots = {}, defaultdict(list)
    while queue:
        area, root, depth = queue.popleft()
        if distance.setdefault(area, depth) < depth or root in roots[area]:
            continue
        roots[area].append(root)
        queue.extend((n, root, depth + 1) for n in sorted(graph[area]))
    links = []
    for i, edge in enumerate(rows):
        u, v = edge["from"], edge["to"]
        why = excluded(edge)
        duplicate = None
        if (u, v) == (103, 102) and edge["condition"] == 0:
            duplicate = next((f"travel.{j:03}" for j, direct in enumerate(rows)
                              if direct == dict(edge, condition=None) and not excluded(direct)), None)
            if duplicate:
                why = "duplicate direct edge"
        if not why and (v, u) not in pairs and (u, v) not in ONE_WAY:
            why = "no eligible reverse"
        elif not why and u not in roots:
            why = "no story root"
        rect = edge["rect"].copy()
        east = (u, v) == (7, 8) and rect == [1000, 168, 1009, 257]
        if east:
            rect[1] = 192
        if (u, v) == (10, 11) and rect == [240, 96, 249, 121]:
            rect = [240, 144, 249, 153]
        if (u, v) == (50, 55):
            rect[3] = min(rect[3], 321)
        if (u, v) == (32, 36):
            rect[2 if edge["at"][0] == 140 else 0] = 244
        if (u, v) == (101, 98) and rect[0] >= 400:
            rect = [400, 96, 416, 104] if rect[0] > 400 else [360, 64, 376, 72]
        x, y, r, b = edge["rect"] if (u, v) == (101, 98) else rect
        at = edge["at"].copy()
        if (u, v) == (11, 10) and at == [240, 116]:
            at = [240, 144]
        if edge["kind"] == "edge":
            at[0] += (r - x) // 2
            at[1] += (b - y) // 2
        if (u, v) == (188, 191):
            at = [456, 568]
        additions = []
        if east:
            additions.append(dict(to=8, threshold=[1000, 136, 1009, 192], landing=[0, 404],
                                  after="ii.training.end"))
        if (u, v) == (50, 55):
            additions.append(dict(to=55, threshold=[0, 392, 9, 441], landing=[448, 416]))
        elif (u, v) == (289, 272):
            additions.append(dict(to=288, threshold=rect, landing=at, after="ii.imperfect"))
        reason = "city milestone" if city_door(edge) else ("one way" if (u, v) in ONE_WAY else "reciprocal")
        trace = f"Walk {u} to {v} at {rect} and back. Check collision, flags and pad reload."
        if duplicate:
            trace = f"Use the single direct exit at {duplicate}. Check that the duplicate never intercepts input."
        elif (u, v) == (1, 19):
            trace = "Keep the future and present separate. Check both Pepper Town visits and the time machine."
        elif city_door(edge):
            trace = f"Check {u} to {v} before and after ii.city, then walk the reverse exit."
        late = None
        if not why and (u, v) == (103, 104) and rect == [480, 976, 513, 993]:
            late = dict(after="ii.training.end", threshold=[480, 816, 513, 833], landing=at)
        if not why and (u, v) == (104, 103) and at == [496, 984]:
            late = dict(after="ii.training.end", threshold=rect, landing=[496, 824])
        links.append(dict(edge, id=f"travel.{i:03}", mounted=not why, reason=why or reason, duplicate_of=duplicate,
                          threshold=rect if not why else None, landing=at if not why else None,
                          additional=additions if not why else [], late=late,
                          owner="R2", trace=trace))
    return links, dict(roots)


def first(layers):
    links = {}
    for i in range(42):
        area, owner = layers.lab("legacy-one", f"maps/l1_{i:02}/source.json")
        require(area["game"] == 1 and area["index"] == i, "invalid first-game source")
        for j, zone in enumerate(area["zones"]):
            if "to" in zone:
                require(0 <= zone["to"][0] < 42 and zone["mode"] in (1, 2, 3), "bad first-game warp")
                links[f"a{i:02}.zone{j:03}"] = dict(zone, kind="zone", layer=owner, room=i, after="district")
    quests, layer = layers.lab("legacy-one", "objectives.json")
    src = (route.SOURCE / "travel/first.rs").read_text(encoding="utf8")
    for table, kind, expected in [("OPEN", "open", 7), ("ADDED", "exit", 3), ("SCENES", "warp", 9)]:
        body = src.split(f"const {table}:", 1)[1].split("= &[", 1)[1].split("];", 1)[0]
        rows = re.findall(r'\((\d+), (\d+), (\d+), (?:(\d+), )?"([^"]+)"\)', body)
        require(len(rows) == expected, f"review first-game {table}")
        for q, a, room, dest, after in rows:
            entry = quests["quests"][int(q)]["actions"][int(a)]
            args = entry["args"]
            require(entry["kind"] == kind, "quest action drift")
            if kind != "warp":
                require(args["area"] == int(room), "quest origin drift")
            if dest:
                require((args if kind == "warp" else args["to"])[0] == int(dest), "quest target drift")
            links[f"q{int(q):02}.action{int(a):02}"] = dict(entry, room=int(room), after=after, layer=layer)
    src = (route.SOURCE / "travel/hops.rs").read_text(encoding="utf8")
    for i, (room, x, y, a, b, after) in enumerate(
            re.findall(r'\((\d+), \((\d+), (\d+)\), \((\d+), (\d+)\), "([^"]+)"\)', src)):
        links[f"hop{i}"] = dict(kind="hop", room=int(room), ends=[[int(x), int(y)], [int(a), int(b)]],
                                after=after, layer="travel/hops.rs", bidirectional=True)
    require("hop17" in links and "hop18" not in links, "review short flights")
    fruit = quests["quests"][33]["actions"][1]["args"]
    if fruit["rect"][0] > fruit["rect"][2] and fruit["to"] == links["q33.action03"]["args"]:
        links["q33.action01"] = dict(kind="inverted", room=fruit["area"], layer=layer,
                                     after="i.fruit", replaced_by="q33.action03")
    return links


def travel(layers, evidence):
    src = (route.SOURCE / "second.rs").read_text(encoding="utf8")
    guided = [int(x) for x in re.findall(r'\((\d+),\s*"', route.table(src, "AREAS"))]
    limit = int(re.search(r"ORIGINAL_AREAS: usize = (\d+)", src)[1])
    require(len(set(guided)) == 59 and limit == 53, "review II room table")
    layer, links, roots = None, [], {}
    if "legacy-travel" in layers.files:
        rows, layer = layers.lab("legacy-travel", "travel.json")
        require(len(rows) == 655 and sum(e["condition"] is None for e in rows) == 586,
                "incomplete II travel index")
        for e in rows:
            x, y, right, bottom = e["rect"]
            gate = e["gate"]
            require(all(1 <= i <= 326 and i != 176 for i in (e["from"], e["to"]))
                    and x < right and y < bottom and all(-32 <= n <= 2080 for n in e["rect"])
                    and len(e["at"]) == 2 and all(0 <= n < 2048 for n in e["at"])
                    and 0 <= e["land_facing"] <= 3 and e["kind"] in ("door", "edge")
                    and (gate is None or 0 <= gate["slot"] < 5 and 1 <= gate["level"] <= 200),
                    "invalid travel row")
        links, roots = passages(rows, guided)
    stops = optional._stops((route.SOURCE / "optional.rs").read_text(encoding="utf8"))
    receipt = evidence["guided"]
    require(len(stops) == 52, "review Journal receipts")
    journal = {k: dict(s, adapted=k in receipt["adapted_anchors"]) for k, s in stops.items()}
    rooms = {}
    for i in range(327):
        path = f"maps/l2_{i:03}/map.json"
        labels = []
        if i in guided or i == 0:
            labels.append("objective")
        if i in roots and (i not in guided or i == 7):
            labels.append("connector")
        ids = [k for k, s in stops.items() if s["area"] == i]
        if ids:
            labels.append("Journal")
        rooms[i] = dict(roles=labels, roots=roots.get(i, []), receipts=ids,
                        correction=path in layers.files.get("legacy-travel", ()),
                        layer=layers.winners.get(path if i else "maps/legacy_training/map.json"))
    one = first(layers)
    directed = sum(2 if e["kind"] == "hop" else int(e["kind"] in ("zone", "warp", "exit"))
                   for e in one.values())
    return dict(first=one, journal=journal, second=links, rooms=rooms, layer=layer,
                approaches=[dict(source=a, destination=b, after=key)
                            for (a, b), key in APPROACHES.items() if a in roots and b in roots],
                counts=dict(first=dict(Counter(v["kind"] for v in one.values())),
                            directed_first=directed, directed_second=sum(e["mounted"] for e in links),
                            direct=sum(e["condition"] is None for e in links),
                            conditional=sum(e["condition"] is not None for e in links),
                            exclusion_or_binding=dict(Counter(e["reason"] for e in links)),
                            connectors=sum("connector" in v["roles"] for v in rooms.values()),
                            corrections=sum(v["correction"] for v in rooms.values())))
