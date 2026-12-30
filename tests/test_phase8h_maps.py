"""Synthetic checks for the private map replays, without game data or a player."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from phase8h_maps import (
    CHAMBER, CHECKS, EXCLUDED, SCENES, chain_slots, cinematic, coverage, field_samples, probe,
    scene_calls, verify_slots,
)


class MapTests(unittest.TestCase):
    def test_source_chain_rejects_spliced_missing_or_stale_slots(self):
        root = CHECKS / "example"
        first = dict(name="start", before=None, after="one")
        last = dict(name="west", before="one", after="two")
        campaign = dict(route="full", legs=[first, last])
        with patch("phase8h_maps.load", return_value=campaign), patch(
                "phase8h_maps.digest", side_effect=lambda path: "one" if path.parent.name == "start" else "two"):
            self.assertEqual(list(chain_slots(root, "west")[0]), ["start", "west"])
            for tail in ([], [dict(last, before=None)], [dict(last, after="three")], [last, last]):
                campaign["legs"] = [first, *tail]
                with self.assertRaises(RuntimeError):
                    chain_slots(root, "west")

    def test_observer_bound_to_inputs_and_frame_range(self):
        row = dict(seed="start", script="buttons", end="result", frames=[[3]])
        args = (CHECKS / "example", "leg", "start", "buttons", "result", 3)
        with patch("phase8h_maps.load", return_value=row), patch("phase8h_maps.digest", side_effect=lambda p: p):
            self.assertEqual(probe(*args), [[3]])
            for changed in (dict(seed="other"), dict(end="other"), dict(script="other"),
                            dict(frames=[]), dict(frames=[[4]]), dict(frames=[[3], [3]])):
                with patch.dict(row, changed), self.assertRaises(RuntimeError):
                    probe(*args)

    def test_new_script_access_forces_reclassification(self):
        original = [(f"s{n}", f"load_scene({room.replace('-', ', ')}, 1, 0, 0)")
                    for room, scripts in SCENES.items() for n in scripts]
        scene_calls(original)
        for call in ("warp(7, 4, 1, 0, 0)", "warp_fade(20, 8, 1, 0, 0)", "load_scene(19, 6, 1, 0, 0)"):
            with self.assertRaises(RuntimeError):
                scene_calls([*original, ("extra", call)])

    def test_exact_disjoint_coverage(self):
        original = {f"1-{n}" for n in range(371)}
        post = {f"2-{n}" for n in range(31)}
        rooms = original | post | CHAMBER | EXCLUDED
        coverage(rooms, original, post, CHAMBER)
        for wrong in (post - {"2-0"}, post | {"6-8"}, post - {"2-0"} | {"7-4"},
                      post - {"2-0"} | {"1-1"}, post - {"2-0"} | {"99-1"}):
            with self.assertRaises(RuntimeError):
                coverage(rooms, original, wrong, CHAMBER)

    def test_field_requires_free_player_in_named_room(self):
        sample = [50, [6, 8, 1], 2, False, False, True, None]
        field_samples([sample], {"6-8": 50})
        for field, value in ((0, 51), (1, [6, 9, 1]), (3, True), (4, True), (5, False)):
            wrong = deepcopy(sample)
            wrong[field] = value
            with self.assertRaises(RuntimeError):
                field_samples([wrong], {"6-8": 50})
        with self.assertRaises(RuntimeError):
            field_samples([sample, sample], {"6-8": 50})

    def test_no_cinematic_credit_if_playable_or_missing_script(self):
        frames = [[i, [20, 9, 1], 0, True, True, False, n] for i, n in enumerate((478, 480), 1)]
        self.assertEqual(cinematic(frames, "20-9"), 2)
        with self.assertRaises(RuntimeError):
            cinematic(frames[:1], "20-9")
        frames[0][5] = True
        with self.assertRaises(RuntimeError):
            cinematic(frames, "20-9")

    def test_reject_missing_old_new_or_cold_bits_and_stale_slots(self):
        def slot(tick, flags):
            return dict(room="pad", story=dict(play_frames=tick, flags=flags), progress={})

        table = {"1-1": 0, "6-8": 8, "7-4": 10}
        before = slot(1, [1])
        saved, cold = slot(2, [1, 1]), slot(3, [1, 1])
        self.assertEqual(verify_slots(before, saved, cold, table, {"6-8"}), 2)
        for flags in ([0, 1], [1, 0], [1, 5], [1, -1]):
            with self.assertRaises(RuntimeError):
                verify_slots(before, slot(2, flags), slot(3, flags), table, {"6-8"})
        for broken in (saved, slot(3, [1, 0]), dict(cold, room="other"), dict(cold, progress={"x": 1})):
            with self.assertRaises(RuntimeError):
                verify_slots(before, saved, broken, table, {"6-8"})


if __name__ == "__main__":
    unittest.main()
