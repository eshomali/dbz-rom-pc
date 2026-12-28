"""Checks shared by the adaptive, fixed, pad and reference runs."""
import itertools

from campaign import check

ROUTE = [[1, n, 1] for n in (1, 2, 5, 3, 4, 10, 11, 12, 13, 14, 15, 16, 17, 10, 20)]
ROUTE += [[0, 22, 1], [1, 20, 1], [0, 96, 1], [2, 1, 1]]
END_FLAGS = [1, 2, 3, *range(6, 14), 157]


def compare(first, second):
    for frame, pair in enumerate(itertools.zip_longest(first, second), 1):
        a, b = pair
        check(a is not None and b is not None, f"Replay length changed at frame {frame}")
        if a != b:
            delta = {k: [a.get(k), b.get(k)] for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k)}
            raise RuntimeError(f"First divergence at frame {frame} at {a.get('area')}, {delta}")


def expected_xp(classic):
    start, regular = (2200, 225) if classic else (17704, 525)
    gains = [regular] * 9 + [400] + ([225] * 12 if classic else []) + [225, 225]
    return list(itertools.accumulate(gains, initial=start))


def summarize(trace, classic=False, reload=False):
    areas, events, xp, awards = [], {}, [], []
    gate = None
    position = None
    phase = 0
    engaged = set()
    for r in trace.rows():
        if not areas or r["area"] != areas[-1]:
            areas.append(r["area"])
        p = r["player"]
        if r["current"] == 0 and p and (not xp or p[7] != xp[-1]):
            xp.append(p[7])
            awards.append([r["frame"], r["area"], p[6], p[7]])
        for event, _ in r["nodes"]:
            events.setdefault(event, r["frame"])
            if event == 102:
                phase = 1
        if r["area"] == [1, 20, 1] and not r["running"] and any(e[1] == 91 for e in r["enemies"]):
            engaged.add(phase)
        if 157 in r["flags"] and not gate:
            gate = [r["frame"], r["area"], r["current"], p[6], p[7]]
        if r["area"] == [2, 1, 1] and r["current"] == 1 and not r["busy"] and p and not position:
            position = p[:2]

    if classic:
        areas = areas[areas.index([1, 2, 1]) - 1:]  # Discard the title and intro.
        route = ROUTE[:11] + [[1, 14, 1], [1, 15, 1]] * 3 + ROUTE[11:]
    else:
        route = ROUTE[5:] if reload else ROUTE
    check(areas == route, f"Unexpected route in {trace.directory} {areas}")
    check(xp == expected_xp(classic), f"Unexpected XP awards in {trace.directory} {awards}")
    check(gate and gate[1:] == [[1, 15, 1], 0, 65, xp[-3]], f"Wrong gate opening {gate}")
    scenes = ([] if reload else [39, 48, 55, 61, 68, 11]) + [
        73, 84, 86, 87, 88, 89, 90, 91, 517, 96, 99, 100, 70, 101, 102, 103]
    check([n for n in events if n in scenes] == scenes and engaged == {0, 1},
          f"Missing or reordered scenes or fights in {trace.directory} {events}, {engaged}")
    check(r["flags"] == END_FLAGS and r["years"] == (not classic), "Wrong handoff flags")
    check(position == [136, 112] and r["player"][:2] == [150, 112] and r["current"] == 1
          and not r["busy"] and not r["running"] and not r["menu"] and r["fade"] == "Normal"
          and not r["arrival"] and r["player"][2] > 0, "No control after the tournament")
    check(r["party"][0][3:] == [65, xp[-1]] and r["party"][1][3:] == [55, 350 if classic else 15345],
          "Lost carried levels or XP")
    return dict(frames=r["frame"], areas=areas, events=events, awards=awards, gate=gate,
                party=r["party"], flags=r["flags"], player=r["player"], years=r["years"])


def verify_windows(trace, rows, every):
    # The Windows harness rounds its last dump up to the next interval.
    samples = itertools.islice(trace.rows(), every - 1, None, every)
    for i, r in enumerate(samples):
        actual = rows[i]
        field, story = actual["field"], actual["story"]
        p = actual["players"][0] if actual["players"] else None
        check(actual["frame"] == r["tick"] and field["area"] == "-".join(map(str, r["area"][:2]))
              and (p and [p["x"], p["y"], p["hp"]]) == (r["player"] and r["player"][:3])
              and story["party"] == [v[:3] for v in r["party"] if v[1] & 1]
              and [f for f in story["flags"] if f <= 13 or f == 157] == r["flags"],
              f"Launcher diverged at input {r['frame']} in {trace.directory}")
    final = rows[-1]
    check(final["field"]["area"] == "2-1" and not final["field"]["busy"]
          and not final["field"]["transition"] and final["story"]["current"] == 1
          and final["players"][0]["x"] == 150, "Launcher did not finish with Gohan")
