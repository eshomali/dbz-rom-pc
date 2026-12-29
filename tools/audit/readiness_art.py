"""Resolve guided icons and inspect actual era atlases. No artwork is exported."""
from collections import Counter, defaultdict
import json
import re

from tools.inventory.rom import require
from . import encounters, route


LOOKS = {
    900: "Gohan form 10 outside dream and training",
    901: "no direct look() branch, trace other callers",
    902: "Gohan second chamber / mastery",
    903: "Gohan dream",
    904: "Gohan form 17",
    905: "Gohan form 16",
    912: "Future Trunks normal",
    913: "Future Trunks perfect",
    914: "Future Trunks perfect transformed",
    915: "Future Trunks first chamber to farewell",
    916: "Future Trunks chamber transformed",
    917: "Future Trunks transformed",
    918: "Future Trunks before loss",
    1046: "Goku after Ginyu until restoration",
    1053: "Goku after Bubbles until Gregory",
}


def exceptional_icons(code, expanded, cameos=False):
    table = code.split("pub fn icon(", 1)[1].split("_ => match goal.icon", 1)[0]
    if not cameos:
        table = "\n".join(line for line in table.splitlines() if " if cameos" not in line)
    table = table.replace(" if mentor", "").replace(" if cameos", "")
    overrides = {}
    for arm, value in re.findall(r'((?:"i{1,2}\.[\w.]+"\s*\|?\s*)+)=>\s*(\d+),', table):
        for key in re.findall(r'"([^"]+)"', arm):
            require(key not in overrides, "Duplicate Legacy icon exception")
            overrides[key] = int(value)
    require(len(overrides) == table.count('"')//2, "Unparsed Legacy icon exception")
    return {k: v for k, v in overrides.items() if expanded or v != 1254}


def icon(step, exceptions):
    base = step["icon"]
    if step["id"] in exceptions:
        return exceptions[step["id"]]
    if base == 7:
        return 1211
    if 400 <= base <= 508:
        return base + 600
    if 700 <= base <= 899:
        return base + 500
    return base


def sheet(meta, pixels, expanded=False):
    """Count frame provenance independently from track reuse. Check effective PNG pixels."""
    from PIL import Image
    with Image.open(pixels) as png:
        atlas = png.convert("RGBA")
    frames = meta["frames"]
    tags = Counter()
    patrol = meta.get("source", {}).get("role") == "patrol"
    for frame in frames:
        x, y, w, h = (frame[k] for k in ("x", "y", "w", "h"))
        require(0 <= x < x + w <= atlas.width and 0 <= y < y + h <= atlas.height
                and atlas.crop((x, y, x + w, y + h)).getbbox(), "bad effective art frame")
        if tag := frame.get("fallback"):
            require(tag in {"breathe", "brace", "recoil", "flinch", "recover", "follow", "step", "lunge"}
                    or patrol and tag == "strike",
                    "review new pose adaptation")
            tags[tag] += 1
        if tag := frame.get("adaptation"):
            require(expanded and tag in {"gesture", "guard", "windup", "charge", "release"},
                    "unexpected pose adaptation")
            tags[tag] += 1
    index = meta["sprite_index"]
    animations = meta["animations"]
    raw = {a["raw_index"] for a in animations.values()}
    cameo = meta.get("source", {}).get("role") == "cameo"
    expected = set(range(1, 23)) if index < 1000 else {1, 2, 5, 8, 10}
    if cameo:
        expected = {1, 2} if index == 1208 else {1}
    elif expanded and index >= 1000 and not patrol:
        expected.update((23, 24, 25))
    require(raw == expected and len(animations) == len(expected), "era track mismatch")
    tracks, total, used = 0, 0, set()
    for animation in animations.values():
        dirs = animation["directions"]
        require(set(dirs) == {"down", "up", "left", "right"}, "missing art direction")
        for steps in dirs.values():
            require(steps, "empty art track")
            tracks += 1
            total += len(steps)
            for step in steps:
                require(0 <= step["frame"] < len(frames) and step["duration_frames"] > 0, "bad era step")
                used.add(step["frame"])
    require(len(used) == len(frames), "unreferenced frame")
    source = meta.get("source") or dict(game="ALFE", form=meta["source_form"], actor=meta["source_actor"])
    style = "gesture" if tags["gesture"] else "lunge" if tags["lunge"] else "source strike"
    return dict(id=index, source=source, frames=len(frames), adapted=dict(tags), tracks=tracks, steps=total,
                style="cameo" if cameo else "patrol" if patrol else "player" if index < 1000 else style,
                state=LOOKS.get(index, "actor"), owner="R4",
                trace=f"Inspect sheet {index} at native scale in all directions. Check foot contact, guard and strike.")


def audit(layers, routes):
    active = "legacy-art" in layers.files
    revision = next((p["revision"] for p in layers.packs if p["name"] == "legacy-art"), 0)
    expanded = revision >= 2
    cameos = revision >= 3
    sheets, portraits = {}, {}
    if active:
        from PIL import Image
        files = layers.files["legacy-art"]
        for path in sorted(files):
            if path.endswith("/sprite.json"):
                meta = json.loads(layers.winner(path).read_bytes())
                i = meta["sprite_index"]
                png = f'sprites/{meta["id"]}/sheet.png'
                require(i not in sheets and meta["sheet"] == "sheet.png" and png in files
                        and path == f'sprites/{meta["id"]}/sprite.json', "bad art sheet identity")
                sheets[i] = dict(sheet(meta, layers.winner(png), expanded), layer=layers.winners[png])
            elif path.startswith("portraits/"):
                with Image.open(layers.winner(path)) as image:
                    require(image.convert("RGBA").getbbox(), "empty era portrait")
                portraits[path] = layers.winners[path]
        faces = {48, 50, 51, 52, 54, 56, 91, 92, 93, 94}
        if expanded:
            faces.update((53, 90, 95))
        scenes = 12 * cameos + (revision >= 4)
        patrols = 56 if revision >= 5 else 0
        require(len(sheets) == 71 + expanded + scenes + patrols and set(LOOKS) <= sheets.keys()
                and sum(s["style"] == "cameo" for s in sheets.values()) == scenes
                and sum(s["style"] == "patrol" for s in sheets.values()) == patrols
                and (1208 in sheets) == (revision >= 4)
                and (1254 in sheets) == expanded and set(portraits) == {f"portraits/legacy_{i:03}.png" for i in faces}
                and len(files) == 2*len(sheets) + len(faces), "incomplete era art pack")
    source = (route.SOURCE / "art.rs").read_text(encoding="utf8")
    special = exceptional_icons(source, expanded, cameos)
    require(len(special) == (25 if cameos else 11 if expanded else 9), "review actor substitutions")
    uses = defaultdict(list)
    goals, fights = {}, defaultdict(list)
    for steps in routes.values():
        for step in steps + list(encounters.rounds(steps)):
            key = step["id"]
            i = icon(step, special) if active else step["icon"]
            stage = step.get("stage", 1)
            if active and i >= 900:
                require(i in sheets, "missing active era actor")
            record = dict(sheet=i, fallback=step["icon"], stage=stage, room=step["room"],
                          style=sheets[i]["style"] if i in sheets else "base / fallback")
            uses[i].append(f"{key}#{stage}")
            if stage == 1:
                goals[key] = record
            if step["level"]:
                fights[key].append(record)
    for i, row in sheets.items():
        row["uses"] = uses.get(i, [])
    require(len(goals) == 166 and len(fights) == 56 and sum(map(len, fights.values())) == 64,
            "review art route coverage")
    return dict(enabled=active, sheets=sheets, portraits=portraits, goals=goals,
                fights=dict(fights), uses=dict(uses),
                totals=dict(styles=dict(Counter(s["style"] for s in sheets.values())),
                            tracks=sum(s["tracks"] for s in sheets.values()),
                            steps=sum(s["steps"] for s in sheets.values()),
                            guards=sum(bool({"brace", "guard"} & s["adapted"].keys()) for s in sheets.values())),
                guest="optional::guest uses sheet 129 idle/walk only. Verify native forms 45 and 47 separately.")
