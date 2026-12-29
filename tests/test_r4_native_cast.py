"""Selector regressions. These tests need no installed pack, images or slots."""
from collections import defaultdict
import unittest

if __package__:
    from . import r4_native_cast as cast
else:
    import r4_native_cast as cast


def classify(sheet=15, raw=1, blank=(), frames=(0,), draw=None, indirect=(), guards=None):
    source = [defaultdict(list) for _ in range(5)]
    if guards is not None:
        source[0][sheet] = [[86, 1]]
        source[4][86] = guards
    return cast.classify(sheet, raw, {"directions": {"down": [{"frame": i} for i in frames]}},
                         {"scripts": [], "placements": []}, {"blanks": blank}, draw,
                         source, indirect)[0]


class Cast(unittest.TestCase):
    def test_unused_is_not_an_inference_from_missing_samples(self):
        self.assertEqual(classify(), "unbound")
        self.assertEqual(classify(indirect=(15,)), "pending")
        self.assertEqual(classify(sheet=163), "pending")

    def test_fully_transparent_only(self):
        self.assertEqual(classify(sheet=141, blank=(0,)), "hidden")
        self.assertEqual(classify(sheet=141, blank=(0,), frames=(0, 1)), "pending")

    def test_ai_requires_guard_node(self):
        self.assertEqual(classify(sheet=200, raw=8, guards=["ChasePlayer"]), "not_selected")
        self.assertEqual(classify(sheet=200, raw=8, guards=["Block"]), "pending")
        self.assertEqual(classify(sheet=200, raw=8, guards=[]), "pending")

    def test_actual_controller_evidence_precedes_static_classification(self):
        self.assertEqual(classify(draw={"sample": {"pixels": 1}}), "route")

    def test_volleyball_fixed_facing(self):
        self.assertEqual(classify(sheet=281, raw=1), "pending")
        self.assertEqual(classify(sheet=281, raw=2), "not_selected")

    def test_flight_walk_exclusion_needs_both_actor_and_known_patrol(self):
        context = [defaultdict(list) for _ in range(5)]
        context[0][244].append([141, 0])
        context[4][141] = ["Selector", "RunMotionController", "IfPlayerOnTop", "TriggerSelf"]

        def status():
            return cast.classify(244, 2, {"directions": {"up": [{"frame": 1}]}},
                                 {"scripts": [], "placements": []}, {"blanks": []},
                                 None, context, ())[0]
        self.assertEqual(status(), "pending")
        context[3][244].append(["0-50", ["0x08039F09"]])
        self.assertEqual(status(), "not_selected")
        context[3][244].append(["0-50", ["0x0800A1AF"]])
        self.assertEqual(status(), "pending")

    def test_form_excluded_and_prior_motion_unchanged(self):
        data = {"native": {"sheets": {"5": {"forms": []}, "6": {"forms": [1]}}},
                "sheets": {key: {"image": key, "animations": {"walk": {}, "idle": {}}}
                           for key in ("5", "6")}, "pixels": {"samples": {"5": {"walk": True}}}}
        self.assertEqual([(k, action) for k, action, *_ in cast.inventory(data)], [(5, "idle")])


if __name__ == "__main__":
    unittest.main()
