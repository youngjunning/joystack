import unittest

from verify_skill_install import skill_contents


class InstalledSkillTests(unittest.TestCase):
    def test_install_metadata_is_allowed_but_description_must_survive(self):
        original = b"---\nname: demo\ndescription: Test demo\nmetadata:\n  author: JoyStack\n---\n\n# Demo\n"
        installed = original.replace(b"  author:", b"  local-path: /example\n  author:")
        expected = skill_contents(original)
        self.assertEqual(expected, skill_contents(installed, installed=True))
        damaged = installed.replace(b"description: Test demo\n", b"")
        self.assertNotEqual(expected, skill_contents(damaged, installed=True))
