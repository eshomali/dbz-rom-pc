"""Replay map side trips from earned Phase 8H slots, or review a private replay archive."""
import argparse
import json
import re
from pathlib import Path
import tempfile

from campaign import check, CONTENT, CONTINUE, EXE
from legacy_one import read
from phase8h import CHECKS, SLOT, digest, private
from r6_continuous import launch
from replay_trace import commands


CHAMBER = {"6-8", "6-10", "6-11", "6-12"}
SCENES = {"7-4": {273, 306}, "20-8": {462, 478, 479, 480}, "20-9": {478, 480}}
ORPHAN = "19-6"
EXCLUDED = set(SCENES) | {ORPHAN}
RELOAD = "N125,A2,N40,A2,N142,A1,N4,A1,N94"


def load(path):
    return json.loads(private(path).read_bytes())


def key(area):
    return f"{area[0]}-{area[1]}"


def scene_calls(sources):
    calls = {room: set() for room in EXCLUDED}
    for name, text in sources:
        for cmd, world, area in re.findall(r"\b(load_scene|warp(?:_fade)?)\s*\(\s*(\d+)\s*,\s*(\d+)\s*,", text):
            room = f"{world}-{area}"
            if room in calls:
                check(cmd == "load_scene", f"Recheck warp to {room}")
                calls[room].add(name)
    for room in calls:
        check(calls[room] == {f"s{n}" for n in SCENES.get(room, ())}, f"Changed scene access to {room}")


def room_table():
    def content(name):
        return json.loads((CONTENT / "base" / name).read_bytes())

    records = content("world/visited.json")["records"]
    bits = [(key((a["world"], a["area"])), a["flag"]) for r in records for a in r["areas"]]
    ui = content("ui/mapscreen/area_maps.json")["records"]
    drawn = [(key((m["world"], m["area"])), 448 + m["bit"]) for r in ui for m in r["rooms"]
             if any(m["map2"]) and m["rect1"] and m["rect2"]]
    check(len(bits) == len(dict(bits)) == len(set(dict(bits).values())) == 410
          and sorted(bits) == sorted(drawn), "Changed or ambiguous map register")
    edges = content("world/graph.json")["edges"]
    areas = {a["key"]: a for a in content("world/areas.json")["areas"]}
    for room, incoming in {"7-4": {"7-3"}, "20-8": {"20-9"}, "20-9": {"20-8"}, ORPHAN: set()}.items():
        check(not areas[room]["objects"] and {e["from"] for e in edges if e["to"] == room} == incoming,
              f"Recheck access to {room}")
    check([e["rect"] for e in edges if e["to"] == "7-4"] == [dict(x=216, y=32, w=33, h=9)],
          "Changed stadium entrance")
    scene_calls((p.stem, p.read_text("utf8")) for p in (CONTENT / "base/scripts").glob("*/*.rhai"))
    return dict(bits)


def registered(doc, table):
    flags = doc["story"]["flags"]
    check(all(type(b) is int and 0 <= b <= 255 for b in flags), "Invalid flag bytes")
    return {room for room, bit in table.items() if bit // 8 < len(flags) and flags[bit // 8] & (1 << (bit % 8))}


def coverage(rooms, original, post, chamber):
    check(len(rooms) == 410 and len(original) == 371 and EXCLUDED | CHAMBER <= rooms - original,
          "Expected the completed route with 39 unregistered rooms")
    check(chamber == CHAMBER and len(post) == 31 and not post & chamber
          and post | chamber | EXCLUDED == rooms - original, "Missing or overlapping field evidence")


def field_samples(samples, seen):
    observed = {f: (key(a), run, busy, player) for f, a, _, run, busy, player, _ in samples}
    check(len(observed) == len(samples), "Duplicate observation")
    for room, f in seen.items():
        check(observed.get(f) == (room, False, False, True), f"No free control at {room}")


def cinematic(samples, room):
    hits = [s for s in samples if key(s[1]) == room]
    check({s[6] for s in hits} == SCENES[room]
          and all(s[3:6] == [True, True, False] for s in hits), f"Recheck cinematic {room}")
    return len(hits)


def verify_slots(before, saved, cold, table, expected):
    rooms = registered(saved, table)
    previous = registered(before, table)
    check(not previous & expected and rooms == previous | expected and not rooms & EXCLUDED,
          "Lost or unexpected rooms")
    check(saved["story"]["flags"] == cold["story"]["flags"] and saved["progress"] == cold["progress"]
          and saved["room"] == cold["room"] and before["story"]["play_frames"]
          < saved["story"]["play_frames"] < cold["story"]["play_frames"], "Invalid Continue or re-save")
    return len(rooms)


def probe(folder, label, seed, keys, result, length):
    doc = load(folder / f"{label}-probe.json")
    check((doc["seed"], doc["script"], doc["end"]) == (digest(seed), digest(keys), digest(result)),
          f"Different controls or slot at {label}")
    samples = doc["frames"]
    times = [s[0] for s in samples]
    check(times and times == sorted(set(times)) and 0 < times[0] <= times[-1] <= length,
          f"Invalid samples in {label}")
    return samples


def replay(out, source, keys):
    profile = out / "profile"
    slot = profile / SLOT
    slot.parent.mkdir(parents=True)
    slot.write_bytes(source.read_bytes())
    again = out / "continue.txt"
    again.write_text(RELOAD, encoding="ascii")
    for label, path in (("replay", keys), ("reload", again)):
        count = sum(n for _, n in commands(path.read_text("ascii").strip()))
        log = launch(profile, "--launcher-keys", CONTINUE, "--input-file", path, "--frames", str(count))
        (out / f"{label}.log").write_bytes(log)
        check(f"{count} steps (".encode() in log, f"Short {label}")
        (out / f"{label}.sav").write_bytes(slot.read_bytes())


def chain_slots(full, final):
    campaign = load(full / "run.json")
    chain, previous, hashes = {}, None, set()
    for leg in campaign["legs"]:
        name = leg["name"]
        check(re.fullmatch("[a-z0-9-]{1,32}", name) and name not in chain, "Invalid or repeated leg")
        slot = private(full / name / "result.sav")
        check(leg["before"] == previous and leg["after"] == digest(slot) and leg["after"] not in hashes,
              f"Broken source chain at {name}")
        hashes.add(leg["after"])
        chain[name] = slot
        previous = leg["after"]
    check(campaign["route"] == "full" and chain and name == final, "Use the completed full campaign")
    return chain, {leg["name"]: leg for leg in campaign["legs"]}


def audit(full, folder, out, review):
    table = room_table()
    chain, legs = chain_slots(full, "west")
    original = registered(read(chain["west"], "iii.field.4.1.1"), table)
    notes = {label: load(folder / f"{label}.json") for label in ("post31", "chamber4", "resume4")}
    seen = {k: row["seen"] for k, row in notes.items()}
    coverage(set(table), original, set(seen["post31"]), set(seen["chamber4"]))

    def story(name, source):
        keys = private(full / name / "buttons.txt")
        check(digest(keys) == legs[name]["buttons"] and legs[name]["before"] == digest(chain[source]),
              f"Unlinked cinematic controls at {name}")
        return probe(folder, name, chain[source], keys, chain[name], legs[name]["frames"])

    stadium = story("iii-0b", "iii-0a")
    wasteland = story("iii-19", "iii-17")
    scenes = {k: cinematic(stadium if k == "7-4" else wasteland, k) for k in SCENES}
    block = load(folder / "blocked74.json")
    check(block["seed"] == digest(chain["iii-0a"]) and key(block["area"]) == "7-3"
          and min(block["walkable_rows"]) == 8 and block["player"][1] == 64, "Missing stadium barrier")
    after = load(folder / "blockedAfter74.json")
    check(key(after["area"]) == "7-2" and after["last"][1] == "s261", "Missing post-match guard")
    kais = [key(a) for _, a, _, running, busy, player, _ in story("kais", "chest")
            if player and not running and not busy]
    check("0-94" in kais and "19-5" in kais[:kais.index("0-94")] and "19-5" in kais[kais.index("0-94")+1:]
          and ORPHAN not in kais, "Missing shop visit and return")
    player = digest(EXE) if not review else load(out / "report.json")["player"]
    result = dict(player=player, original=len(original), field=sorted(seen["chamber4"] | seen["post31"]),
                  cinematic_samples=scenes, unused=[ORPHAN], branches={})
    for label, source, room in (("post31", "west", "4.1"), ("chamber4", "iii-13", "6.6"),
                                ("resume4", "chamber4", "6.6")):
        src = chain[source]
        keys, reference = (private(folder / f"{label}.{ext}") for ext in ("txt", "sav"))
        frames = sum(n for _, n in commands(keys.read_text("ascii").strip()))
        samples = probe(folder, label, src, keys, reference, frames)
        check(notes[label]["seed"] == digest(src) and notes[label]["frame"] == frames
              and notes[label]["room"] == room.replace(".", "-"), "Stale branch notes")
        field_samples(samples, seen[label])
        if label == "post31":
            check(any(s[-1] == 256 and key(s[1]) == "7-2" for s in samples), "Missing postgame guard")
        branch = private(out / label)
        if not review:
            replay(branch, src, keys)
        first, cold = (private(branch / f"{part}.sav") for part in ("replay", "reload"))
        check(digest(first) == digest(reference), f"Different replay at {label}")
        expected = {"post31": set(seen["post31"]), "chamber4": CHAMBER | {"6-6", "6-9"},
                    "resume4": {"6-7"}}[label]
        before = read(src, legs[source]["room"] if source in legs else "iii.field.6.6.1")
        saved, reloaded = (read(p, f"iii.field.{room}.1") for p in (first, cold))
        total = verify_slots(before, saved, reloaded, table, expected)
        if label == "resume4":
            check(not registered(before, {"win": 130}) and registered(saved, {"win": 130}),
                  "Sparring did not advance after the detour")
        chain[label] = first
        result["branches"][label] = dict(seed=digest(src), inputs=digest(keys), frames=frames,
                                         saved=digest(first), cold=digest(cold), total=total)
    if review:
        check(result == load(out / "report.json"), "Different archive")
    else:
        check(digest(EXE) == player, "Player changed during replay")
        (out / "report.json").write_text(json.dumps(result, indent=2), encoding="ascii")
    return result


def continuous(full, folder, run):
    """Check each replacement against its observed inputs and every retained map bit."""
    baseline, original = chain_slots(full, "west")
    chain, legs = chain_slots(run, "post31")
    check(len(legs) == 36 and list(legs) == [*original, "post31"], "Different campaign order")
    table = room_table()
    chamber, post = set(), set(load(folder / "post31.json")["seen"])
    extra = {"iii-14": ("detour", "continuous4", "iii-13"), "post31": ("complete", "post31", "west")}
    for name, leg in legs.items():
        keys = private(run / name / "buttons.txt")
        check(leg["buttons"] == digest(keys), f"Changed inputs at {name}")
        if name == "iii-14":
            chamber = CHAMBER
        ref = "west" if name == "post31" else name
        expected = registered(read(baseline[ref], original[ref]["room"]), table) | chamber
        if name == "post31":
            expected |= post
        if name in extra:
            tag, label, source = extra[name]
            notes = load(folder / f"{label}.json")
            check(set(notes["seen"]) == (CHAMBER if name == "iii-14" else post)
                  and leg["frames"] == notes["frame"] and leg["buttons"] == digest(private(folder / f"{label}.txt")),
                  f"Unobserved inputs at {name}")
            samples = probe(folder / "continuation", tag, chain[source], keys, chain[name], leg["frames"])
            field_samples(samples, notes["seen"])
        else:
            check(leg["buttons"] == original[name]["buttons"] and leg["frames"] == original[name]["frames"],
                  f"Unexpected replacement at {name}")
        check(registered(read(chain[name], leg["room"]), table) == expected, f"Map drift at {name}")
    check(expected == set(table) - EXCLUDED and digest(private(run / "profile" / SLOT)) == digest(chain["post31"]),
          "Incomplete final profile")
    return len(expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("full", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--review", type=Path, help="Check an existing replay without launching the player")
    parser.add_argument("--continuous", type=Path, help="Also check an uninterrupted 406-room release run")
    args = parser.parse_args()
    out = private(args.review) if args.review else Path(tempfile.mkdtemp(prefix="phase8h-maps-", dir=CHECKS))
    print(out, flush=True)
    result = audit(private(args.full), private(args.evidence), out, args.review is not None)
    print(len(result["field"]), "field rooms across separate branches,", len(result["cinematic_samples"]),
          "cinematic,", len(result["unused"]), "unused")
    if args.continuous:
        count = continuous(private(args.full), private(args.evidence), private(args.continuous))
        print(count, "registered in one release profile")


if __name__ == "__main__":
    main()
