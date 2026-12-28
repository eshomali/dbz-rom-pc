"""Synthetic R1 checks. Never depend on a player's images, logs or installed packs."""
import json
from pathlib import Path
import tempfile
import unittest

from tools.inventory.rom import Invalid
from tools.audit import readiness, readiness_art as art, readiness_cases as cases, readiness_layers as layers
from tools.audit.readiness_view import render


def edge(u, v, **kwargs):
    return {**dict([("from", u)], to=v, kind="door", at=[10, 20], rect=[0, 0, 10, 10],
                   gate=None, review=False, condition=None), **kwargs}


def classified():
    return dict(game="legacy1", category="example", id="a", status="unresolved",
                owner="R2", evidence="reference", state="first", variant="base", trace="walk")


class Inventory(unittest.TestCase):
    def test_complete_gate_report_rejects_one_missing_branch_or_arrival(self):
        walls = [f"III{i:02}" for i in range(1, 27)]
        progress = dict(native_input_replay=walls, native_staged_only=[])
        visit = dict(signs=22, maps=dict(windows_rooms=310, distinct_areas=309))
        both = dict(Full=visit, Main=visit)

        def validate(p=progress, routes=both):
            readiness.require_earned(dict(progression=p, second=dict(first_visits=routes)))

        validate()
        for partial in (walls[1:], walls[:-1], walls[:-1] + [walls[0]]):
            with self.assertRaises(Invalid):
                validate(dict(progress, native_input_replay=partial))
        with self.assertRaises(Invalid):
            validate(dict(progress, native_staged_only=["III11"]))
        for routes in (dict(Main=visit), dict(Full=visit), dict(both, Main=dict(visit, signs=21)),
                       dict(both, Full=dict(visit, maps=dict(visit["maps"], windows_rooms=309))),
                       dict(both, Main=dict(visit, maps=dict(visit["maps"], distinct_areas=308)))):
            with self.assertRaises(Invalid):
                validate(routes=routes)

    def test_recovery_requires_refusal_respawn_return_and_same_baseline(self):
        active = [dict(register="III01", evidence="", tournament=[
            dict(route="adaptive", level=65, xp=22829, frame=10)])]
        base = dict(opened=10, attempts=[[9, 65, 22829]])
        retry = dict(survivors=[[1], [0, 1, 2]], awards=[[8, 15, 64, 22304], [12, 14, 65, 22829]],
                     attempts=[[11, 64, 22304], [13, 65, 22829]], opened=14, crossed=15, control=16)
        frames = dict(extra_to_open=4, attempt_to_award=1, attempt_to_open=3,
                      attempt_to_cross=4, identical_repeat=16)
        case = dict(baseline=base, missed=retry, frames=frames)
        readiness.recovery_case(active, case)
        self.assertEqual(active[0]["recovery"]["frames"]["attempt_to_open"], 3)
        for change in (dict(missed=dict(retry, survivors=[[1], [0, 2, 3]])),
                       dict(missed=dict(retry, crossed=12)), dict(baseline=dict(base, opened=9)),
                       dict(frames=dict(frames, identical_repeat=15))):
            with self.assertRaises(Invalid):
                readiness.recovery_case(active, dict(case, **change))

    def test_level_projections_do_not_count_as_earned_wall_runs(self):
        walls = [dict(id=f"III0{i}", location=f"1-{i}.0", base_xp=10, target_xp=20,
                      last_level_xp=10, candidates={"local": [{"gain": 5}]},
                      nearest_index={"local": {"always": 0}}) for i in (1, 2)]
        active = [dict(category="gate", game="buu", register=v["id"],
                       stages=[dict(gate=v["location"])]) for v in walls]
        training = dict(stages=walls, summary={})
        windows = dict(gates=[], scope="roster")
        progress = readiness.gate_progress(active, windows, training)
        self.assertEqual(progress["native_staged_only"], ["III01", "III02"])
        active[0]["tournament"] = [{"route": "adaptive"}]
        progress = readiness.gate_progress(active, windows, training)
        self.assertEqual(progress["native_input_replay"], ["III01"])
        self.assertEqual(progress["native_staged_only"], ["III02"])
        for change in (dict(candidates={}), dict(location="1-99.0"), dict(id="III01")):
            with self.assertRaises(Invalid):
                readiness.gate_progress(active, windows, dict(training, stages=[walls[0], dict(walls[1], **change)]))

    def test_earned_walls_only_count_same_stage_northbound_crossings(self):
        wall = dict(id="III02", location="2-33.0", fighter="Gohan", level=140, base_xp=10, target_xp=20,
                    last_level_xp=10, candidates={"local": [{"gain": 5}]}, nearest_index={"local": {"always": 0}})
        stage = dict(gate=wall["location"], slot=1, level=140, target_xp=20, opened=187)
        sample = dict(run="a", id="III02", gate=wall["location"], required=140, xp_floor=20, flag=187,
                      arrival=dict(frame=1), trigger=2, resolved=3, crossing=4, fighter=1, level=140, xp=20,
                      blocked=True, open=True, side="south")
        proof = dict(verified={"III02": sample}, alternatives={}, returns={}, denials={}, incomplete={},
                     pending=[], runs={"a": dict(frames=4)})

        def progress(report):
            row = dict(category="gate", game="buu", register=wall["id"], stages=[stage], evidence="")
            return readiness.gate_progress([row], dict(gates=[], scope="roster"),
                                           dict(stages=[wall], summary={}), report)["native_input_replay"]

        self.assertEqual(progress(proof), ["III02"])
        refusal = dict(sample, level=139, xp=19, open=False, push_frame=4)
        partial = dict(proof, verified={}, pending=["III02"])
        self.assertEqual(progress(dict(partial, denials={"III02": [refusal]})), [])
        self.assertEqual(progress(dict(partial, returns={"III02": [dict(sample, side="north")]})), [])
        for changes in [dict(level=139), dict(xp=19), dict(fighter=0), dict(gate="2-90.0"),
                        dict(crossing=5), dict(trigger=1), dict(flag=186), dict(blocked=False),
                        dict(side="north"), dict(open=False), dict(run="b")]:
            with self.subTest(changes=changes), self.assertRaises(Invalid):
                progress(dict(proof, verified={"III02": dict(sample, **changes)}))
        with self.assertRaises(Invalid):
            progress(dict(proof, pending=["III02"]))
        with self.assertRaises(Invalid):
            progress(dict(proof, denials={"III03": [refusal]}))

    def test_unearned_sign_and_wrong_route_exception_fail(self):
        row = dict(category="gate", game="legacy2", register="II07", id="173.000")
        measured = dict(status="earned", xp_goal=100, qualified=dict(xp=100))
        deferred = dict(status="deferred to postgame")
        sign = dict(id=row["id"], key="II07", Full=measured, Main=deferred)
        def check(case):
            readiness.gate_progress([row], dict(gates=[case], scope="test"), dict(stages=[], summary={}))
        check(sign)
        self.assertEqual(row["roster_windows"]["Main"], deferred)
        for change in (dict(Full=deferred), dict(Full=dict(measured, qualified=dict(xp=99))),
                       dict(id="172.000"), dict(Main=dict(status="leader unavailable"))):
            with self.assertRaises(Invalid):
                check(dict(sign, **change))

    def test_only_the_walked_gate_gets_tournament_evidence(self):
        def result(xp, years=True):
            return dict(gate=[11, [1, 15, 1], 0, 65, xp], flags=[13, 157], frames=100, years=years,
                        events=dict(zip(("517", "99", "101", "102", "103"), [10, 20, 30, 40, 50])),
                        areas=[[2, 1, 1]], player=[150, 112], party=[[0, 0, 2, 65, xp + 450]])

        active = [dict(classified(), game="buu", category="gate", id=key, source="level=65")
                  for key in ("1-15.0.2", "2-90.0.0")]
        report = {name: result(22829) for name in ("adaptive", "fixed", "pad")}
        report["classic"] = result(7325, False)
        readiness.tournament_case(active, report)
        self.assertEqual(len(active[0]["tournament"]), 4)
        self.assertNotIn("tournament", active[1])
        for name, change in [("pad", dict(years=False)), ("classic", dict(gate=[11, [1, 15, 1], 0, 64, 7325])),
                             ("fixed", dict(frames=10)), ("classic", dict(areas=[[1, 20, 1]]))]:
            with self.assertRaises(Invalid):
                readiness.tournament_case(active, {**report, name: {**report[name], **change}})

    def test_exact_coverage(self):
        baseline = [["legacy1", "example", "a"], ["legacy1", "example", "b"]]
        a, b = classified(), dict(classified(), id="b")
        readiness.validate(baseline, [b, a])
        for records in [[a, a], [a], [a, dict(b, trace="")], [a, dict(b, owner="")],
                        [a, dict(b, status="installed")], [a, dict(b, id="c")]]:
            with self.assertRaises(Invalid):
                readiness.validate(baseline, records)

    def test_unknown_native_not_silently_accepted(self):
        def step(text):
            return ["legacy2", "event_step", "w.001", "review", text, ""]
        sites, unknown = cases.native_index([step("code calls=5 39x1 82x2 98x1 123x1")])
        self.assertEqual(unknown, {"w.001": [82, 98, 123]})
        self.assertEqual(sites[39], ["w.001"])
        for text in ("code calls=1 145x1", "code calls=3 82x1"):
            with self.assertRaises(Invalid):
                cases.native_index([step(text)])

    def test_register_separates_labels_and_guest(self):
        keys = cases.register()
        self.assertEqual(len(keys), 48)
        for site, item in [("008.000", "Label1"), ("008.001", "II01"), ("250.001", "Label2"),
                           ("067.000", "II20")]:
            self.assertEqual(keys["legacy2", site]["Key"], item)
        self.assertEqual(keys["buu", "20-4.1"]["Reference level"], "175")

    def test_viewer_keeps_metadata_inert(self):
        trap = "</script><script>alert(1)</script>"
        html = render({"example": trap})
        self.assertNotIn(trap, html)
        data = html.split('id="data">')[1].split("</script>")[0]
        self.assertEqual(json.loads(data)["example"], trap)

    def test_preserve_shared_flags_not_double_awards(self):
        pickup = dict(flag=79, area=13, xy=[4, 2], kind="field",
                      alternatives=[dict(flag=79, area=14, xy=[2, 8])])
        optional = dict(capsules=dict(awards=[pickup]), trophies=dict(sources=[]))
        index, _ = cases.items(optional, {"legacy2": {"balls": []}})
        self.assertEqual(index[(13, 17, 4, 2)], (79, False))
        self.assertEqual(index[(14, 17, 2, 8)], (79, True))


class Travel(unittest.TestCase):
    def test_parallel_approaches_and_directional_arrivals(self):
        original = [216, 0, 273, 17]
        first = edge(32, 36, rect=original, at=[140, 308])
        other = edge(32, 36, rect=original, at=[148, 308])
        shore = edge(101, 98, kind="edge", rect=[432, 0, 529, 17], at=[320, 488])
        entries, _ = layers.passages([first, other, edge(36, 32), shore, edge(98, 101),
                                      edge(188, 191), edge(289, 272), edge(272, 289)], [32, 98, 191, 272])
        self.assertEqual(entries[0]["threshold"], [216, 0, 244, 17])
        self.assertEqual(entries[1]["threshold"], [244, 0, 273, 17])
        self.assertEqual(original, [216, 0, 273, 17])
        self.assertEqual(entries[3]["landing"], [368, 496])
        self.assertEqual(entries[5]["landing"], [456, 568])
        self.assertEqual(entries[6]["additional"][0]["to"], 288)

    def test_require_reciprocal_present_day_and_closest_story_roots(self):
        rows = [edge(u, v) for u, v in [(10, 20), (20, 10), (20, 30), (30, 20), (20, 40),
                                         (50, 51), (51, 50), (20, 1), (1, 20)]]
        links, roots = layers.passages(rows, [10, 30])
        self.assertEqual(roots, {10: [10], 30: [30], 20: [10, 30]})
        self.assertEqual([e["mounted"] for e in links], [True] * 4 + [False] * 5)

    def test_all_exclusions_and_reverse_dependency(self):
        for pair in [(55, 58), (66, 96), (117, 118), (186, 187), (211, 212), (230, 232)]:
            self.assertFalse(layers.excluded(edge(*pair)))
            self.assertFalse(layers.excluded(edge(*reversed(pair))))
        for first in [edge(55, 56, condition=0), edge(30, 35, gate={"matched": True, "clear": 0}),
                      edge(30, 35, gate={"matched": False}), edge(30, 35, review=True)]:
            links, roots = layers.passages([first, edge(first["to"], first["from"])], [first["from"]])
            self.assertFalse(roots)
            self.assertEqual(links[1]["reason"], "no eligible reverse")

    def test_crop_and_landing_preserve_reference(self):
        raw = edge(50, 55, rect=[0, 300, 17, 350], kind="edge")
        links, _ = layers.passages([raw, edge(55, 50)], [50])
        self.assertEqual(links[0]["threshold"], [0, 300, 17, 321])
        self.assertEqual(links[0]["landing"], [18, 30])
        self.assertEqual(links[0]["additional"][0]["landing"], [448, 416])
        self.assertEqual(raw["rect"][3], 350)
        self.assertEqual(raw["at"], [10, 20])


class Overlays(unittest.TestCase):
    def test_icon_priority(self):
        for old, new in [(7, 1211), (404, 1004), (709, 1209), (129, 129)]:
            step = {"id": "test", "icon": old}
            self.assertEqual(art.icon(step, {}), new)
            self.assertEqual(art.icon(step, {"test": 900}), 900)

    def test_layer_order_differs_from_lab_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for i, name in enumerate(layers.ORDER):
                folder = root / name
                folder.mkdir()
                (folder / "pack.json").write_text(json.dumps(dict(id=name, revision=1, inputs=["a"])))
                if name in ("legacy-two", "legacy-two-overrides", "legacy-travel"):
                    (folder / "source.json").write_text(str(i))
            stack = layers.Layers(root)
            # Last content pack wins for ordinary files. The lab reads its own pair.
            self.assertEqual(stack.winners["source.json"], "legacy-two-overrides")
            self.assertEqual(stack.lab("legacy-travel", "source.json")[1], "legacy-travel")
            self.assertEqual(len(stack.edits), 1)
            (root / "legacy-art-overrides/new.png").touch()
            with self.assertRaises(Invalid):
                layers.Layers(root)


if __name__ == "__main__":
    unittest.main()
