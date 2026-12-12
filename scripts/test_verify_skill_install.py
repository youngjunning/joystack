import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from verify_skill_install import skill_contents, verify


class InstalledSkillTests(unittest.TestCase):
    def test_extra_asset_or_link_in_an_installed_module_fails_verification(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as tmp:
            root = Path(tmp)
            source = root / "source"
            source.mkdir()
            (source / "note.md").write_text("expected")
            (root / "catalog.json").write_text(json.dumps([{"name": "demo", "path": "source"}]))
            package = root / "installed/demo"
            package.mkdir(parents=True)
            (package / "note.md").write_text("expected")
            with patch("verify_skill_install.ROOT", root), patch(
                    "verify_skill_install.subprocess.check_output", return_value=b"note.md\0"):
                extra = package / "untracked.py"
                extra.touch()
                with self.assertRaisesRegex(ValueError, "unexpected=.*untracked"):
                    verify(package.parent)
                extra.unlink()
                (package / "note.md").unlink()
                (package / "note.md").symlink_to(source / "note.md")
                with self.assertRaisesRegex(ValueError, "file type"):
                    verify(package.parent)

    def test_install_metadata_is_allowed_but_description_must_survive(self):
        original = b"---\nname: demo\ndescription: Test demo\nmetadata:\n  author: JoyStack\n---\n\n# Demo\n"
        installed = original.replace(b"  author:", b"  local-path: /example\n  author:")
        expected = skill_contents(original)
        self.assertEqual(expected, skill_contents(installed, installed=True))
        damaged = installed.replace(b"description: Test demo\n", b"")
        self.assertNotEqual(expected, skill_contents(damaged, installed=True))
