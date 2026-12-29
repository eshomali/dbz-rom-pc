"""Resolve the stock III script selectors and join actual native dispatches to source sites."""

from collections import defaultdict
import hashlib
import json
import re

from tools.inventory.rom import require
from . import third


# These are reviewed source rules, not a general Rhai interpreter. Reject a changed
# branch, revised caller or added script rather than assigning it a stock resolution.
REVIEWED = (13, 14, 216, 218, 219, 227, 233, 435, 437, 439, 451, 452, 458, 459, 460,
            463, 467, 469, 485, 501, 502, 503, 504, 512, 513, 514)
CONTROL_FLOW = "5370bfcde31d89ac43924647afb1ffae693628378ee50419b381ca2bdc9818cd"
PARTNERS = {2: 3, 3: 2, 0: 4, 4: 0}
NORMAL = {120: 115, 121: 117}
WINGS = {1: (123, 269), 2: (110, 269), 3: (110, 123)}
PAIR = {123: 269, 3: 4}
FUSION = {5: (126, 127, 128), 7: (102, 105, 104)}
OPS = {53: "spawn_actor", 78: "change_sprite", 157: "set_char_form"}
PREFIX = "R4 script "


def rules():
    # Keys use third.scripts() line numbers, which exclude dialogue rows. The
    # report also stores actual file lines for source review. IDs 1..8 resolve
    # through sprite_of. A char_sprite result is already a graphic ID.
    return {
        (13, 32): ("initiator's partner with 120/121 normalized", (), tuple(PARTNERS.values())),
        (435, 23): ("leader 2 selects 269, otherwise 123", (269, 123), ()),
        (437, 23): ("leader 2 selects 269, otherwise 123", (269, 123), ()),
        (439, 24): ("leader 2 selects character 3, otherwise 2", (4, 3), ()),
        (467, 30): ("left partner for leaders 1, 2, 3", (123, 110), ()),
        (467, 31): ("right partner for leaders 1, 2, 3", (269, 123), ()),
        (501, 37): ("missing dance partner with 120/121 normalized", (), tuple(PARTNERS.values())),
        (501, 149): ("dance result by character and success or failure", (126, 127, 128, 102, 104, 105), ()),
        (502, 16): ("second actor if absent", (269, 4), ()),
        (502, 98): ("successful actor dance", (126,), ()),
        (502, 123): ("first failed actor dance branch", (127,), ()),
        (502, 126): ("second failed actor dance branch", (128,), ()),
        (503, 60): ("split partner, including the field timer path", (3, 4, 1, 5, 115, 117), ()),
        (504, 27): ("first actor restored", (123, 3), ()),
        (504, 28): ("second actor restored", (269, 4), ()),
        (512, 29): ("travel companion when the leader needs one", (8, 1), ()),
        (514, 13): ("departing leader before the swap", (), tuple(range(8))),
    }


def origins(base, scripts):
    body = "\n".join("".join(scripts[f"s{n:03}"].split()) for n in REVIEWED)
    require(hashlib.sha256(body.encode()).hexdigest() == CONTROL_FLOW, "Review changed III event selectors")
    sites = defaultdict(list)
    watched = {i for i, _ in rules()} | {513}
    for key, code in scripts.items():
        for m in re.finditer(r"\brun_(event|script)\((\d+)\b([^\n;]*)\);", code):
            event = int(m[2])
            if event not in watched:
                continue
            require((key.startswith("s") and int(key[1:]) in REVIEWED) or
                    (event == 512 and key.startswith("inline_")), f"Review new III caller {key}")
            sites[event].append(dict(script=key, line=code.count("\n", 0, m.start()) + 1,
                                     call=m[1], arguments=m[3].lstrip(", ")))
    # Six inline travel-pad callers and the four direct event triggers.
    by_name = {s["script"]: s for s in sites[512]}
    require(len(by_name) == len(sites[512]) == 6, "Review III travel callers")
    layouts = {m["id"]: m for m in third.read(base, "maps/index.json")["maps"]}
    for area in third.read(base, "world/areas.json")["areas"]:
        for obj in third.objects(base, area, layouts):
            for name in third.actions(obj):
                if name not in by_name and name not in ("s435", "s437", "s439", "s467"):
                    continue
                loc = dict(room=area["key"], index=obj["list"], condition=third.condition(obj))
                if name in by_name:
                    by_name[name].update(loc)
                else:
                    sites[int(name[1:])].append(loc)
    require(all(s.get("room") == "0-51" for s in sites[512]), "Review III travel origin")
    sites[13].append(dict(engine="player.rs skill 12", parameter="current character"))
    for site in sites[503]:
        if site["script"] == "s014":
            site["engine"] = "player/fusion.rs field_tick"
    for site in sites[514]:
        if site["script"] == "s513":
            site["callers"] = sites[513]
    require(set(sites) == watched and all(sites.values()), "Missing III selector caller")
    return sites


def resolve(base, native):
    scripts = {key: code for key, _, code in third.scripts(base)}
    sites = origins(base, scripts)
    reviewed = rules()
    forms = native["forms"]
    links = {}
    for pending in native["unresolved"]:
        script, line = pending["script"], pending["line"]
        event = int(script[1:])
        key = (event, line)
        require(key in reviewed and key not in links, f"Unreviewed III selector at {script}:{line}")
        rule, selectors, by_char = reviewed[key]
        physical = (base/"scripts"/"events"/f"{script}.rhai").read_text(encoding="utf8").splitlines()
        number = [n for n, text in enumerate(physical, 1) if "say:" not in text][line-1]
        call = scripts[script].splitlines()[line-1].strip()
        require(call.startswith(pending["action"] + "("), "III selector line changed")
        slots = set(by_char) | {x-1 for x in selectors if 1 <= x <= 8}
        domain = {x for x in selectors if x >= 9}
        for char in slots:
            graphics = {f["gfx"] for f in forms.values() if f["character"] == char}
            require(graphics and min(graphics) >= 9, f"Missing III character {char}")
            if event in (13, 501):
                graphics = {NORMAL.get(x, x) for x in graphics}
            domain.update(graphics)
        sheets = sorted(n-9 for n in domain)
        require(sheets and all(s in native["sheets"] for s in sheets), "Unknown dynamic III sheet")
        link = dict(script=script, line=line, file_line=number, action=pending["action"],
                    rule=rule, callers=sites[event], selectors=list(selectors), slots=sorted(slots),
                    sheets=sheets, routes=[], probes=[])
        if pending["action"] == "change_sprite":
            link["actor_selectors"] = sorted(PAIR)
        if pending["action"] == "set_char_form":
            # The native takes the first matching form, including duplicate graphics.
            link["destinations"] = [
                dict(character=c, gfx=g, form=next(n for n, f in sorted(forms.items())
                                                 if f["character"] == c and f["gfx"] == g))
                for c, targets in FUSION.items() for g in targets]
        links[key] = link
    require(set(links) == set(reviewed), "Missing dynamic III selector")
    return links


def selected(r, forms):
    """Return the reviewed source key after checking the selector against runtime state."""
    event, op = r["event"], r["op"]
    args, p, g, leader = r["args"], r["params"], r["globals"], r["leader"]
    require(type(r["probe"]) is bool and op in OPS and len(args) == (3 if op == 53 else 2)
            and type(r["frame"]) is int and r["frame"] >= 0 and type(r["target"]) is int and r["target"] >= 0,
            "Failed III script dispatch")
    for values, count in ((args, len(args)), (r["area"], 3), (p, 4), (g, 4), (r["forms"], 8)):
        require(len(values) == count and all(type(v) is int for v in values), "Malformed III dispatch")

    def character(slot):
        require(slot in range(8) and r["forms"][slot] in forms, "Missing III dispatch form")
        f = forms[r["forms"][slot]]
        require(f["character"] == slot, "III dispatch form belongs to a different slot")
        return f["gfx"]

    raw = args[0] if op == 53 else args[1]
    resolved = character(raw-1) if op != 157 and 1 <= raw <= 8 else raw
    require(resolved == r["gfx"], "Incorrect III selector graphic")
    if event == 13 or (event == 501 and op == 53):
        initiator = p[0] if event == 13 else p[3]
        require(initiator in PARTNERS, "Unknown III dance initiator")
        gfx = character(PARTNERS[initiator])
        require(raw == g[2] == NORMAL.get(gfx, gfx), "Incorrect III dance partner")
        line = 32 if event == 13 else 37
    elif event in (435, 437, 439):
        expected = (4 if leader == 2 else 3) if event == 439 else (269 if leader == 2 else 123)
        require(raw == p[0] == expected, "Incorrect III companion")
        line = 24 if event == 439 else 23
    elif event == 467:
        require(leader in WINGS and args[1] in (58, 72), "Unknown III arrival")
        side = int(args[1] == 72)
        require(raw == g[side] == WINGS[leader][side], "Incorrect III arrival partner")
        line = 30 + side
    elif event == 501:
        require(args == [p[0], p[2]] and p[0] in FUSION, "Unexpected III transformation")
        success, *failed = FUSION[p[0]]
        require(raw in ([success] if g[3] else failed), "Wrong III fusion result")
        line = 149
    elif event == 502:
        require(p[0] in PAIR and PAIR[p[0]] == p[1], "Unexpected actor dance pair")
        if op == 53:
            require(raw == p[1], "Missing actor not restored")
            line = 16
        else:
            require(args == [p[0], p[2]] and raw in ([126] if g[2] else [127, 128]), "Wrong actor result")
            line = {126: 98, 127: 123, 128: 126}[raw]
    elif event == 503:
        require(raw == p[1] and raw in {3: (4,), 4: (3,), 1: (5,), 5: (1, 115, 117)}.get(p[0], ()),
                "Incorrect III split partner")
        line = 60
    elif event == 504:
        require(p[0] in PAIR and PAIR[p[0]] == p[1] and raw in p[:2], "Incorrect actor split")
        line = 27 + int(raw == p[1])
    elif event == 512:
        require(raw == g[0] and leader != 7 and (raw == 8 or (raw == 1 and leader != 0)),
                "Incorrect travel companion")
        line = 29
    else:
        require(event == 514 and raw == g[0] == character(leader), "Unknown III swap partner")
        line = 13
    return event, line


def audit(base, native, lines=()):
    links = resolve(base, native)
    for line in lines:
        if PREFIX not in line:
            continue
        r = json.loads(line.partition(PREFIX)[2])
        key = selected(r, native["forms"])
        link = links[key]
        require(OPS[r["op"]] == link["action"] and r["gfx"] - 9 in link["sheets"], "III dispatch mismatch")
        if r["op"] == 157:
            require(dict(character=r["args"][0], gfx=r["gfx"], form=r["target"]) in link["destinations"],
                    "Wrong III target form")
        link["probes" if r["probe"] else "routes"].append(r)
    rows = list(links.values())
    unseen = [f"{s['script']}:{s['file_line']}" for s in rows if not s["routes"] and not s["probes"]]
    summary = dict(static=len(rows), routes=sum(bool(s["routes"]) for s in rows),
                   probes=sum(bool(s["probes"]) for s in rows), seen=len(rows)-len(unseen), unseen=unseen,
                   dispatches=sum(len(s["routes"])+len(s["probes"]) for s in rows))
    native.update(resolved_scripts=rows, script_summary=summary, unresolved=[])
    return summary
