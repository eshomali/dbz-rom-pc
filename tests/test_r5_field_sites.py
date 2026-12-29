"""A clear approach and a live placement are separate claims."""
from contextlib import redirect_stdout
from io import StringIO
from unittest import TestCase
from unittest.mock import Mock

from r5_field_sites import observations


class FieldEvidenceTests(TestCase):
    def setUp(self):
        self.rows = [
            dict(game=1, source=2, slot=1, type=1629, approach=[528, 400]),
            dict(game=1, source=2, slot=2, type=1630, approach=[688, 216]),
        ]
        self.line = "R5 encounterI 2 1 1629 (632, 384) (528, 400) 16"

    def observe(self, *lines):
        log = Mock()
        log.read_text.return_value = "\n".join(lines)
        with redirect_stdout(StringIO()):
            return observations(self.rows, [log], [])

    def test_duplicate_activation_and_geometry_cannot_cover_a_second_slot(self):
        missing = self.observe(self.line, self.line, "R5 Legacy I live encounters 2, missing []")
        self.assertEqual(missing, [(1, 2, 2)])
        self.assertEqual(self.rows[0]["probe"]["input"], 16)
        self.assertNotIn("probe", self.rows[1])

    def test_wrong_type_era_and_input_are_rejected(self):
        for line in [self.line.replace("1629", "1630"), self.line.replace("I ", "II "), self.line[:-2] + "1"]:
            with self.subTest(line=line), self.assertRaises(RuntimeError):
                self.observe(line)
