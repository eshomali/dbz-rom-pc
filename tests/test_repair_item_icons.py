"""Fault injection for the opt-in repair. These tests use only synthetic, disposable files."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import repair_item_icons as icons
from tools.inventory.rom import Invalid


class IconRepair(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.checks = self.root / "checks"
        self.base = self.checks / "test/content/base"
        self.base.mkdir(parents=True)
        self.workspace = self.checks / "scratch"
        self.workspace.mkdir()
        for field, value in (("ROOT", self.root), ("CHECKS", self.checks)):
            override = patch.object(icons, field, value)
            override.start()
            self.addCleanup(override.stop)
        (self.base / "index").write_bytes(b"old")
        self.original = icons.inventory(self.base)
        self.changes = {"one": b"image", "index": b"new"}
        self.after = icons.fingerprint({k: sha256(v).digest() for k, v in self.changes.items()})

    def test_targets_are_restricted_and_backups_survive(self):
        self.assertEqual(icons.target(self.base), self.base)
        for path in [self.root / "userdata/saves", self.checks / "content/override", self.root / "other/content/base"]:
            path.mkdir(parents=True, exist_ok=True)
            with self.assertRaises(Invalid):
                icons.target(path)
        icons.publish(self.base, self.changes, self.original, self.after, self.workspace)
        self.assertEqual(icons.fingerprint(icons.inventory(self.base)), self.after)
        saved = next(self.checks.glob("icon-backup-*"))
        self.assertEqual((saved / "index").read_bytes(), b"old")
        self.assertFalse((saved / "one").exists())

    def test_failed_verification_rolls_back_all_changed_files(self):
        with self.assertRaisesRegex(Invalid, "post-repair"):
            icons.publish(self.base, self.changes, self.original, "wrong", self.workspace)
        self.assertEqual(icons.inventory(self.base), self.original)

    def test_changes_during_review_are_not_overwritten(self):
        (self.base / "index").write_bytes(b"edited")
        with self.assertRaisesRegex(Invalid, "changed"):
            icons.publish(self.base, self.changes, self.original, self.after, self.workspace)
        self.assertEqual((self.base / "index").read_bytes(), b"edited")
        self.assertFalse((self.base / "one").exists())

    def test_new_file_is_never_overwritten(self):
        (self.base / "one").write_bytes(b"custom")
        with self.assertRaisesRegex(Invalid, "overwritten"):
            icons.publish(self.base, self.changes, self.original, self.after, self.workspace)
        self.assertEqual((self.base / "one").read_bytes(), b"custom")
        self.assertEqual((self.base / "index").read_bytes(), b"old")

    def test_unknown_pack_is_rejected_before_extraction(self):
        with patch.object(icons, "read_image", return_value=("buu", "rom", None)), \
                patch.object(icons.subprocess, "run") as extract:
            with self.assertRaisesRegex(Invalid, "stock"):
                icons.repair(self.base, None, None, apply=True)
            extract.assert_not_called()
        self.assertEqual(icons.inventory(self.base), self.original)

    def test_dry_run_repeat_and_restore_reject_a_tampered_backup(self):
        executable = self.root / "bin/wf-extract.exe"
        executable.parent.mkdir()
        executable.touch()
        pack = json.dumps({"source_rom": {"sha1": "rom"}}).encode()
        changes = {name: b"changed" for name in (*icons.CHANGED, *icons.NEW)}
        changes["pack.json"] = pack + b"\n"
        for name in icons.CHANGED:
            target = self.base / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(pack if name == "pack.json" else b"old")
        (self.base / icons.NEW[0]).parent.mkdir()
        old = icons.inventory(self.base)
        fixed = old | {name: sha256(data).digest() for name, data in changes.items()}
        known = {icons.fingerprint(old): icons.fingerprint(fixed)}
        with patch.object(icons, "read_image", return_value=("buu", "rom", None)), \
                patch.object(icons, "VANILLA", known), patch.object(icons.subprocess, "run") as extract, \
                patch.object(icons, "replacements", return_value=changes):
            args = (self.base, executable, executable)
            icons.repair(*args)
            self.assertEqual(icons.inventory(self.base), old)
            self.assertFalse(any(self.checks.glob("icon-backup-*")))
            icons.repair(*args, apply=True)
            icons.repair(*args, apply=True)
            self.assertEqual(extract.call_count, 2)
            self.assertEqual(icons.inventory(self.base), fixed)
            backup, = self.checks.glob("icon-backup-*")
            (backup / icons.INDEX).write_bytes(b"tampered")
            with self.assertRaisesRegex(Invalid, "candidate"):
                icons.repair(*args, apply=True, restore=backup)
            self.assertEqual(icons.inventory(self.base), fixed)
            (backup / icons.INDEX).write_bytes(b"old")
            icons.repair(*args, apply=True, restore=backup)
            self.assertEqual(icons.inventory(self.base), old)
