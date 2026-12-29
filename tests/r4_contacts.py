"""Reconcile the four-way review overlays with an installed R4 Windows run."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

from tools.audit.r4 import windows_log
from tools.inventory.rom import require

DIRECTIONS = ("down", "up", "left", "right")
ACTIONS = {5: "attack1", 8: "guard", 23: "windup", 24: "charge", 25: "release"}


def projection(body, direction):
    left, top, right, bottom = body
    cx, cy = (left + right) >> 1, (top + bottom) >> 1
    hit = [[0, top, 16, bottom - 6], [0, top, 16, 0],
           [left - 4, cy, cx, bottom + 3], [cx, cy, right + 3, bottom + 3]]
    hand = [[cx, 0], [cx, cy], [left, cy], [right, cy]]
    return hit[direction], hand[direction]


def verify(inventory, raw):
    require(any(run["mode"] == "installed" and run["sha256"] == sha256(raw).hexdigest()
                for run in inventory["runs"]), "Regenerate the inventory from this installed log")
    expected = {(r["goal"], r["stage"]): r["installed"] for r in inventory["bindings"]
                if r["combat"] and r["installed"] >= 1000}
    actions = defaultdict(set)
    contacts = set()
    reloads = []
    turns = set()
    for line in windows_log(raw).splitlines():
        if line.startswith("R4 reload "):
            reloads.append(line)
        if line.startswith("R4 turn "):
            turns.add(line.split()[2])
        if not line.startswith(("R4 cue ", "R4 contact ")):
            continue
        _, kind, data = line.split(" ", 2)
        row = json.loads(data)
        key = row["goal"], row["stage"]
        number, direction = row["sheet"], row["dir"]
        require(expected.get(key) == number and direction in range(4), f"Unexpected opponent {row}")
        sheet = inventory["sheets"][str(number)]
        facing = DIRECTIONS[direction]
        body = sheet["body_box"][facing]
        hit, hand = projection(body, direction)
        require(hand == row["hand"], f"Projectile origin shifted at {key} {facing}")
        if kind == "contact":
            require(row["body"] == body and row["strike"] == hit, f"Contact mismatch at {key} {facing}")
            guard = sheet["animations"]["guard"]["directions"][facing][0]["frame"]
            require(row["guard"] == guard, f"Guard mismatch at {key} {facing}")
            contacts.add((key, direction))
        else:
            action = ACTIONS[row["raw"]]
            frames = sheet["animations"][action]["directions"][facing]
            require(any(step["frame"] == row["frame"] for step in frames), f"Wrong {action} at {key}")
            actions[action].add(key)
    require(expected and len(contacts) == 4 * len(expected), "Missing directional probes")
    require(actions["attack1"] == actions["windup"] == set(expected), "Missing live melee or anticipation")
    require(actions["release"] == actions["charge"] and len(actions["release"]) == 28, "Check ranged branches")
    require({"i.gregory", "i.swap", "ii.training", "ii.perfect", "ii.pass"} <= turns, "Missing turn probes")
    require(reloads, "No first-visible-frame comparisons")
    return dict(stages=len(expected), opponents=len(set(expected.values())), directions=len(contacts),
                cues={k: len(v) for k, v in actions.items()}, reloads=len(reloads),
                room_sheet_pairs=len(set(reloads)), turn_cases=len(turns))


if __name__ == "__main__":
    print(json.dumps(verify(json.loads(Path(sys.argv[1]).read_bytes()), Path(sys.argv[2]).read_bytes())))
