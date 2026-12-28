"""Repeat the Phase 8A comparison on three local files and the default installed packs."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.audit.__main__ import ROOT, audit, render
from tools.inventory.rom import require


def check(paths):
    def signatures():
        return [sha256(p.read_bytes()).digest() for p in paths]

    before = signatures()
    report = audit(paths, ROOT / "userdata/content")
    reverse = audit(paths[::-1], ROOT / "userdata/content")
    require(report == reverse and render(report) == render(reverse), "input order changed the report")
    require(before == signatures(), "input changed during audit")
    records = report["records"]

    def subset(game, kind, status=None):
        return [(key, detail, links) for g, k, key, s, detail, links in records
                if g == game and k == kind and (status is None or status == s)]

    require(len(subset("legacy1", "warp", "gap")) == 95, "review Legacy I travel changes")
    require(len(subset("legacy2", "area", "installed")) == 267, "review Legacy II map bindings")
    require(len(subset("legacy2", "boss_phase", "gap")) == 9, "review Legacy II encounter changes")
    require(len(subset("legacy2", "gate", "review")) == 3, "review unmatched labels")
    checks = subset("legacy2", "gate", "gap")
    require(len(checks) == 19 and sum("flag_clear" in d for _, d, _ in checks) == 4,
            "review Legacy II gate predicates")
    require(any(k == "323.000" and "Goku level>=40" in d and "flag_clear=195" in d and link == "ii.games"
                for k, d, link in checks), "Cell Games check changed")
    require({key for key, d, _ in subset("legacy2", "fight_art") if "Attack repeats" in d}
            == {"ii.gravity", "ii.dino"}, "review attack poses")
    gates = subset("buu", "gate", "linked")
    locations = {(k.split(".")[0], re.search(r"rect=(\S+)", d)[1]) for k, d, _ in gates}
    require((len(gates), len(locations)) == (26, 13), "review Buu gate locations")
    exhibits = subset("buu", "collectible", "linked")
    require(Counter(d.split("source=")[1] for _, d, _ in exhibits)
            == {"give": 32, "drop": 2, "pickup": 3, "shop": 3}, "review exhibit acquisition")
    print(f"PASS {len(records):,} records. Both orders agree. Input files unchanged.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs=3, type=Path, metavar="IMAGE")
    check(parser.parse_args().inputs)
