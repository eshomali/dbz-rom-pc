"""End-to-end shape and failure checks. No cartridge or private pack required."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.audit import route
from tools.audit.__main__ import export, validate
from tools.inventory.rom import Invalid


class AuditTests(unittest.TestCase):
    def test_live_route_order_and_site_types(self):
        paths = route.read_routes()
        one, two = paths["legacy1"], paths["legacy2"]
        self.assertEqual((len(one), len(two)), (83, 83))
        all_steps = one + two
        self.assertEqual(sum(s["path"] == "main" for s in all_steps), 131)
        self.assertEqual(sum(s["level"] > 0 for s in all_steps), 56)
        self.assertEqual((two[0]["id"], two[0]["room"], two[1]["after"]), ("ii.training", 0, "ii.training"))
        self.assertEqual(two[0]["after"], "i.frieza.final")
        self.assertEqual(next(s["args"] for s in two if s["id"] == "ii.juniors"), (23,))
        self.assertEqual(route.objective(one[1])[-1], "q00.task00")
        self.assertEqual(len({s["room"] for s in two}), 60)

    def test_table_reader_ignores_dialogue_and_rejects_unknown_syntax(self):
        body = 'step("i.test", 4, Actor(1), 6, "Target", "redacted, \\"quote\\" and .fight(43)"),'
        step, = route.parse(body, False)
        self.assertNotIn("redacted", str(step))
        self.assertEqual(step["level"], 0)
        for bad in (body + "mystery(),", body.replace("Actor(1)", "Actor(1,2)")):
            with self.assertRaises(Invalid):
                list(route.parse(bad, False))

    def test_missing_duplicate_and_invalid_state_fail(self):
        record = ("buu", "map", "123", "review", "test", "")
        totals = {"buu": {"map": 1}}
        validate([record], totals)
        for records in ([], [record, record], [(*record[:3], "complete", *record[4:])]):
            with self.assertRaises(Invalid):
                validate(records, totals)

    def test_offline_html_escapes_end_tags_and_keeps_previous_output(self):
        data = {"records": [["legacy1", "npc", "01", "review", "</script><img>", ""]]}
        with TemporaryDirectory() as tmp:
            one = export(data, Path(tmp))
            two = export(data, Path(tmp))
            self.assertNotEqual(one, two)
            for path in (one, two):
                html = (path / "index.html").read_text(encoding="utf8")
                self.assertNotIn("</script><img>", html)
                self.assertNotIn("{{REPORT}}", html)
                self.assertEqual(json.loads((path / "audit.json").read_bytes()), data)


if __name__ == "__main__":
    unittest.main()
