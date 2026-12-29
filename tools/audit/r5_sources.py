"""Read-only encounter census. Detailed game records stay in private checks/."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from tests.source_cast_one import source
from tools.inventory import legacy2
from tools.inventory.rom import read_image, require
from . import combat, encounters, r3_events, route, second, story_second, third

ROOT = Path(__file__).resolve().parents[2]
PREDICATES = {"always", "never", "flag_clear", "flag_set", "quest_clear", "quest_set", "script"}


def census(definitions, slots, extra=()):
    """Repetition is per room and class. Every occurrence keeps its own predicate."""
    pairs, positions, keys, classes = Counter(), Counter(), set(), Counter()
    for row in slots:
        key = row["room"], row["slot"]
        require(key not in keys, "duplicate encounter slot")
        keys.add(key)
        pair = row["room"], row["cls"]
        require(row["cls"] in definitions, "encounter class missing")
        require(len(row["when"]) == 1 and set(row["when"]) <= PREDICATES, "unknown predicate")
        pairs[pair] += 1
        positions[pair, tuple(row["at"])] += 1
        classes[row["cls"]] += 1
    for row in slots:
        pair = row["room"], row["cls"]
        row["same_class"] = pairs[pair]
        row["same_position_and_class"] = positions[pair, tuple(row["at"])]
    for cls, definition in definitions.items():
        definition["placements"] = classes[cls]
    return dict(definitions=len(definitions), placements=len(slots), classes_placed=len(classes),
                unplaced=sorted(set(definitions) - classes.keys() - set(extra)),
                rooms=len({room for room, slot in keys}), room_classes=len(pairs),
                repeated_groups=sum(n > 1 for n in pairs.values()),
                repeated_members=sum(n for n in pairs.values() if n > 1),
                colocated_groups=sum(n > 1 for n in positions.values()),
                colocated_members=sum(n for n in positions.values() if n > 1),
                entry=Counter(next(iter(r["when"])) for r in slots),
                roles=Counter(r["role"] for r in slots))


def legacy_one(image, pack, steps):
    rooms, changes = source(image, pack)
    definitions, slots, records = {}, [], []
    for i, address in enumerate(image.records(0x6B6094, 34, 64)):
        require(image.half(address) == i, "wrong template ordinal")
        definitions[i] = dict(hp=image.word(address + 56), xp=image.word(address + 12))

    linked = defaultdict(list)
    for step in [*steps, *encounters.rounds(steps)]:
        if step["level"] and step["anchor"] == "Actor":
            linked[step["room"], step["args"][0]].append(step["id"])
    for n, room in enumerate(rooms):
        for i, o in enumerate(room):
            if o["kind"] != 2:
                continue
            sprite, q = o["sprite"], o["quest"]
            when = ({"always": True}, {"quest_clear": q}, {"quest_set": q})[o["condition"]]
            links = linked.get((n, i), [])
            slots.append(dict(room=n, slot=i, at=o["at"], cls=image.byte(0x15A69C + sprite),
                              sprite=sprite, when=when, role="round" if links else "field",
                              links=links))

    phases = {k: links.split() for _, k, _, _, links in combat.first_phases(image, pack, steps)}
    for q in json.loads((pack / "objectives.json").read_bytes())["quests"]:
        for i, t in enumerate(q["tasks"]):
            if t["kind"] not in ("activate", "defeat"):
                continue
            key = f'q{q["id"]:02}.task{i:02}'
            sprite, n = t["args"]["actor"], t["area"]
            cls = image.byte(0x15A69C + sprite)
            require(cls in definitions and phases[key], "unmatched Legacy I quest fight")
            records.append(dict(key=key, kind=t["kind"], room=n, cls=cls, sprite=sprite,
                                quest_actions=q["actions"], links=phases[key],
                                possible_slots=[j for j, o in enumerate(rooms[n]) if o["sprite"] == sprite],
                                actor_changes=changes.get(n, [])))
    require(len(slots) == 208 and len(records) == 18, "Legacy I encounter total drift")
    summary = census(definitions, slots, {r["cls"] for r in records})
    summary["boss_tasks"] = Counter(r["kind"] for r in records)
    return dict(summary=summary, definitions=definitions, placements=slots, boss_tasks=records)


def legacy_two(image, content, steps):
    bosses = encounters.inspect(image, steps)
    encounters.verify(bosses)
    definitions, slots, drops = {}, [], {}
    for cls, pos in enumerate(image.records(0x6D56AC, 109, 24)):
        definitions[cls] = dict(hp=image.word(pos + 4), xp=image.word(pos),
                                tail=image.pointer(pos + 20))
    for n, area in enumerate(image.records(legacy2.AREAS, 327, 56)):
        mounted = second._source(content, n)
        _, details, enemies = legacy2.room(image, n, area)
        if mounted:
            require(details["zone_area"] == [mounted["zone"], mounted["area"]]
                    and mounted["index"] == n and mounted["game"] == 2, "wrong ALFE map")
        else:
            require(n == 176 and not enemies, "missing ALFE field")
        refs = iter(enemies)
        for i, o, kind in encounters._objects(image, area):
            if kind != "enemy":
                continue
            ref, actor = next(refs), mounted["actors"][i]
            xy = second._xy(image, o + 12)
            cls = ref["class"]
            require(actor["kind"] == kind and actor["at"] == xy and actor["class"] == cls
                    and actor["sprite"] == ref["actor"], "ALFE installed actor mismatch")
            cond = r3_events._condition(image, o + 4)
            if "constant" in cond:
                when = {"always" if cond["constant"] else "never": True}
            else:
                when = {"flag_" + k: v for k, v in cond.items()}
            handler, calls = encounters._death(image, o)
            target = ref["target"]
            if handler == "script" and target not in drops:
                program = list(story_second.instructions_at(image, target))
                drops[target] = [arg for ((op, arg), command) in zip(program, program[1:])
                                 if op == 0 and command == (2, 87)]
            boss = bosses.get((n, i))
            links = [[s["id"], s.get("stage", 1)] for s in boss["bindings"]] if boss else []
            role = "round" if links else "transit" if boss else "field"
            slots.append(dict(room=n, slot=i, at=xy, cls=cls, sprite=ref["actor"], when=when,
                              role=role, links=links, handler=handler, callback=target,
                              effects=calls, activations=boss["activations"] if boss else []))
        require(next(refs, None) is None, "missed ALFE encounter")
    require(len(slots) == 666 and [(r["room"], r["slot"]) for r in slots if r["role"] == "transit"]
            == [(297, 0)], "ALFE encounter total or transit drift")
    summary = census(definitions, slots)
    summary["handlers"] = Counter(r["handler"] for r in slots)
    summary["item_calls"] = sum(bool(drops.get(r["callback"])) for r in slots)
    return dict(summary=summary, definitions=definitions, placements=slots, drop_candidates=drops)


def buu(base):
    defs = dict(third.catalog(base, "enemies", "type"))
    bosses = dict(third.catalog(base, "bosses", "type"))
    require(len(defs) == 150 and len(bosses) == 71, "Buu catalog total drift")
    definitions, slots = {}, []
    for cls, row in defs.items():
        require(bool(row.get("boss")) == (cls in bosses), "wrong boss role")
        if cls in bosses:
            require(bosses[cls]["enemy"] == row["id"] and bosses[cls]["id"] == row["boss"],
                    "wrong boss link")
        definitions[cls] = dict(hp=row["hp"], xp=row["exp"], boss=cls in bosses,
                                ai=row["ai_state"], drop_script=row["drop_script"],
                                drops=bool(row.get("drops")))
    layouts = {m["id"] for m in third.read(base, "maps/index.json")["maps"]}
    for area in third.read(base, "world/areas.json")["areas"]:
        for obj in third.objects(base, area, layouts):
            if obj["type"] != "enemy":
                continue
            cls, origin = obj["enemy_type"], obj["list"]
            slots.append(dict(room=area["key"], slot=(origin["list"], origin["index"]),
                              at=obj["pos"], cls=cls, sprite=obj["sprite_index"],
                              when={"never": True} if obj["condition"].get("never") else obj["condition"],
                              role="boss" if cls in bosses else "field",
                              behaviour=[op["op"] for op in obj["behaviour"]],
                              effects=list(third.actions(obj))))
    require(len(slots) == 1559, "Buu placement total drift")
    summary = census(definitions, slots)
    summary.update(boss_classes=len(bosses), drop_classes=sum(d["drops"] for d in definitions.values()),
                   with_actions=sum(bool(r["effects"]) for r in slots))
    return dict(summary=summary, definitions=definitions, placements=slots)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("one", type=Path)
    parser.add_argument("two", type=Path)
    parser.add_argument("--content", type=Path, default=ROOT / "userdata/content")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    dest = args.out.resolve()
    require(dest.is_relative_to(ROOT / "checks"), "use a private checks path")
    g1, _, first = read_image(args.one)
    g2, _, second_rom = read_image(args.two)
    require((g1, g2) == ("legacy1", "legacy2"), "expected standalone US Legacy I and II")
    steps = route.read_routes()
    result = dict(legacy1=legacy_one(first, args.content / "legacy-one", steps["legacy1"]),
                  legacy2=legacy_two(second_rom, args.content, steps["legacy2"]),
                  buu=buu(args.content / "base"))
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("x", encoding="utf8") as stream:
        json.dump(result, stream)
    print(json.dumps({key: data["summary"] for key, data in result.items()}))


if __name__ == "__main__":
    main()
