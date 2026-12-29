"""Synthetic buffers for the independent Legacy II source checks."""
from copy import deepcopy
import struct
import unittest

from tools.audit import r3_source_ii as source
from tools.inventory.rom import Image, Invalid


def stream(bits):
    bits += "0" * (-len(bits) % 32)
    return Image(b"".join(struct.pack("<I", int(bits[i:i+32], 2)) for i in range(0, len(bits), 32)))


def literal(byte):
    return "1" + format(byte, "08b")


END = "0" * 12
ZERO = "0010001"


class Messages(unittest.TestCase):
    def test_word_boundary_and_overlapping_copy(self):
        short_copy = "000" + format(2, "07b") + "10"
        bits = literal(65) + literal(66) + short_copy + ZERO + END
        self.assertEqual(source._message(stream(bits), 0), b"ABABAB\0")

    def test_seven_bit_base_and_repeated_offset(self):
        window = "0010000" + "00" + format(32, "08b")
        repeated = "01" + "00" + "00"
        bits = window + "1" + format(33, "07b") + repeated + ZERO + END
        self.assertEqual(source._message(stream(bits), 0), b"AAA\0")

    def test_invalid_reference_and_truncation(self):
        for bits in ["0010010" + END, "010000" + END, literal(44) + END, "1" * 64, ZERO * 2049 + END]:
            with self.subTest(length=len(bits)), self.assertRaises(Invalid):
                source._message(stream(bits), 0)


class SourceEvidence(unittest.TestCase):
    def cold(self):
        rows = [dict(zip(("label", "frame", "area", "leader", "xp", "control", "hud", "flags"), row))
                for row in source.COLD]
        rows[3]["xy"] = [353, 128]
        rows[7]["xy"] = [354, 128]
        rows[4].update(hp=85, opponent=130)
        rows[5].update(hp=85, opponent=0)
        return deepcopy(dict(mode="cold", rows=rows))

    def test_cold_rejects_staging_and_early_unlock(self):
        proof = self.cold()
        self.assertEqual(source.check_cold(proof)["fight_frames"], 552)
        with self.assertRaises(Invalid):
            source.check_cold(dict(proof, mode="volatile"))
        proof["rows"][3]["flags"].append(273)
        with self.assertRaises(Invalid):
            source.check_cold(proof)

    def test_rejects_incomplete_fight_and_missing_gate(self):
        for i, edit in ((5, dict(opponent=1)), (3, dict(xy=[0, 0])), (8, dict(area=8)), (4, dict(xp=60))):
            proof = self.cold()
            proof["rows"][i].update(edit)
            with self.assertRaises(Invalid):
                source.check_cold(proof)

    def test_redirect_order_active_slot_and_flag(self):
        rows = [[1, 123, 1, 7, 1, 0, False], [3, 123, 2, 7, 1, 0, False]]
        rows.extend([n + 4, source.SPECIAL, n, 1, 1, 0, True] for n in range(1, 27))
        source._order(rows, 123, 2, 0)
        for i, j, value in [(1, 0, 1), (0, 6, True), (2, 4, 0), (3, 2, 5), (4, 5, 1), (5, 6, False)]:
            edited = deepcopy(rows)
            edited[i][j] = value
            with self.assertRaises(Invalid):
                source._order(edited, 123, 2, 0)
        with self.assertRaises(Invalid):
            source._order(rows[:-1], 123, 2, 0)

    def test_cold_and_staged_are_separate(self):
        with self.assertRaises(Invalid):
            source.check_staged(Image(b""), self.cold())
        with self.assertRaises(Invalid):
            source._matches(Image(b""), [], [(4, 1)])
