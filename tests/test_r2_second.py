import unittest

from tools.audit import r2_second, readiness_cases
from tools.inventory.rom import Invalid


def fixture():
    cases = [dict(register=v["Key"], state=v["Fighter"], category="gate", game="legacy2")
             for v in readiness_cases.register().values() if v["Era"] == "II"]
    trace = [f"R2 door {u}->{v} start=(16, 24) feet=(16, 56) actor={row['state']} hint=X  Go"
             for row in cases if (action := r2_second.ACTIONS.get(row["register"]))
             for u, v in [action]]
    return cases, trace


class SecondEvidence(unittest.TestCase):
    def test_walks_are_not_staged_threshold_counts(self):
        lines = [f"R2 padII {r} 40 80" for r in range(46, 102)]
        lines += ["R2 actionII 46 40 80 16 40", "R2 walkII 46 16 40 0 24 102 40 80 1 0 1"]
        lines += [f"R2 walkII {102 + n % 204} 40 80 {n} 24 {102 + (n+1) % 204} 40 80 1 0 1"
                  for n in range(550)]
        tail = ["R2 reachII 260 rooms 551 crossings 1 local actions",
                "Checked field links [123, 623], 9 denied to this leader, 228 connecting rooms",
                "R2 ridge 188->191 447 568 returned at ii.virus", "R2 ridge 188->192 451 752 returned at ii.gero"]
        evidence = r2_second.exploration(lines + tail)
        self.assertEqual((evidence["crossings"], evidence["denied"]), (551, 9))
        for bad in (lines[:-1] + tail, lines + tail[:1], lines[1:] + [lines[1]] + tail,
                    lines[:-1] + [lines[-1].replace("40 80", "80 40", 1)] + tail,
                    lines[:56] + lines[57:] + tail, lines + [tail[0].replace("260", "261")] + tail[1:],
                    lines + tail[:-1], lines + tail[:-1] + [tail[-1].replace("192", "191")]):
            with self.assertRaises(Invalid):
                r2_second.exploration(bad)

    def test_two_labels_and_two_visits(self):
        cases, trace = fixture()
        self.assertEqual(r2_second.integrate(cases, trace + trace)["approaches"], 20)
        by_key = {v["register"]: v for v in cases}
        self.assertEqual(len(by_key["Label1"]["field_runs"]), 2)
        self.assertNotIn("field_runs", by_key["Label2"])
        self.assertEqual(by_key["II04"]["status"], readiness_cases.OPEN)
        self.assertIn("field_runs", by_key["II05"])

    def test_reject_partial_and_staged_on_trigger(self):
        cases, trace = fixture()
        for lines in [trace[1:], [trace[0].replace("16, 24", "16, 56")] + trace[1:],
                      trace + ["R2 door broken"]]:
            with self.assertRaises(Invalid):
                r2_second.integrate(cases, lines)

    def test_custom_install_needs_fresh_review(self):
        cases, trace = fixture()
        r2_second.integrate(cases, trace, True)
        self.assertEqual({v["status"] for v in cases}, {readiness_cases.OPEN})
