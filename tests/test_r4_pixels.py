import json
import unittest

from tools.audit import r4_pixels as proof, r4_register
from tools.inventory.rom import Invalid


class FramebufferTests(unittest.TestCase):
    def setUp(self):
        self.sheet = dict(image="a", frames=[{}, {}], tracks=1, steps=2, blanks=[],
                          animations={"idle": {"directions": {"down": [{"frame": 0}, {"frame": 1}]}}})
        self.data = dict(sheets={5: self.sheet}, portraits={"face": {"image": "b"}})
        self.cel = dict(bounds=[12, 12, 14, 14], pixels=3, tick=32, dir=0, flip=False)

    def test_compositor_report_must_cover_whole_pack(self):
        sheet = dict(sheet=5, actions=1, frames=2, tracks=1, steps=2, rendered=2, hidden=[])
        face = dict(portrait="face", colours=5)
        self.assertEqual(proof.isolated(self.data, map(json.dumps, [sheet, face])), 2)
        for rows in [[face], [sheet], [sheet, face, face], [dict(sheet, hidden=[1]), face],
                     [dict(sheet, rendered=1), face], [sheet, dict(face, colours=1)]]:
            with self.assertRaises(Invalid):
                proof.isolated(self.data, map(json.dumps, rows))

    def test_frame_and_reflection_and_direction_must_match(self):
        draws = {(5, 0, True, 0): self.cel, (5, 1, False, 2): self.cel}
        summary, links = proof.match(self.data, draws, {})
        self.assertEqual((summary["no_match"], links), (1, {}))
        draws[5, 1, False, 0] = self.cel
        summary, links = proof.match(self.data, draws, {})
        self.assertEqual(summary["some_cels"], 1)
        self.assertEqual(links["a"]["idle"]["seen"], 1)
        draws[5, 0, False, 0] = self.cel
        summary, _ = proof.match(self.data, draws, {"face": self.cel})
        self.assertEqual((summary["all_cels"], summary["dialogs"]), (1, 1))

    def test_visible_extent_and_controller_tick(self):
        self.assertTrue(proof.check_sample(self.cel, 32))
        for changes in [dict(tick=33), dict(tick=0), dict(pixels=0), dict(pixels=5),
                        dict(bounds=[10, 10, 12, 161]), dict(dir=9)]:
            with self.assertRaises(Invalid):
                proof.check_sample(dict(self.cel, **changes), 32)

    def test_roles_reject_other_rooms_modes_and_staged_poses(self):
        draw = dict(role="marker", probe=False, era=True, room=27, sheet=5, goal="east", stage=1)
        self.sheet["draws"] = [draw, dict(draw, room=28, goal="north"), dict(draw, era=False),
                               dict(draw, probe=True, goal="staged")]
        report = proof.roles(self.data, {("installed", 27, 5, "actor"): self.cel,
                                         ("installed", 28, 5, "enemy"): self.cel})
        self.assertEqual(len(report["matched"]), 1)
        self.assertEqual(report["matched"][0]["goal"], "east")
        self.assertEqual(len(report["missing"]), 2)

    def test_both_route_modes_required_for_combat_evidence(self):
        b = dict(goal="quest", combat=True, installed=5, observed={"installed": ["opponent"], "fallback": []})
        self.data.update(pixels={"samples": {}}, native={"props": []}, bindings=[b])
        r = dict(owner="R4", game="legacy2", category="fight_art", id="quest")
        with self.assertRaises(Invalid):
            r4_register.review(self.data, dict(active=[r]))
        b["observed"]["fallback"].append("opponent")
        report = r4_register.review(self.data, dict(active=[r]))
        self.assertEqual(report["with_rendered_sheet"], 1)
        self.assertEqual(report["with_matching_gameplay_cel"], 0)
        with self.assertRaises(Invalid):
            r4_register.review(self.data, dict(active=[r, r]))
