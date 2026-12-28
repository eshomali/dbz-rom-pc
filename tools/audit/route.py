"""Read the two declarative Rust route tables without running game code.

Reject unparsed expressions. Accidentally dropping a step would turn real
references into apparent gaps. Keep the training handoff in its source area.
"""
from pathlib import Path
import re

from tools.inventory.rom import require

SOURCE = Path(__file__).resolve().parents[2] / "engine/crates/wf-core/src/legacy"
STRING = r'"(?:\\.|[^"\\])*"'
STEP = re.compile(
    rf'(?P<fn>step|beat)\(\s*(?P<id>"i{{1,2}}\.[a-z0-9_.]+"|EXIT),\s*(?P<room>\d+),\s*'
    r'(?:(?P<anchor>Actor|Task|Approach)(?:\((?P<args>[\d, ]+)\))?,\s*)?'
    rf'(?P<icon>\d+),\s*(?P<label>{STRING}),\s*{STRING},?\s*\)\s*'
    r'(?:\.enemy\((?P<enemy>\d+)\)\s*)?(?:\.fight\((?P<level>\d+)\)\s*)?,\s*'
)
SIDE = re.compile(r'Path\s*\{\s*name:\s*"([^"]+)",\s*after:\s*"([^"]+)",\s*steps:\s*&\[(.*?)\],\s*\},\s*', re.S)


def sequence(pattern, body):
    pos = 0
    while pos < len(body):
        hit = pattern.match(body, pos)
        require(hit, "unrecognized route expression, review the table reader")
        yield hit
        pos = hit.end()


def parse(body, second, path="main", after="", exit_id=""):
    for match in sequence(STEP, body.strip()):
        s = match.groupdict()
        require(s["fn"] == ("beat" if second else "step"), "unexpected route constructor")
        ident = exit_id if s["id"] == "EXIT" else s["id"][1:-1]
        require(ident and (second == (s["anchor"] is None)) and (second or not s["enemy"]),
                "unsupported step declaration")
        anchor = "Enemy" if s["enemy"] else s["anchor"] or "Approach"
        args = tuple(map(int, (s["args"] or s["enemy"] or "").replace(",", " ").split()))
        require(len(args) == dict(Enemy=1, Task=2, Actor=1, Approach=0)[anchor], "bad route position")
        room = int(s["room"])
        if not second and room == 42:
            require(ident == "ii.training", "unknown Legacy I handoff")
            room = 0
        yield dict(id=ident, room=room, path=path, after=after, icon=int(s["icon"]), label=s["label"][1:-1],
                   level=int(s["level"] or 0), anchor=anchor, args=args)
        after = ident


def table(text, name):
    match = re.search(rf"pub const {name}: [^=\n]+? = &\[(.*?)\n\];", text, re.S)
    require(match, "missing route table " + name)
    return match[1].strip()


def read_routes():
    routes = {"legacy1": [], "legacy2": []}
    seen = set()
    names = {}
    for second, filename, main in [(False, "route.rs", "STORY"), (True, "second.rs", "MAIN")]:
        src = (SOURCE / filename).read_text(encoding="utf-8")
        if second:
            for num, label in re.findall(r'\((\d+),\s*"([^"]+)"\)', table(src, "AREAS")):
                names["legacy2", int(num)] = label
        else:
            labels = src.split("pub const NAMES:", 1)[1].split("];", 1)[0]
            for i, label in enumerate(re.findall(STRING, labels)):
                key = ("legacy2", 0) if i == 42 else ("legacy1", i)
                names[key] = label[1:-1]
        end = re.search(r'pub const EXIT: &str = "([^"]+)";', src)
        paths = [parse(table(src, main), second, after="ii.training" if second else "",
                       exit_id=end[1] if end else "")]
        for part in sequence(SIDE, table(src, "SIDES")):
            paths.append(parse(part[3], second, part[1], part[2]))
        for path in paths:
            for step in path:
                key = step["id"]
                require(key not in seen and (not step["after"] or step["after"] in seen),
                        "duplicate step or invalid route prerequisite")
                seen.add(key)
                game = "legacy2" if second or key == "ii.training" else "legacy1"
                require((game, step["room"]) in names, "step outside the active area table")
                step["location"] = names[game, step["room"]]
                routes[game].append(step)
    return routes


def objective(step):
    """Predecessor is route order. Script checks and roster locks can add prerequisites."""
    desc = [step["label"], step["path"], f'{step["location"]} (area {step["room"]})']
    args, anchor = step["args"], step["anchor"]
    if anchor == "Task":
        source = f"q{args[0]:02}.task{args[1]:02}"
    elif anchor == "Actor":
        source = ("000.000" if step["id"] == "ii.training"
                  else f'a{step["room"]:02}.actor{args[0]:03}')
    elif anchor == "Enemy":
        source = f'area {step["room"]} class {args[0]}'
    else:
        source = "Approach"
    if step["icon"]:
        desc.append(f'sprite {step["icon"]}')
    if step["level"]:
        desc.append(f'fight target {step["level"]}')
    if step["after"]:
        desc.append("after " + step["after"])
    return "objective", step["id"], "linked", " · ".join(desc), source
