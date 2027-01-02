"""Offline regression checks for product discovery."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SHAPE = ROOT / "skills/joy-shape"


class Discovery(unittest.TestCase):
    def setUp(self):
        guide = (SHAPE / "references/product-discovery.md").read_text()
        self.report = json.loads(guide.split("```json\n")[1].split("```")[0])
        self.case = self.report["items"][0]

    def check(self, *items, history=None, error=False):
        data = dict(self.report, items=items, history=history or {})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "cases.json"
            path.write_text(json.dumps(data))
            result = subprocess.run([sys.executable, SHAPE / "scripts/opportunities.py", path],
                                    capture_output=True, text=True, cwd=folder)
            self.assertEqual(result.returncode, 2 if error else 0, result.stderr)
            if error:
                self.assertFalse(result.stdout)
                return
            return json.loads(result.stdout)

    def test_entrypoints(self):
        self.assertIn("references/product-discovery.md", (SHAPE / "SKILL.md").read_text())
        self.assertIn("references/product-discovery.md", (ROOT / "skills/joy-stack/SKILL.md").read_text())

    def test_documented_example_and_empty_result(self):
        self.assertEqual(self.check(self.case)["verify"], [self.case])
        self.assertEqual(self.check()["priorities"], [])

    def test_evidence_and_impact(self):
        use = dict(self.case, id="export", kind="use", basis="reproduced")
        observed = dict(use, id="import", basis="observed")
        fix = dict(use, id="unsafe", kind="fix", impact="harm", cost="large")
        easy = dict(fix, id="filter", impact="comfort", cost="small")
        result = self.check(easy, observed, fix, use, self.case)
        self.assertEqual(result["available"], [use])
        self.assertEqual(result["priorities"], [fix, easy])
        self.assertEqual(result["verify"], [observed, self.case])

    def test_repeat_requires_changed_premise(self):
        history = {"old": "done", "later": "declined", "retry": "declined"}
        retry = dict(self.case, id="retry", changed="new input")
        result = self.check(dict(self.case, id="old"), dict(self.case, id="later"), retry, history=history)
        self.assertEqual(result["verify"], [retry])
        self.assertEqual([x["reason"] for x in result["excluded"]], ["done", "declined"])

    def test_bad_data_never_produces_ranking(self):
        self.check(self.case, self.case, error=True)
        for field in ("missing", "reuse", "guard", "evidence", "changed", "pass", "impact", "basis"):
            self.check(dict(self.case, **{field: " "}), error=True)
        self.check(dict(self.case, basis="guessed"), error=True)
