"""Private Legacy I actor inventory and original pose inspection."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import html
import json

from PIL import Image as Raster, ImageDraw, ImageFont

from tools.inventory.rom import Invalid, require, read_image
from . import first, r3_dialogue, r3_first, r4_sources, readiness_layers

FONT = ImageFont.load_default()
ROOT = Path(__file__).resolve().parents[2]
DIRECTIONS = ("down", "up", "left", "right")


def signed(n):
    return n - 65536 if n >= 32768 else n


def color(word):
    channels = [(word >> k) & 31 for k in (0, 5, 10)]
    return tuple((v << 3) | (v >> 2) for v in channels)


def decode(image, ptr, palette):
    x, y = signed(image.half(ptr)), signed(image.half(ptr+2))
    w, h = image.half(ptr+4), image.half(ptr+6)
    attr = image.half(ptr+8)
    require(w in (8, 16, 32, 64) and h in (8, 16, 32, 64) and attr & ~0x1800 == w*h//64,
            "Unknown ALGE frame geometry")
    src = image.pointer(ptr+12, w*h//2)
    data = image.data[src:src+w*h//2]
    raw = bytearray(w*h)
    for i in range(w*h):
        tile, inside = divmod(i, 64)
        ty, tx = divmod(tile, w//8)
        dy, dx = divmod(inside, 8)
        u = tx*8+dx
        if attr & 0x800:
            u = w-1-u
        v = ty*8+dy
        if attr & 0x1000:
            v = h-1-v
        raw[v*w+u] = (data[i//2] >> (4*(i%2))) & 15
    frame = Raster.frombytes("P", (w, h), bytes(raw))
    frame.putpalette(bytes(c for rgb in palette for c in rgb))
    frame.info["transparency"] = 0
    return frame.convert("RGBA"), (x, y)


# Revision 2 already provided these actor sets. Keep that baseline intact even
# after an upgrade so an inventory can account for every prior gap.
ORIGINAL = {4, 9, 10, 12, 14, 15, 34, 35, 36, 37, 41, 42, 44, 46, 47, 53,
            54, 56, 57, 60, 68, 70, 71, 73, 78, 84, 85, 86, 87, 88, 91, 92, 93, 94, 103, 104}
MARKERS = {
    "i.battle.road": 0, "i.detour.sail": 7, "i.detour.sue": 8, "i.detour.lab": 13,
    "i.rescue.home": 33, "i.ship": 51, "i.rage": 63, "i.city.home": 65, "i.detour.west": 69,
    "i.detour.east": 72, "i.detour.north": 72, "i.detour.nest": 82, "i.detour.pet": 106,
}
VISITS = {"i.tien": 99, "i.chiaotzu": 14, "i.yamcha": 108, "i.puar": 83}
# Each row is a meaningful substitution or a different gameplay role. These
# are not claims that every placement on the source map is recreated.
ALTERNATIVES = {
    "i.island.roshi": "native Roshi", "i.island.return": "native Roshi",
    "i.landing": "combat tutorial, native criminal at a squirrel spawn",
    "i.crater": "native Piccolo", "i.kai": "native King Kai",
    "i.swap": "native Krillin", "i.restore": "native Goku body",
    "i.refuge": "survivor at hostile location", "i.frieza.second": "next form",
    "i.frieza.third": "next form",
}


def poses(image, descriptor):
    """Decode the 19 shared source rows. No look-ahead into adjacent tables."""
    ptr = image.pointer(0x5C0C80 + 4*descriptor, 44)
    pal = image.pointer(ptr + 36, 32)
    colors = [color(image.half(pal + 2*i)) for i in range(16)]
    table = image.pointer(ptr + 40, 19*16)
    out = {}
    for row in range(19):
        refs = [table + 16*row + 4*i for i in range(4)]
        if not any(image.word(p) for p in refs):
            continue
        require(all(image.word(p) for p in refs), "Incomplete source facing row")
        out[row] = [decode(image, image.pointer(p, 16), colors) for p in refs]
    require(0 in out and all(pic.getbbox() for pic, _ in out[0]), "No visible resting pose")
    return out


def contact(rows, slots, path):
    """Build a four-column diagnostic with row numbers and original offsets."""
    cell = 80
    page = Raster.new("RGB", (4*cell + 50, cell*len(rows)), "#a0bad0")
    draw = ImageDraw.Draw(page)
    for n, (name, poses_) in enumerate(rows):
        draw.text((5, n*cell+32), str(name), fill="black", font=FONT)
        for i, (pic, (x, y)) in enumerate(poses_):
            left, top = (i*cell+50, n*cell)
            anchor = (left+32, top+55)
            frame = Raster.new("RGB", (cell, cell), "#a0bad0")
            marker = ImageDraw.Draw(frame)
            marker.line((1, 63, cell-2, 63), fill="#84a2b5")
            dx, dy = anchor[0]-left+x, anchor[1]-top+y
            if dx < 0 or dy < 0 or dx+pic.width > cell or dy+pic.height > cell:
                dx, dy = (cell-pic.width)//2, (cell-pic.height)//2
                slots.append([name, i])
            frame.paste(pic, (dx, dy), pic)
            page.paste(frame, (left, top))
    page.save(path)


def check_marker(folder, actor, poses_):
    meta = json.loads((folder/"sprite.json").read_bytes())
    require(meta["sprite_index"] == 1000 + actor and meta["source"]["actor"] == actor
            and meta["id"] == folder.name and meta["source"]["game"] == "ALGE"
            and meta["source"]["role"] == "cameo" and meta["footprint"] == [16, 8]
            and set(meta["animations"]) == {"idle"} and len(meta["frames"]) == 4,
            "Unexpected stationary marker")
    track = meta["animations"]["idle"]
    require(track["raw_index"] == 1 and track["loop"] and set(track["directions"]) == set(DIRECTIONS),
            "Invalid stationary action")
    with Raster.open(folder/"sheet.png") as f:
        atlas = f.convert("RGBA")
    require(atlas.size == (128, 32), "Wrong cameo canvas")
    for i, (pic, (x, y)) in enumerate(poses_[0]):
        key = DIRECTIONS[i]
        step, = track["directions"][key]
        record = meta["frames"][i]
        require(step == dict(frame=i, flip=False, duration_frames=120, box=[x, y, *pic.size])
                and record["anchor"] == dict(x=-x, y=-y)
                and [record[k] for k in ("x", "y", "w", "h")] == [i*32, 0, *pic.size]
                and record["source"]["direction"] == key, "Wrong marker position or direction")
        actual = atlas.crop((i*32, 0, i*32+pic.width, pic.height))
        require(actual.tobytes() == pic.tobytes(), "Marker pixels differ from cartridge")


def quest_links(image, book, cast):
    for i, slot in enumerate(image.records(0x5439E0, 75, 4)):
        q = book["quests"][i]
        require(q["id"] == i, "Wrong mounted quest")
        for task in (True, False):
            for n, op, row, _ in first._operations(image, image.pointer(slot), q, task):
                data = row["args"]
                event = dict(quest=i, index=n, kind=op)
                if task and "actor" in data:
                    cast[data["actor"]]["tasks"].append(dict(event, room=row["area"]))
                    if "follower" in data:
                        cast[data["follower"]]["tasks"].append(dict(event, room=row["area"], follower=True))
                elif op in ("change_actor", "remove_actor"):
                    room, actor = data[:2]
                    if op == "remove_actor":
                        event["kind"] = "become_hostile"
                    else:
                        cast[data[2]]["changes"].append(dict(event, room=room, previous=actor))
                        event["replacement"] = data[2]
                    cast[actor]["changes"].append(dict(event, room=room))


def link_anchors(rows, cast, expanded):
    lookup = {(p["room"], p["index"]): (i, p) for i, a in cast.items() for p in a["placements"]}
    require(len(lookup) == 283, "Incomplete source placement inventory")
    checked = set()
    for step in rows:
        if step["game"] != "I" or step["source_anchor"][0] != "Actor":
            continue
        key = step["goal"]
        actor, placement = lookup[step["room"], step["source_anchor"][1]]
        if key in MARKERS:
            require(actor == MARKERS[key] and not step["combat"], "Invalid cameo actor or fight")
            checked.add(key)
        target = step["installed"]
        if expanded and (key in MARKERS or key == "i.spirit.guide"):
            require(target == 1000 + actor and not step["combat"], "Expected a matching cameo")
        reason = "same actor" if target == actor+1000 else ALTERNATIVES.get(key, "earlier marker")
        placement["goals"].append(dict(goal=key, stage=step["stage"], installed=target,
                                        fallback=step["fallback"], role=reason))
    require(checked == MARKERS.keys(), "Missing source objective")


def classify(actor):
    roles = set()
    if actor["actor"] in (52, 53, 98):
        roles.add("player")
    if actor["dialogue"]:
        roles.add("speaker")
    if actor["scenes"]:
        roles.add("scene dialogue")
    if actor["calls"]:
        roles.add("guided dialogue")
    if actor["tasks"] or actor["changes"]:
        roles.add("quest")
    for p in actor["placements"]:
        roles.add(p["kind"])
        if p["goals"]:
            roles.add("anchor")
    return sorted(roles) or ["no identified reference"]


def staged(path, digest, cast):
    source = json.loads(path.read_bytes())
    require(source["image"] == digest and len(source["runs"]) == 327, "Incomplete original stage run")
    rooms = defaultdict(dict)
    for actor, row in cast.items():
        for p in row["placements"]:
            rooms[p["room"]][p["id"]] = (actor, p)
    cases = set()
    for run in source["runs"]:
        area = run["area"]
        members = rooms[area]
        key = (area, tuple(run["enabled"]))
        require(key not in cases and run["returned_via"] != area, "Invalid staged return")
        cases.add(key)
        active = {v["id"]: v for v in run["active"]}
        require(len(active) == len(run["active"]) and not active.keys() & set(run["hidden"])
                and active.keys() | set(run["hidden"]) == members.keys(), "Partial staged room")
        for name, (actor, p) in members.items():
            visible = p["condition"] == "always" or (
                (p["quest"] in run["enabled"]) == (p["condition"] == "after"))
            require(visible == (name in active), "Wrong quest visibility")
            if visible:
                current = active[name]
                shape = current["sprite"]
                require(shape == actor or actor == 34 and shape in (35, 36), "Unexpected replacement")
                p["seen"][shape] += 1
            else:
                p["hidden"] += 1
    require(len(rooms) == 42 and all(p["seen"] and bool(p["hidden"]) == (p["condition"] != "always")
            for actors in rooms.values() for _, p in actors.values()), "Missing staged placement")
    return dict(loads=len(cases), placements=sum(map(len, rooms.values())),
                active=sum(sum(p["seen"].values()) for actors in rooms.values() for _, p in actors.values()))


def runtime(text):
    require("panicked at" not in text and "FAILED" not in text
            and text.rfind("test result: ok.") > text.rfind("R4 draw "), "Unfinished Windows run")
    rooms = {r["goal"]: r["room"] + 1 for r in r4_sources.routes(True, cameos=True)
             if r["goal"] in MARKERS}
    seen = Counter()
    for line in text.splitlines():
        if "R4 draw " not in line:
            continue
        d = json.loads(line.split("R4 draw ", 1)[1])
        key = d["goal"]
        if key in MARKERS and d["role"] == "marker" and not d["probe"]:
            require(d["era"] and d["stage"] == 1 and d["sheet"] == 1000 + MARKERS[key]
                    and d["room"] == rooms[key] and 0 <= d["frame"] < 4, "Wrong Windows cameo")
            seen[key] += 1
    require(seen.keys() == MARKERS.keys(), "Missing Windows cameo")
    return dict(seen)


def review_page(report):
    stats = report["summary"]
    cards = []
    for number, row in report["cast"].items():
        places = [f'{p["room"]}/{p["index"]}' for p in row["placements"]]
        goals = [f'{g["goal"]} -> {g["installed"]} ({g["role"]})'
                 for p in row["placements"] for g in p["goals"]]
        calls = sorted({c[0] for c in row["calls"]})
        tags = " ".join([f'{number:03}', row["disposition"], *row["roles"], *goals, *calls])
        label = row["disposition"] if row["prior_gap"] else "prior actor set"
        lines = [("Roles", row["roles"]), ("Shared with", list(map(str, row["same_descriptor"]))),
                 ("Room / slot", places), ("Markers", goals), ("Conversations", calls)]
        text = "".join(f"<p><b>{title}</b> {html.escape(', '.join(items))}</p>"
                       for title, items in lines if items)
        cards.append(f'<details data-q="{html.escape(tags)}" data-gap="{int(row["prior_gap"])}">'
                     f'<summary>{number:03} &nbsp; {html.escape(label)} &nbsp; ({len(places)})</summary>'
                     f'{text}<img loading="lazy" src="source-{row["record"]:02}.png" '
                     f'alt="Directional source poses for actor {number}"></details>')
    return """<!doctype html><html lang="en"><meta charset="utf-8">
<title>Legacy I | private actor references</title>
<style>body{max-width:920px;margin:3rem auto;padding:0 1rem;background:#111e29;color:#e1edf4;
font:16px/1.5 system-ui}summary{cursor:pointer;padding:.6rem}details{border-top:1px solid #426077}
img{max-width:100%;image-rendering:pixelated}label,input{margin:.5rem;padding:.4rem}
b,a{color:#91d5fd}strong{color:#ffdc91}</style><h1>Legacy I actor references</h1>
<p><strong>Private review</strong> | Source rows face down, up, left and right.
The count beside each ID is its number of field placements.
<a href="prior-gaps.png">Original gaps</a> | <a href="one.json">Evidence</a></p>""" + (
        f'<p>Art revision {stats["revision"]} | {stats["markers"]} marker goals observed in the Windows log</p>'
    ) + """<input type="search" id="query" placeholder="ID, role or goal" aria-label="ID, role or goal">
<label><input type="checkbox" id="prior" checked>Only the 73 original gaps</label>
""" + "".join(cards) + """<script>
const query=document.querySelector('#query'),prior=document.querySelector('#prior');
function apply(){for(const item of document.querySelectorAll('details'))
item.hidden=(prior.checked&&item.dataset.gap==='0')||!item.dataset.q.toLowerCase().includes(query.value.trim().toLowerCase())}
query.oninput=prior.onchange=apply;apply()
</script></html>"""


def audit(image, root, dest, art=None, cast_report=None, log=None):
    game, digest, rom = read_image(image)
    require(game == "legacy1", "Use standalone US Legacy I")
    layers = readiness_layers.Layers(root)
    cast = r4_sources.first(rom, layers)
    book, _ = layers.lab("legacy-one", "objectives.json")
    groups = r3_dialogue.validate(r3_dialogue.encode(rom))
    calls = r3_dialogue.objective_calls(rom, groups)
    art = art or root / "legacy-art"
    pack = json.loads((art/"pack.json").read_bytes())
    require(pack["id"] == "legacy-art" and pack["inputs"][0] == digest
            and pack["revision"] in (2, 3), "Wrong art version")
    upgraded = pack["revision"] == 3
    expected = ORIGINAL | (set(MARKERS.values()) if upgraded else set())
    members = defaultdict(list)
    for i, row in cast.items():
        index = rom.byte(0x15A709 + i)
        members[index].append(i)
        row.update(record=index, prior_gap=i not in ORIGINAL, tasks=[], changes=[], calls=[],
                   sheet=1000+i if i in expected else None)
        for p in row["placements"]:
            p["id"] = f"a{p['room']:02}.actor{p['index']:03}"
            p["goals"], p["seen"], p["hidden"] = [], Counter(), 0
    quest_links(rom, book, cast)
    for key, parts in calls.items():
        for phase, pairs in parts.items():
            for group, entry in pairs:
                for actor in set(r3_first.branch(groups[group], entry)["speakers"]):
                    cast[actor]["calls"].append([key, phase, group, entry])
    for key, actor in VISITS.items():
        require(any(c[0] == key for c in cast[actor]["calls"]), "Missing visit speaker")
    for key, actor in MARKERS.items():
        if key not in ("i.battle.road", "i.rage"):
            require(any(c[:2] == [key, "approach"] for c in cast[actor]["calls"]), "Wrong marker speaker")
    routes = r4_sources.routes(True, cameos=True) if upgraded else r4_sources.routes(True)
    link_anchors(routes, cast, upgraded)
    for i in expected:
        require((art/"sprites"/f"{1000+i}_era_actor_{i:03}"/"sprite.json").is_file(), "Missing era actor")
    require(set(members) == set(range(84)) - {48}, "Unexpected source descriptors")
    source = staged(cast_report, digest, cast) if cast_report else None
    if log:
        require(upgraded, "Use revision 3 for marker playback")
    draws = runtime(log.read_text(encoding="utf-8-sig")) if log else None

    dest.mkdir(parents=True, exist_ok=True)
    roster, descriptors, summary = [], {}, Counter()
    for index, actors in sorted(members.items()):
        frames = poses(rom, index)
        centered = []
        contact(list(frames.items()), centered, dest/f"source-{index:02}.png")
        descriptors[index] = dict(actors=actors, rows=list(frames), centered=centered)
        for i in actors:
            row = cast[i]
            row["roles"] = classify(row)
            row["same_descriptor"] = [j for j in actors if j != i]
            row["shared_sheets"] = [1000+j for j in actors if j != i and j in expected]
            row["disposition"] = ("dedicated" if i in expected else "same descriptor" if row["shared_sheets"]
                                  else "native player" if i in (52, 98) else
                                  "alternate marker" if "anchor" in row["roles"] else
                                  "dialogue" if row["calls"] else
                                  "source placement" if row["placements"] else
                                  "source speaker" if row["dialogue"] else "unlinked")
            if row["prior_gap"]:
                summary[row["disposition"]] += 1
                roster.append((i, frames[0]))
            if upgraded and i in MARKERS.values():
                check_marker(art/"sprites"/f"{1000+i}_era_actor_{i:03}", i, frames)
    centered = []
    contact(sorted(roster), centered, dest/"prior-gaps.png")
    gap = [a for a in cast.values() if a["prior_gap"]]
    require(len(gap) == 73 and len({a["record"] for a in gap}) == 58
            and sum(len(a["placements"]) for a in gap) == 231, "Unexpected previous I inventory")
    stats = dict(revision=pack["revision"], references=len(cast), prior_gaps=len(gap),
                 placements=sum(len(a["placements"]) for a in cast.values()),
                 prior_placements=sum(len(a["placements"]) for a in gap),
                 distinct_descriptors=len(descriptors), prior_descriptors=len({a["record"] for a in gap}),
                 direction_cells=sum(len(r["rows"])*4 for r in descriptors.values()),
                 prior_direction_cells=sum(len(descriptors[i]["rows"])*4 for i in {a["record"] for a in gap}),
                 dispositions=summary, staged=source, markers=len(draws or {}))
    report = dict(source=digest, summary=stats, cast=cast, descriptors=descriptors,
                  centered=centered, marker_draws=draws)
    (dest / "one.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (dest / "index.html").write_text(review_page(report), encoding="utf-8")
    return stats


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("image", type=Path)
    p.add_argument("--content", type=Path, default=ROOT/"userdata/content")
    p.add_argument("--art", type=Path, help="Optional separately staged legacy-art directory")
    p.add_argument("--out", type=Path, default=ROOT/"checks/r4/legacy-i")
    p.add_argument("--cast", type=Path, help="Staged source_cast_one.json")
    p.add_argument("--log", type=Path, help="Completed revision 3 Windows R4 log")
    args = p.parse_args()
    try:
        require((ROOT/"checks").resolve() in args.out.resolve().parents, "Keep diagnostics under checks")
        require(not args.out.exists() or all(f.is_file() and not f.is_symlink()
                and (f.name in {"one.json", "prior-gaps.png", "index.html"} or f.match("source-??.png"))
                for f in args.out.iterdir()), "Use a dedicated private actor directory")
        result = audit(args.image, args.content, args.out, args.art, args.cast, args.log)
    except Invalid as e:
        p.error(str(e))
    except (OSError, ValueError, IndexError, KeyError, TypeError):
        p.error("Invalid or missing private inputs")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
