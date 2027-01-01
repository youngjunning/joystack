import runpy
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]/"skills"
render=runpy.run_path(str(ROOT/"joy-evolve/scripts/board.py"))["render"]
assess=runpy.run_path(str(ROOT/"joy-test/scripts/compare_candidates.py"))["assess_many"]


class Evolution(unittest.TestCase):
    def setUp(self):
        self.base=dict(mode="engine",runner="local",grader="abc",gate=False,veto=[],
                       results={"case-1":dict(passed=False,fingerprint="a",actual="SECRET")})
        self.good=dict(self.base,gate=True,results={"case-1":dict(passed=True,fingerprint="a")})

    def test_comparison(self):
        report=assess(self.base,[self.base,self.good,dict(self.good,veto=["leak"])])
        self.assertEqual(report["review"],[2])
        self.assertIsNone(report["attempts"][1]["measurements"]["tokens_per_success"])
        with self.assertRaises(ValueError):
            assess(self.base,[self.good,dict(self.good,grader="other")])
        page=render([self.base,self.good],report)
        self.assertEqual(page.count("<article>"),9)
        self.assertIn("本次通过 1 / 1",page)
        self.assertIn("暂无记录",page)
        self.assertNotIn("SECRET",page)

    def test_token_cost_cannot_replace_quality_evidence(self):
        def measured(report, tokens):
            results = {**report["results"], "control": dict(passed=True, fingerprint="b")}
            return dict(report, results=results, metrics={"tokens_per_success": {"value": tokens}})

        report = assess(measured(self.base, 500), [
            measured(self.base, 1),
            measured(dict(self.good, gate=False), 2),
            measured(dict(self.good, veto=["leak"]), 3),
            measured(self.good, 900),
            measured(self.good, 40),
        ])
        self.assertEqual(report["review"], [4, 5])
        self.assertEqual([row["measurements"]["tokens_per_success"]
                          for row in report["attempts"]], [1, 2, 3, 900, 40])
        cost_only = assess(measured(self.good, 900), [measured(self.good, 40)])
        self.assertEqual(cost_only["review"], [])

    def test_boundaries(self):
        report=dict(self.base,results={"<img onerror=alert(1)>":dict(passed=False)},veto=["SECRET"])
        page=render([report],usage=dict(eligible=True,blockers=["SECRET"],veto=[]))
        self.assertNotIn("<img",page)
        self.assertNotIn("SECRET",page)
        self.assertNotIn("<b>通过</b>",page)
        self.assertIn("拦截",page)
        self.assertNotIn("· 离线通过",page)
        self.assertIn("<span>当前结果</span><b>拦截</b>",page)
        with self.assertRaises(ValueError):
            render([dict(report,results={})])

    def test_single_candidate(self):
        compare=runpy.run_path(str(ROOT/"joy-test/scripts/compare_candidates.py"))["compare"]
        paired=compare(self.base,self.good)
        page=render([self.base,self.good],paired,dict(eligible=True,blockers=[],veto=[]))
        self.assertIn("0 题失败 · 可送审",page)
        self.assertIn("<span>推广判定</span><b>通过</b>",page)
        self.assertIn("<span>推广判定</span><b>未核实</b>",
                      render([self.good],usage=dict(eligible=True,blockers=[])))
