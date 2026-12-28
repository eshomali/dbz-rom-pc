"""Check or install Legacy I dialogue locally from the owner's standalone US image."""

import argparse
import hashlib
import json
from pathlib import Path
from collections import defaultdict

from tools.inventory.rom import Invalid, read_image, require
from .r2_readings import ROOT, field_text, pages
from . import story_first

ENDING_DIGEST = "ce589d8397d04833afc533c85aa86e9b7b82c016"
INDEX_DIGEST = "bb1af46d0ad435424682fd31929af655ac38052c"
DIGEST = "56b0bcf67c0e2c4a4b17a0f88fbd98ab526f975a"


def encode(rom):
    groups = []
    for slot in rom.records(0x15BF28, 80, 4):
        start = rom.pointer(slot, 8)
        group = []
        for index, (speaker, nxt) in enumerate(story_first._conversation(rom, start)):
            text = [] if speaker == 255 else pages(field_text(rom, start + 8 * index + 4))
            group.append(dict(speaker=speaker, next=nxt, pages=text))
        require(group[-1]["speaker"] == 255, "Missing conversation boundary")
        groups.append(group)
    return json.dumps(groups, sort_keys=True, separators=(",", ":")).encode("ascii")


def validate(payload):
    require(hashlib.sha1(payload, usedforsecurity=False).hexdigest() == DIGEST,
            "Legacy I dialogue differs from the checked US layout")
    return json.loads(payload)


# These are adapter decisions about *when* a source call belongs. The actual
# set and entry always come from a resolved caller. For merged beats play
# deliveries on return, not on collecting the corresponding items.
APPROACH = {
    "island.roshi": "a00.actor000",
    "island.return": "q00.task01 q01.task01 q02.task01",
    "rescue.girl": "q04.task00", "rescue.home": "q05.task00",
    "crater": "a09.actor001", "raditz": "q22.task00", "yemma": "a10.actor000",
    "princess": "q25.task00",
    "spirit.east": "q27.task00", "spirit.south": "q28.task00", "spirit.west": "q29.task00",
    "spirit.guide": "q27.task01 q28.task01 q29.task01",
    "kai": "q35.task00", "revive": "q38.task00 q39.task00",
    "snow.child": "q40.task00", "city.home": "q41.task00",
    "nappa": "q49.task00", "namek": "a24.actor000", "recoome": "q56.task00",
    "burter": "q58.task00", "jeice": "q60.task00", "ginyu": "q62.action00",
    "ship": "a36.actor000", "frieza.first": "q64.task00",
    "detour.nest": "q06.task01", "detour.sail": "q16.task01",
    "detour.sue": "q18.task00", "detour.cat": "q20.task00", "detour.pet": "q20.task01",
    "detour.lab": "q42.task00 q43.task01", "detour.west": "a25.actor000",
    "detour.east": "a26.actor000", "detour.north": "a27.actor000",
    "tien": "q12.task00", "chiaotzu": "q13.task00", "yamcha": "q14.task00",
    "puar": "q15.task00", "river.warning": "q74.action00", "solar": "q71.action01",
}
COMPLETE = {
    "island.return": "q03.action02 q03.action03",
    "bridge.cross": "q11.action00", "raditz": "q23.action01",
    "princess": "q73.action00", "spirit.guide": "q30.action00 q31.task00 q31.action01",
    "fruit": "q33.action00 q33.action02", "bubbles": "q36.action00",
    "gregory": "q37.action00 q37.action01", "beam": "q37.action06",
    "nappa": "q50.action01", "vegeta": "q51.action01 q52.action02",
    "relic.last": "q54.action00", "seal.east": "q55.action03",
    "recoome": "q57.action00", "burter": "q59.action00", "jeice": "q61.action00",
    "swap": "q63.action01", "restore": "q63.action02", "tank": "q70.action00",
    "frieza.first": "q65.action02", "frieza.second": "q66.action02",
    "rage": "q67.action02", "frieza.final": "q68.action01",
}


def callers(rom):
    """Resolve direct stock selectors. A task watching talk also needs a speaker."""
    refs = defaultdict(list)
    scenes = defaultdict(list)
    actors = {}

    def call(group, entry, origin):
        refs[origin].append((group, entry))

    placed = story_first._rooms(rom, call)
    for (room, i), (_, group) in placed.items():
        if group is not None:
            key = f"a{room:02}.actor{i:03}"
            actors[room, *refs[key][0]] = key
    for i, q in enumerate(story_first._quests(rom, call, scenes)):
        record = rom.pointer(0x5439E0 + i * 4, 20)
        links = rom.indirect(record + 8, rom.word(record + 4), 4)
        for task, link in zip(q["tasks"], links, strict=True):
            key = task["id"]
            if task["kind"] == "after_talk":
                speaker = actors.get((task["room"], *refs[key][0]))
                require(speaker and refs[key] == refs[speaker], "Missing first-game conversation owner")
            elif task["kind"] == "escort":
                # The receiver calls this pair. +10 is the returning
                # follower's separate global set, not a second start.
                obj = rom.pointer(link, 16)
                call(rom.byte(obj + 8), rom.byte(obj + 9), key)
    for scene in story_first._scenes(rom, call, scenes):
        for source in scene["quests"]:
            refs[source] = [(v["conversation"], v["entry"]) for v in scene["calls"]]
    return dict(refs)


def resolve(refs, groups, selector):
    result = []
    for key in selector.split():
        require(refs.get(key), "Missing objective conversation caller")
        for group, entry in refs[key]:
            require(0 <= group < len(groups) and 0 <= entry < len(groups[group])
                    and groups[group][entry]["speaker"] != 255, "Bad objective conversation start")
            result.append((group, entry))
    return result


def objective_calls(rom, groups=None):
    """Preserve receipt order. Scene calls are dialogue only, without camera commands."""
    groups = groups if groups is not None else validate(encode(rom))
    refs = callers(rom)
    return {"i." + key: dict(approach=resolve(refs, groups, APPROACH.get(key, "")),
                             complete=resolve(refs, groups, COMPLETE.get(key, "")))
            for key in sorted(APPROACH.keys() | COMPLETE.keys())}


def index_bytes(rom, groups):
    return json.dumps(objective_calls(rom, groups), sort_keys=True, separators=(",", ":")).encode("ascii")


def ending_bytes(rom):
    """The last scene contains a standalone text command outside the 80 sets."""
    selectors = []
    for slot in rom.records(0x15A778, 22, 8):
        for link in rom.indirect(slot + 4, rom.word(slot), 4):
            cmd = rom.pointer(link, 4)
            if rom.pointer(cmd) == 0xDF15:
                selectors.append((slot, cmd))
    require(len(selectors) == 1 and selectors[0][0] == 0x15A778 + 21 * 8,
            "Expected one standalone message in the ending")
    output = pages(field_text(rom, selectors[0][1] + 4))
    raw = json.dumps(output, separators=(",", ":")).encode("ascii")
    require(hashlib.sha1(raw, usedforsecurity=False).hexdigest() == ENDING_DIGEST,
            "Legacy I ending differs from the checked layout")
    return raw


def save(dest, raw, install):
    if install and not dest.exists():
        with dest.open("xb") as stream:
            stream.write(raw)
    if dest.exists():
        require(dest.read_bytes() == raw, "Existing dialogue differs. Preserve it before reimport.")


def inspect(path, root, install=False):
    game, digest, rom = read_image(path)
    require(game == "legacy1", "Use the standalone US Legacy I image")
    manifest = json.loads((root / "pack.json").read_bytes())
    require(manifest["id"] == "legacy-one" and manifest["inputs"][0] == digest,
            "Source differs from installed Legacy I")
    raw = encode(rom)
    groups = validate(raw)
    index = index_bytes(rom, groups)
    require(hashlib.sha1(index, usedforsecurity=False).hexdigest() == INDEX_DIGEST,
            "Legacy I dialogue index differs from the checked layout")
    ending = ending_bytes(rom)
    files = {root / "dialogue.json": raw, root / "dialogue-index.json": index,
             root / "dialogue-ending.json": ending}
    for dest, payload in files.items():
        save(dest, payload, False)
    if install:
        for dest, payload in files.items():
            save(dest, payload, True)
    return dict(installed=all(path.exists() for path in files), groups=len(groups),
                objectives=len(json.loads(index)), index_digest=INDEX_DIGEST, entries=sum(map(len, groups)),
                ending_pages=len(json.loads(ending)), ending_digest=ENDING_DIGEST,
                pages=sum(len(r["pages"]) for rows in groups for r in rows), digest=DIGEST)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--content", type=Path, default=ROOT / "userdata/content")
    parser.add_argument("--install", action="store_true", help="create missing dialogue sidecars")
    args = parser.parse_args()
    try:
        print(json.dumps(inspect(args.image, args.content / "legacy-one", args.install)))
    except Invalid as exc:
        parser.error(str(exc))
    except (OSError, UnicodeError, ValueError, KeyError, IndexError, TypeError):
        parser.error("Unreadable source, layout or destination")


if __name__ == "__main__":
    main()
