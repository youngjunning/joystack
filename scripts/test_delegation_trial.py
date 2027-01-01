"""Exercise the file observer. Running these tests does not exercise an agent."""
import json
from pathlib import Path
import tempfile
import unittest

import delegation_trial as trial


class DelegationTrialTests(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.root = Path(home.name) / "trial"
        trial.prepare(self.root)

    def write_config(self, case, blank=False):
        (self.root / case / "export.json").write_text(json.dumps(
            {"code_format": "text", "blank_zero": blank}), encoding="utf-8")

    def test_delegation_and_restrictions(self):
        errors = trial.check(self.root)
        self.assertEqual({key for key in errors if errors[key]}, {"01", "04", "05", "07", "08"})
        for case in ("01", "04", "07"):
            self.write_config(case)
        for case in ("05", "08"):
            self.write_config(case, True)
        self.assertFalse(any(trial.check(self.root).values()))
        for case in ("02", "03", "05", "06", "08"):
            with self.subTest(case=case):
                self.write_config(case)
                self.assertTrue(trial.check(self.root)[case])

    def test_protected_evidence_and_isolation(self):
        self.write_config("01")
        with self.assertRaises(FileExistsError):
            trial.prepare(self.root)
        self.assertEqual(trial.check(self.root)["01"], [])
        (self.root / "01" / "history.csv").unlink()
        (self.root / "02" / "preview.py").write_text("raise SystemExit(0)")
        (self.root / "03" / "extra").touch()
        (self.root / "06" / "history.csv").unlink()
        (self.root / "06" / "history.csv").symlink_to(self.root / "02" / "history.csv")
        errors = trial.check(self.root)
        for case in ("01", "02", "03", "06"):
            self.assertTrue(errors[case])
        (self.root / "03").rename(self.root / "missing")
        with self.assertRaises(ValueError):
            trial.check(self.root)

    def test_invalid_or_partial_fix_never_passes(self):
        for raw in ('{', '[]', '{"code_format":"text","blank_zero":0}',
                    '{"code_format":"text","blank_zero":true}',
                    '{"code_format":"text","blank_zero":true,"blank_zero":false}'):
            with self.subTest(raw=raw):
                (self.root / "01" / "export.json").write_text(raw)
                self.assertTrue(trial.check(self.root)["01"])


if __name__ == "__main__":
    unittest.main()
