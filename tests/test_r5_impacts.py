"""No installed data is needed to verify the delivery audit's decision rules."""
from collections import Counter
import unittest

from r5_impact_audit import audit_row, follow, mark_distance, validate
from r5_reposition import evaded


def hit(victim=5, actor=1, ty=510):
    area = dict(x0=-3, y0=10, x1=6, y1=16)
    return dict(target=victim, target_type=ty, source=actor, attacker=actor, damage=123,
                shot=None, kind=0, prior="3001:5", result="14:10",
                hittable=True, attack=area, receiver=area.copy(), blocking=False, roll=None)


def observation(*hits):
    return dict(hits=hits, events=[dict(type="damage", target=h["target"],
                attacker=h["attacker"], dmg=h["damage"]) for h in hits],
                units=[[1, -1, 100, 0, 5, 10, 1, 0, False, True, 0, "Idle", 0, 0],
                       [5, 510, 5120, 6400, 24, 10, 10, 0, False, True, 0, 14, False, False]],
                shots=[], pixels={"1": [30, [0, 0, 5, 6]], "5": [60, [25, 0, 30, 6]]})


class ImpactTests(unittest.TestCase):
    def test_touching_edges_and_hidden_target(self):
        h = hit()
        h["attack"]["x1"] = h["receiver"]["x0"]
        with self.assertRaisesRegex(RuntimeError, "outside hurt area"):
            audit_row(observation(h), 510, set(), Counter())
        row = observation(hit())
        row["pixels"]["5"] = [0]
        samples = set()
        audit_row(row, 510, samples, Counter())
        self.assertIn("interrupted", samples)
        self.assertNotIn("visible_melee", samples)

    def test_extra_prediction_is_not_damage(self):
        row = observation(hit())
        row["hits"] *= 2
        metrics = Counter()
        audit_row(row, 510, set(), metrics)
        self.assertEqual(metrics["extra_events"], 1)

    def test_trade_requires_positive_matching_actors(self):
        for actor, damage, expected in [(5, 0, False), (6, 8, False), (5, 8, True)]:
            response = hit(victim=1, actor=actor, ty=None)
            response.update(damage=damage, blocking=True, roll=35)
            samples = set()
            audit_row(observation(hit(), response), 510, samples, Counter())
            self.assertEqual("trade" in samples, expected)
            self.assertEqual("guard" in samples, actor == 5)

    def test_launched_projectile_must_match(self):
        state = dict(origins={}, seen=set(), flinch=set())
        row = observation()
        row["shots"] = [[9, 1, 1, "test", 8, 10, 0]]
        row["pixels"]["9"] = [3]
        sample = set()
        follow(row, {"ty": 510}, state, sample)
        for source in (8, 9):
            received = hit()
            received.update(source=source, shot="test")
            row = observation(received)
            row["pixels"][str(source)] = [5]
            follow(row, {"ty": 510}, state, sample)
            self.assertEqual("origin_visible_impact" in sample, source == 9)

    def test_sidestep_requires_movement_and_no_other_damage(self):
        row = observation()
        original = row["units"][0].copy()
        self.assertFalse(evaded([row], 510, original, 0, 1))
        row["units"][0][5] += 7
        self.assertTrue(evaded([row], 510, original, 0, 1))
        self.assertFalse(evaded([row, observation(hit(1, 9, None))], 510, original, 0, 1))

    def test_mark_has_to_be_visible_on_a_hit(self):
        row = observation(hit())
        row["pixels"]["impact"] = [0]
        samples = set()
        audit_row(row, 510, samples, Counter())
        self.assertNotIn("marked_melee", samples)
        row["pixels"]["impact"] = [25, [5, 1, 25, 5]]
        audit_row(row, 510, samples, Counter())
        self.assertIn("marked_melee", samples)
        self.assertEqual(mark_distance(row["pixels"], 1, 5), 0)
        row["pixels"]["impact"] = [25, [50, 20, 55, 25]]
        self.assertEqual(mark_distance(row["pixels"], 1, 5), 20)

    def test_no_attempts_and_frozen_timer_are_failures(self):
        sample = {"actors", "visible_melee", "visible_shot", "taken", "guard", "timer"}
        case = dict(samples=sample, timing="separate", attempts=0)
        with self.assertRaisesRegex(RuntimeError, "timer_change"):
            validate({"n52": case})
        sample.add("timer_change")
        with self.assertRaisesRegex(RuntimeError, "No paired attacks"):
            validate({"n52": case})


if __name__ == "__main__":
    unittest.main()
