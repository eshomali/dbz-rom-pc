import ctypes as c
import unittest
from unittest.mock import Mock

from tools.audit.cartridge import Game, pad
from tools.inventory.rom import Invalid


class CartridgeTests(unittest.TestCase):
    def test_input(self):
        self.assertEqual(pad(""), 0)
        self.assertEqual(pad("ABSlr"), 0xD09)
        for keys in ("UU", "UD", "LR", "a", "L Q", None):
            with self.assertRaises(Invalid):
                pad(keys)

    def test_wrong_image_never_loads(self):
        with self.assertRaises(Invalid):
            Game(b"test", "missing.dll")

    def test_private_region(self):
        buf = c.create_string_buffer(b"abcd")
        g = Game.__new__(Game)
        g.lib, g.regions, g.loaded, g.closed = Mock(), {0x02000000: (c.addressof(buf), 4)}, True, False
        self.assertEqual(g.u16(0x02000002), 0x6463)
        for address, size in [(0x02000003, 2), (0x02000000, -1), (0x03000000, 1)]:
            with self.assertRaises(Invalid):
                g.read(address, size)
        g.close()
        g.close()
        g.lib.retro_deinit.assert_called_once()
        g.lib.retro_unload_game.assert_called_once()
        with self.assertRaises(Invalid):
            g.step()
        with self.assertRaises(Invalid):
            g.read(0x02000000, 1)
