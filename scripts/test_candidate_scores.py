import copy
import runpy
import unittest
from pathlib import Path

module=Path(__file__).resolve().parents[1]/"skills/engineering/joy-test/scripts/compare_candidates.py"
compare=runpy.run_path(str(module))["compare"]


class Comparison(unittest.TestCase):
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
