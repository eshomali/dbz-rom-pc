"""Synthetic Scouter and shop regressions. No content files required."""
from copy import deepcopy
import unittest

from PIL import Image

from phase8h_scans import confirm, coverage, visible
from phase8h_shops import purchases, receipt


class Scans(unittest.TestCase):
    def test_label_and_unlock_do_not_make_a_blank_hand_visible(self):
        page = Image.new("RGB", (240, 160))
        page.putpixel((56, 56), (0, 74, 0))
        page.putpixel((56, 140), (255, 255, 255))
        with self.assertRaises(RuntimeError):
            visible(page, 107)
        page.putpixel((50, 54), (230, 0, 0))
        visible(page, 107)
        page.putpixel((56, 140), (0, 0, 0))
        with self.assertRaises(RuntimeError):
            visible(page, 107)

    def test_exclusions_cannot_replace_a_live_target(self):
        ids = set(range(232)) - {8, 17, 21, 51, 81, 88, 111, 127, 140, 183, 186, 200, 231}
        coverage(ids)
        with self.assertRaises(RuntimeError):
            coverage(ids - {104} | {81})

    def test_only_selected_new_bit_counts(self):
        state = {"dump": 501, "story": {"flags": [1, 999, 1204]}}
        flags = [0] * 141
        confirm(103, 501, flags, state)
        for index, frames in [(102, 501), (103, 500), (232, 501)]:
            with self.assertRaises(RuntimeError):
                confirm(index, frames, flags, state)
        state["story"]["flags"].append(1001)
        with self.assertRaises(RuntimeError):
            confirm(103, 501, flags, state)
        state["story"]["flags"].pop()
        flags[999 // 8] = 1 << (999 % 8)
        with self.assertRaises(RuntimeError):
            confirm(103, 501, flags, state)


class Shops(unittest.TestCase):
    def setUp(self):
        self.stock = {(28, False, 0, 1): (80, 0)}
        self.selected = dict(action="select", shop=28, frame=100, row=[0, 1, 80, 0],
                             flags=[], bag=[1], supplies=[0, 2], z=180)
        self.bought = dict(self.selected, action="bought", frame=120, z=100, supplies=[0, 3])

    def test_wrong_price_era_or_item_is_rejected(self):
        receipt(self.selected, self.bought, self.stock)
        for bad in [dict(z=99), dict(supplies=[1, 2]), dict(bag=[]), dict(shop=30), dict(frame=100)]:
            with self.assertRaises(RuntimeError):
                receipt(self.selected, dict(self.bought, **bad), self.stock)
        with self.assertRaises(RuntimeError):
            receipt(dict(self.selected, flags=[119]), self.bought, self.stock)

    def test_require_reopen_between_purchases(self):
        opened = dict(action="open", shop=28, offers=[self.selected["row"]])
        events = [dict(action="baseline"), opened, self.selected, self.bought,
                  dict(self.bought, action="select", frame=200),
                  dict(self.bought, supplies=[0, 4], frame=220, z=20),
                  dict(action="save"), dict(action="readback")]
        with self.assertRaises(RuntimeError):
            purchases(events, self.stock)
        events.insert(4, deepcopy(opened))
        counts, cost = purchases(events, self.stock)
        self.assertEqual((dict(counts), cost), ({(28, False, 0, 1): 2}, 160))

    def test_gear_is_appended_once(self):
        key = (28, False, 1, 6)
        first = dict(self.selected, row=[1, 6, 80, 0])
        second = dict(first, action="bought", frame=150, bag=[1, 6], z=100)
        self.assertEqual(receipt(first, second, {key: (80, 0)}), key)
        with self.assertRaises(RuntimeError):
            receipt(first, dict(second, bag=[1, 6, 6]), {key: (80, 0)})
