"""Audit attack deliveries captured by the test-only contact observer."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r5_native import check, commands, load, private


def overlap(a, b):
    return a["x0"] < b["x1"] and b["x0"] < a["x1"] and a["y0"] < b["y1"] and b["y0"] < a["y1"]


def visible(pixels, key):
    return pixels.get(str(key), [0])[0] > 0


def gap(a, b):
    """Largest empty interval along either axis of two pixel bounds."""
    return max(0, a[0]-b[2], b[0]-a[2], a[1]-b[3], b[1]-a[3])


def mark_distance(pixels, source, target):
    a, b, spark = (pixels[str(k)][1] for k in (source, target, "impact"))
    return min(gap(a, b), max(gap(a, spark), gap(b, spark)))


def layers(row, ty, target, player, samples):
    pixels = row["pixels"]
    if visible(pixels, "impact"):
        samples.add("impact")
    if visible(pixels, "bar"):
        samples.add("bar")
    if visible(pixels, "timer"):
        samples.add("timer")
    if target and player and visible(pixels, target[0]) and visible(pixels, player[0]):
        samples.add("actors")
    if target and target[6] in (23, 24, 25) and visible(pixels, target[0]) and ty >= 500:
        samples.add("cue_window")
    if any(visible(pixels, h[0]) for h in row.get("hands", [])):
        samples.add("hand")
    for shot in row.get("shots", []):
        if visible(pixels, shot[0]):
            samples.add(f"projectile{shot[2]}")


def audit_row(row, ty, samples, counts):
    seen = Counter()
    events = Counter((d["target"], d["attacker"], d["dmg"]) for d in row.get("events", [])
                     if d["type"] == "damage")
    pixels = row.get("pixels", {})
    units = row.get("units", [])
    player = next((u for u in units if u[1] == -1), None)
    targets = {u[0]: u for u in units if u[1] == ty}
    target = next(iter(targets.values()), None)
    if pixels:
        layers(row, ty, target, player, samples)
    if row.get("bars"):
        check(all(0 <= fill <= 53 for _, fill in row["bars"]), "Health meter outside its range")

    incoming, outgoing = set(), set()
    for h in row["hits"]:
        counts["deliveries"] += 1
        damage = h["damage"]
        if damage is None:
            counts["non_damage_deliveries"] += 1
            continue
        counts["damage_events"] += 1
        check(overlap(h["attack"], h["receiver"]), "Damage outside hurt area")
        check(h["hittable"] and damage >= 0, "Damage to an untargetable actor")
        seen[h["target"], h["attacker"], damage] += 1
        source = h["source"] if h["shot"] else h["attacker"]
        on_screen = visible(pixels, source) and visible(pixels, h["target"])
        if on_screen and "impact" in samples and (damage or h["blocking"]):
            distance = mark_distance(pixels, source, h["target"])
            counts["measured_contacts"] += 1
            counts["largest_gap"] = max(counts["largest_gap"], distance)
        if h["target_type"] == ty and player and h["attacker"] == player[0]:
            samples.add("contact")
            if h["roll"] is not None and h["roll"] > damage and h["blocking"]:
                samples.add("enemy_guard")
            if damage > 0:
                outgoing.add((h["attacker"], h["target"]))
                if h["shot"]:
                    samples.add("ranged")
                    if on_screen:
                        samples.add("visible_shot")
                        if "impact" in samples:
                            samples.add("marked_shot")
                elif h["kind"] == 0:
                    samples.add("melee")
                    if on_screen:
                        samples.add("visible_melee")
                        if "impact" in samples:
                            samples.add("marked_melee")
                if h["prior"] != h["result"]:
                    if h["result"].endswith(":10"):
                        samples.add("hurt")
                    state = int(h["prior"].split(":")[0])
                    if 3000 <= state < 3060 and h["result"].startswith("14:"):
                        samples.add("knockback")
                        if (state - 3000) % 6 in (1, 2, 5):
                            samples.add("interrupted")
                        if ty == 601 and h["result"] == "14:1" and on_screen:
                            samples.add("held_reaction")
        elif h["target_type"] is None:
            if h["attacker"] in targets or (ty == 51 and any(
                    hand[0] == h["attacker"] and hand[2] for hand in row.get("hands", []))):
                if damage > 0:
                    incoming.add((h["target"], h["attacker"]))
                    samples.add("taken")
                    if on_screen:
                        samples.add("visible_incoming")
                        if "impact" in samples:
                            samples.add("marked_incoming")
                    if h["shot"]:
                        samples.add("shot_taken")
                if h["blocking"] and h["roll"] is not None and h["roll"] > damage:
                    samples.add("guard")
                    if "impact" in samples:
                        samples.add("marked_guard")
                if h["blocking"] and damage == 0:
                    samples.add("no_damage")
    if incoming & outgoing:
        samples.add("trade")
    if "events" in row:
        counts["full_steps"] += 1
        counts["event_checks"] += sum(events.values())
        counts["lost_events"] += sum((events - seen).values())
        counts["extra_events"] += sum((seen - events).values())


def follow(row, case, state, sample):
    """Keep temporal checks inside one controller branch and actor identity."""
    if "units" not in row:
        return
    pl = next((u for u in row["units"] if u[1] == -1), None)
    if not pl:
        return
    units = {u[0]: u for u in row["units"] if u[1] == case["ty"]}
    pixels = row.get("pixels", {})
    for shot, owner, team, kind, x, y, t in row["shots"]:
        if team == 1 and owner == pl[0]:
            if t == 0:
                offset = max(abs(x - pl[4]), abs(y - pl[5]))
                state["origins"][shot] = (offset, kind)
                if offset <= 32:
                    sample.add("launched")
            if visible(pixels, shot) and visible(pixels, owner):
                state["seen"].add(shot)
    for h in row["hits"]:
        if not h["damage"] or h["target_type"] != case["ty"] or h["attacker"] != pl[0]:
            continue
        source = h["source"]
        if h["shot"] and source in state["origins"]:
            distance, kind = state["origins"][source]
            if distance <= 32 and kind == h["shot"]:
                sample.add("origin_contact")
                if source in state["seen"] and visible(pixels, source) and visible(pixels, h["target"]):
                    sample.add("origin_visible_impact")
        if h["result"].endswith(":10") or h["result"] == "14:1":
            state["flinch"].add(h["target"])
    if "taken" in sample and pl[11] == "Hurt":
        state["hit"] = pl[0]
    if pl[0] == state.get("hit") and pl[2] > 0 and pl[11] in ("Walk", "Idle", "Punch", "Skill", "Block"):
        sample.add("recovered")
    for u in units.values():
        if u[0] in state["flinch"] and u[2] > 0 and u[11] != 14 and u[6] != 10 and u[9] and not u[13]:
            sample.add("enemy_recovered")


def audit(out):
    all_results = {}
    totals = Counter()
    for path in sorted(out.glob("*/controls.json")):
        cases = load(path)
        evidence = {k: set() for k in cases}
        counts = {k: Counter() for k in cases}
        meters, timers = {}, {}
        trades = {}
        followups = defaultdict(lambda: dict(origins={}, seen=set(), flinch=set()))
        with (path.parent / "impacts.jsonl").open("rb") as stream:
            for line in stream:
                row = json.loads(line)
                name, variant = row["probe"].split("_", 1)
                sample = set()
                audit_row(row, cases[name]["ty"], sample, totals)
                probe = row["probe"]
                follow(row, cases[name], followups[probe], sample)
                evidence[name].update(sample)
                if "trade" in sample and variant.endswith("_scan"):
                    trades[name] = row["frame"]
                if row.get("pixels"):
                    totals["rendered_steps"] += 1
                if row.get("timer") is not None:
                    if timers.setdefault(probe, row["timer"]) != row["timer"]:
                        evidence[name].add("timer_change")
                for y, fill in row.get("bars", ()):
                    if meters.setdefault((probe, y), fill) != fill:
                        evidence[name].add("meter_change")
                counts[name][variant] += 1
        for label, case in cases.items():
            check(counts[label]["route"] > 0, "Missing ordinary route")
            for plan, keys in case["inputs"].items():
                check(counts[label][plan] == sum(n for _, n in commands(keys)),
                      f"Changed recording at {label} {plan}")
            check(label not in all_results, "Repeated case")
            timing = case.get("timing", {})
            if timing.get("evaded"):
                evidence[label].add("evade")
            if timing.get("status") == "trade":
                check(trades.get(label) == timing["at"], f"Unsubstantiated trade {label}")
            all_results[label] = dict(ty=case["ty"], samples=sorted(evidence[label]),
                                      timing=timing.get("status"),
                                      attempts=len(timing.get("attempts", [])))
    check(all_results, "No controller data")
    totals["windows"] = len(all_results)
    for kind, expected in (("g", 64), ("n", 56)):
        size = sum(k.startswith(kind) for k in all_results)
        check(size in (0, expected), f"Incomplete {kind} group")
    (out / "audit.json").write_text(json.dumps(dict(totals=totals, cases=all_results), indent=2))
    print(totals)
    for prefix in ("g", "n"):
        group = [v for k, v in all_results.items() if k.startswith(prefix)]
        if group:
            print(prefix, Counter(item for case in group for item in case["samples"]))
            print(Counter(case["timing"] for case in group), sum(case["attempts"] for case in group))
    check(totals["lost_events"] == totals["extra_events"] == 0, "Damage delivery mismatch")
    check(totals["largest_gap"] <= 5, "Guided cue too far from the displayed contact")
    validate(all_results)
    return totals


def validate(results):
    for label, case in results.items():
        expected = {"actors", "visible_melee", "visible_shot", "taken", "guard"}
        if label.startswith("g"):
            expected.update({"cue_window", "bar", "meter_change", "interrupted",
                             "enemy_recovered", "marked_incoming", "marked_shot", "marked_melee", "marked_guard"})
        else:
            check("impact" not in case["samples"], "Guided cue on native art")
        if label in ("n52", "n53", "n55"):
            expected.update({"timer", "timer_change"})
        missing = expected.difference(case["samples"])
        check(not missing, f"Missing evidence at {label}: {sorted(missing)}")
        check(case["timing"] in {"trade", "separate"} and case["attempts"] > 0,
              f"No paired attacks at {label}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    audit(private(parser.parse_args().root))
