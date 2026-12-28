"""A chain must start at a verified pad and connect every measured approach."""
import unittest

from tools.audit.r2_first import destinations, walks
from tools.inventory.rom import Invalid


def sample():
    return [
        "R2 padI 0 80 96",
        "R2 padI 1 32 128",
        "R2 walkI 0 0 80 96 8 32 1 96 128 0 2 0",
        "R2 walkI 1 0 96 128 72 120 0 8 32 2 2 0",
    ]


class FieldWalks(unittest.TestCase):
    expected = {(0, 0): ("a00.zone000", 1), (1, 0): ("q01.action02", 0)}

    def test_source_order_excludes_edits_and_counts_both_hop_directions(self):
        links = destinations(dict(
            zone=dict(kind="zone", room=1, to=[0, 32, 8]),
            edit=dict(kind="open", room=1),
            duplicate=dict(kind="inverted", room=1),
            extra=dict(kind="exit", room=1, args=dict(to=[2, 16, 32])),
            scene=dict(kind="warp", room=1, args=[3, 48, 16]),
            ledge=dict(kind="hop", room=1)))
        self.assertEqual(list(links.values()), [
            ("zone", 0), ("extra", 2), ("scene", 3), ("ledge.out", 1), ("ledge.back", 1)])

    def test_arrival_is_a_valid_origin(self):
        pads, traces = walks(sample(), self.expected, range(2))
        self.assertEqual(pads[0], (80, 96))
        self.assertEqual(traces["q01.action02"]["start"], traces["a00.zone000"]["arrival"])

    def test_unknown_origin_wrong_target_duplicates_and_incomplete_logs_fail(self):
        log = sample()
        for bad in [log[:-1], log[1:], log + [log[2]], log + [log[0]],
                    [*log[:2], log[3], log[2]],
                    log[:3] + [log[3].replace("96 128", "80 128")],
                    log[:3] + [log[3].replace("120 0", "120 1")],
                    log[:3] + [log[3].replace("72 120", "2040 120")],
                    log[:3] + [log[3].replace("8 32", "8 -1")],
                    log[:3] + ["R2 walkI x"]]:
            with self.subTest(lines=bad), self.assertRaises(Invalid):
                walks(bad, self.expected, range(2))
