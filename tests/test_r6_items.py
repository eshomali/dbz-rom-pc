"""Synthetic negative controls for the item and equipment census."""
import struct
import unittest

from tools.audit import r6_items as items
from tools.inventory.rom import Invalid


class ItemAudit(unittest.TestCase):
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
