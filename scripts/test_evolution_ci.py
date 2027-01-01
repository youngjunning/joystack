import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import evolution_ci as ci


class ScheduledEvolution(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)

    def test_partial_sync_keeps_baselines_and_flags_truncation(self):
        registry = self.out / "sources.json"
        source = dict(repository="demo/demo", base_commit="a" * 40, path="plugin")
        registry.write_text(json.dumps(dict(first=source, second=source)))
        original = registry.read_bytes()
        ahead = dict(head_commit="b" * 40, repository_commits_ahead=4, compare_url="url")
        with patch.object(ci, "REGISTRY", registry), patch.object(
                ci, "review_range", side_effect=[subprocess.TimeoutExpired("gh", 25), ahead]), \
                patch.object(ci, "github", return_value=json.dumps([{}] * 300)) as api:
            self.assertFalse(ci.sync(self.out))
        rows = json.loads((self.out / "upstreams.json").read_text())
        self.assertEqual(rows["first"]["status"], "blocked")
        self.assertEqual(rows["second"]["status"], "review")
        self.assertTrue(rows["second"]["possibly_truncated"])
        self.assertIn("a" * 40 + "..." + "b" * 40, api.call_args.args[0])
        self.assertEqual(original, registry.read_bytes())

    def test_no_edit_requires_passing_control_and_baseline(self):
        decision = dict(stable=True, blockers={}, review=[])
        baseline = dict(gate=True, results={"entry": dict(passed=True)})
        self.assertEqual(ci.outcome(decision, baseline), "covered")
        self.assertEqual(ci.outcome(dict(decision, stable=False), baseline), "blocked")
        self.assertEqual(ci.outcome(decision, dict(baseline, gate=False)), "blocked")
        baseline["results"]["entry"]["passed"] = False
        self.assertEqual(ci.outcome(decision, baseline), "blocked")

    def test_public_cases_leave_originals_untouched(self):
        originals = {p: p.read_bytes() for p in (ci.ROOT / "skills").glob("*/SKILL.md")}
        self.assertTrue(ci.trials(self.out))
        for module in ci.CASES:
            result = self.out / module / "result"
            decision = json.loads((result / "decision.json").read_text())
            for name in decision["review"]:
                self.assertTrue((result / (name + ".patch")).is_file())
                self.assertTrue((result / (name + ".replay.json")).is_file())
        self.assertTrue(all(p.read_bytes() == data for p, data in originals.items()))
