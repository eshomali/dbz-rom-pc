"""Synthetic R4 fixtures only. No private logs, gameplay assets or cartridges."""

from pathlib import Path
import json
import tempfile
import unittest

from tools.audit import r4, r4_sources as source, r4_view, readiness_art
from tools.inventory.rom import Invalid
from tests.r4_contacts import projection


def sheet(pack, forms=()):
    return dict(pack=pack, layer=pack, frames=[{}], uses=[], draws=[], forms=forms, blanks=[],
                tracks=1, steps=1)


def draw(**kw):
    return dict(dict(goal="ii.example", stage=1, room=42, role="marker", sheet=1000,
                     frame=0, form=None, era=True, probe=False), **kw)


class ShotList(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(goal="ii.example", stage=1, game="II", room=2, source_anchor=["Enemy", 9],
                          installed=1000, fallback=700, combat=True)]
        self.sheets = {1000: sheet("legacy-art"), 700: sheet("legacy-two"), 129: sheet("base", [47]),
                       100: sheet("base", [2]), 828: sheet("legacy-two"), 912: sheet("legacy-art")}
        self.keys = r4.attach(self.rows, self.sheets)
        self.portraits = {"portraits/portrait_068_hercule.png": dict(layer="base", draws=[])}

    def observe(self, mode="installed", **kw):
        r4.observe(self.keys, self.sheets, self.portraits, mode, draw(**kw))

    def test_mode_and_probe_are_independent(self):
        self.observe()
        self.observe(probe=True, role="opponent")
        self.observe(mode="fallback", sheet=700, era=False, role="opponent")
        summary = r4.summarize({}, dict(sheets={}, unresolved=[]), self.sheets, self.portraits, self.rows)
        self.assertEqual(summary["approved"], 0)
        self.assertEqual(summary["coverage"]["installed"]["confirmed"], {"marker": 1})
        self.assertEqual(summary["coverage"]["installed"]["missing"]["opponent"], ["ii.example#1"])
        self.assertEqual(summary["coverage"]["fallback"]["confirmed"], {"opponent": 1})
        self.assertEqual(summary["evidence"]["installed"]["probes"], {"opponent": 1})

    def test_reject_wrong_mode_goal_stage_or_sheet(self):
        for case in (dict(era=False), dict(sheet=700), dict(goal="ii.typo"), dict(stage=2),
                     dict(frame=1), dict(frame=-1), dict(role="portrait", sheet="missing", frame=None),
                     dict(mode="fallback", era=False, role="body", sheet=912)):
            with self.subTest(case=case), self.assertRaises(Invalid):
                self.observe(**case)

    def test_status_is_a_portrait_even_if_a_sprite_has_the_same_number(self):
        path = "portraits/legacy_095.png"
        self.sheets[95] = sheet("base")
        self.portraits[path] = dict(layer="legacy-art", draws=[])
        self.observe(role="status", sheet=95, probe=True)
        self.assertEqual(len(self.portraits[path]["draws"]), 1)
        self.assertEqual(len(self.sheets[95]["draws"]), 0)
        self.assertFalse(self.rows[0]["observed"]["installed"])

    def test_dojo_slot_does_not_resolve_to_hercule(self):
        self.observe(goal="iii.dojo.24", role="guest", sheet=100, form=45, probe=True)
        self.observe(goal="ii.journal.196", role="guest", sheet=129, form=47)
        self.observe(goal="ii.journal.196", role="portrait", sheet=next(iter(self.portraits)), frame=None, form=47)
        with self.assertRaises(Invalid):
            self.observe(goal="iii.dojo.24", role="guest", sheet=129, form=45, probe=True)
        with self.assertRaises(Invalid):
            self.observe(goal="ii.journal.196", role="guest", sheet=100, form=47)

    def test_form_fixture_and_future_trunks(self):
        self.observe(goal="iii.form.2", form=2, role="body", sheet=100, probe=True)
        self.observe(form=55, role="body", sheet=912)
        self.observe(mode="fallback", era=False, form=56, role="body", sheet=828)
        with self.assertRaises(Invalid):
            self.observe(goal="iii.form.4", form=4, role="body", sheet=100, probe=True)
        with self.assertRaises(Invalid):
            self.observe(form=55, role="body", sheet=100)

    def test_expanded_mentor_and_faces_require_the_new_pack(self):
        code = 'pub fn icon() { "ii.training" | "ii.spar" if mentor => 1254, _ => match goal.icon {} }'
        self.assertEqual(readiness_art.exceptional_icons(code, False), {})
        self.assertEqual(readiness_art.exceptional_icons(code, True), {"ii.training": 1254, "ii.spar": 1254})
        table = "fn portrait_id(sheet) {\n 918 if expanded => 95,\n 913 | 915 => 92,\n _ => return None }"
        self.assertEqual(set(source.faces(table, False)), {913, 915})
        self.assertEqual(source.faces(table, True)[918], "portraits/legacy_095.png")

    def test_earliest_class_placement_is_an_anchor_not_a_render(self):
        cast = {"II": {3: dict(placements=[dict(room=2, index=4, enemy_class=9)]),
                        6: dict(placements=[dict(room=2, index=0, enemy_class=9)])}}
        self.sheets[1000].update(game="II", actor=6)
        self.sheets[700].update(game="II", actor=3)
        r4.anchored(self.rows, cast, self.sheets)
        self.assertEqual(self.rows[0]["anchor_actor"], dict(actor=6, index=0, installed="same actor",
                                                            fallback="other actor"))
        self.assertFalse(self.sheets[1000]["draws"])

    def test_unsupported_guest_and_impossible_portraits(self):
        native = dict(name="", char_index=8, gfx_id=0, portrait_or_anim_bytes=[0]*6)
        self.assertIsNone(source.native_form(45, native, {})["sheet"])
        with self.assertRaises(Invalid):
            source.native_form(47, native, {})
        with self.assertRaises(Invalid):
            source.native_form(47, dict(native, gfx_id=138, portrait_or_anim_bytes=[76]*6), {})

    def test_geometry_uses_footprint_for_vertical_strikes_and_body_for_horizontal(self):
        body = [-2, -26, 18, 10]
        self.assertEqual(projection(body, 0), ([0, -26, 16, 4], [8, 0]))
        self.assertEqual(projection(body, 1), ([0, -26, 16, 0], [8, -8]))
        self.assertEqual(projection(body, 2), ([-6, -8, 8, 13], [-2, -8]))
        self.assertEqual(projection(body, 3), ([8, -8, 21, 13], [18, -8]))

    def test_windows_log_encodings(self):
        data = "R4 draw {}\r\ntest result: ok."
        for enc in ("utf8", "utf-8-sig", "utf-16"):
            self.assertEqual(r4.windows_log(data.encode(enc)), data)

    def test_logs_cannot_count_failed_or_truncated_tests(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"test.log"
            def read(text):
                path.write_text(text, encoding="utf8")
                return r4.read_draws(path, "installed", self.keys, self.sheets, self.portraits)
            data = "R4 draw " + json.dumps(draw()) + "\n"
            for log in [data, data + "test result: FAILED", "test result: ok.", "test result: ok.\n" + data]:
                with self.assertRaises(Invalid):
                    read(log)
            self.assertEqual(read(data + "test result: ok.")["observed"], {"marker": 1})
            with self.assertRaises(Invalid):
                read("panicked at fixture\n" + data + "test result: ok.")

    def test_review_marks_depend_on_art_and_motion_but_not_replayed_observations(self):
        data = dict(sha256="pixels", frames=[dict(x=4)], uses=[dict(stage=1)], draws=[])
        key = r4_view.version(data)
        self.assertEqual(key, r4_view.version(dict(data, draws=[draw()], review="pending")))
        for field in [dict(sha256="replacement"), dict(frames=[dict(x=5)]), dict(uses=[])]:
            self.assertNotEqual(key, r4_view.version(dict(data, **field)))

    def test_output_stays_private_and_escapes_local_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            with self.assertRaises(Invalid):
                r4.private(directory)
            value = "</script><script>bad()</script>"
            r4_view.write(dict(test=value), directory, directory)
            text = (directory/"index.html").read_text(encoding="utf8")
            self.assertNotIn(value, text)
            self.assertIn("default-src 'none'", text)


if __name__ == "__main__":
    unittest.main()
