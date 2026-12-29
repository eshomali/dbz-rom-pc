"""Source references and static Windows bindings for the private R4 shot list."""

from collections import defaultdict
import re

from tools.inventory import legacy2
from tools.inventory.rom import require
from . import encounters, r3_events, r4_scripts, readiness_art, route, second, story_first, third


def first(image, layers):
    flags = image.data[0x543988:0x5439E0]
    actors = {}
    for i in range(109):
        image.text_ref(0x109F0 + i*4)
        descriptor = image.byte(0x15A709 + i)
        actors[i] = dict(actor=i, descriptor=image.pointer(0x5C0C80 + 4*descriptor, 44),
                         template=image.byte(0x15A69C + i), placements=[], dialogue=[], scenes=[])
    for room in range(42):
        block = image.pointer(image.pointer(0x1CA09C + 4*room) + 20, 44)
        rows = image.indirect(block + 12, image.word(block + 8), 12)
        mounted, _ = layers.lab("legacy-one", f"maps/l1_{room:02}/source.json")
        require(len(rows) == len(mounted["actors"]), "ALGE actor count changed")
        for n, p in enumerate(rows):
            sprite, show, flag = image.byte(p+4), image.byte(p+5), image.half(p+6)
            row = dict(sprite=sprite, condition=show, flag=flag, kind=image.byte(p+8),
                       at=[image.half(p), image.half(p+2)], conversation=image.byte(p+9), entry=image.byte(p+10))
            require(row == mounted["actors"][n], "Mounted ALGE actor differs from input")
            actors[sprite]["placements"].append(dict(room=room, index=n, at=row["at"],
                kind="enemy" if row["kind"] == 2 else "npc", condition=("always", "before", "after")[show],
                quest=flags[flag] if show else None, conversation=row["conversation"], entry=row["entry"]))
    groups = {}
    for group in range(80):
        groups[group] = list(story_first._conversation(image, image.pointer(0x15BF28 + 4*group)))
        for entry, (speaker, _) in enumerate(groups[group]):
            if speaker != 255:
                actors[speaker]["dialogue"].append([group, entry])
    # Source conversation dependencies do not prove a model appears in a scene.
    for scene in story_first._scenes(image, lambda *_: None, defaultdict(list)):
        for call in scene["calls"]:
            i, start = call["conversation"], call["entry"]
            for speaker, _ in groups[i][start:]:
                if speaker == 255:
                    break
                actors[speaker]["scenes"].append(scene["id"])
    for row in actors.values():
        row["scenes"] = sorted(set(row["scenes"]))
    return actors


def second_cast(image, layers):
    actors = {n: dict(actor=n, descriptor=image.pointer(0x3B4E74 + 4*n), placements=[])
              for n in range(3, 157)}
    for room, area in enumerate(image.records(legacy2.AREAS, 327, 56)):
        slots = image.indirect(area+20, image.byte(area+4), 4)
        if room == 176:  # dedicated flight screen
            require(not slots, "New actors on ALFE flight screen")
            continue
        pack, key = ("legacy-two", f"l2_{room:03}") if room else ("legacy-one", "legacy_training")
        source, _ = layers.lab(pack, f"maps/{key}/source.json")
        require(len(source["actors"]) == len(slots), "ALFE actor count changed")
        for n, slot in enumerate(slots):
            p = image.pointer(slot)
            row = r3_events._actor(image, p, source["actors"][n], room == 0)
            row.update(room=room, index=n, condition=r3_events._condition(image, p+4))
            actors[row.pop("sprite")]["placements"].append(row)
    forms = [dict(form=i, actor=image.byte(p+1)) for i, p in enumerate(image.records(0x1D967C, 22, 20))]
    fighters = []
    for i, p in enumerate(image.records(0x1D9548, 6, 28)):
        start = image.byte(p+8)
        fighters.append(dict(slot=i, name=second.SLOTS[i], initial=start, actor=forms[start]["actor"]))
    return actors, forms, fighters


def native_form(index, data, portraits):
    gfx = data["gfx_id"]
    ids = [arg-8 if arg >= 8 else None for arg in data["portrait_or_anim_bytes"]]
    require(len(ids) == 6 and all(i is None or i in portraits for i in ids), "Missing III portrait")
    require(gfx >= 9 or (index == 45 and gfx == 0), "Unknown III form graphic")
    return dict(form=index, character=data["char_index"], name=data["name"] or "Dynamic guest slot",
                gfx=gfx, sheet=gfx-9 if gfx else None, portraits=ids, scripts=[])


def native(base, lines=()):
    rows = {r["sprite_index"]: dict(sheet=r["sprite_index"], name=r["name"], category=r["category"],
            key=third.token(r["id"]), placements=[], scripts=[], forms=[]) for r in third.read(base, "sprites/index.json")}
    portraits = {p["portrait_index"]: "portraits/" + p["png"] for p in third.read(base, "portraits/index.json")}
    forms = {n: native_form(n, f, portraits) for n, f in third.catalog(base, "forms", "index")}
    require(len(forms) == 54 and len(rows) == 297 and forms[45]["sheet"] is None and forms[47]["sheet"] == 129,
            "Review native III sheet and form bindings")
    for n, f in forms.items():
        if f["sheet"] is not None:
            rows[f["sheet"]]["forms"].append(n)
    dynamic, props, slots, pending = [], [], [], []
    layouts = {m["id"]: m for m in third.read(base, "maps/index.json")["maps"]}
    for area in third.read(base, "world/areas.json")["areas"]:
        for obj in third.objects(base, area, layouts):
            if "sprite_index" not in obj and obj["type"] != "map_sprite":
                continue
            address = obj["list"]
            record = dict(room=area["key"], index=[address["list"], address["index"]],
                          kind=obj["type"], at=obj["pos"], condition=third.condition(obj),
                          enemy_class=obj.get("enemy_type"), scripts=list(third.actions(obj)))
            if obj["type"] == "map_sprite":
                props.append(dict(record, prop=obj["sprite"]))
            elif 1 <= obj["sprite_index"] <= 8:
                dynamic.append(dict(record, character=obj["sprite_index"]-1))
            else:
                rows[obj["sprite_index"]-9]["placements"].append(record)
    # Only decode literal calls. A variable or nested expression stays in the review queue.
    for script, _, code in third.scripts(base):
        for hit in re.finditer(r"\b(spawn_actor|change_sprite|set_form|set_char_form)\(([^;\n]*)", code):
            command, args = hit.groups()
            cols = args.split(",")
            slot = 1 if command in ("change_sprite", "set_char_form") else 0
            link = dict(script=script, action=command, line=code.count("\n", 0, hit.start()) + 1)
            # The first parameter of change_sprite can be an expression with its
            # own comma. Do not accidentally take that for the destination.
            if slot and not cols[0].strip().isdigit():
                pending.append(dict(link, reason="dynamic target"))
                continue
            arg = re.match(r"\s*(\d+)\s*(?:\)|$)", cols[slot]) if slot < len(cols) else None
            if not arg:
                pending.append(dict(link, reason="dynamic sprite or form"))
                continue
            value = int(arg[1])
            if command == "set_form":
                target = forms[value]
            elif command == "set_char_form":
                target = next((f for f in forms.values() if f["gfx"] == value
                               and f["character"] == int(cols[0])), None)
                if target is None:
                    pending.append(link)
                    continue
            elif 1 <= value <= 8:
                # sprite_of resolves these from the current form at execution.
                slots.append(dict(link, character=value-1))
                continue
            else:
                target = rows.get(value-9)
                if not target:
                    pending.append(dict(link, gfx=value))
                    continue
            target["scripts"].append(link)
    result = dict(sheets=rows, portraits=portraits, forms=forms, dynamic=dynamic, props=props,
                  character_scripts=slots, unresolved=pending)
    r4_scripts.audit(base, result, lines)
    return result


def faces(code, expanded):
    table = code.split("fn portrait_id(", 1)[1].split("_ => return None", 1)[0]
    if expanded:
        table = table.replace(" if expanded", "")
    result = {}
    for arm, value in re.findall(r"^\s*([\d |]+)=>\s*(\d+),", table, re.M):
        for key in re.findall(r"\d+", arm):
            result[int(key)] = f"portraits/legacy_{int(value):03}.png"
    return result


def routes(expanded, cameos=False):
    special = readiness_art.exceptional_icons((route.SOURCE / "art.rs").read_text(encoding="utf8"), expanded, cameos)
    rows = []
    for game, steps in route.read_routes().items():
        for step in steps + list(encounters.rounds(steps)):
            stage = step.get("stage", 1)
            rows.append(dict(goal=step["id"], game="I" if game == "legacy1" else "II", stage=stage,
                             label=step["label"], room=step["room"], path=step["path"],
                             source_anchor=[step["anchor"], *step["args"]], combat=bool(step["level"]),
                             installed=readiness_art.icon(step, special), fallback=step["icon"]))
    require(set(special) <= {s["goal"] for s in rows} and len(rows) == 174
            and sum(s["combat"] for s in rows) == 64, "Review guided art bindings")
    return rows
