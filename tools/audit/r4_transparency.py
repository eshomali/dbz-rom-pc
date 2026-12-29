"""Review four deliberately separate zero-pixel cases against installed cels and story fights."""
from .r4 import frames
from .r4_followup import ROOT, DIRECTIONS, digest, key, lines, private, read, require, verify_run
from tests.r4_sentinels import BLANK, ROUTES, fixture, recipe
import json


def check_track(track, frame):
    directions = track["directions"]
    require(set(directions) == set(DIRECTIONS)
            and all(steps and {s["frame"] for s in steps} == {frame} for steps in directions.values()),
            "Blank action has another frame or an empty direction")


def check_art(sheets):
    for index in {s for s, _ in BLANK}:
        s = sheets[str(index)]
        pack = (ROOT/"userdata/content/base").resolve()
        meta, image = [(pack.parent/s[k]).resolve(strict=True) for k in ("metadata", "image")]
        require(meta.is_relative_to(pack) and image.is_relative_to(pack), "Unexpected sprite location")
        current = json.loads(meta.read_bytes())
        require(digest(image) == s["sha256"] and current["frames"] == s["frames"]
                and current["animations"] == s["animations"], "Installed action changed")
        decoded = frames(current, image)
        require(decoded["rgba_sha256"] == s["rgba_sha256"] and decoded["blanks"] == s["blanks"],
                "Unexpected opacity change")
        for (sheet, raw), frame in BLANK.items():
            if sheet != index:
                continue
            require(frame in decoded["blanks"], "Opaque stand-in")
            tracks = [t for t in current["animations"].values() if t["raw_index"] == raw]
            require(len(tracks) == 1, "Missing or ambiguous blank action")
            check_track(tracks[0], frame)


def sequence(transitions, draws):
    # These actors have positive controls in the same branches. Reject even a
    # single selection of a supposedly inactive slot, including occluded ones.
    allowed = {141: {19, 20}, 142: {1, 2, 19, 20}, 192: {1, 2, 5, 6, 8, 10, 20}}
    zeros = [x for x in transitions if "zero" in x]
    states = [x for x in transitions if "zero" not in x]
    require(all(x["raw"] in allowed[x["sheet"]] for x in states), "Revisit inactive slot")
    require(not {key(x) for x in draws}.intersection(BLANK), "Unexpected visible action")
    required = {"portal": {(141, 19), (141, 20)}, "ambush": {(142, 19)}, "ninja": {(192, 1), (192, 2), (192, 20)}}
    for label, pairs in required.items():
        require(pairs <= {key(x) for x in draws if x["label"] == label and x["pixels"] > 0},
                "Missing neighboring attack")
    hidden = {}
    for item in zeros:
        row = item["zero"]
        require(key(row) in {(142, 1), (142, 2)} and row["pixels"] == row["frame"] == 0
                and row["controller"] == row["raw"] and row["ty"] == 57, "Unexpected blank draw")
        if row["label"] == "ambush":
            hidden.setdefault(row["raw"], item)
    require(set(hidden) == {1, 2} and hidden[1]["id"] == hidden[2]["id"], "Missing ambush cycle")
    start, end = [hidden[i]["zero"]["tick"] for i in (1, 2)]
    require(any(x["label"] == "ambush" and x["id"] == hidden[1]["id"] and key(x) == (142, 19)
                and start < x["tick"] < end for x in states)
            and any(x["label"] == "ambush" and key(x) == (142, 19) and start < x["tick"] < end
                    for x in draws), "Blank states did not bracket the strike")
    return hidden


def review(root, inventory, sheets, tracks, shots):
    check_art(sheets)
    runs, draws, transitions = [], [], []
    for i in ROUTES:
        path = private(root/f"run{i:03}")
        plan, proof = read(path/"plan.json"), read(path/"proof.json")
        require("battle" not in plan and plan["watch"] == [141, 142, 192]
                and plan["blank"] == [list(p) for p in sorted(BLANK)]
                and proof["base"] == recipe(i)[-1]["at"], "Unexpected encounter plan")
        runs.append(verify_run(path, inventory, tracks, shots, fixture(i), recipe(i)))
        require(all(digest(private(p/"transitions.jsonl")) == proof["transitions"]
                    for p in (path, path/"repeat")), "Changed selector history")
        draws.extend(lines(path/"pixels.jsonl"))
        for item in lines(path/"transitions.jsonl"):
            if "zero" in item:
                row = item["zero"]
                if row["file"]:
                    require(row["file"] == f"pixels/{row['label']}/{row['tick']}.png"
                            and digest(private(path/row["file"])) == digest(private(path/"repeat"/row["file"])),
                            "Changed zero witness")
                    row["file"] = (path/row["file"]).relative_to(ROOT).as_posix()
            transitions.append(item)
    hidden = sequence(transitions, draws)
    notes = {
        (141, 1): "Portal creation selects 19 or 20 directly. Both attacks rendered. No idle assignment.",
        (142, 1): "Waiting for ambush. Zero changed pixels before the hand rises.",
        (142, 2): "Sink completed. Zero changed pixels after the hand retreats.",
        (192, 19): "Star throw uses 20. Teleport moves the boss with a puff. No selector for 19.",
    }
    result = {}
    for pair, reason in notes.items():
        example = hidden[pair[1]]["zero"] if pair[0] == 142 else None
        require(not example or example["file"], "Missing zero image")
        result[pair] = dict(status="hidden" if example else "inactive", reason=reason, zero=example)
    return result, runs
