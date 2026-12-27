"""Synthetic fixtures only. These tests do not use or download any game files."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha1
from io import StringIO
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.inventory import baseline, events, legacy1, legacy2, rom
from tools.inventory.__main__ import inventory, main
from tools.inventory.rom import BUS, Image, Invalid


def fixture(code=b"ALGE", size=0x200):
    content = bytearray(size)
    content[0xAC:0xB0] = code
    content[0xB2] = 0x96
    content[0xBD] = (-sum(content[0xA0:0xBD]) - 25) & 255
    return bytes(content)


class InputTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.image = self.root / "do-not-show-private-name.gba"
        size = patch.object(rom, "SIZE", 0x200)
        size.start()
        self.addCleanup(size.stop)

    def test_bad_input_has_no_stdout_or_private_path(self):
        for invalid, message in [
            (b"", "incomplete"), (fixture()[:-1], "8 MiB"), (fixture() + b"x", "8 MiB"),
            (bytes(512), "header"), (fixture(b"TEST"), "unsupported game"),
            (fixture(), "revision"), (fixture(b"BLFE"), "compilation"),
            (fixture(b"BUFE"), "compilation"),
        ]:
            with self.subTest(message=message):
                self.image.write_bytes(invalid)
                error, output = StringIO(), StringIO()
                with redirect_stderr(error), redirect_stdout(output), self.assertRaises(SystemExit) as exc:
                    main([str(self.image)])
                self.assertEqual(exc.exception.code, 2)
                self.assertIn(message, error.getvalue())
                self.assertNotIn(self.image.name, error.getvalue())
                self.assertEqual(output.getvalue(), "")
                self.assertEqual(self.image.read_bytes(), invalid)

    def test_missing_file(self):
        with self.assertRaisesRegex(Invalid, "missing or unreadable"):
            rom.read_image(self.image)

    def test_duplicate_title_before_decoding(self):
        content = fixture()
        self.image.write_bytes(content)
        other = self.root / "renamed.gba"
        other.write_bytes(content)
        with patch.dict(rom.KNOWN, {sha1(content).hexdigest(): "legacy1"}), \
                patch.object(legacy1, "scan") as reader:
            with self.assertRaisesRegex(Invalid, "duplicate legacy1"):
                inventory([self.image, other])
            with self.assertRaisesRegex(Invalid, "matching Buu"):
                inventory([self.image], self.root)
            reader.assert_not_called()

    def test_buu_alone_and_incorrect_pack(self):
        content = fixture(b"BG3E")
        self.image.write_bytes(content)
        with patch.dict(rom.KNOWN, {sha1(content).hexdigest(): "buu"}):
            with redirect_stdout(StringIO()) as output:
                main([str(self.image)])
            report = json.loads(output.getvalue())
            self.assertEqual(report["titles"]["buu"]["code"], "BG3E")
            self.assertNotIn(self.image.name, output.getvalue())
            self.assertEqual(list(self.root.iterdir()), [self.image])
            with self.assertRaisesRegex(Invalid, "incomplete"):
                inventory([self.image], self.root)
            (self.root / "pack.json").write_text(
                '{"id":"base","source_rom":{"sha1":"different"}}', encoding="utf-8")
            with self.assertRaisesRegex(Invalid, "does not match"):
                inventory([self.image], self.root)


class StructureTests(unittest.TestCase):
    def test_pointer_and_table_bounds(self):
        image = Image(struct.pack("<II", BUS + 4, BUS - 1))
        self.assertEqual(image.pointer(0, 4), 4)
        self.assertEqual(list(image.indirect(4, 0, 12)), [])
        for read in [lambda: image.pointer(4), lambda: image.pointer(0, 5),
                     lambda: image.word(-1), lambda: image.records(4, 2, 4),
                     lambda: image.text_ref(4), lambda: image.half(7)]:
            with self.assertRaises(Invalid):
                read()

    def test_wrong_layout_fails_closed(self):
        for reader in (legacy1.scan, legacy2.scan, legacy2.journal):
            with self.assertRaises(Invalid):
                reader(Image(bytes(256)))

    def test_event_numbering_and_termination(self):
        data = bytearray(48)
        struct.pack_into("<III", data, 0, BUS + 20, BUS + 32, 0)
        struct.pack_into("<H", data, 20, 1)
        struct.pack_into("<H", data, 32, 2)
        with patch.object(events, "LO", 0), patch.object(events, "HI", 48):
            self.assertEqual(list(events.candidates(data)), [(0, [20, 32])])
            data[8] = 1
            self.assertFalse(list(events.candidates(data)))
            data[8], data[32] = 0, 4
            self.assertFalse(list(events.candidates(data)))

    def test_static_vm_counts_skip_operands_and_follow_forward_branch(self):
        # Multi-value push, branch over the first end, two actual calls.
        code = bytes([29, 2, 2, 128, 2, 2, 19, 19, 1, 17, 2, 21, 17])
        self.assertEqual(events.code_calls(Image(code), 0), {19: 1, 21: 1})

    def test_bad_bytecode(self):
        for code in ([30], [2, 145, 17], [3, 17, 17], [1, 128], [1] + [255] * 6,
                     [18, 1, 2, 19, 17], [28, 5, 17], [0, 1]):
            with self.subTest(code=code), self.assertRaises(Invalid):
                events.code_calls(Image(bytes(code)), 0)

    def test_animation_requires_all_four_directions_and_valid_frames(self):
        directions = {k: [{"frame": 0}] for k in baseline.DIRECTIONS}
        sprite = {"frames": [{}], "animations": {"idle": {"directions": directions}}}
        self.assertTrue(baseline.covers(sprite, "idle"))
        self.assertFalse(baseline.covers(sprite, "walk"))
        directions["up"] = [{"frame": 1}]
        self.assertFalse(baseline.covers(sprite, "idle"))
        directions["up"] = []
        self.assertFalse(baseline.covers(sprite, "idle"))


if __name__ == "__main__":
    unittest.main()
