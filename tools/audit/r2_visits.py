"""Verify both earned II gate itineraries from the chronological Windows logs."""
from collections import defaultdict
import json
import re

from tools.inventory.rom import require
from . import route

# Actual story checkpoints and actors, independent of the native test planner.
ACTORS = ("", *["Gohan"] * 5, *["Piccolo"] * 4, *["Vegeta"] * 3,
          "Trunks", "Trunks", *["Goku"] * 5, "Hercule", "Gohan")
SLOTS = {"Goku": 0, "Gohan": 1, "Vegeta": 4, "Trunks": 9, "Piccolo": 10}
PROGRESS = re.compile(r"Progress (ii\.\S+) in (\d+) (\d+) (\[.*\])")


def room(n):
    if n == 7:
        return 109  # present street, never the time-machine save room
    return 43 + GUIDED.index(n) if n in GUIDED else n + 102


GUIDED = [int(x) for x in re.findall(r'\((\d+),\s*"', route.table(
    (route.SOURCE / "second.rs").read_text(encoding="utf-8"), "AREAS"))]


def point(value):
    return (isinstance(value, list) and len(value) == 2
            and all(type(x) is int and 0 <= x < 2048 for x in value))


def follow(v, gate):
    """Reject a staged origin, skipped approach, unearned swap or missing return."""
    route_ids, actions = v["path"], v["actions"]
    require(route_ids and route_ids[0] in GUIDED and route_ids[0] >= 8
            and v["row"] in (0, 3) and v["pad"] == room(route_ids[0])
            and point(v["start"]) and v["start"] == v["return"]
            and 0 <= gate <= len(actions), "invalid II itinerary or return")
    source, pos = v["pad"], v["start"]
    progress = [source]
    for index, event in enumerate(actions):
        require(event["room"] == source and event["start"] == pos and point(event["end"]),
                "disconnected II controller path")
        if "patrol" in event:
            require(source == room(186) and event["patrol"] == 186 and event["defeats"] == 7
                    and event["xp"] == 210 and index + 1 < len(actions)
                    and actions[index + 1].get("at") == [192, 104]
                    and actions[index + 1].get("leader") == event["leader"],
                    "incomplete South Island patrol route")
        elif "party" in event:
            actor = event["party"]
            require(index < gate and actor in SLOTS and actor in v["party"] and not v["post"]
                    and event["leader"] == SLOTS[actor] and (source < 102 or event["end"] == pos),
                    "unavailable II teammate or displaced passage swap")
        else:
            require(point(event["feet"]) and point(event["at"]) and bool(event["hint"])
                    and max(abs(x-y) for x, y in zip(event["feet"], event["at"])) <= 1,
                    "II gate used outside the activation point")
            if event["locked"]:
                require(index == gate == len(actions)-1 and event["feet"] == event["end"],
                        "continued past a locked II gate")
            else:
                source = event["to"]
            if index <= gate and (event["to"] != progress[-1] or index == gate
                                  or len(progress) < len(route_ids) and room(route_ids[len(progress)]) == event["to"]):
                progress.append(event["to"])
        pos = event["end"]
    require(progress == list(map(room, route_ids)), "missing II field approach")
    return source


def validate(v, pair):
    route_ids, actions, gate = v["path"], v["actions"], v["gate"]
    shore = v["goal"] == "ii.scout"
    if shore:
        require(pair == (55, 56) and v["leader"] == 9 and v["party"] == ["Trunks"],
                "wrong II first shore checkpoint")
        pair = (55, 55)
    require(tuple(route_ids[-2:]) == pair and v["actor"] == ACTORS[v["id"]]
            and gate < len(actions), "wrong II gate or actor")
    source = follow(v, gate)
    action = actions[gate]
    require("party" not in action and (action["room"], action["to"]) == tuple(map(room, pair))
            and action["wall"] == (pair[0] == pair[1] and not shore)
            and action["leader"] == v["leader"] and source == room(pair[0]),
            "II gate, approach or reciprocal exit mismatch")
    if shore or v["id"] == 20 and v["goal"].startswith("ii."):
        require("Story locked" in action["hint"], "II story locks opened early")
    if v["id"] == 4:
        require(v["party"] == ["Piccolo"] and v["leader"] == 10 and "Gohan Lv 50" in action["hint"],
                "wrong II early trophy gate")
    if v["id"] == 7 and v["post"]:
        require("Piccolo helps" in action["hint"] and v["leader"] == 0 and v["level"] >= 50,
                "missing II postgame reserve")
    if v["id"] == 12:
        require(route_ids[:2] == [298, 299], "missing II early island approach")
    if v["id"] == 18:
        if v["goal"] == "ii.ball.5":
            require(route_ids[:3] == [320, 318, 317], "missing II opposite bank approach")
        else:
            require(any(e.get("to") == e["room"] == room(315) and not e["wall"]
                        for e in actions), "missing II Highlands short flight")
    if not action["locked"] and v["id"] in (3, 8, 11, 12):
        other = {3:206, 8:212, 11:232, 12:311}[v["id"]]
        require([e["to"] for e in actions[gate+1:]] == [room(other), room(pair[0])],
                "missing II round trip beyond the wall")
    if v["id"] == 5 and not action["locked"]:
        require([e["to"] - 102 for e in actions[gate+1:]] == [290, 291, 292, 291, 290, 289, 288],
                "missing II trophy round trip")
    if v["id"] == 15 and not action["locked"]:
        require(any(e.get("party") == "Goku" and e["room"] == room(28) for e in actions)
                and any(e.get("to") == room(22) and e["leader"] == 4 for e in actions),
                "II cave needs an earned Vegeta entry and a Goku change")
    if not action["locked"] and v["actor"] != "Hercule" and not v["post"]:
        require(v["actor"] in v["party"] and v["leader"] == SLOTS[v["actor"]],
                "II door opened by the wrong leader")
    return action["locked"]


def collect(lines):
    routes, current, pending = [], None, set()
    for line in lines:
        if line.startswith("R2 storyII ii.spar "):
            require(not pending, "unfinished II checkpoint")
            current = dict(visits=[], progress={}, party={}, guided={}, branches=[])
            routes.append(current)
        if current is None:
            continue
        if line.startswith("Party ii."):
            _, key, team = line.split(" ", 2)
            require(not pending or pending == {key}, "II branch moved to a different objective")
            pending.clear()
            current["party"][key] = team.split(",")
        elif line.startswith("R2 storyII "):
            _, _, goal, field, x, y = line.split()
            require(int(field) not in current["guided"] and point([int(x),int(y)]),
                    "invalid II objective arrival")
            current["guided"][int(field)] = dict(goal=goal, feet=[int(x),int(y)])
            pending.add(goal)
        elif line.startswith("R2 routeII "):
            v = json.loads(line[11:])
            current["branches"].append(v)
            pending.add(v["goal"])
        elif line.startswith("R2 firstII "):
            v = json.loads(line[11:])
            current["visits"].append(v)
            if v["goal"].startswith("ii."):
                pending.add(v["goal"].removesuffix(".snow"))
        elif m := PROGRESS.fullmatch(line):
            current["progress"][m[1]] = dict(zip(SLOTS, json.loads(m[4]), strict=True))
    require(not pending and len(routes) == 2, "need both II campaign logs")
    routes = {"Full" if "ii.record" in r["progress"] and r["party"]["ii.record"] != ["0"]
              else "Main": r for r in routes}
    require(set(routes) == {"Full", "Main"}, "missing distinct II itineraries")
    return routes


def itinerary(full):
    """Include refusals and the first successful retry, preserving story order."""
    events = [(16, "scout", True), (16, "home", True), (21, "dream", False), (1, "dream", False),
              (10, "city", True)]
    if full:
        events.extend([(6, "record", False), (20, "record", True)])
    events.append((6, "mayor", False))
    if not full:
        events.append((20, "mayor", True))
    for goal in (["jungle", "parts"] if full else ["parts"]):
        events.extend([(10, goal, False), (15, goal, True), (13, goal, True)])
    events.extend([(2, "evacuate", False), (13, "evacuate", True),
                   (3, "cliff", False), (8, "cliff", False), (11, "cliff", True),
                   (17, "cliff", True), (14, "pod", False), (9, "shell", False),
                   (4, "imperfect", True), (5, "blueprints", True)])
    if full:
        events.append((5, "chip", True))
    events.extend([(5, "cure", True), (12, "second.form", False)])
    if full:
        events.append((7, "cooler", False))
    events.extend([(16, "dende", False), (17, "dende", False), (18, "dende.snow", False),
                   (5, "ball.1", False), (11, "ball.1", False), (13, "ball.1", False),
                   (15, "ball.1", False), (18, "ball.5", False), (19, "games", False)])
    if not full:
        events.append((7, "cooler", False))
    events.append((18, "tracks", full))
    return [(n, "ii." + key, locked) for n, key, locked in events] + [
        (20, "journal.48", True), (20, "journal.50", False)]


def validate_level(v, run):
    actor, xp, level = v["actor"], v["xp"], v["level"]
    goal = v["goal"].removesuffix(".snow")
    if actor == "Hercule":
        require(xp == -1 and (goal == f"journal.{level}" or
                level == 40 and goal in ("ii.record", "ii.mayor") and v["party"] == run["party"][goal]),
                "wrong II guest drill checkpoint")
        return
    require(goal in run["progress"] and run["progress"][goal][actor] == xp and xp >= 0,
            "II first visit not tied to campaign XP")
    if xp < 17700:
        require(5 * level * (level-1) <= xp < 5 * level * (level+1),
                "II first visit XP disagrees with level")
    if not v["post"] and not v["goal"].endswith(".snow"):
        require(v["party"] == run["party"][goal], "wrong II campaign party")
    if v["post"]:
        require(v["party"] == ["West City"] and run["party"][goal] == ["0"],
                "party selector unexpectedly available after credits")


def maps(run, full):
    from .r2_variants import SCRIPT, LATE
    guided, routes = run["guided"], run["branches"]
    require(set(guided) == set(range(42, 102)), "missing II guided room")
    expected = {room(n) for n in range(7, 327) if n not in SCRIPT and n != 176}
    expected.update(guided)
    require(len(expected) == 310, "unexpected II field identities")
    first = {i: dict(**row, source="objective") for i, row in guided.items()}
    layouts = {}
    detours = {}
    controls = set()
    for index, v in enumerate(routes):
        path = v["path"]
        require(v["goal"] in run["progress"] and v["pad"] in guided
                and (not v["post"] and v["party"] == run["party"][v["goal"]]
                     or v["post"] and not full and v["party"] == ["West City"]),
                "II field attempt has no matching story checkpoint")
        require(follow(v, len(v["actions"])) == room(path[-1]), "unconfirmed II field arrival")
        for step, action in enumerate([dict(to=v["pad"], layout=v["layout"]), *v["actions"]]):
            if "party" in action or "patrol" in action:
                continue
            target = action["to"]
            require(target in expected, "unknown II field")
            n = GUIDED[target - 43] if target < 102 else target-102
            layout = action["layout"]
            require(layout == f"l2_{n:03}" or n in LATE and layout == f"l2_{n:03}_late",
                    "wrong II field layout")
            layouts.setdefault(layout, v["goal"])
            if action.get("wall"):
                controls.add(n)
            first.setdefault(target, dict(goal=v["goal"], post=v["post"], source="walk",
                                          route=index, step=step, layout=layout))
        for target in (150, 241, 284, 34):
            if target in path:
                detours.setdefault(target, v["goal"])
    require(set(first) == expected, f"missing II room arrivals {sorted(expected-set(first))}")
    require(detours == {150:"ii.track", 241:"ii.cliff", 284:"ii.imperfect", 34:"ii.ball.1"}
            and {47,48,40,38,39,148,153,154,156} <= controls,
            "missing II switch and divided-field itinerary")
    require(all(f"l2_{i:03}_late" in layouts and (f"l2_{i:03}" in layouts or i == 103 and not full)
                for i in LATE), "missing II training layout visit")
    return dict(guided=len(guided), connectors=len(first) - len(guided),
                windows_rooms=len(first), distinct_areas=len(first)-1, first=first,
                switches=sorted(controls), layout_visits=layouts,
                trips=len(routes), branches=routes)


def display(v):
    """Keep the actual leader distinct from the requested actor at a refusal."""
    gate = v["actions"][v["gate"]]
    who = f"{v['actor']} {v['level']}"
    if v["actor"] != "Hercule" and SLOTS[v["actor"]] != v["leader"]:
        leader = next(k for k, slot in SLOTS.items() if slot == v["leader"])
        who = leader if gate["locked"] else f"{leader} with {who}"
    outcome = "refused · " + gate["hint"].split(" / ")[-1] if gate["locked"] else "opened"
    return f"{v['goal']} · {who} {outcome}"


def summary(key, traces):
    if key == "Label2":
        return dict(status="Shared display", evidence="The II14 trips cover this second label in area 250.")
    text = ". ".join(f"{route} · " + ", ".join(map(display, visits)) for route, visits in traces.items())
    state = "Shared opening at II05" if key == "II04" else "Controller visits"
    return dict(status=state, evidence=text + ". Both routes returned to the launch point.")


def integrate(lines, signs, actions, custom):
    by_key = dict(actions, II04=(272, 289))
    report = {}
    for name, run in collect(lines).items():
        full = name == "Full"
        expected = itinerary(full)
        require(len(expected) == len(run["visits"]), f"wrong II visit count on {name}")
        traces = defaultdict(list)
        seen = set()
        for v, (n, goal, denied) in zip(run["visits"], expected):
            key = "Label1" if n == 21 else f"II{n:02}"
            require((v["goal"], v["id"], v["post"]) ==
                    (goal, n, not full and goal in ("ii.cooler", "ii.tracks", "journal.48", "journal.50")),
                    f"unexpected II route checkpoint at {name}/{key}")
            require(validate(v, by_key[key]) == denied, f"wrong II lock state at {name}/{key}")
            validate_level(v, run)
            traces[key].append(v)
            seen.update(v["path"])
        require(set(traces) == set(by_key), f"missing physical II gate on {name}")
        for key in ("II01", "II05", "II07", "II10", "II11", "II13", "II15",
                    "II16", "II17", "II18", "II20"):
            require(any(not v["actions"][v["gate"]]["locked"] for v in traces[key]),
                    f"missing controller opening at {name}/{key}")
        for key, group in traces.items():
            signs[key].setdefault("first_visits", {})[name] = group
        report[name] = dict(checkpoints=len(expected), refusals=sum(v[2] for v in expected),
                            maps=maps(run, full),
                            signs=len(traces)+1, areas_on_gate_paths=sorted(seen))
    signs["Label2"]["first_visits"] = dict(shared_with="II14")
    if not custom:
        for key, sign in signs.items():
            sign["campaign_summary"] = summary(key, sign["first_visits"])
            sign["evidence"] += (" Full and Main controller branches start at earned pads and verify "
                                 "the return. See R2_II_FIRST.md.")
    return report
