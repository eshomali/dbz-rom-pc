"""Private three-campaign R4 shot inventory. No copy of the mounted art leaves its folder."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

from tools.era_review import FEATURED, PLAYERS
from tools.inventory.rom import KNOWN, Invalid, read_image, require
from . import r4_sources as source, readiness_art, readiness_layers, route

ROOT = Path(__file__).resolve().parents[2]
ART = "legacy-art"
MODES = ("installed", "fallback")
CODES = {"ALGE": "I", "ALFE": "II"}


def frames(meta, png):
    from PIL import Image
    with Image.open(png) as file:
        image = file.convert("RGBA")
    digest = hashlib.sha256()
    digest.update(str(image.size).encode())
    digest.update(image.tobytes())
    blanks, used = [], Counter()
    for i, frame in enumerate(meta["frames"]):
        x, y, w, h = (frame[k] for k in ("x", "y", "w", "h"))
        require(0 <= x < x+w <= image.width and 0 <= y < y+h <= image.height, "Out-of-bounds sprite")
        if not image.crop((x, y, x+w, y+h)).getbbox():
            blanks.append(i)
    tracks = 0
    for action in meta["animations"].values():
        for steps in action["directions"].values():
            tracks += 1
            for step in steps:
                i = step["frame"]
                require(0 <= i < len(meta["frames"]) and step["duration_frames"] > 0, "Invalid sprite step")
                used[i] += 1
    return dict(blanks=blanks, tracks=tracks, steps=sum(used.values()), rgba_sha256=digest.hexdigest(),
                unused=sorted(set(range(len(meta["frames"]))) - used.keys()))


def capture(layers, path):
    from PIL import Image
    owner = layers.winners[path]
    file = layers.winner(path)
    require(file.resolve().is_relative_to(layers.root.resolve()) and file.suffix == ".png",
            "Expected image in the mounted pack")
    with Image.open(file) as png:
        require(png.format == "PNG" and png.convert("RGBA").getbbox(), "Empty or invalid image")
    return dict(image=owner + "/" + path, layer=owner, sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                draws=[], review="pending")


def catalog(layers, art, native, cast, forms, faces):
    sheets, portraits, duplicate = {}, {}, defaultdict(list)
    names = {**FEATURED, **PLAYERS, 1254: "Prologue mentor"}
    for path in sorted(layers.winners):
        if not (path.startswith("sprites/") and path.endswith("/sprite.json")):
            continue
        meta = json.loads(layers.winner(path).read_bytes())
        i = meta["sprite_index"]
        require(i not in sheets and path == f'sprites/{meta["id"]}/sprite.json' and meta["sheet"] == "sheet.png",
                "Inconsistent or duplicate sprite")
        owner = layers.winners[path]
        pack = owner.removesuffix("-overrides")
        png = path.removesuffix("sprite.json") + "sheet.png"
        data = dict(sheet=i, name=names.get(i, meta.get("name", meta["id"])), category=meta["category"],
                    pack=pack, metadata=owner + "/" + path, uses=[], shared=[], frames=meta["frames"],
                    animations=meta["animations"], body_box=meta.get("body_box"), **capture(layers, png),
                    **frames(meta, layers.winner(png)))
        if pack == "base":
            require(i in native["sheets"], "Unknown III sheet")
            data.update(game="III", forms=native["sheets"][i]["forms"])
        else:
            if pack == ART:
                state = art["sheets"][i]
                src = state["source"]
                game, actor = CODES[src["game"]], src["actor"]
                data.update(style=state["style"], adapted=state["adapted"], state=state["state"])
                if "form" in src:
                    f = forms[src["form"]]
                    require(f["actor"] == actor, "Wrong Legacy II form")
                    if i in faces:
                        require(faces[i] == f'portraits/legacy_{f["portrait"]:03}.png', "Wrong form portrait")
                    data.update(source_form=src["form"], portrait=faces.get(i))
                    f["sheet"] = i
            else:
                require(pack in ("legacy-one", "legacy-two"), "Unknown sprite pack")
                game, actor = ("I", i-400) if pack == "legacy-one" else ("II", i-700)
                data.update(style="fallback")
            data.update(game=game, actor=actor)
            cast[game][actor]["sheets"].append(i)
        duplicate[data["rgba_sha256"]].append(i)
        sheets[i] = data
    for ids in duplicate.values():
        for i in ids:
            sheets[i]["shared"] = sorted(set(ids) - {i})
    for i, path in native["portraits"].items():
        forms_using = [j for j, f in native["forms"].items() if i in f["portraits"]]
        portraits[path] = dict(id=i, game="III", forms=forms_using, **capture(layers, path))
    for path in art["portraits"]:
        users = [i for i, p in faces.items() if path == p]
        portraits[path] = dict(id=int(path[-7:-4]), game="II", sheets=users, **capture(layers, path))
    require(set(faces.values()) <= portraits.keys(), "Missing menu portrait")
    require(Counter(s["pack"] for s in sheets.values()) ==
            Counter({"base": 297, "legacy-one": 32, "legacy-two": 19, ART: len(art["sheets"])}),
            "Review mounted sprite count")
    return sheets, portraits


def anchored(rows, cast, sheets):
    """The point used by install::anchor need not be the character shown there."""
    locations = defaultdict(list)
    for game, actors in cast.items():
        for i, actor in actors.items():
            for placement in actor["placements"]:
                locations[game, placement["room"]].append((placement["index"], i, placement.get("enemy_class")))
    for row in rows:
        anchor, *args = row["source_anchor"]
        if anchor not in ("Actor", "Enemy"):
            continue
        game = row["game"]
        matches = sorted((index, i) for index, i, enemy in locations[game, row["room"]]
                         if (index if anchor == "Actor" else enemy) == args[0])
        require(matches, "Missing source actor anchor")
        index, actor = matches[0]
        row["anchor_actor"] = dict(actor=actor, index=index)
        for mode in MODES:
            target = sheets.get(row[mode], {})
            row["anchor_actor"][mode] = (
                "no marker" if not target else "native substitute" if target["game"] == "III"
                else "same actor" if (target["game"], target["actor"]) == (game, actor)
                else "other actor"
            )
        cast[game][actor].setdefault("anchors", []).append([row["goal"], row["stage"]])


def attach(rows, sheets):
    keys = {}
    for row in rows:
        key = (row["goal"], row["stage"])
        require(key not in keys, "Repeated guided stage")
        keys[key] = row
        row["observed"] = {mode: [] for mode in MODES}
        for mode in MODES:
            i = row[mode]
            if i:
                require(i in sheets and (mode == "installed" or sheets[i]["pack"] != ART),
                        "Missing binding or disabled-pack dependency")
                roles = ["marker"] if row["stage"] == 1 else []
                if row["combat"]:
                    roles.append("opponent")
                sheets[i]["uses"].append(dict(goal=key[0], stage=key[1], mode=mode, roles=roles))
            else:
                require(not row["combat"], "Invisible encounter")
    return keys


def observe(rows, sheets, portraits, mode, record):
    """Attach one measured draw. A probe may never satisfy a campaign draw."""
    goal, stage, role = record["goal"], record["stage"], record["role"]
    sheet, frame, form = record["sheet"], record["frame"], record.get("form")
    active = mode == "installed"
    require(mode in MODES and record["era"] is active and type(record["probe"]) is bool,
            "Wrong art mode or missing observation context")
    require(isinstance(goal, str) and type(stage) is int and stage >= 1 and type(record["room"]) is int
            and role in ("opponent", "marker", "body", "guest", "portrait", "menu", "status", "save", "scene"),
            "Malformed draw")
    if role == "status":
        # Menu diagnostics log portrait numbers, which overlap stock sprite IDs.
        require(active and type(sheet) is int and frame == 0, "Unexpected status draw")
        path = f"portraits/legacy_{sheet:03}.png"
        require(path in portraits, "Unknown status portrait")
        target = portraits[path]
    elif isinstance(sheet, str):
        require(sheet in portraits and frame is None and role in ("portrait", "menu", "save", "scene"),
                "Unknown portrait")
        target = portraits[sheet]
    else:
        require(type(sheet) is int and sheet in sheets and type(frame) is int
                and 0 <= frame < len(sheets[sheet]["frames"]), "Unknown sheet or cel")
        target = sheets[sheet]
    require(active or target["layer"].removesuffix("-overrides") != ART, "Disabled pack draw")
    if form in (55, 56) and role == "body":
        require((912 <= sheet <= 918) if active else sheet == 828, "Future Trunks identity")
    if goal.startswith("iii.form."):
        require(record["probe"] and form in target["forms"] and goal == f"iii.form.{form}",
                "Incorrect III form fixture")
    if role == "guest":
        require((sheet == 129) == (form == 47), "Incorrect guest body")
        if form == 45:
            require(goal.startswith("iii.dojo."), "Unresolved form outside the Dojo")
    if goal.startswith("ii.journal.") and role in ("guest", "portrait"):
        require(form == 47 and (role, sheet) in (("guest", 129), ("portrait", "portraits/portrait_068_hercule.png")),
                "Journal guest mismatch")
    row = rows.get((goal, stage))
    if row is not None and role in ("opponent", "marker"):
        require(row[mode] == sheet and (role != "opponent" or row["combat"]), "Wrong guided binding")
    if not record["probe"] and role in ("marker", "opponent", "body"):
        require(row is not None, "Unknown guided draw")
        if role not in row["observed"][mode]:
            row["observed"][mode].append(role)
    target["draws"].append(record)


def windows_log(raw):
    # Windows PowerShell can redirect native-program output as UTF-16 LE.
    encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    return raw.decode(encoding, errors="replace")


def read_draws(path, mode, keys, sheets, portraits):
    raw = path.read_bytes()
    text = windows_log(raw)
    require("test result: ok." in text and "test result: FAILED" not in text and "panicked at" not in text and
            text.rfind("test result: ok.") > text.rfind("R4 draw "), "Incomplete or failed Windows run")
    seen, probes = Counter(), Counter()
    for line in text.splitlines():
        if "R4 draw " in line:
            record = json.loads(line.split("R4 draw ", 1)[1])
            observe(keys, sheets, portraits, mode, record)
            (probes if record["probe"] else seen)[record["role"]] += 1
    require(seen or probes, "Missing R4 draw diagnostics")
    return dict(mode=mode, sha256=hashlib.sha256(raw).hexdigest(), observed=dict(seen), probes=dict(probes))


def summarize(cast, native, sheets, portraits, rows):
    summary = dict(approved=0, sheets=len(sheets), portraits=len(portraits), bindings=len(rows),
                   frames=sum(len(s["frames"]) for s in sheets.values()),
                   tracks=sum(s["tracks"] for s in sheets.values()), steps=sum(s["steps"] for s in sheets.values()),
                   blanks=[[i, j] for i, s in sheets.items() for j in s["blanks"]], coverage={},
                   unresolved_iii=len(native["unresolved"]), sources={}, evidence={})
    for title, refs in {**cast, "III": native["sheets"]}.items():
        summary["sources"][title] = dict(refs=len(refs), placements=sum(len(r["placements"]) for r in refs.values()),
                                         without_sheet=[i for i, r in refs.items() if not r.get("sheets", True)])
    for mode in MODES:
        missing = defaultdict(list)
        observed = Counter()
        for row in rows:
            roles = row["observed"][mode]
            needed = ["body"] if row["stage"] == 1 else []
            if row[mode] and row["stage"] == 1:
                needed.append("marker")
            if row["combat"]:
                needed.append("opponent")
            for role in needed:
                if role in roles:
                    observed[role] += 1
                else:
                    missing[role].append(f'{row["goal"]}#{row["stage"]}')
        summary["coverage"][mode] = dict(
            confirmed=dict(observed), missing=dict(missing),
            anchor_matches=dict(Counter(r["anchor_actor"][mode] for r in rows if "anchor_actor" in r)))
        all_draws = [d for s in (*sheets.values(), *portraits.values()) for d in s["draws"]
                     if d["era"] == (mode == "installed")]
        summary["evidence"][mode] = dict(
            observed=dict(Counter(d["role"] for d in all_draws if not d["probe"])),
            probes=dict(Counter(d["role"] for d in all_draws if d["probe"])),
            dynamic_guest=sorted({d["sheet"] for d in all_draws if d.get("form") == 45 and d["role"] == "guest"}))
    return summary


def script_lines(paths):
    seen = set()
    for path in paths:
        sources = sorted(path.rglob("stderr.log")) if path.is_dir() else [path]
        require(sources, f"No script dispatch logs in {path}")
        for file in sources:
            require(file.resolve() not in seen, "Duplicate script log")
            seen.add(file.resolve())
            text = windows_log(file.read_bytes())
            require("panicked at" not in text and "test result: FAILED" not in text, "Failed script replay")
            yield from text.splitlines()


def inventory(one, two, content, logs=(), dispatch=()):
    name1, digest1, image1 = read_image(one)
    name2, digest2, image2 = read_image(two)
    require((name1, name2) == ("legacy1", "legacy2"), "Expected Legacy I and II in that order")
    layers = readiness_layers.Layers(content)
    packs = {p: json.loads((content/p/"pack.json").read_bytes()) for p in ("legacy-one", "legacy-two", "base")}
    require(packs["legacy-one"]["inputs"] == [digest1, digest2] and packs["legacy-two"]["inputs"] == [digest2]
            and KNOWN.get(packs["base"]["source_rom"]["sha1"]) == "buu", "Unexpected mounted inputs")
    art = readiness_art.audit(layers, route.read_routes())
    require(art["enabled"], "Install era art for the paired review")
    expanded = 1254 in art["sheets"]
    cast2, forms, fighters = source.second_cast(image2, layers)
    for f in forms:
        f["portrait"] = image2.byte(0x1D967C+20*f["form"]+2)-8
    cast = {"I": source.first(image1, layers), "II": cast2}
    for refs in cast.values():
        for actor in refs.values():
            actor["sheets"] = []
    native = source.native(content/"base", script_lines(dispatch))
    faces = source.faces((route.SOURCE.parent/"menu/party_art.rs").read_text(encoding="utf8"), expanded)
    sheets, portraits = catalog(layers, art, native, cast, forms, faces)
    rows = source.routes(expanded, cameos=1000 in art["sheets"])
    anchored(rows, cast, sheets)
    keys = attach(rows, sheets)
    evidence = [read_draws(path, mode, keys, sheets, portraits) for mode, path in logs]
    require(len(set(r["sha256"] for r in evidence)) == len(evidence), "Duplicate run supplied")
    return dict(summary=summarize(cast, native, sheets, portraits, rows), layers=layers.packs,
                era=art["totals"], cast=cast, forms_ii=forms, fighters_ii=fighters, native=native,
                sheets=sheets, portraits=portraits, bindings=rows, faces=faces, runs=evidence)


def private(folder):
    root = ROOT / "checks"
    require(root.resolve() == root and folder.resolve().is_relative_to(root), "Keep review data under checks")
    for name in ("shots.json", "index.html"):
        require((folder/name).resolve().parent == folder.resolve(), "Unsafe review output")
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("one", type=Path)
    parser.add_argument("two", type=Path)
    parser.add_argument("--require-routes", action="store_true", help="Require all guided draws in both modes")
    parser.add_argument("--require-rooms", action="store_true", help="Require a framebuffer match by room, sheet and role in both modes")
    parser.add_argument("--content", type=Path, default=ROOT/"userdata/content")
    parser.add_argument("--out", type=Path, default=ROOT/"checks/r4/inventory")
    parser.add_argument("--log", type=Path, action="append", default=[])
    parser.add_argument("--fallback-log", type=Path, action="append", default=[])
    parser.add_argument("--atlas", type=Path, help="Native isolated render report")
    parser.add_argument("--readiness", type=Path, help="Cross-reference R4 readiness items")
    parser.add_argument("--pixels", type=Path, action="append", default=[],
                        help="Private folder of verified framebuffer replays (repeatable)")
    parser.add_argument("--script-log", type=Path, action="append", default=[],
                        help="Native dispatch log or directory containing per-run stderr.log files")
    args = parser.parse_args()
    try:
        out = private(args.out)
        logs = [("installed", p) for p in args.log] + [("fallback", p) for p in args.fallback_log]
        data = inventory(args.one, args.two, args.content, logs, args.script_log)
        require(not args.require_rooms or (args.pixels and args.require_routes),
                "Use --require-rooms with --require-routes and --pixels")
        require(bool(args.pixels) == bool(args.atlas), "Use --pixels and --atlas together")
        if args.pixels:
            from . import r4_pixels
            r4_pixels.attach(data, out, args.pixels, args.atlas, private)
        if args.readiness:
            from . import r4_register
            require(args.pixels and args.require_routes, "Readiness needs framebuffer and route evidence")
            data["register"] = r4_register.review(data, json.loads(args.readiness.read_bytes()))
        out.mkdir(exist_ok=True, parents=True)
        (out/"shots.json").write_text(json.dumps(data, ensure_ascii=True, separators=(",", ":")), encoding="utf8")
        from .r4_view import write
        write(data, args.content, out)
        print(out/"index.html")
        overview = data["summary"]
        print(json.dumps({key: overview[key] for key in ("sheets", "portraits", "frames", "tracks", "steps", "approved")}))
        for mode in MODES:
            coverage = overview["coverage"][mode]
            missing = {k: len(v) for k, v in coverage["missing"].items()}
            print(mode, "confirmed", coverage["confirmed"], "missing", missing)
        if args.require_routes:
            require(all(not overview["coverage"][mode]["missing"] for mode in MODES), "Missing guided draws")
        if args.require_rooms:
            rooms = data["pixels"]["roles"]
            require(not rooms["missing"] and all(rooms["coverage"].get(mode) == overview["coverage"][mode]["confirmed"]
                    for mode in MODES), "Missing visual evidence for guided rooms")
    except (Invalid, KeyError, OSError, ValueError, IndexError) as ex:
        parser.error(str(ex))


if __name__ == "__main__":
    main()
