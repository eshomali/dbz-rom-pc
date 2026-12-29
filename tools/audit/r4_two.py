"""Private ALFE reference sheets and placement crosswalk. Nothing is installed."""

import argparse
from collections import Counter
from functools import lru_cache
import hashlib
import html
import json
from pathlib import Path
import struct
import tempfile

from PIL import Image

from tools.inventory.rom import Invalid, read_image, require
from . import r2_layers, r3_events, readiness_layers

ROOT = Path(__file__).resolve().parents[2]
DIRECTIONS = ("down", "up", "left", "right")
# Numbers of consecutive 12-byte frame descriptors in the US image.
# Recheck every start and end against all 150 standard descriptors below.
LENGTHS = (2, 4, 4, 4, 4, 3, 4, 4, 4, 4, 4, 2, 4, 4, 5, 3, 7, 2, 7, 7, 4, 4, 2)


def frame_header(image, p):
    return (image.half(p+4) in (0x2000, 0x6000, 0xA000)
            and image.byte(p+2) in (8, 16, 32, 64)
            and image.byte(p+3) in (8, 16, 32, 64)
            and 0x08000000 <= image.word(p+8) < 0x08000000 + len(image.data))


def sequences(image, cast):
    rows, ranges = {}, {}
    for i in range(7, 157):
        base = cast[i]["descriptor"]
        count = image.byte(base+2)
        require(0 < count <= len(LENGTHS), "Unexpected row count")
        entries = {}
        for row in range(count):
            table = base + 76 + row*16
            if not any(image.word(table+4*d) for d in range(4)):
                continue
            entries[row] = {}
            for d, name in enumerate(DIRECTIONS):
                addr = image.pointer(table+4*d, LENGTHS[row]*12)
                entries[row][name] = addr
                require(ranges.setdefault(addr, LENGTHS[row]) == LENGTHS[row], "Conflicting frame run")
        require(0 in entries, "Missing ALFE idle row")
        rows[i] = entries
    for start, count in ranges.items():
        for p in range(start, start+count*12, 12):
            require(frame_header(image, p) and (p == start or p not in ranges), "Bad ALFE frame boundary")
        end = start + count*12
        require(end in ranges or not frame_header(image, end), "Unaccounted ALFE frame")
    # The four early table entries are pointers to individual runs of
    # frames. Reading them as actor headers would consume unrelated data.
    for i, direction in enumerate(DIRECTIONS, 3):
        p = cast[i]["descriptor"]
        require(p == rows[152][4][direction] == rows[153][4][direction], "Unexpected ALFE alias")
        rows[i] = {4: {direction: p}}
    return rows


def untile(raw, w, h, flags):
    require(w*h == len(raw) and 0 < w <= 64 and 0 < h <= 64 and not (w%8 or h%8), "Bad tile dimensions")
    pixels = bytearray()
    for y in range(h):
        v = h-1-y if flags & 32 else y
        for x in range(0, w, 8):
            u = w-8-x if flags & 16 else x
            p = (v//8 * (w//8) + u//8)*64 + (v%8)*8
            strip = raw[p:p+8]
            pixels.extend(strip[::-1] if flags & 16 else strip)
    return bytes(pixels)


def renderer(image):
    palette = image.data[0x3ECEA4:0x3ECEA4 + 768]

    @lru_cache(maxsize=1024)
    def decode(p):
        x, y, w, h = struct.unpack_from("<bbBB", image.data, p)
        addr, flags = image.pointer(p+8), image.byte(p+7)
        raw = r2_layers.wfz(image, addr, w*h)
        frame = Image.frombytes("P", (w, h), untile(raw, w, h, flags))
        frame.putpalette(palette)
        frame.info["transparency"] = 0
        pose = frame.convert("RGBA")
        return pose, dict(record=p, block=addr, origin=[x, y], size=[w, h],
                          flip_x=bool(flags & 16), flip_y=bool(flags & 32),
                          transparent=pose.getbbox() is None)
    return decode


def contact(rows, decode):
    # One strip per source row and facing. Retain all holds and mirrors.
    records, left, top, right, bottom = [], 0, 0, 0, 0
    for row, facings in rows.items():
        for name, start in facings.items():
            frames = []
            for step in range(LENGTHS[row]):
                _, record = decode(start + step*12)
                x, y = record["origin"]
                w, h = record["size"]
                left, top = min(left, x), min(top, y)
                right, bottom = max(right, x+w), max(bottom, y+h)
                frames.append(dict(record, step=step))
            records.append(dict(row=row, facing=name, frames=frames))
    cw, ch = right-left+2, bottom-top+2
    width = cw * max(len(r["frames"]) for r in records)
    sheet = Image.new("RGBA", (width, ch*len(records)))
    for n, record in enumerate(records):
        for frame in record["frames"]:
            pose = decode(frame["record"])[0]
            x, y = frame["origin"]
            frame["at"] = [frame["step"]*cw+1+x-left, n*ch+1+y-top]
            sheet.paste(pose, tuple(frame["at"]))
    require(sheet.getbbox(), "Empty ALFE reference sheet")
    return sheet, dict(cell=[cw, ch], anchor=[1-left, 1-top], rows=records)


def mounted(layers, sequences, decode):
    """Compare every unmodified era cel against the source, independent of packing."""
    present, checked, changed = {}, 0, []
    for path in sorted(layers.files["legacy-art"]):
        if not path.endswith("/sprite.json"):
            continue
        meta = json.loads(layers.winner(path).read_bytes())
        src = meta.get("source")
        if src and src["game"] != "ALFE":
            continue
        actor = src["actor"] if src else meta["source_actor"]
        present.setdefault(actor, []).append(meta["sprite_index"])
        png = path.replace("sprite.json", "sheet.png")
        with Image.open(layers.winner(png)) as file:
            atlas = file.convert("RGBA")
        for i, f in enumerate(meta["frames"]):
            if f.get("adaptation") or f.get("fallback"):
                continue
            if "source_record" in f:
                p = f["source_record"]
            else:
                source = f["source"]
                p = sequences[actor][source["row"]][source["direction"]] + source["step"]*12
            pose, record = decode(p)
            x, y, w, h = (f[k] for k in ("x", "y", "w", "h"))
            crop = atlas.crop((x, y, x+w, y+h))
            if pose.size != crop.size or pose.tobytes() != crop.tobytes():
                require(layers.winners[png] == "legacy-art-overrides", "Unexpected imported ALFE pixel mismatch")
                changed.append([meta["sprite_index"], i])
            else:
                checked += 1
    # The base campaign pack can supply its own art independently of era mode.
    for path in sorted(layers.files["legacy-two"]):
        if path.endswith("/sprite.json"):
            i = json.loads(layers.winner(path).read_bytes())["sprite_index"]
            present.setdefault(i-700, []).append(i)
    require(set(present) <= sequences.keys(), "Unknown ALFE actor")
    return present, checked, changed


def role(placements, forms, alias):
    kinds = set(p["kind"] for p in placements)
    require(kinds <= {"npc", "walking_npc", "enemy"}, "Unknown source actor role")
    labels = []
    if alias:
        labels.append("shared direction")
    if forms:
        labels.append("fighter form")
    if "enemy" in kinds:
        labels.append("enemy")
    if "npc" in kinds:
        labels.append("fixed NPC")
    if "walking_npc" in kinds:
        labels.append("walking NPC")
    if not kinds:
        labels.append("no direct placement")
    return labels


def forms_trace(image, content):
    known, excluded, _, _ = r3_events._historical(image)
    areas, scripts = r3_events._areas(image, content, [])
    lists, _ = r3_events._events(image, known, excluded, areas)
    require(not any(c["native"] == 73 for s in scripts for c in s["calls"]), "Additional form script")
    changes = [dict(base=e["base"], slot=s["slot"], origins=e["origins"], args=args)
               for e in lists for s in e["steps"] for c in s.get("calls", [])
               if c["native"] == 73 for args in c["operands"]]
    pairs = {(c["base"], c["slot"], tuple(c["args"])) for c in changes}
    require(len(changes) == 13 and {(0x3B8E14, 2, (0, 55)), (0x3C33F8, 3, (0, 55)),
            (0x3B88A0, 7, (0, 53)), (0x3CCAA4, 30, (0, 53))} <= pairs, "Form assignments changed")
    return changes


def cold(image, core):
    """The same controller route as the R3 opening, starting at power on."""
    from tests import source_two
    from .cartridge import Game
    from . import r3_source_ii as original
    with Game(image, core) as game:
        source_two.flight(game)
        result = []
        for name, sequence in source_two.STEPS.items():
            source_two.buttons(game, sequence)
            form = game.u8(0x03000EA4)
            require(game.u8(0x03000E90) == 0 and form == (1 if name in ("hill", "wild") else 3),
                    "Unexpected Gohan form")
            result.append(dict(at=name, frame=game.frame, room=original.area(game), form=form,
                               actor=image.byte(0x1D967C+20*form+1), flag8=8 in original.flags(game)))
        require(result[-3]["frame"] == 36671 and not result[-3]["flag8"]
                and result[-2]["frame"] == 41599 and result[-2]["flag8"], "Gohan change boundary differs")
        return result


def spy(image, cast):
    """Connect the hidden class 74 to Newman's reveal, defeat and reward."""
    from .r3_source_ii import _message
    enemy = next(p for p in cast[146]["placements"] if p["room"] == 155 and p["index"] == 1)
    npc = next(p for p in cast[111]["placements"] if p["room"] == 155 and p["index"] == 0)
    require(enemy["enemy_class"] == 74 and enemy["condition"] == {"constant": False}
            and npc["condition"] == {"clear": 209}, "Changed basement participants")
    before, after = [image.pointer(r["event_pointer"]) for r in (npc, enemy)]
    steps = r3_events._trace(image, before)[0]
    resolution = r3_events._trace(image, after)[0]
    require((before, after) == (0x3D012C, 0x3D0490) and resolution[2]["kind"] == "compressed",
            "Changed spy events")
    words = _message(image, resolution[2]["header"]+4).lower()
    require(all(w in words for w in (b"newman", b"research", b"living", b"organisms")) and b"robot" not in words,
            "Changed spy evidence")
    for table, slot, native, args in [(steps, 5, 85, (146,)), (resolution, 4, 27, (209,)),
                                      (resolution, 8, 27, (210,)), (resolution, 10, 26, (41,))]:
        require(any(c["native"] == native and args in c["operands"] for c in table[slot]["calls"]),
                "Unexpected basement outcome")
    return dict(area=155, spy=111, opponent=146, enemy_class=74, introduction=before, defeat=after,
                flags=[209, 210], reward_item=41)


def review(image, layers, out):
    from . import r4_sources
    cast, forms, _ = r4_sources.second_cast(image, layers)
    rows = sequences(image, cast)
    decode = renderer(image)
    present, checked, changed = mounted(layers, rows, decode)
    missing = sorted(cast.keys() - present.keys())
    goals = [g for g in r4_sources.routes(1254 in present.get(54, [])) if g["game"] == "II"]
    roles, sites, assignments = {}, Counter(), Counter()
    records = set()
    for i in missing:
        actor = cast[i]
        places = actor["placements"]
        aliases = [152, 153] if i < 7 else []
        fighter = [f["form"] for f in forms if f["actor"] == i]
        labels = role(places, fighter, aliases)
        for p in places:
            sites[p["kind"]] += 1
            p["same_area_goals"] = [g["goal"] for g in goals if g["room"] == p["room"]]
            p["anchors"] = [g["goal"] for g in goals if g["room"] == p["room"] and
                            (g["source_anchor"] == ["Actor", p["index"]] or
                             g["source_anchor"] == ["Enemy", p.get("enemy_class")])]
        # A room match without an actor anchor cannot identify the Windows speaker.
        require(not any(p["anchors"] for p in places), "Additional guided actor needs direct review")
        purpose = ("form counterpart" if fighter else "no field placement" if not places
                   else "source population outside guided spawns")
        assignments[purpose] += 1
        sheet, layout = contact(rows[i], decode)
        frames = [f for row in layout["rows"] for f in row["frames"]]
        records.update(f["record"] for f in frames)
        path = out/f"actor-{i:03}.png"
        sheet.save(path)
        roles[i] = dict(**actor, forms=fighter, purpose=purpose, roles=labels, alias_of=aliases,
                        atlas=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                        cels=len(frames), hidden=sum(f["transparent"] for f in frames), **layout)
    # Include every native and cross-era substitution as a separate cue.
    # These reflect route roles, not an asserted one-to-one actor conversion.
    native = {v["sprite_index"]: v["name"] for v in json.loads(
        layers.winner("sprites/index.json").read_bytes())}
    substitutes = []
    for g in goals:
        sheet = g["installed"]
        if 0 < sheet < 900 or 1000 <= sheet < 1200:
            substitutes.append(dict(goal=g["goal"], stage=g["stage"], room=g["room"], label=g["label"],
                                    installed=sheet, fallback=g["fallback"],
                                    proxy=native[sheet] if sheet < 400 else "Legacy I actor"))
    return dict(summary=dict(reference_sheets=len(roles), mounted_actors=len(present),
                placements=dict(sites), purposes=dict(assignments), checked_imported_cels=checked,
                unique_descriptors=len(records), poses=sum(r["cels"] for r in roles.values()),
                transparent=sum(r["hidden"] for r in roles.values())), actors=roles, mounted=present,
                changed_overrides=changed, substituted_cues=substitutes, spy=spy(image, cast),
                form_changes=forms_trace(image, layers.root))


def page(data):
    esc = html.escape
    sections = []
    for i, r in data["actors"].items():
        places = ", ".join(f'{p["room"]}/{p["index"]}' for p in r["placements"]) or "No field placement"
        rows = ", ".join(map(str, dict.fromkeys(v["row"] for v in r["rows"])))
        directions = r["rows"][0]["facing"] if r["alias_of"] else "down, up, left, right"
        sections.append(f'<details id="actor-{i}"><summary>{i} · {esc(", ".join(r["roles"]))} · '
                        f'{len(r["placements"])} placements · {r["cels"]} cels</summary>'
                        f'<p>Area / index — {esc(places)}</p><p>Rows {esc(rows)} · {directions}</p>'
                        f'<img loading="lazy" src="{r["atlas"]}" alt="Actor {i} contact sheet"></details>')
    cues = "".join(f'<li>{esc(c["goal"])} · {c["installed"]} · {esc(c["proxy"])}</li>'
                   for c in data["substituted_cues"])
    return """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Legacy II source references</title>
<style>body{background:#122026;color:#f2fbf8;font:16px/1.5 system-ui;max-width:64rem;margin:auto;padding:1rem}
details{padding:.55rem;border-bottom:1px solid #537171}summary{cursor:pointer}p{color:#cce2dd}
img{background:#354652;image-rendering:pixelated;max-width:100%;height:auto}</style>
<h1>Legacy II · Private source references</h1>
<p>Raw animation strips in source row order. Each facing occupies one line, with frames from left to right.
The first four entries each share a single direction of row 4 with 152 and 153.
These sheets are outside the installed game. Visual review is pending.</p>
""" + f"<details><summary>Expected role substitutions</summary><ul>{cues}</ul></details>" + "".join(sections)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("two", type=Path)
    parser.add_argument("--content", type=Path, default=ROOT/"userdata/content")
    parser.add_argument("--core", type=Path, help="Optional local mGBA core for a fresh controller replay")
    args = parser.parse_args()
    try:
        name, _, image = read_image(args.two)
        require(name == "legacy2", "Expected standalone US Legacy II")
        parent = ROOT/"checks/r4"
        require(parent.resolve() == parent, "Use a private project directory")
        parent.mkdir(parents=True, exist_ok=True)
        out = Path(tempfile.mkdtemp(prefix="reference-ii-", dir=parent))
        data = review(image, readiness_layers.Layers(args.content), out)
        if args.core:
            data["cold_opening"] = cold(image, args.core)
        (out/"references.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf8")
        (out/"index.html").write_text(page(data), encoding="utf8")
        print(out/"index.html")
        print(json.dumps(data["summary"]))
    except (Invalid, KeyError, OSError, ValueError, IndexError) as ex:
        parser.error(str(ex))


if __name__ == "__main__":
    main()
