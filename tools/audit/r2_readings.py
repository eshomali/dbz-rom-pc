"""Install private Legacy I field dialogue without rewriting any map or save identity."""
import argparse
import hashlib
import json
from pathlib import Path
import textwrap

from tools.inventory.rom import Invalid, read_image, require
from .first import _zone
from .story_first import _conversation

ROOT = Path(__file__).resolve().parents[2]
DIGEST = "3fc7eb8da3d1c97aebfa9d0c055b4eeede91d6c4"


def validate(payload):
    require(hashlib.sha1(payload, usedforsecurity=False).hexdigest() == DIGEST,
            "Field pages differ from the US layout")
    return {f"a{row['room']:02}.zone{row['zone']:03}": row for row in json.loads(payload)}


def pages(text):
    require(text and text.isascii() and text.isprintable(), "Unexpected field text encoding")
    lines = textwrap.wrap(text, width=34, break_on_hyphens=False)
    require(lines, "Empty field notice")
    return ["\n".join(lines[n:n+2]) for n in range(0, len(lines), 2)]


def field_text(rom, at):
    rom.text_ref(at)
    start = rom.pointer(at)
    return rom.data[start:rom.data.index(b"\0", start)].decode("ascii")


def inspect(path, root):
    game, digest, rom = read_image(path)
    require(game == "legacy1", "Use the standalone US Legacy I cartridge")
    manifest = json.loads((root / "pack.json").read_bytes())
    require(manifest["id"] == "legacy-one" and manifest["inputs"][0] == digest,
            "Cartridge differs from installed Legacy I")
    records = []
    for room in range(42):
        src = json.loads((root / f"maps/l1_{room:02}/source.json").read_bytes())
        region = rom.pointer(rom.pointer(0x1CA09C + room*4, 52) + 20, 44)
        links = rom.indirect(region + 28, rom.word(region + 24), 4)
        require(len(links) == len(src["zones"]), "Different zone count")
        for index, link in enumerate(links):
            obj = rom.pointer(link, 16)
            kind, zone = _zone(rom, obj)
            if kind not in {"event", "message"}:
                continue
            require(zone == src["zones"][index], "Different source region")
            if kind == "message":
                rows = [field_text(rom, obj + 16)]
            else:
                talk, entry = zone["talk"]
                first = rom.pointer(0x15BF28 + 4*talk, 8)
                conversation = _conversation(rom, first)
                rows = []
                for n in range(entry, len(conversation)):
                    if conversation[n][0] == 255:
                        break
                    rows.append(field_text(rom, first + 8*n + 4))
                require(rows and n == entry + len(rows), "Missing conversation boundary")
            records.append(dict(room=room, zone=index, source=zone, rows=len(rows),
                                pages=[p for text in rows for p in pages(text)]))
    require(len(records) == 59 and sum(r["rows"] for r in records) == 83, "Field text layout changed")
    return json.dumps(records, sort_keys=True, separators=(",", ":")).encode("ascii")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--content", type=Path, default=ROOT / "userdata/content")
    parser.add_argument("--install", action="store_true", help="create the private sidecar if absent")
    args = parser.parse_args()
    root = args.content / "legacy-one"
    try:
        raw = inspect(args.image, root)
        validate(raw)
        file = root / "field-notes.json"
        if args.install and not file.exists():
            with file.open("xb") as output:
                output.write(raw)
        if file.exists():
            require(file.read_bytes() == raw, "Existing field notes differ. Preserve them before reimport.")
        print("Legacy I field dialogue", len(json.loads(raw)), "regions,",
              sum(len(row["pages"]) for row in json.loads(raw)), "pages,",
              hashlib.sha1(raw, usedforsecurity=False).hexdigest(),
              "installed and matched" if file.exists() else "dry run")
    except (Invalid, OSError, UnicodeError, ValueError, KeyError, IndexError) as exc:
        parser.error(str(exc) if isinstance(exc, Invalid) else "Unreadable source, layout or destination")


if __name__ == "__main__":
    main()
