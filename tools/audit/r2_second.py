"""Join actual R2 actions to individual II signs, preserving source identities."""
from collections import defaultdict
import re

from tools.inventory.rom import require
from .readiness_cases import ADAPTED, OPEN

# This list is intentionally independent of the runtime threshold construction.
ACTIONS = {
    "II01": (8, 10), "II02": (184, 196), "II03": (205, 205),
    "II05": (288, 289), "II06": (97, 97), "II07": (173, 174),
    "II08": (211, 211), "II09": (268, 268), "II10": (13, 22),
    "II11": (230, 230), "II12": (310, 310), "II13": (98, 107),
    "II14": (250, 255), "II15": (28, 31), "II16": (55, 56),
    "II17": (217, 217), "II18": (317, 318), "II19": (323, 323),
    "II20": (67, 67), "Label1": (8, 8),
}
LINE = re.compile(r"R2 door (\d+)->(\d+) start=\((\d+), (\d+)\) feet=\((\d+), (\d+)\) actor=(.+?) hint=(.+)")


def exploration(lines):
    """Verify the reachability summary separately from staged thresholds."""
    walks = []
    seen = set()
    pads, origins, controls = {}, set(), []
    ridge = defaultdict(list)
    for line in lines:
        if line.startswith("R2 ridge "):
            match = re.fullmatch(r"R2 ridge 188->(191|192) (\d+) (\d+) returned at (ii\.virus|ii\.gero)", line)
            require(match and ((match[1] == "191") == (match[4] == "ii.virus")), "wrong ridge branch")
            ridge[match[4]].append(dict(destination=int(match[1]), arrival=[int(match[2]), int(match[3])]))
            continue
        if not line.startswith(("R2 padII ", "R2 actionII ", "R2 walkII ")):
            continue
        fields = line.split()[2:]
        kind = line.split()[1]
        require(len(fields) == {"padII": 3, "actionII": 5, "walkII": 11}[kind]
                and all(v.isdecimal() for v in fields), "bad II walk")
        room, x, y = map(int, fields[:3])
        require(46 <= room <= 428 and max(x, y) < 2048, "bad II origin")
        if kind == "padII":
            require(46 <= room <= 101 and room not in pads, "duplicate or invalid Revisit pad")
            pads[room] = [x, y]
            origins.add((room, x, y))
            continue
        require((room, x, y) in origins, "II approach disconnected from pads and prior arrivals")
        if kind == "actionII":
            a, b = map(int, fields[3:])
            require(max(a, b) < 2048, "bad II control")
            controls.append(dict(room=room, start=[x, y], feet=[a, b]))
            origins.add((room, a, b))
            continue
        room, x, y, a, b, dest, u, v, facing, leader, form = map(int, fields)
        key = room, a, b, dest
        require(key not in seen and 46 <= room <= 428 and 46 <= dest <= 428
                and facing < 4 and max(x, y, a, b, u, v) < 2048, "duplicate or invalid II walk")
        seen.add(key)
        origins.add((dest, u, v))
        walks.append(dict(room=room, start=[x, y], feet=[a, b], destination=dest,
                          arrival=[u, v], facing=facing, leader=leader, form=form))
    summary = [re.fullmatch(r"R2 reachII (\d+) rooms (\d+) crossings (\d+) local actions", line)
               for line in lines if line.startswith("R2 reachII ")]
    totals = [re.fullmatch(r"Checked field links \[123, 623\], (\d+) denied to this leader, 228 connecting rooms", line)
              for line in lines if line.startswith("Checked field links ")]
    require(len(summary) == len(totals) == 1 and summary[0] and totals[0], "missing II field summary")
    rooms, crossings, actions = map(int, summary[0].groups())
    require(len(pads) == 56 and len({r for r, _, _ in origins}) == rooms
            and len(controls) == actions, "inconsistent II field summary")
    require(len(ridge) == 2 and len(ridge["ii.virus"]) == len(ridge["ii.gero"]), "missing ridge branch")
    require(crossings == len(walks) and crossings >= 550 and rooms >= 255, "incomplete II walk coverage")
    return dict(rooms=rooms, crossings=crossings, actions=actions, walks=walks,
                pads=pads, controls=controls, ridge=dict(ridge), denied=int(totals[0][1]), connecting_rooms=228)


def integrate(rows, lines, custom=False):
    signs = {row["register"]: row for row in rows
             if row["game"] == "legacy2" and row["category"] == "gate"}
    require(set(signs) == set(ACTIONS) | {"II04", "Label2"}, "incomplete II gate register")
    traces = defaultdict(list)
    for line in lines:
        if not line.startswith("R2 door "):
            continue
        observed = LINE.fullmatch(line)
        require(observed, "malformed II gate observation")
        u, v, x, y, a, b = map(int, observed.groups()[:6])
        require((x, y) != (a, b) and (u, v) in ACTIONS.values(), "unexpected II gate approach")
        traces[u, v].append(dict(start=[x, y], feet=[a, b], actor=observed[7], hint=observed[8]))
    require(set(traces) == set(ACTIONS.values()), "missing II gate approach")
    for key, pair in ACTIONS.items():
        row = signs[key]
        observed = traces[pair]
        require(key == "Label1" and all(v["actor"] == "Gohan" for v in observed)
                or all(v["actor"].split(" Lv")[0] in row["state"] for v in observed),
                f"unexpected II leader at {key}")
        mode = "wall and reload" if pair[0] == pair[1] else "passage"
        row.update(status=OPEN if custom else ADAPTED, field_runs=observed,
                   evidence=f"R2 {mode} at {pair[0]}. Walked the final approach on cloned states. "
                            "These runs do not establish first access from a story pad.")
    signs["II04"].update(status=OPEN, evidence="The early visit requires Piccolo. The later Gohan "
                         "route in 288 shares this opening. No early Gohan crossing claimed.")
    signs["Label2"].update(status=ADAPTED if not custom else OPEN,
                           evidence="Slot 255 display at the same position as II14. No independent predicate.")
    return dict(approaches=len(traces), runs=sum(map(len, traces.values())), custom=custom)
