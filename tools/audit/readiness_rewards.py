"""Check R7 pickup and receipt evidence against the current imports."""
from collections import Counter
import json
from pathlib import Path

from tests import r7_forage
from tools.inventory.rom import require

SLOT = Path("saves/legacy-one/slot1.sav")


def paths(args):
    post = args.collection / "post"
    return dict(forage=args.forage, main=args.contacts / "main/profile" / SLOT,
                alternate=args.contacts / "alternate/profile" / SLOT,
                island=args.campaign / "return.sav", start=post / "onfoot" / SLOT,
                fields_walk=post / "fields" / SLOT, cold=post / "field-profile" / SLOT)


def receipts(slot):
    progress = slot["progress"]
    require(len(progress["quests"]) == 166 and set(progress["quests"].values()) == {"complete"},
            "Expected a completed island return")
    result = [r for r in progress["rewards"] if r.startswith("optional.")]
    require(len(set(result)) == len(result), "Repeated optional receipt")
    return set(result)


def second(audit, main, alternate, island, start, walked, cold):
    journal = audit["journal"]
    physical = {r["receipt"] for r in journal if r["source"]["role"] in ("npc", "capsule", "trophy")}
    all_ids = {r["receipt"] for r in journal}
    require(len(physical) == 43 and len(journal) == len(all_ids) == 52, "Changed Journal roster")
    require(receipts(main) == receipts(alternate) == {f"optional.{i}" for i in physical},
            "Check both ordinary map walks")
    paid = {f"optional.{i}" for i in all_ids}
    require(receipts(island) == receipts(start) == paid and "ii.field.322" in start["progress"]["events"],
            "Expected all Journal claims and the guard drop before the remaining stat stops")
    after = paid | {f"optional.{i}" for i in (4, *range(244, 272), 1190)}
    require(len(after) == 82 and receipts(walked) == receipts(cold) == after and
            start["story"]["play_frames"] < walked["story"]["play_frames"] < cold["story"]["play_frames"]
            and walked["progress"] == cold["progress"] and walked["story"]["chars"] == cold["story"]["chars"],
            "Missing on-foot rewards or changed progress after cold Continue")

    rows = audit["inventory"]["pickups"]
    anchors = {(r["source"]["area"], r["source"]["role"], r["receipt"]) for r in journal
               if r["source"]["role"] in ("capsule", "trophy")}
    require(len(anchors) == 26 and
            {(r["area"], r["role"], r["flag"]) for r in rows if r["role"] in ("capsule", "trophy")} == anchors,
            "Changed physical pickup receipts")
    # Two stat prizes use scripted awards instead of fixed pickup actors.
    require(Counter(r["flag"] for r in rows if r["role"] in ("stat", "book")) ==
            Counter({4, *range(244, 272)} - {263, 265}), "Changed fixed stat or book receipts")
    aliases = Counter((r["flag"], r["area"]) for r in rows if r["role"] == "alias")
    require(aliases == Counter([(225, 273), (227, 179), (234, 308), (235, 271)]),
            "Changed shared pickup location")
    result = {}
    for r in rows:
        key = r["area"], r["slot"]
        role, flag = r["role"], r["flag"]
        if role in ("capsule", "trophy", "alias"):
            require(flag in physical, "Unclaimed ordinary map award")
            result[key] = "shared receipt" if role == "alias" else "map receipt"
        elif role in ("stat", "book"):
            require(f"optional.{flag}" in after - paid, "Unclaimed field award")
            result[key] = "field receipt"
    require(Counter(result.values()) == {"shared receipt": 4, "map receipt": 26, "field receipt": 27},
            "Check Legacy II pickup bindings")
    return result


def check(inputs, sources, content):
    lines = inputs["forage"].decode("utf-8-sig").splitlines()
    forage = r7_forage.check(lines, r7_forage.read_fields(content / "legacy-one"))
    require(forage["walked"] == forage["collected"] == len(sources["first"]["field"]) == 234,
            "Incomplete Legacy I walk")
    saves = ("main", "alternate", "island", "start", "fields_walk", "cold")
    return second(sources["second"], *(json.loads(inputs[k]) for k in saves))
