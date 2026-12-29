"""Measure later dodges or a launch already in progress at the first poll."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r5_impacts import Experiment, SLOT, Trace, check, digest, load, masks, play_frames, private
from r5_impact_audit import audit_row, follow


def player(row):
    return next((u for u in row["units"] if u[1] == -1 and u[2] > 0), None)


def evaded(rows, ty, original, start, due):
    after = player(rows[due - 1])
    return (after and original and after[4:6] != original[4:6]
            and all(not h["damage"] for r in rows[start:] for h in r["hits"] if h["target_type"] is None)
            and any(u[1] == ty and u[2] > 0 for u in rows[due - 1]["units"]))


class Additional(Experiment):
    def record(self, tag, action):
        rows = self.branch(tag, action)
        state = dict(origins={}, seen=set(), flinch=set())
        for row in rows:
            step = set()
            audit_row(row, self.ty, step, self.counts)
            follow(row, dict(ty=self.ty), state, step)
            self.observed.update(step)
        return rows

    def dodge(self):
        baseline = self.record("still", lambda t: t.play("N1050"))
        previous = 0
        attempts = 0
        for due, row in enumerate(baseline, 1):
            if self.incoming([row]) is None:
                continue
            prior, previous = previous, due
            if due - prior < 18 or player(row) is None:
                continue
            for lead in (56, 24):
                start = max(prior, due - lead)
                wait = f"N{start}," if start else ""
                for turn in ("U", "D", "L", "R", "UR", "DL", "DR", "UL"):
                    move = wait + turn + str(due + 12 - start)
                    tag = f"dodge{due}t{lead}{turn}"
                    rows = self.record(tag, lambda t: t.play(move))
                    if evaded(rows, self.ty, player(row), start, due):
                        self.observed.add("evade")
                        return dict(variant=tag, due=due, start=start)
            attempts += 1
            if attempts == 3:
                break
        return None

    def probe(self, missing, counts, lead):
        self.observed, self.counts = set(), counts
        dodge = self.dodge() if "evade" in missing else None
        if "origin_visible_impact" in missing:
            state = dict(origins={}, seen=set(), flinch=set())
            for row in lead:
                step = set()
                audit_row(row, self.ty, step, self.counts)
                follow(row, dict(ty=self.ty), state, step)
                self.observed.update(step)
        if "recovered" in missing and "recovered" not in self.observed:
            self.record("recovery", lambda t: self.pressure(t, "approach", 18))
        check(self.t.send("back setup") == self.first, "Opening changed")
        file = self.t.directory / SLOT
        check((digest(file) if file.exists() else None) == self.pad, "Changed the slot")
        return dict(dodge=dodge, inputs=self.evidence, samples=sorted(self.observed),
                    missing=sorted(missing.difference(self.observed)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe", required=True, type=Path)
    p.add_argument("--audit", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--run", required=True, type=Path)
    p.add_argument("--fallback", "--content", type=Path, help="isolated guided content directory")
    p.add_argument("--photos", action="store_true")
    args = p.parse_args()
    source, run, out = map(private, (args.audit, args.run, args.out))
    exe = args.exe.resolve(strict=True)
    check(digest(exe) == (source / "observer.txt").read_text(), "Use the original observer")
    for key in ("WF_LEGACY_TEST_CONTENT", "WF_R4_PIXELS", "WF_R5_PHOTOS"):
        os.environ.pop(key, None)
    os.environ.update(WF_MUSEUM_PILOT="1", WF_R5_IMPACTS="1")
    if args.photos:
        os.environ["WF_R5_PHOTOS"] = "1"
    if args.fallback:
        os.environ.update(WF_R4_PIXELS="1", WF_LEGACY_TEST_CONTENT=str(private(args.fallback)))
    out.mkdir(parents=True)
    targets = {"evade", "origin_visible_impact", "recovered"}
    missing = {k: targets.difference(v["samples"]) for k, v in load(source / "audit.json")["cases"].items()}
    results = {}
    totals = Counter()
    for file in sorted(source.glob("*/controls.json")):
        group = file.parent.name
        cases = [(k, v) for k, v in load(file).items() if missing[k]]
        if not cases:
            continue
        native = group.startswith("run")
        route = run / "verified" / group if native else run
        frames = masks(route / ("second.txt" if group == "second" else "buttons.txt"))
        slot = route / "start.sav" if native else run / SLOT if group == "second" else None
        dest = out / group
        with Trace(dest, slot, exe, new_campaign=not slot) as t, (dest / "impacts.jsonl").open("rb") as stream:
            for label, case in sorted(cases, key=lambda item: item[1]["frame"]):
                frame = case["frame"]
                lead = []
                if "origin_visible_impact" in missing[label]:
                    # Preserve the real input stream across the polling boundary.
                    start = max(t.state["frame"], frame - 32)
                    if start > t.state["frame"]:
                        play_frames(t, frames[t.state["frame"]:start])
                    t.send("mark earlier")
                    t.send(f"impact {label}_lead")
                    play_frames(t, frames[start:frame + 36])
                    t.send("impact off")
                    lead = [json.loads(line) for line in stream]
                    check(len(lead) == frame + 36 - start, "Short approach")
                    t.send("back earlier")
                if t.state["frame"] < frame:
                    play_frames(t, frames[t.state["frame"]:frame])
                check(t.state["frame"] == case["frame"] and t.state["area"] == case["area"]
                      and any(e[1] == case["ty"] and e[4] > 0 for e in t.state["enemies"]),
                      f"Wrong encounter {label}")
                exp = Additional(t, stream, label, case["ty"])
                results[label] = exp.probe(missing[label], totals, lead)
                print(label, results[label]["missing"], flush=True)
    check(set(results) == {k for k in missing if missing[k]}, "Absent phase")
    (out / "supplement.json").write_text(json.dumps(dict(totals=totals, cases=results), indent=2))
    check(not totals["lost_events"] and not totals["extra_events"], "Damage event mismatch")
    check(all(not item["missing"] for item in results.values()), "Incomplete supplementary evidence")
    print(totals)


if __name__ == "__main__":
    main()
