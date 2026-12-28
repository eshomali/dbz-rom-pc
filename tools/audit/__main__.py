"""Produce a private, offline record of trilogy bindings and unresolved work."""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import tempfile

from tools.inventory import baseline, legacy1, legacy2
from tools.inventory.rom import Invalid, read_image, require
from . import combat, first, route, second, third

ROOT = Path(__file__).resolve().parents[2]
GAMES = {"legacy1": "Legacy I", "legacy2": "Legacy II", "buu": "Buu’s Fury"}
STATES = ("linked", "installed", "gap", "review")


def verify(images, content):
    require(images.keys() == GAMES.keys(), "provide exactly one supported image per game")
    for pack, names in [("legacy-one", ["legacy1", "legacy2"]), ("legacy-two", ["legacy2"])]:
        meta = json.loads((content / pack / "pack.json").read_bytes())
        require(meta["id"] == pack and meta["revision"] == 1
                and meta["inputs"] == [images[name][0] for name in names], "wrong Legacy pack revision or inputs")
    return {"legacy1": legacy1.scan(images["legacy1"][1]),
            "legacy2": legacy2.scan(images["legacy2"][1]),
            "buu": baseline.scan(content / "base", images["buu"][0])}


def validate(rows, totals):
    keys = set()
    counts = Counter()
    for row in rows:
        require(len(row) == 6 and all(isinstance(field, str) for field in row), "bad audit record")
        game, category, key, state, detail, _ = row
        require(game in GAMES and state in STATES and category and key and detail, "incomplete audit record")
        require((game, category, key) not in keys, "duplicate audit record")
        keys.add((game, category, key))
        counts[game, category] += 1
    for game, table in totals.items():
        for category, expected in table.items():
            require(counts[game, category] == expected, f"reconcile {game} {category} with inventory")


def coverage(baselines):
    """Cross-check primary record types against the independent Phase 1 totals."""
    a, b, c = (baselines[key] for key in ("legacy1", "legacy2", "buu"))
    return {
        "legacy1": dict(area=a["areas"], **a["placements"], quest=a["story"]["quests"],
                        task=a["story"]["task_refs"], action=a["story"]["action_refs"],
                        conversation=a["story"]["conversation_sets"], form=a["player_appearance_descriptors"],
                        enemy_template=a["referenced_enemy_templates"]),
        "legacy2": dict(area=b["areas"], map=b["maps"], journal=b["journal"]["entries"],
                        event=b["events"]["lists"], event_step=b["events"]["steps"],
                        form=b["forms"], fighter=b["player_records"], enemy_class=b["enemy_classes"],
                        conditional=b["placements"]["conditional_objects"],
                        **{k: b["placements"][k] for k in ("npc", "walking_npc", "enemy")}),
        "buu": dict(area=c["areas"], map=c["maps"], event=c["scripts"]["events"],
                    inline=c["scripts"]["inline"], form=c["forms"], character=c["characters"],
                    sprite_sheet=c["sprite_sets"]),
    }


def audit(paths, content):
    images = {}
    for path in paths:
        game, digest, rom = read_image(path)
        require(game not in images, "duplicate game")
        images[game] = digest, rom
    baseline_counts = verify(images, content)
    routes = route.read_routes()
    rows = []
    for game, reader in (("legacy1", first), ("legacy2", second), ("buu", third)):
        steps = routes.get(game, [])
        rom = images[game][1]
        rows.extend((game, *route.objective(s)) for s in steps)
        rows.extend((game, *r) for r in reader.rows(rom, content, steps))
        if game == "legacy1":
            rows.extend((game, *r) for r in combat.first_phases(rom, content / "legacy-one", steps))
        elif game == "legacy2":
            rows.extend((game, *r) for r in combat.second_phases(rom, steps))
    rows.extend(combat.audit_art(content, routes))
    totals = coverage(baseline_counts)
    for game, steps in routes.items():
        totals[game].update(objective=len(steps), fight_art=sum(s["level"] > 0 for s in steps))
    validate(rows, totals)
    counts = {}
    for game, category, _, status, _, _ in rows:
        counts.setdefault(game, {}).setdefault(category, Counter())[status] += 1
    return dict(schema=1, games=GAMES, counts=counts, fields=["game", "category", "id", "status", "evidence", "links"],
                records=rows)


def render(report):
    data = json.dumps(report, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return Path(__file__).with_name("report.html").read_text(encoding="utf8").replace("{{REPORT}}", data)


def export(report, checks):
    html = render(report)
    checks.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    with tempfile.TemporaryDirectory(dir=checks, prefix="writing-") as temp:
        folder = Path(temp)
        (folder / "index.html").write_text(html, encoding="utf8", newline="\n")
        (folder / "audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8", newline="\n")
        dest = checks / ("phase8a-" + stamp + "-" + folder.name.removeprefix("writing-"))
        folder.rename(dest)
    return dest


def main(argv=None):
    parser = argparse.ArgumentParser(description="Audit original trilogy inputs and unmodified installed packs.")
    parser.add_argument("images", nargs=3, type=Path, metavar="IMAGE")
    parser.add_argument("--content", type=Path, default=ROOT / "userdata/content")
    args = parser.parse_args(argv)
    try:
        report = audit(args.images, args.content)
        dest = export(report, ROOT / "checks")
    except Invalid as exc:
        parser.error(str(exc))
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError, StopIteration):
        parser.error("unreadable or inconsistent installation, route or output folder")
    print(f"Indexed {len(report['records']):,} records. Static references only.")
    print(f"Open checks/{dest.name}/index.html")


if __name__ == "__main__":
    main()
