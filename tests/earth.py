"""Input-only walking and flight for native Story traces."""
from functools import lru_cache
from heapq import heappop, heappush
import json
import math
import sys

from campaign import ROOT
from tournament import free, until

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools.audit.r2_native import Layers, decode


@lru_cache(maxsize=1)
def mounted():
    layers = Layers(ROOT / "userdata/content")
    areas = json.loads(layers.winner("world/areas.json").read_bytes())
    return layers, {a["key"]: a["maps"] for a in areas["areas"]}


@lru_cache(maxsize=16)
def tiles(area):
    layers, maps = mounted()
    w, a, v = area
    name = maps[f"{w}-{a}"][v-1]
    data = json.loads(layers.winner(f"maps/{name}/collision.json").read_bytes())
    raw = decode(data["walk"])
    return {i for i in range(65535) if raw[i] and raw[i+1] and i % 256 < 255}


def live_tiles(t):
    rows = t.send("details")["walk"]
    return {y*256+x for y, row in enumerate(rows) for x in range(255) if row[x:x+2] == "11"}


def route(cells, x, y, tx, ty):
    start = round(y/8)*256 + round(x/8)

    def dist(i):
        return abs(i % 256 * 8 - tx) + abs(i // 256 * 8 - ty)

    fringe = [(0, 0, start)]
    parent = {start: None}
    cost = {start: 0}
    best = start
    while fringe:
        _, n, i = heappop(fringe)
        if n > cost[i]:
            continue
        if dist(i) < dist(best):
            best = i
        if dist(i) <= 8:
            best = i
            break
        for j in (i-256, i+256, i-1, i+1):
            if j in cells and cost.get(j, n+2) > n+1:
                parent[j] = i
                cost[j] = n+1
                heappush(fringe, (8*(n+1)+dist(j), n+1, j))
    path = []
    while best != start:
        path.append((best % 256 * 8, best // 256 * 8))
        best = parent[best]
    return path[::-1] + [(tx, ty)]


def keys(dx, dy):
    return (("R" if dx > 0 else "L") if dx else "") + (("D" if dy > 0 else "U") if dy else "")


def walk(t, tx, ty, *, tolerance=3, live=False, limit=1600, stop_event=False, quiet=False):
    """Walk to a point, allowing a transition during the approach."""
    area = tuple(t.state["area"])
    cells = live_tiles(t) if live else tiles(area)
    end = t.state["frame"] + limit
    path = []
    stopped = 0
    while t.state["frame"] < end:
        r = t.state
        if tuple(r["area"]) != area or (stop_event and r["running"]):
            return
        if not free(r):
            t.play("A,N4" if r["running"] else "N3")
            path = []
            continue
        x, y = r["player"][:2]
        if max(abs(x-tx), abs(y-ty)) <= tolerance:
            return
        if not path:
            path = route(cells, x, y, tx, ty)
        while len(path) > 1 and max(abs(x-path[0][0]), abs(y-path[0][1])) <= 1:
            path.pop(0)
        while len(path) > 1:
            a, b = path[0]
            nx, ny = path[1]
            if nx == a == x or ny == b == y:
                path.pop(0)
            else:
                break
        a, b = path[0]
        dx, dy = a-x, b-y
        if abs(dx) > 1 and abs(dy) <= 1:
            dy = 0
        if abs(dy) > 1 and abs(dx) <= 1:
            dx = 0
        steps = min(abs(n) for n in (dx, dy) if n)
        count = max(1, min(9, int(steps / 1.6)))
        t.play(("l" if quiet else "") + keys(dx, dy) + str(count))
        if t.state["player"] and t.state["player"][:2] == [x, y]:
            stopped += count
            if stopped > 24 and len(path) > 1:
                cells = cells - {round(path[0][0]/8) + 256*round(path[0][1]/8)}
                path = []
                stopped = 0
            elif stopped > 72:
                break
        else:
            stopped = 0
    raise RuntimeError(f"Cannot reach {tx},{ty} from {t.state['player']} in {area}")


def transition(t, w, a, direction, limit=350):
    until(t, f"travel to {w}-{a}", lambda r: r["area"][:2] == [w, a], limit,
          lambda r: "A,N4" if r["running"] else direction)
    until(t, "regain control", free, 6000, "A,N4")


def flight_keys(r, x, y, w, h):
    f = r["flight"]
    if not f or not r["player"] or r["running"]:
        return "A,N4" if r["running"] else "N"
    px, py = r["player"][:2]
    dx, dy = x + w/2 - px, y + h/2 - py
    distance = math.hypot(dx, dy)
    if distance < min(w, h)/2 - 4:
        return "A"
    angle = math.atan2(dx, -dy) * 128 / math.pi
    delta = (angle - f["h"]/1024 + 128) % 256 - 128
    turn = ("R" if delta > 0 else "L") if abs(delta) > 3 else ""
    move = "U" if abs(delta) < 40 or distance > 120 else ""
    climb = "B" if f["z"] < 105*1024 and distance > 150 else ""
    if not climb and distance < 400 and f["z"] > 20*1024:
        climb = "A"
    return (turn + move + climb) or "N"


def fly(t, x, y, w, h):
    until(t, "take off", lambda r: r["area"][:2] == [0, 50], 6000, "A,N4")
    until(t, "land", lambda r: r["area"][:2] != [0, 50], 4500,
          lambda r: flight_keys(r, x, y, w, h))
    until(t, "finish landing", free, 6000, "A,N4")
