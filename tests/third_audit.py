"""Audit the locally installed script graph. Never copy dialogue, art or saves."""
from collections import Counter
from pathlib import Path
from datetime import datetime
import json
import re

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "userdata/content/base"
EXPECTED = {
    "set_character": 47, "join_party": 17, "leave_party": 6,
    "set_char_flag2": 32, "clear_char_flag2": 23, "set_char_form": 42, "set_form": 15,
    "get_level": 33, "level_up_to": 1, "boost_stats": 2, "give_xp": 2, "party_xp_total": 1,
    "give_equipment": 32, "give_item": 73, "set_zenie": 4,
    "learn_skill": 14, "replace_skill": 17, "forget_skill": 6, "set_skill_level": 20,
    "fuse_characters": 6, "load_scene": 97, "load_scene_fade": 13,
    "warp": 120, "warp_fade": 18, "save_field_on_next_scene": 48,
    "save_menu": 3, "run_credits": 1, "return_to_title": 3,
}
GATES = {0: [65, 70, 100, 135, 175], 1: [65, 100, 120, 140, 140, 165],
         2: [80, 80, 100, 120, 145], 3: [80, 80, 80, 110, 135],
         4: [100, 120, 155], 5: [125, 140]}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(file):
    return json.loads((BASE / file).read_bytes())


def main():
    index = read("scripts/index.json")
    events = {r["id"] for r in index["events"]}
    check(events == {f"s{i:03}" for i in range(522)}, "Incomplete event table")
    check(len(index["inline"]) == 774, "Unexpected inline script count")
    totals, records, gates, source = Counter(), {}, {}, {}
    for entry in index["events"] + index["inline"]:
        key = entry["id"]
        text = (BASE / entry["file"]).read_text(encoding="utf8")
        code = "\n".join(line.split("//")[0] for line in text.splitlines() if "say:" not in line)
        source[key] = code
        calls = Counter(re.findall(r"\b(\w+)\(", code))
        totals.update(calls)
        links = [int(v) for v in re.findall(r"\b(?:run_event\(|jump:\s*)(\d+)", code)]
        check(all(f"s{n:03}" in events for n in links), f"Invalid target in {key}")
        for actor, level in re.findall(r"run_event\(51[78], (\d+), (\d+)", code):
            gates.setdefault(int(actor), []).append(int(level))
        for actor in re.findall(r"\b(?:set_character|join_party|leave_party|set_char_form)\((\d+)", code):
            check(0 <= int(actor) <= 8, f"Unexpected party slot in {key}")
        # Keep only call sites, numeric event links and guard IDs. A flag in
        # a script alone is not proof that every execution path is guarded.
        records[key] = {
            "calls": {op: calls[op] for op in EXPECTED if calls[op]},
            "links": links,
            "tests": sorted(set(map(int, re.findall(r"(?:get|not)_flag\((\d+)\)", code)))),
            "writes": sorted(set(map(int, re.findall(r"(?:set|clear)_flag\((\d+)\)", code)))),
        }
    check({k: totals[k] for k in EXPECTED} == EXPECTED, "Review new script operations")
    permanent = [key for key, code in source.items() for _ in re.finditer(r"\bboost_stats\(0,", code)]
    check(permanent == ["s455"], "Review permanent stat grants and their story guards")
    check({k: sorted(v) for k, v in gates.items()} == GATES, "Review level gates")
    for key, steps in {
        "inline_0x0807C21C": ["get_flag(73) != 0 && not_flag(74) != 0"],
        "s102": ["learn_skill(0, 20)"],
        "s125": ["forget_skill(0, 20)"],
        "s126": ["set_flag(16)"],
        "s127": ["set_flag(17)"],
        "s128": ["set_flag(18)", "learn_skill(0, 20)"],
        "s191": ["set_character(3)", "set_form(25)"],
        "s192": ["set_flag(44)", "set_char_form(3, 269)"],
        "s260": ["set_flag(50)", "set_char_flag2(0)", "set_character(0)", "clear_char_flag2(1)"],
        "s314": ["set_character(1)", "set_char_flag2(4)", "set_char_flag2(0)", "set_char_flag2(1)", "set_flag(54)"],
        "s339": ["set_character(0)"],
        "s341": ["set_character(4)", "replace_skill(4, 20, 21)", "set_form(30)", "set_flag(73)"],
        "s342": ["set_flag(74)", "clear_char_flag2(1)"],
        "s344": ["set_form(26)", "set_form(27)", "replace_skill(4, 21, 20)", "clear_char_flag2(4)", "set_flag(75)"],
        "s345": ["set_character(0)", "set_char_flag2(0)"],
        "s103": ["set_flag(13)", "join_party(1)", "set_character(1)", "leave_party(0)"],
        "s455": ["set_character(1)", "level_up_to(get_character(), get_level() + 25)",
                 "boost_stats(0, 8, 9, 8, 10)", "set_flag(132)"],
        "s463": ["set_flag(149)", "warp_fade(0, 50,"],
        "s476": ["fuse_characters(6,", "set_character(6)"],
        "s190": ["jump: 311"], "s311": ["jump: 312"],
        "s312": ["run_credits()", "return_to_title()"],
        "inline_0x08079A90": ["run_event(12)"],
    }.items():
        cursor = 0
        for token in steps:
            cursor = source[key].index(token, cursor) + len(token)
    pads = []
    passage, stages = set(), {}
    areas = read("world/areas.json")["areas"]
    ending = False
    for area in areas:
        for n, name in enumerate(area["maps"], 1):
            for layer in read(f"maps/{name}/objects.json")["areas"]:
                if layer["key"] != area["key"] or layer["variant"] != n:
                    continue
                for o in layer["objects"]:
                    if area["key"] == "8-16" and o.get("event") == "s342":
                        check(o["condition"] == {"script": "inline_0x0807C21C"}
                              and o["activation"] == {"mode": "button", "button": "A"},
                              "Review the post-duel interaction")
                        passage.add(n)
                    if area["key"] in {"8-70", "8-71"} and n == 1 and o.get("on_defeat"):
                        event = o["on_defeat"].get("event")
                        if event in {"s325", "s338", "s340", "s341", "s344"}:
                            stages[area["key"], o["list"]["index"]] = (o["enemy_type"], event)
                    if o.get("event") == "s190" and o["condition"] == {"flag_set": 149}:
                        ending = True
                    if o.get("event") == "s011" or o.get("script") == "inline_0x08079A90":
                        check(layer["variant"] == n and area["key"] == layer["key"], "Pad variant")
                        r = o["rect"]
                        pads.append([area["world"], area["area"], n, r["x"] + r["w"] // 2,
                                     r["y"] + r["h"] // 2, o.get("event") == "s011"])
    expected = {("8-70", i): (70, event) for i, event in enumerate(("s325", "s338", "s340", "s341"))}
    expected["8-71", 1] = (27, "s344")
    check(stages == expected and passage == {1, 2}, "Review duel callbacks and passage variants")
    check(ending and len(pads) == 46 and sum(p[-1] for p in pads) == 44, "Save or ending triggers")
    check([4, 1, 1, 152, 584, True] in pads, "Missing West City return pad")
    folder = ROOT / "checks" / ("third-audit-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    folder.mkdir(parents=True)
    (folder / "audit.json").write_text(json.dumps(records, sort_keys=True), encoding="utf8")
    (folder / "pads.json").write_text(json.dumps(pads), encoding="utf8")
    print(f"Checked {len(events)} events, {len(index['inline'])} inline scripts, {len(areas)} areas, "
          f"{len(pads)} save triggers and {sum(map(len, gates.values()))} character level gates.")
    print(folder.name)


if __name__ == "__main__":
    main()
