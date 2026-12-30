"""Synthetic coverage of the portable install and rollback boundaries."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.windows import package, setup


class Portable(unittest.TestCase):
    def setUp(self):
        checks = ROOT / "checks"
        checks.mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=checks)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = self.root / "userdata"
        self.live = self.data / "content"
        self.live.mkdir(parents=True)
        self.ready = self.root / "ready"
        self.ready.mkdir()
        self.previous = self.data / ".trilogy-previous"
        (self.live / "old").write_bytes(b"old")
        (self.ready / "new").write_bytes(b"new")

    def test_identification(self):
        files = [Path(k) for k in reversed(setup.TITLES)]
        with patch.object(setup, "read_image", side_effect=lambda p: (p.name, None, None)):
            self.assertEqual(setup.identify(files), {p.name: p.absolute() for p in files})
            with self.assertRaisesRegex(setup.Invalid, "Still needed"):
                setup.identify(files[:-1])
            with self.assertRaisesRegex(setup.Invalid, "Two files"):
                setup.identify(files + files[:1])

    def test_preserve(self):
        for name in ("mods/one", "legacy-one-overrides"):
            entry = self.live / name / "edit"
            entry.parent.mkdir(parents=True)
            entry.write_bytes(b"edit")
            setup.preserve(self.live, self.ready)
            self.assertEqual((self.ready / name / "edit").read_bytes(), b"edit")
        base = self.live / "base"
        base.mkdir()
        (base / "pack.json").write_text(json.dumps({"id": "other", "format_version": 1}))
        with self.assertRaisesRegex(setup.Invalid, "Unrecognized"):
            setup.preserve(self.live, self.ready)

    def test_refuse_link(self):
        try:
            (self.live / "external").symlink_to(self.ready, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        with self.assertRaisesRegex(setup.Invalid, "linked"):
            setup.preserve(self.live, self.ready)

    def test_recover_between_renames(self):
        self.live.rename(self.previous)
        setup.recover(self.data)
        self.assertEqual((self.live / "old").read_bytes(), b"old")
        self.assertIsNone(setup.recover(self.data))

    def test_recover_after_publish(self):
        self.live.rename(self.previous)
        self.ready.rename(self.live)
        setup.recover(self.data)
        self.assertTrue((self.live / "new").is_file())
        self.assertEqual(len(list((self.data / "pack-backups").glob("*/old"))), 1)
        self.assertIsNone(setup.recover(self.data))

    def test_failed_switch_rolls_back(self):
        rename = Path.rename

        def attempt(source, target):
            if source == self.ready:
                raise PermissionError("locked")
            return rename(source, target)

        with patch.object(Path, "rename", attempt), self.assertRaisesRegex(PermissionError, "locked"):
            setup.activate(self.data, self.ready)
        self.assertTrue((self.live / "old").is_file())
        self.assertFalse(self.previous.exists())

    @unittest.skipUnless(sys.platform == "win32", "Windows sharing modes")
    def test_exclusive(self):
        with setup.exclusive(self.data):
            with self.assertRaisesRegex(setup.Invalid, "Close the game"):
                with setup.exclusive(self.data):
                    self.fail("Shared a writer lock")
        with setup.exclusive(self.data):
            pass

    @unittest.skipUnless(sys.platform == "win32", "Windows portable installation")
    def test_failed_preflight_keeps_live(self):
        with patch.object(setup, "identify"), patch.object(setup, "generate"), \
                patch.object(setup, "verify", side_effect=setup.Invalid("failed validation")):
            with self.assertRaisesRegex(setup.Invalid, "failed validation"):
                setup.execute(self.root, "install")
        self.assertEqual((self.live / "old").read_bytes(), b"old")
        self.assertFalse((self.data / "pack-backups").exists())
        self.assertFalse(list(self.data.glob(".trilogy-stage-*")))

    def test_mod_selection(self):
        mods = self.live / "mods"
        mods.mkdir()
        (mods / "notes").write_bytes(b"ignored")
        self.assertEqual(setup.enabled_mods(self.data, self.live), [])
        for name in ("disabled", "active"):
            (mods / name).mkdir()
        prefs = self.data / "settings.json"
        prefs.write_text(json.dumps({"disabled_mods": ["disabled"]}))
        self.assertEqual(setup.enabled_mods(self.data, self.live), [mods / "active"])
        prefs.write_text(json.dumps({"disabled_mods": ["active", "disabled"]}))
        self.assertEqual(setup.enabled_mods(self.data, self.live), [])
        prefs.write_text(json.dumps({"disabled_mods": "active"}))
        with self.assertRaises(setup.Invalid):
            setup.enabled_mods(self.data, self.live)

    def test_report_must_explain_every_primary(self):
        report = ("slot1.sav: valid play_frames=13\nslot1.sav.bak: invalid\nslot2.sav: missing\n"
                  "slot3.sav: missing\noptions.sav: valid\n")
        setup.inspect_slots("Classic", report)
        for bad in ("", report + report, report.split("options")[0], report.replace(": valid", ": invalid")):
            with self.assertRaises(setup.Invalid):
                setup.inspect_slots("Classic", bad)

    def test_archive(self):
        dest = self.root / "package"
        files = dict.fromkeys(package.FILES, self.ready / "new")
        with self.assertRaises(ValueError):
            package.assemble(dest, dict(files, userdata=self.live))
        record = package.assemble(dest, files)
        (dest / "userdata").mkdir()
        (dest / "userdata/private").write_bytes(b"private")
        target = self.root / "test.zip"
        package.archive(dest, target, record)
        with zipfile.ZipFile(target) as z:
            self.assertEqual(set(z.namelist()), {*package.FILES, "SHA256.json"})
        (dest / package.SETUP).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "mismatch"):
            package.archive(dest, self.root / "changed.zip", record)


if __name__ == "__main__":
    unittest.main()
