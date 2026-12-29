"""Synthetic controls for the supplementary R4 roster report."""
import unittest

if __package__:
    from .r4_roster_finish import accepts, splice
else:
    from r4_roster_finish import accepts, splice


class RosterChecks(unittest.TestCase):
    def test_partial_input_cut(self):
        self.assertEqual(list(splice("U8,A2,N5", 6, 12)), [(64, 2), (1, 2), (0, 2)])
        self.assertEqual(list(splice("N8,U8", 0, 8)), [(0, 8)])
        with self.assertRaises(ValueError):
            list(splice("N8", 2, 9))

    def test_same_frame_not_same_role(self):
        sheet = dict(forms=[7], animations={
            "first": dict(raw_index=3, directions=dict(up=[dict(frame=4, flip=False)])),
            "second": dict(raw_index=8, directions=dict(up=[dict(frame=4, flip=False)])),
        })
        row = dict(kind="player", ty=7, raw=3, controller=3, frame=4, dir=1, flip=False,
                   file="pixels/control.png", pixels=5)
        self.assertTrue(accepts(row, sheet))
        for changed in (dict(kind="actor"), dict(ty=9), dict(raw=8), dict(controller=8),
                        dict(dir=2), dict(flip=True), dict(pixels=0), dict(file=None), dict(frame=12)):
            with self.subTest(changed=changed):
                self.assertFalse(accepts(row | changed, sheet))


if __name__ == "__main__":
    unittest.main()
