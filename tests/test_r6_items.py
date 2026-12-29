"""Synthetic negative controls for the item and equipment census."""
import struct
import unittest

from tools.audit import r6_items as items
from tools.inventory.rom import Image, Invalid


class ItemAudit(unittest.TestCase):
    def test_headerless_event_literal_repeat_and_invalid_source(self):
        # One literal, then a short overlapping copy at distance one. End on all-zero bits.
        code = int(("11" + "000" + "0000001" + "01").ljust(32, "0"), 2)
        self.assertEqual(items.inflate_event(Image(struct.pack("<I", code)), 0), bytes([1] * 4))
        with self.assertRaisesRegex(Invalid, "back-reference"):
            items.inflate_event(Image(struct.pack("<I", 1 << 22)), 0)

    def test_operand_boundaries_and_distinct_category_numbers(self):
        # Branch operand bytes that resemble an opcode and a grant are not instructions.
        code = bytes([0x12, 2, 0x80, 0, 22, 2, 0x86, 0, 66, 2, 0x80, 0x11])
        refs, *_ = items.inventory_refs([("test", code)])
        self.assertEqual(refs, {("test", "drop_equipment", 22): 1, ("test", "give_item", 66): 1})
        for malformed in ([0x12, 1], [0x1D, 2, 4], [2], [0x20], [2, 0x81], [2, 0x80]):
            with self.subTest(malformed=malformed), self.assertRaises(Invalid):
                items.inventory_refs([("test", bytes(malformed))])

    def test_forced_item_is_the_final_argument_and_shop_is_unlinked(self):
        def integer(n):
            v = 2 * abs(n) + int(n < 0)
            return [v] if v < 128 else [128 + (v >> 7), v & 127]

        code = bytes([0x1D, 3, *integer(497), *integer(135), *integer(-1), 2, 0xD8, 0x11])
        _, _, forced, _ = items.inventory_refs([("test", code)])
        self.assertEqual(forced, {-1: 1})
        with self.assertRaisesRegex(Invalid, "store"):
            items.inventory_refs([("test", bytes([0, 36, 2, 0xB5]))])
        with self.assertRaisesRegex(Invalid, "glove"):
            items.inventory_refs([("test", bytes([0, 1, 0, 66, 0, 1, 0, 0, 2, 0xCD]))])

    def test_new_grant_gate_or_indirect_source_invalidates_exclusions(self):
        refs = {("s497", "equipment_count", "p(1)"): 1, ("s497", "drop_equipment", "p(1)"): 1,
                ("s510", "give_equipment", "p(3)"): 1, ("s510", "give_item", "p(3)"): 1,
                ("s499", "drop_item", "g(3)"): 1, ("s505", "give_item", "g(3)"): 1,
                ("s036", "sell_gear", 66): 1, ("test", "drop_equipment", 22): 1}
        items.verify_exclusions(refs)
        for name, item in (("give_item", 22), ("item_count", 38), ("give_equipment", 66),
                           ("sell_gear", 135), ("is_equipped", 135), ("drop_item", "g(0)")):
            with self.subTest(name=name, item=item), self.assertRaises(Invalid):
                items.verify_exclusions(refs | {("test", name, item): 1})

    def test_food_fallback_cannot_reuse_a_threshold_or_an_excluded_item(self):
        code = "set_g(3, -1);" + "".join(
            f"set_g(3, g(1) / 100); if g(2) <= g(3) {{ give_item({i}); return; }} set_g(3, {i});"
            for i in range(1, 20)) + "give_item(g(3));"
        items.fallback(code, "give_item")
        for wrong in (code.replace("set_g(3, 4);", ""), code.replace("set_g(3, 4);", "set_g(3, 22);"),
                      code.replace("give_item(g(3));", "set_g(3, 38); give_item(g(3));")):
            with self.assertRaises(Invalid):
                items.fallback(wrong, "give_item")

    def test_discount_rounding_and_exploits(self):
        shop = """
        set_p(0, 100);
        if is_equipped(27) != 0 { set_p(0, p(0) - 10); }
        if is_equipped(129) != 0 { set_p(0, p(0) - 10); }
        set_g(0, p(0));
        shop_add_item(1, 4, 103 * g(0) / 100, 0);
        shop_add_item(0, 7, 15, 1);
        """
        self.assertEqual(list(items.offers(shop)), [((1, 4), [103, 92, 82], 0), ((0, 7), [15], 1)])
        with self.assertRaisesRegex(Invalid, "discount"):
            list(items.offers(shop.replace("129", "128")))
        with self.assertRaisesRegex(Invalid, "expression"):
            list(items.offers(shop.replace("103", "p(1)")))
        row = dict(resale=83, purchases=[], sources=[])
        with self.assertRaisesRegex(Invalid, "profitable"):
            items.add_sale(row, "test", [103, 92, 82])
        self.assertFalse(row["sources"])
        self.assertFalse(row["purchases"])

    def test_selling_price_is_not_the_purchase_price(self):
        self.assertIsNone(items.resale(0))
        self.assertEqual(items.resale(1), 0)
        self.assertEqual(items.resale(101), 50)
        self.assertEqual(items.resale(-101), 101)
        for p in (-2**31, 2**31):
            with self.assertRaises(Invalid):
                items.resale(p)

    def test_first_copy_gate_and_shadowed_roll(self):
        first = "set_g(3, g(1) / 100); if g(2) <= g(3) { drop_equipment(7); }"
        second = ("if 110 >= g(0) && 90 <= g(0) { set_g(3, g(1) / 93); "
                  "if g(2) <= g(3) { if equipment_count(8) == 0 { drop_equipment(8); } } }")
        self.assertEqual(items.loot_windows(first + second, [100]), {7: [100], 8: [100]})
        with self.assertRaisesRegex(Invalid, "unreachable"):
            items.loot_windows(first + second.replace("/ 93", "/ 100"), [100])
        with self.assertRaisesRegex(Invalid, "ownership"):
            items.loot_windows(first + second.replace("count(8)", "count(7)"), [100])

    def test_signed_modifiers_and_level(self):
        data = bytearray(44)
        struct.pack_into("<BB5b", data, 20, 1, 75, -5, 2, 1, 0, 4)
        struct.pack_into("<IiI", data, 28, 128, 500, 0)
        row = dict(raw=data.hex(), slot="hands", required_level=75, STR=-5, POW=2, END=1, END_energy=0,
                   SPD=4, exp_bonus_256ths=128, exp_multiplier=1.5, flags_0x24=0, recalc_flag=False,
                   script_effects=[], effect_script_disasm=None, other_effects=None)
        self.assertEqual(items.equipment(row, data)["stats"]["STR"], -5)
        for key, wrong in [("STR", 251), ("slot", "feet"), ("required_level", 1), ("exp_multiplier", 2)]:
            with self.subTest(key=key), self.assertRaises(Invalid):
                items.equipment({**row, key: wrong}, data)

    def test_drink_checks_both_branches_and_consumption(self):
        code = ("if is_equipped(118) != 0 { set_hp(get_energy() + 15); } "
                "else { set_energy(get_energy() + 12); } take_item(14);")
        row = dict(item=14, price=25, story_item=False, use_script_disasm=[True],
                   effect=dict(restore_ep=12, restore_ep_with_straw=15))
        self.assertEqual(items.supply(row, bytes(52), code)["classic_bonus_target"], "hp")
        for wrong in [code.replace("take_item(14)", "take_item(13)"), code.replace("+ 15", "+ 11"),
                      code.replace("118", "119"), code + "take_item(14);"]:
            with self.assertRaises(Invalid):
                items.supply(row, bytes(52), wrong)

    def test_script_units_and_conditions(self):
        items.verify_effects(10, "eq_add_thorns(10);", [{"thorns_damage": 25}])
        items.verify_effects(11, "eq_add_hp_regen(5);", [{"hp_regen_per_frame_256ths": 21}])
        with self.assertRaisesRegex(Invalid, "bonus"):
            items.verify_effects(10, "eq_add_thorns(10);", [{"thorns_damage": 10}])
        with self.assertRaisesRegex(Invalid, "multiplier"):
            items.verify_effects(10, "eq_halve_energy_cost();", [{"energy_attack_cost": "x2"}])
        with self.assertRaisesRegex(Invalid, "condition"):
            items.verify_effects(153, "eq_add_str(50);", [{"STR": 50}])
