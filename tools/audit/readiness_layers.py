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
                require(meta["revision"] == 1 and meta["inputs"] == inputs, f"incompatible {name}")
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


def excluded(edge):
    """Mirror wf-core/legacy/travel/passages.rs. Keep exclusions as trace requests."""
    u, v = edge["from"], edge["to"]
    if tuple(sorted((u, v))) in ((55, 58), (66, 96), (117, 118), (186, 187), (211, 212), (230, 232)):
        return "disconnected reverse island"
    if (u == 55 and v == 50 and edge["rect"][1] >= 392
            or u == 101 and v == 98 and edge["rect"][0] >= 400):
        return "omitted opening"
    if min(u, v) < 8:
        return "timeline restricted"
    if edge["condition"] is not None:
        return "conditional"
    if edge["review"]:
        return "review flag"
    gate = edge["gate"]
    if gate and (not gate["matched"] or gate["clear"] is not None):
        return "unmatched or conditional gate"
    return ""


def passages(rows, seeds):
    pairs = {(e["from"], e["to"]) for e in rows if not excluded(e)}
    graph = defaultdict(set)
    for u, v in pairs:
        if (v, u) in pairs:
            graph[u].add(v)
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
        if not why and (v, u) not in pairs:
            why = "no eligible reverse"
        elif not why and u not in roots:
            why = "no story root"
        rect = edge["rect"].copy()
        if (u, v) == (50, 55):
            rect[3] = min(rect[3], 321)
        x, y, r, b = rect
        at = edge["at"].copy()
        if edge["kind"] == "edge":
            at[0] += (r - x) // 2
            at[1] += (b - y) // 2
        links.append(dict(edge, id=f"travel.{i:03}", mounted=not why, reason=why or "reciprocal",
                          threshold=rect if not why else None, landing=at if not why else None,
                          owner="R2", trace=f"Walk {u} to {v} at {rect} and back. Check collision, flags and pad reload."))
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
    require("hop7" in links and "hop8" not in links, "review short flights")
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
        links, roots = passages(rows, guided[:limit])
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
        elif i in roots:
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
                counts=dict(first=dict(Counter(v["kind"] for v in one.values())),
                            directed_first=directed, directed_second=sum(e["mounted"] for e in links),
                            direct=sum(e["condition"] is None for e in links),
                            conditional=sum(e["condition"] is not None for e in links),
                            exclusion_or_binding=dict(Counter(e["reason"] for e in links)),
                            connectors=sum("connector" in v["roles"] for v in rooms.values()),
                            corrections=sum(v["correction"] for v in rooms.values())))
