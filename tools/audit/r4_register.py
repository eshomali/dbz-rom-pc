"""Cross-reference each R4 readiness item with mounted, reference or controller evidence."""
from collections import Counter
from tools.inventory.rom import require


def review(data, readiness):
    native = data["native"]
    shots = data["pixels"]["samples"]
    props = {p["room"]+"."+".".join(map(str, p["index"])): p for p in native["props"]}
    rows = []
    keys = set()

    def describe(game, kind, label):
        if kind == "sprite_sheet":
            return "installed sheet" if game == "buu" else "alternate sheet", [int(label)]
        if kind == "map_sprite":
            return f'placed map prop {props[label]["prop"]}', []
        if kind == "character":
            forms = [v for v in native["forms"].values() if v["character"] == int(label)]
            require(forms, "No character forms")
            return "character forms", sorted({f["sheet"] for f in forms if f["sheet"] is not None})
        if kind == "form" and game == "buu":
            f = native["forms"][int(label)]
            if f["form"] == 45:
                require(f["sheet"] is None, "Expected dynamic guest")
                return "dojo selection", []
            return "native form", [f["sheet"]]
        if kind == "form" and game == "legacy2":
            form = next((f for f in data["forms_ii"] if f["form"] == int(label)), None)
            require(form is not None, "Missing II form")
            if "sheet" in form:
                return "converted form", [form["sheet"]]
            return f'source form on actor {form["actor"]}', []
        if kind == "fighter":
            fighter = next((f for f in data["fighters_ii"] if f["slot"] == int(label)), None)
            require(fighter, "Missing II fighter")
            return f'initial form {fighter["initial"]} on actor {fighter["actor"]}', []
        if kind == "fight_art":
            fights = [b for b in data["bindings"] if b["goal"] == label and b["combat"]]
            require(fights and all("opponent" in b["observed"][mode] for b in fights
                                   for mode in ("installed", "fallback")), "Missing staged opponent")
            return f'{len(fights)} combat stage(s) in both modes', [b["installed"] for b in fights]
        require(kind in ("sprite", "form") and game != "buu", "Unhandled readiness item")
        actor = int(label.removeprefix("sprite").removeprefix("form"))
        ref = data["cast"]["I" if game == "legacy1" else "II"][actor]
        ids = ref["sheets"]
        return ("actor with mounted art" if ids else "source reference"), ids

    for r in readiness["active"]:
        if r["owner"] != "R4":
            continue
        key = (r["game"], r["category"], r["id"])
        require(key not in keys, "Duplicate R4 readiness row")
        keys.add(key)
        decision, ids = describe(*key)
        matches = sorted({i for i in ids if data["sheets"][i]["image"] in shots})
        rows.append(dict(game=key[0], category=key[1], id=key[2], evidence=decision,
                         sheets=ids, shared_gameplay_cels=matches))
    require(rows, "No R4 register")
    return dict(total=len(rows), categories=dict(Counter(r["category"] for r in rows)),
                with_rendered_sheet=sum(bool(r["sheets"]) for r in rows),
                with_matching_gameplay_cel=sum(bool(r["shared_gameplay_cels"]) for r in rows), rows=rows)
