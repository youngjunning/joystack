import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


MODULE = Path(__file__).resolve().parents[1] / "skills/joy-test"
CLI = MODULE / "scripts/replay_decision.py"
TRIAL = MODULE / "examples/cache_trial.py"
sys.path.insert(0, str(CLI.parent))
from replay_decision import review
sys.path.pop(0)


def snapshot(**updates):
    return dict({"pair": ["p", "q"], "premises": {"caller": "v1", "oracle": "v1"},
                 "gates": [True, True], "scope_verified": True, "cases": ["x", "y"],
                 "scores": {"x": [1, 0], "y": [0, 0]}}, **updates)


class DecisionReplay(unittest.TestCase):
    def setUp(self):
        self.old = snapshot(examples=["x"])

    def test_changed_caller_and_rescoring(self):
        fresh = snapshot(premises={"caller": "v2", "oracle": "v1"},
                         scores={"x": [0, 0], "y": [1, 0]})
        report = review(self.old, fresh)
        self.assertEqual(report["changed_premises"], ["caller"])
        self.assertEqual(report["action"], "replace")
        self.assertEqual(report["suggested_examples"], ["y"])

    def test_partial_replay_only_a_loss_can_refute(self):
        for score, expected in (([1, 0], "unresolved"), ([0, 0], "unresolved"), ([0, 1], "reopen")):
            report = review(self.old, snapshot(scores={"y": score}))
            self.assertEqual(report["action"], expected)
            self.assertEqual(report["missing"], ["x"])
            self.assertNotIn("suggested_examples", report)
        for change in (dict(scope_verified=False), dict(cases=[], scores={}),
                       dict(gates=[True, None])):
            self.assertEqual(review(self.old, snapshot(**change))["action"], "unresolved")
        for gates in ([False, True], [True, False], [None, False]):
            self.assertEqual(review(self.old, snapshot(gates=gates))["action"], "reclassify")

    def test_no_renewal_from_a_bad_baseline(self):
        for bad in (snapshot(scope_verified=False), snapshot(gates=[True, False]),
                    snapshot(scores={"x": [1, 0], "y": [0, 1]}),
                    snapshot(scores={"x": [1, 1], "y": [0, 0]})):
            with self.assertRaises(ValueError):
                review(bad, self.old)

    def test_malformed_or_incomparable_observations(self):
        for change in (dict(pair=["q", "p"]), dict(pair=["p", "p"]), dict(pair=["p", "q2"]),
                       dict(gates=[1, True]), dict(scope_verified="true"), dict(cases=["x", "x"]),
                       dict(scores={"z": [1, 0]}), dict(scores={"x": [True, 0]}),
                       dict(premises={}), dict(examples=["y"]), dict(examples=["x", "x"])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                review(self.old, snapshot(**change))

    def test_all_small_domain_edits_against_full_comparison(self):
        # Saved win, other win, tie and a new input. Each can be absent or have any sign.
        old = snapshot(cases=list("xyz"), examples=["x"],
                       scores={"x": [1, 0], "y": [1, 0], "z": [0, 0]})
        for signs in itertools.product((None, -1, 0, 1), repeat=4):
            scores = {k: [v, 0] for k, v in zip("xyzw", signs) if v is not None}
            report = review(old, snapshot(cases=list(scores), scores=scores))
            expected = ("unresolved" if not scores else "reopen" if -1 in signs else
                        "withdraw" if 1 not in signs else "keep" if signs[0] == 1 else "replace")
            self.assertEqual(report["action"], expected, signs)
            self.assertEqual(report["added"], ["w"] if "w" in scores else [])
            self.assertEqual(report["removed"], sorted(set("xyz") - scores.keys()))

    def test_one_edit_example_budget_does_not_filter_losses(self):
        run = snapshot(scores={"x": [1, 0], "y": [1, 0]}, examples=["y"])
        for budget, expected in ((0, ["y"]), (1, ["y", "x"]), (10, ["y", "x"])):
            self.assertEqual(review(run, max_invalidated=budget)["suggested_examples"], expected)
            self.assertEqual(review(run, snapshot(scores={"x": [0, 1]}), budget)["action"], "reopen")

    def test_cli_real_cache_traces_and_invalid_json(self):
        def execute(script, *args, status=0):
            result = subprocess.run([sys.executable, script, *args], capture_output=True, text=True)
            self.assertEqual(result.returncode, status, result.stderr)
            return result.stdout

        with tempfile.TemporaryDirectory() as directory:
            old, new = (Path(directory) / name for name in ("old.json", "new.json"))
            old.write_text(execute(TRIAL, "abaca", "abacaa", "abc", "--save", "abaca"))
            self.assertEqual(json.loads(execute(CLI, old))["action"], "record")
            new.write_text(execute(TRIAL, "abacaa", "abc"))
            self.assertEqual(json.loads(execute(CLI, old, new))["action"], "replace")
            new.write_text(execute(TRIAL, "abaca", "abacaa", "abc", "abacb"))
            result = json.loads(execute(CLI, old, new, status=1))
            self.assertEqual(result["action"], "reopen")
            self.assertEqual(result["surviving_examples"], ["abaca"])
            self.assertEqual(result["losses"], ["abacb"])
            for invalid in ('{"x":1,"x":2}', "null", "[]"):
                new.write_text(invalid)
                execute(CLI, old, new, status=2)
