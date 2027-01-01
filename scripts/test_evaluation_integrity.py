"""Exercise the real adapter boundary as well as candidate report consistency."""
import copy
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1] / "skills/joy-test/scripts"
engine = runpy.run_path(str(SCRIPTS / "evaluate.py"))
comparison = runpy.run_path(str(SCRIPTS / "compare_candidates.py"))
compare = comparison["compare"]
board = runpy.run_path(str(SCRIPTS.parents[1] / "joy-evolve/scripts/board.py"))


class Integrity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.skill = Path(tmp.name) / "skill"
        self.skill.mkdir()
        (self.skill / "SKILL.md").write_text("before")
        self.adapter = self.skill.parent / "run.py"
        self.adapter.write_text("""import json,sys
from pathlib import Path
value=json.load(sys.stdin)
result=dict(answer=value, veto=[])
if value == 1:
    result['tokens']=7
print(json.dumps(result))
""")

    def evaluate(self, *cases):
        return engine["evaluate"](self.skill, self.adapter, list(cases))

    def test_reject_lossy_json_numbers_before_grading(self):
        self.adapter.write_text('print(\'{"answer":9007199254740993.0,"veto":[]}\')')
        report = self.evaluate(dict(id="large", rule="numeric", input="x", expected=9007199254740992))
        self.assertEqual(report["results"]["large"]["reason"], "protocol")
        self.assertFalse(report["gate"])
        for raw in ("1e-600", "0.10000000000000001", "9007199254740993.0"):
            with self.assertRaises(ValueError):
                engine["parse"](raw)
        self.assertEqual(engine["parse"]("[0.1,1e-5,9007199254740993]"), [0.1, 1e-5, 9007199254740993])

    def test_partial_token_measurements_are_visible(self):
        report = self.evaluate(dict(id="one", input=1, expected=1), dict(id="two", input=2, expected=2))
        self.assertIsNone(report["metrics"]["tokens_per_success"]["value"])
        self.assertEqual(report["metrics"]["tokens_per_success"]["numerator"], 7)
        self.assertEqual(report["metrics"]["token_coverage"]["value"], .5)
        page = board["render"]([report])
        self.assertIn("Token 计量覆盖</span><b>50.0% · 1/2", page)
        self.assertIn("已计量 Token</span><b>7", page)
        self.assertIn("每成功任务 Token</span><b>—", page)
        missing = self.evaluate(dict(id="two", input=2, expected=2))
        self.assertIn("已计量 Token</span><b>—", board["render"]([missing]))

    def test_automatic_probes_preserve_explicit_controls(self):
        value = ["yes", 0, {}, []]
        case = dict(id="row", input=value, expected=value, rule="unordered",
                    field_mutations=True, mutants=[["yes!", 0, {}, []]])
        report = self.evaluate(case, dict(id="other", input=True, expected=True))
        self.assertEqual(report["metrics"]["mutation_coverage"]["value"], .5)
        self.assertEqual(len(report["mutations"]), 4)
        self.assertTrue(report["mutations"]["row:0"])
        self.assertTrue(report["gate"])
        with self.assertRaises(ValueError):
            self.evaluate(dict(id="n", input=1, expected=1, rule="numeric", field_mutations=True))

    def test_field_probes_catch_a_grader_ignoring_a_nested_field(self):
        expected = {"hidden-key": [{"id": "private", "n": 12, "flag": True, "extra": None}]}
        case = dict(id="row", input=expected, expected=expected, field_mutations=True)
        good = self.evaluate(case)
        self.assertTrue(good["gate"])
        self.assertEqual(good["metrics"]["mutation_detection"]["denominator"], 4)
        self.assertNotIn("private", json.dumps(good))
        self.assertNotIn("hidden-key", json.dumps(good))

        def weak_grader(case, answer):
            changed = copy.deepcopy(answer)
            changed["hidden-key"][0]["id"] = "private"
            return engine["grade"](case, changed)

        with patch.dict(engine["evaluate"].__globals__, grade=weak_grader):
            weak = self.evaluate(case)
        self.assertEqual(weak["score"], 100)
        self.assertFalse(weak["gate"])
        self.assertEqual(board["summary"](dict(weak, gate=True))[-1], "拦截")
        self.assertEqual(weak["metrics"]["mutation_detection"]["numerator"], 3)
        self.assertEqual(expected["hidden-key"][0]["id"], "private")

    def test_replay_or_inconsistent_reports_cannot_qualify(self):
        case = dict(id="item", input=1, expected=1, mutants=[0])
        self.adapter.write_text("""from pathlib import Path
import json
print(json.dumps(dict(answer=int(Path("SKILL.md").read_text()=="after"), veto=[])))
""")
        bad = self.evaluate(case)
        (self.skill / "SKILL.md").write_text("after")
        good = self.evaluate(case)
        self.assertTrue(compare(bad, good)["eligible"])
        self.assertIn("inconsistent_gate", compare(dict(bad, gate=True), good)["blockers"])
        self.assertIn("inconsistent_score", compare(dict(bad, score=100), good)["blockers"])
        self.assertIn("no_skill_change", compare(dict(bad, tree=good["tree"]), good)["blockers"])
        row = bad["results"]["item"]
        original = row["observed"]
        row["observed"] = good["results"]["item"]["observed"]
        unchanged = compare(bad, good)
        self.assertFalse(unchanged["eligible"])
        self.assertIn("unchanged_output", unchanged["blockers"])
        row["observed"] = original
        for reason in ("exit", "protocol", "timeout", "veto"):
            row["reason"] = reason
            self.assertFalse(compare(bad, good)["eligible"])
        row["reason"] = "value"
        for changes in ({"mutations": {"item:0": False}}, {"mutations": {}}, {"failed": ["item"]}):
            self.assertFalse(compare(bad, dict(good, **changes))["eligible"])
        for changes in ({"veto": ["leak"]}, {"reason": "veto"}, {"reason": "protocol"}, {"observed": None}):
            report = copy.deepcopy(good)
            report["results"]["item"].update(changes)
            self.assertFalse(compare(bad, report)["eligible"])
            self.assertEqual(board["summary"](report)[-1], "拦截")

    def test_adapter_recovery_is_not_a_skill_fix(self):
        self.adapter.write_text("""from pathlib import Path
marker=Path(__file__).with_suffix('.seen')
if not marker.exists():
    marker.touch()
    raise SystemExit(1)
print('{"answer":1,"veto":[]}')
""")
        case = dict(id="item", input=1, expected=1, mutants=[0])
        first, second = self.evaluate(case), self.evaluate(case)
        self.assertTrue(second["gate"])
        outcome = compare(first, second)
        self.assertIn("execution_error", outcome["blockers"])
        self.assertIn("no_skill_change", outcome["blockers"])
        self.assertFalse(outcome["eligible"])
        self.assertFalse(comparison["check_replay"](first, second)["stable"])
