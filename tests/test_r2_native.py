"""Geometry and evidence checks, no installed data required."""
from pathlib import Path
from tempfile import TemporaryDirectory
import base64
import csv
import json
import unittest

from tools.audit import r2_native as native
from tools.inventory.rom import Invalid


class NativeLanes(unittest.TestCase):
    def test_budgets_require_both_postgame_orders_and_all_stages(self):
        with (native.ROOT / "docs/PRE_8H_GATES.csv").open(encoding="utf-8-sig") as file:
            refs = [r for r in csv.DictReader(file) if r["Era"] == "III"]
        rows = [dict(gate=r["Location"], slot=native.SLOTS.index(r["Fighter"]),
                     level=int(r["Reference level"]), base_xp=100, target_xp=170,
                     last_level_xp=10, base_gap=70, flags=[163], opened=187 if i < 5 else 186)
                for i, r in enumerate(refs)]
        last = next(row for row in rows if row["gate"] == "20-4.1")
        with TemporaryDirectory() as tmp:
            run = Path(tmp) / "gates.log"

            def verify(extra):
                run.write_text("".join("R2 cost " + json.dumps(r) + "\n" for r in rows + extra),
                               encoding="utf8")
                report = dict(summary={})
                native.gate_budget(report, run)
                return report["summary"]["gates"]

            self.assertEqual(verify([dict(last, flags=[])])["cases"], 27)
            with self.assertRaises(Invalid):
                native.gate_budget(dict(summary={}), run, require_pads=True)
            log = run.read_text(encoding="utf8")
            pads = [f"R2 padIII {r['gate']} {r['opened']} {r['level']}\n" for r in rows]
            run.write_text(log + "".join(pads), encoding="utf8")
            native.gate_budget(dict(summary={}), run, require_pads=True)
            for bad in [pads[1:], pads + pads[:1], [*pads[1:], pads[0].replace(" 187 ", " 100 ")]]:
                run.write_text(log + "".join(bad), encoding="utf8")
                with self.assertRaises(Invalid):
                    native.gate_budget(dict(summary={}), run, require_pads=True)
            for extra in [[], [last], [dict(last, flags=[], level=174)], [dict(last, flags=[], opened=163)]]:
                with self.assertRaises(Invalid):
                    verify(extra)

    def test_grid_rectangles_and_unsigned_runs(self):
        # One blocked cell then all remaining cells open.
        grid = native.decode(base64.b64encode(bytes([1, 255, 255, 3])))
        self.assertFalse(native.fits(grid, 0, 0))
        self.assertTrue(native.fits(grid, 8, 0))
        self.assertTrue(native.fits(grid, 2032, 2040))
        self.assertFalse(native.fits(grid, 2033, 2040))
        grid[3 + 256] = 0
        self.assertTrue(native.fits(grid, 8, 1))
        self.assertTrue(native.fits(grid, 9, 0))
        self.assertFalse(native.fits(grid, 9, 1))
        for data in ([1], [128], [129, 128, 4]):
            with self.assertRaises(Invalid):
                native.decode(base64.b64encode(bytes(data)))

    def test_feet_do_not_fit_single_tile_bridge_or_wrap(self):
        grid = bytearray(65536)
        for i in [0, 1, 254, 255, 256, 257, 258, 259, 514, 770, 771]:
            grid[i] = 1
        labels, sizes = native.components(grid)
        self.assertEqual(labels[0], labels[256])
        self.assertNotEqual(labels[0], labels[254])
        self.assertNotEqual(labels[256], labels[770])
        self.assertEqual(labels[514], 0)
        self.assertEqual(sorted(sizes), [0, 1, 1, 4])

    def test_entry_lane_facing_and_relative_destination(self):
        rect = dict(x=80, y=16, w=33, h=17)
        self.assertEqual(next(native.samples(rect, "up")), (96, 32))
        self.assertEqual(next(native.samples(rect, "right")), (80, 24))
        edge = dict(rect=rect, dest=[16, 152], relative=True)
        self.assertEqual(native.landing(edge, 96, 32), (32, 168))
        self.assertEqual(native.landing(dict(edge, relative=False), 96, 32), (16, 152))
        self.assertEqual(native.camera([120, 280], 0, 777), [0, 280])

    def test_approach_evidence_cannot_omit_a_saga_or_pass_a_wrong_variant(self):
        def result(phase, variant=2, x=16, facing=1):
            row = dict(phase=phase, id=0, variant=1, status="cleared", approach=[[0, 0]],
                       area=[1, 3, variant], camera=[0, 0, 240, 160], player=[x, 32, facing])
            return "R2 path " + json.dumps(row) + "\n"
        with TemporaryDirectory() as tmp:
            run = Path(tmp) / "probe.log"
            def verify(contents, pending=False):
                run.write_text(contents, encoding="utf8")
                report = dict(routes=[dict(edge=dict(to="1-3"), paths=[dict(destination_variant=1),
                                                                       dict(destination_variant=2)])],
                              summary={})
                native.observations(report, [[0, 1, 2, 1, 0, 0, "up", 1, 3, 2, "up", 16, 48, 0]], run)
                return report["follow_up"] if pending else report["summary"]["observations"]
            self.assertEqual(verify(result("early") + result("return"))["early"], {"cleared": 1})
            blocked = result("early").replace("cleared", "arrival blocked")
            self.assertEqual(verify(blocked + result("return"), True), [])
            pending = verify(blocked + result("return").replace("cleared", "entry busy"), True)
            self.assertEqual(len(pending), 1)
            self.assertIn("entry scene", pending[0]["trace"])
            self.assertIn("destination wall", pending[0]["trace"])
            for data in [result("early"), result("return") * 2, result("early", 1) + result("return"),
                         result("early").replace("[[0, 0]]", "[[0, 8]]") + result("return"),
                         result("early").replace("approach", "absent") + result("return"),
                         result("early").replace("cleared", "unexpected") + result("return"),
                         result("early", x=240) + result("return"),
                         result("early", facing=0) + result("return")]:
                with self.assertRaises(Invalid):
                    verify(data)
