"""Tie private framebuffer observations to cels. Never infer approval or an action from a shared cel."""
import hashlib
from collections import Counter, defaultdict
import json
import os
from urllib.parse import quote

from tools.inventory.rom import require

DIRECTIONS = ("down", "up", "left", "right")


def isolated(data, lines):
    """Reject stale, partial or inconsistent compositor runs."""
    remaining = dict(data["sheets"])
    portraits = set(data["portraits"])
    total = 0
    for line in lines:
        row = json.loads(line)
        if "portrait" in row:
            require(row["portrait"] in portraits and row["colours"] > 1, "Missing or flat portrait")
            portraits.remove(row["portrait"])
            continue
        s = remaining.pop(row["sheet"])
        expected = {(i, False) for i in range(len(s["frames"]))}
        for action in s["animations"].values():
            for steps in action["directions"].values():
                expected.update((step["frame"], step.get("flip", False)) for step in steps)
        require((row["actions"], row["frames"], row["tracks"], row["steps"], row["rendered"]) ==
                (len(s["animations"]), len(s["frames"]), s["tracks"], s["steps"], len(expected))
                and set(row["hidden"]) == set(s["blanks"]), "Compositor mismatch")
        total += row["rendered"]
    require(not remaining and not portraits, "Incomplete compositor report")
    return total


def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_sample(row, frames):
    x, y, right, bottom = row["bounds"]
    require(0 <= x < right <= 240 and 0 <= y < bottom <= 160
            and 0 < row["pixels"] <= (right-x)*(bottom-y)
            and type(row["tick"]) is int and 0 < row["tick"] <= frames
            and row["dir"] in range(5) and type(row["flip"]) is bool, "Invalid visible draw")
    return x > 0 and y > 0 and right < 240 and bottom < 160


def collect(paths, out, data, private):
    best, faces, rooms, runs, seen = {}, {}, {}, [], set()
    for path in paths:
        files = sorted(private(path).rglob("verified.json"))
        require(files, "Missing replay manifests")
        for manifest in files:
            folder = private(manifest.parent).resolve()
            proof = json.loads(manifest.read_bytes())
            stream = folder/"pixels.jsonl"
            require(proof["verified"] is True and proof["trace"] not in seen,
                    "Uncompared or repeated gameplay")
            seen.add(proof["trace"])
            require(digest(stream) == proof["samples"] and digest(folder/"buttons.txt") == proof["buttons"]
                    and digest(folder/"trace.jsonl") == proof["trace"], "Changed replay data")
            slot = folder/"saves/legacy-one/slot1.sav"
            require((digest(slot) if slot.exists() else None) == proof["slot"], "Changed replay save")
            lines = stream.read_bytes().splitlines()
            require(lines and len(lines) == proof["records"], "Missing observations")
            logs = (folder/"stderr.log").read_text(encoding="utf8", errors="replace").splitlines()
            packs = next((s for s in logs if s.startswith("content: ")), None)
            require(packs and "legacy-one (" in packs and "legacy-two (" in packs, "Missing mounted packs")
            mode = "installed" if "legacy-art (" in packs else "fallback"
            runs.append(dict(frames=proof["frames"], trace=proof["trace"], draws=len(lines), mode=mode))
            for line in lines:
                r = json.loads(line)
                interior = check_sample(r, proof["frames"])
                sheet, frame = r["sheet"], r["frame"]
                if sheet == -1:
                    require(r["kind"] == "dialog", "Unknown dialog observation")
                    group, key = faces, data["native"]["portraits"][frame]
                else:
                    require(0 <= frame < len(data["sheets"][sheet]["frames"]), "Unknown gameplay cel")
                    group, key = best, (sheet, frame, r["flip"], r["dir"])
                rank = (interior, r["pixels"])
                if r["area"] and r["area"][0] == 99:
                    place = (mode, r["area"][1], sheet, r["kind"])
                    if place not in rooms or rank > rooms[place][0]:
                        rooms[place] = rank, folder, r
                if key not in group or rank > group[key][0]:
                    group[key] = rank, folder, r

    def sample(entry):
        _, folder, r = entry
        png = folder/"pixels"/f'{r["tick"]}.png'
        require(png.resolve().is_relative_to(folder) and png.is_file(), "Missing gameplay capture")
        ref = quote(os.path.relpath(png, out).replace(os.sep, "/"), safe="/")
        return dict(r, src=ref)
    return (runs, {k: sample(v) for k, v in best.items()}, {k: sample(v) for k, v in faces.items()},
            {k: sample(v) for k, v in rooms.items()})


def roles(data, rooms):
    """A room/role/sheet match can cover multiple goals. Keep that distinction explicit."""
    kinds = {"body": "player", "marker": "actor", "opponent": "enemy"}
    choices = defaultdict(list)
    for s in data["sheets"].values():
        for draw in s["draws"]:
            role = draw["role"]
            if draw["probe"] or role not in kinds:
                continue
            mode = "installed" if draw["era"] else "fallback"
            key = (mode, role, draw["goal"], draw["stage"])
            choices[key].append((mode, draw["room"], draw["sheet"], kinds[role]))
    counts = defaultdict(Counter)
    matched, absent = [], []
    for (mode, role, goal, stage), options in sorted(choices.items()):
        shots = [rooms[k] for k in options if k in rooms]
        item = dict(mode=mode, role=role, goal=goal, stage=stage)
        if shots:
            counts[mode][role] += 1
            matched.append(dict(item, shot=max(shots, key=lambda r: r["pixels"])))
        else:
            absent.append(item)
    return dict(coverage=dict(counts), matched=matched, missing=absent)


def match(data, draws, faces):
    """An action counts a match only for a particular frame, reflection AND facing."""
    evidence = {}
    visible = {(sheet, frame) for sheet, frame, _, _ in draws}
    observed = {sheet for sheet, _ in visible}
    total = any_match = full = 0
    for i, sheet in data["sheets"].items():
        actions = {}
        for name, action in sheet["animations"].items():
            keys = {(i, step["frame"], step.get("flip", False), DIRECTIONS.index(direction))
                    for direction, steps in action["directions"].items() for step in steps}
            hits = [draws[k] for k in sorted(keys) if k in draws]
            total += 1
            if hits:
                any_match += 1
                full += len(hits) == len(keys)
                def rank(r):
                    x, y, right, bottom = r["bounds"]
                    return x > 0 and y > 0 and right < 240 and bottom < 160, r["pixels"]
                actions[name] = dict(seen=len(hits), total=len(keys), shot=max(hits, key=rank))
        if actions:
            evidence[sheet["image"]] = actions
    for path, sample in faces.items():
        evidence[data["portraits"][path]["image"]] = {"*": dict(shot=sample)}
    return dict(sheets=len(observed), cels=len(visible), actions=total, all_cels=full,
                some_cels=any_match-full, no_match=total-any_match, dialogs=len(faces)), evidence


def attach(data, out, paths, atlas, private):
    with (private(atlas.parent)/atlas.name).open(encoding="utf8") as stream:
        rendered = isolated(data, stream)
    runs, draws, faces, rooms = collect(paths, out, data, private)
    summary, samples = match(data, draws, faces)
    summary.update(runs=len(runs), ticks=sum(r["frames"] for r in runs),
                   observations=sum(r["draws"] for r in runs), renders=rendered)
    bindings = roles(data, rooms)
    summary["room_matches"] = bindings["coverage"]
    data["pixels"] = dict(summary=summary, runs=runs, samples=samples, roles=bindings)
    print("Gameplay", json.dumps(summary))
