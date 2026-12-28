"""Synthetic ALFE steps and Rust combat declarations. No retail inputs."""
import struct
import unittest

from tools.audit.encounters import effects, rounds, sequence
from tools.inventory.rom import BUS, Image, Invalid


class EffectTests(unittest.TestCase):
    def test_keep_call_order_and_refills(self):
        script = bytes([
            0, 80, 2, 139, 0, 3, 2, 70, 2, 16, 3, 15, 2, 14, 3, 13,
            29, 2, 24, 10, 2, 104, 0, 1, 2, 115, 17,
        ])
        self.assertEqual(list(effects(Image(script), 0)), [
            ("xp", 80), ("leader", 3), ("refill ki",), ("refill HP",),
            ("replace", 12, 5), ("leader", 1),
        ])

    def test_signed_warp_then_spawn(self):
        # Four packed literals, unary minus applied only to the fourth,
        # then the fifth argument arrives via a separate push.
        script = bytes([29, 4, 4, 6, 2, 40, 6, 0, 76, 2, 38, 0, 5, 2, 84, 17])
        self.assertEqual(list(effects(Image(script), 0)), [
            ("warp", 2, 3, 1, -20, 76), ("spawn", 5),
        ])

    def test_skip_noncode_and_stop_on_repeated_link(self):
        data = struct.pack("<IIII", BUS + 16, 2, BUS + 19, 2)
        data += bytes([1, 0, 1, 3, 0, 0, 0, 2, 2, 27, 17])
        self.assertEqual(list(sequence(Image(data), 0)), [("set", 2)])

    def test_reject_ambiguous_operands_and_invalid_links(self):
        for script in ([2, 11, 2, 70, 17], [2, 139, 17], [0, 1, 2, 104, 17], [0, 1, 2, 27]):
            with self.subTest(script=script), self.assertRaises(Invalid):
                list(effects(Image(bytes(script)), 0))
        for target in (512, BUS + 9):
            with self.subTest(target=target), self.assertRaises(Invalid):
                list(sequence(Image(struct.pack("<I", target)), 0))


class RoundTests(unittest.TestCase):
    def test_resolve_both_declaration_styles(self):
        table = """pub(super) const ROUNDS: &[Round] = &[
            Round { id: "i.test", room: 9, object: 3, class: None, icon: 427, leader: Goku, },
            // The same class appears twice at different object slots.
            round("ii.test", 85, 1, 7, 742, Vegeta),
            round(
                "ii.test", 85, 3, 7, 742, Gohan,
            ),
        ];"""
        first, = rounds([dict(id="i.test", level=12)], table)
        self.assertEqual((first["room"], first["args"], first["stage"]), (9, (3,), 2))
        stages = rounds([dict(id="ii.test", level=24)], table)
        self.assertEqual([(s["args"], s["stage"], s["leader"]) for s in stages],
                         [((1,), 2, "Vegeta"), ((3,), 3, "Gohan")])

    def test_reject_orphan_or_unparsed_round(self):
        for bad in ('round("ii.unknown", 0, 1, 1, 700, Goku)', 'unexpected()',
                    'round("ii.test", 0, 1, 1, 700, Unknown)'):
            with self.subTest(bad=bad), self.assertRaises(Invalid):
                list(rounds([dict(id="ii.test", level=5)], f"const ROUNDS: &[Round] = &[{bad},];"))
