import copy
import runpy
import unittest
from pathlib import Path

module=Path(__file__).resolve().parents[1]/"skills/engineering/joy-test/scripts/compare_candidates.py"
compare=runpy.run_path(str(module))["compare"]


class Comparison(unittest.TestCase):
    def test_replay_requires_matching_outputs_even_when_both_pass(self):
        replay=runpy.run_path(str(module))["check_replay"]
        row=dict(fingerprint="numeric",passed=True,reason="pass",veto=[],observed="first")
        first=dict(mode="adapter",tree="tree",runner="local",grader="a",gate=True,veto=[],
                   results={"task":row},mutations={},metrics={"mean_seconds":1})
        self.assertTrue(replay(first,dict(first,metrics={}))["stable"])
        second=dict(first,results={"task":dict(row,observed="other")})
        self.assertEqual(replay(first,second)["changed"],["task"])
        self.assertFalse(replay(first,second)["stable"])
        with self.assertRaises(ValueError):
            replay(first,dict(first,tree="different"))

    def test_controls(self):
        a=dict(mode="script", runner="cpu", grader="a", gate=False, veto=[],
               results={"task":{"fingerprint":"fixture","passed":False}})
        b=copy.deepcopy(a)
        b["results"]["task"]["passed"]=True
        b["gate"]=True
        self.assertTrue(compare(a,b)["eligible"])
        self.assertFalse(compare(b,b)["eligible"])
        self.assertFalse(compare(a,dict(b,veto=["leak"]))["eligible"])
        self.assertEqual(compare(b,a)["regressed"],["task"])
        for key,value in (("grader","b"),("seed",55),("runner","other"),("results",{})):
            with self.assertRaises(ValueError):
                compare(a,dict(b,**{key:value}))
