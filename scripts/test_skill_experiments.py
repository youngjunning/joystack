"""End-to-end checks using a small text-formatting skill unrelated to finance."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]/"skills"
ENGINE=ROOT/"joy-test/scripts/evaluate.py"
EXPERIMENT=ROOT/"joy-evolve/scripts/experiment.py"
lib=runpy.run_path(str(ENGINE))
contribute=runpy.run_path(str(EXPERIMENT.with_name("contribute.py")))


class Experiments(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.skill=self.root/"formatter"
        self.skill.mkdir()
        (self.skill/"SKILL.md").write_text("format=lower\nnotes=plain\n")
        self.adapter=self.root/"adapter.py"
        self.adapter.write_text("""import json,sys
from pathlib import Path
s=json.load(sys.stdin)
rules=Path('SKILL.md').read_text()
value=s.upper() if 'format=upper' in rules else s.lower()
print(json.dumps(dict(answer=value,veto=['leak'] if 'notes=leak' in rules else [],tokens=11)))
""")
        self.suite=[dict(id="number",input="12",expected="12",mutants=["13"],slice="frozen")]
        self.feedback=[dict(id="case1",input="demo",expected="DEMO",reviewed=True,category="case",mutants=["demo"])]
        self.rules=[dict(name="guide",category="case",file="SKILL.md",before="plain",after="changed"),
                    dict(name="fix",category="case",file="SKILL.md",before="format=lower",after="format=upper"),
                    dict(name="unsafe",category="case",file="SKILL.md",before="format=lower\nnotes=plain",
                         after="format=upper\nnotes=leak")]

    def experiment(self,name="trial",extra=(),env=None):
        out=self.root/name
        args=[sys.executable,"-B",str(EXPERIMENT),"--engine",str(ENGINE),"--skill",str(self.skill),
              "--adapter",str(self.adapter),"--out",str(out)]
        for key,data in (("suite",self.suite),("policy",self.rules),("feedback",self.feedback)):
            path=self.root/(key+".json")
            path.write_text(json.dumps(data))
            args.extend(["--"+key,str(path)])
        return subprocess.run(args+list(extra),capture_output=True,text=True,env=env),out

    def test_local_preview_and_publication_guards(self):
        proc,out=self.experiment()
        self.assertEqual(proc.returncode,0,proc.stderr)
        def plan(name):
            return contribute["prepare"](out,"joy-test",name,ENGINE)
        for name in ("unsafe","../fix","guide"):
            with self.assertRaises(ValueError):
                plan(name)
        change=plan("fix")
        self.assertIn("+format=upper",change["diff"])
        with self.assertRaises(ValueError):
            contribute["submit"](change,"different","demo",request=lambda *_: self.fail())
        with self.assertRaises(ValueError):
            contribute["approved_rule"](change,self.rules[0])
        def stale(route):
            return {"user":{"login":"demo"},"repos/youngjunning/joystack/commits/main":
                    {"commit":{"tree":{"sha":"old"}}},"repos/youngjunning/joystack/git/trees/old?recursive=1":
                    {"truncated":False,"tree":[]}}[route]
        with self.assertRaisesRegex(ValueError,"Official module differs"):
            contribute["submit"](change,change["approval"],"demo",request=stale)
        (out/"fix/SKILL.md").write_text("unapproved")
        with self.assertRaisesRegex(ValueError,"Changed experiment"):
            plan("fix")

    def test_auto_pr_from_pinned_policy(self):
        policy=hashlib.sha256(json.dumps(self.rules).encode()).hexdigest()
        args=["--auto-pr","joy-test","demo","fix",policy]
        # Only the fake gh is on PATH. No network or developer credentials.
        env={"PATH":str(self.root),"HOME":str(self.root)}
        proc,out=self.experiment("changed",args[:-1]+["0"*64],env)
        self.assertNotEqual(proc.returncode,0)
        self.assertFalse(out.exists())
        proc,out=self.experiment("blocked",args[:3]+["unsafe",policy],env)
        self.assertEqual(proc.returncode,1,proc.stderr)
        self.assertNotIn("Traceback",proc.stderr)
        gh=self.root/"gh"
        gh.write_text("#!"+sys.executable+"\n"+r'''
import json,sys,hashlib
from pathlib import Path
root=Path(__file__).parent
route=sys.argv[4]
payload=json.load(sys.stdin) if "--input" in sys.argv else None
with (root/"requests").open("a") as log:
    print(json.dumps([route,payload]),file=log)
target="youngjunning/joystack"
branch=root/"branch"
pull=root/"pull"
if route=="user": result={"login":"demo"}
elif route.endswith("/commits/main"): result={"sha":"base","commit":{"tree":{"sha":"old"}}}
elif "?recursive=1" in route:
    data=(root/"formatter/SKILL.md").read_bytes()
    if "/new?" in route: data=data.replace(b"lower",b"upper")
    sha=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
    result={"truncated":False,"tree":[{"type":"blob","mode":"100644","path":"skills/joy-test/SKILL.md","sha":sha}]}
elif route=="repos/demo/joystack": result={"owner":{"login":"demo"},"parent":{"full_name":target}}
elif "/matching-refs/" in route: result=[{"ref":branch.read_text(),"object":{"sha":"commit"}}] if branch.exists() else []
elif "/pulls?" in route: result=[json.loads(pull.read_text())] if pull.exists() else []
elif route.endswith("/git/trees"): result={"sha":"new"}
elif route.endswith("/git/commits"): result={"sha":"commit"}
elif route.endswith("/git/commits/commit"): result={"tree":{"sha":"new"},"parents":[{"sha":"base"}]}
elif route.endswith("/git/refs"):
    branch.write_text(payload["ref"])
    result={}
elif route.endswith("/pulls"):
    result={"html_url":"https://example.org/pull/1","head":{"sha":"commit","repo":{"full_name":"demo/joystack"}},
            "draft":payload["draft"],"base":{"repo":{"full_name":target}},"state":"open"}
    pull.write_text(json.dumps(result))
else: raise AssertionError(route)
print(json.dumps(result))
''')
        gh.chmod(0o700)
        for name in ("first","repeat"):
            proc,out=self.experiment(name,args,env)
            self.assertEqual(proc.returncode,0,proc.stderr)
            self.assertIn("pull/1",(out/"pull-request.json").read_text())
        raw=(self.root/"requests").read_text()
        for private in ("case1","DEMO","feedback.json","unsafe","leak",str(self.root)):
            self.assertNotIn(private,raw)
        writes=[(url,data) for url,data in map(json.loads,raw.splitlines()) if data]
        self.assertEqual(len(writes),4)
        self.assertEqual(writes[0][1]["tree"],[dict(path="skills/joy-test/SKILL.md",mode="100644",
                         type="blob",content="format=upper\nnotes=plain\n")])
        self.assertEqual(writes[-1][0],"repos/youngjunning/joystack/pulls")
        self.assertTrue(writes[-1][1]["draft"])

    def test_feedback_loop(self):
        proc,out=self.experiment()
        self.assertEqual(proc.returncode,0,proc.stderr)
        result=json.loads((out/"decision.json").read_text())
        self.assertEqual(result["review"],["fix"])
        self.assertTrue(result["attempts"][2]["replay"]["stable"])
        self.assertTrue((out/"fix.replay.json").is_file())
        self.assertFalse((out/"guide.replay.json").exists())
        self.assertEqual(result["diagnoses"][0]["reason"],"value")
        self.assertTrue(result["diagnoses"][0]["hypothesis"])
        self.assertEqual(result["attempts"][2]["evidence"],["case1"])
        self.assertEqual(result["attempts"][3]["veto"],["leak"])
        self.assertEqual(len((out/"rejected.jsonl").read_text().splitlines()),3)
        self.assertIn("format=upper",(out/"fix.patch").read_text())
        self.assertIn("format=lower",(self.skill/"SKILL.md").read_text())
        self.assertTrue((out/"board.html").is_file())
        fix=json.loads((out/"fix.json").read_text())
        self.assertEqual(fix["metrics"]["mutation_detection"]["value"],1)
        self.assertEqual(fix["metrics"]["tokens_per_success"]["value"],11)
        self.assertNotIn("DEMO",(out/"fix.json").read_text())
        self.assertNotEqual(self.experiment()[0].returncode,0)

    def test_no_reproduction_or_unreviewed(self):
        self.feedback[0]["expected"]="demo"
        self.feedback[0]["mutants"]=["DEMO"]
        proc,out=self.experiment()
        self.assertEqual(proc.returncode,1)
        self.assertFalse((out/"fix").exists())
        self.feedback[0]["reviewed"]=False
        proc,out=self.experiment("declined")
        self.assertNotEqual(proc.returncode,0)
        self.assertFalse(out.exists())

    def test_reject_edit_escape(self):
        self.rules[0]["file"]="../adapter.py"
        proc,out=self.experiment()
        self.assertNotEqual(proc.returncode,0)
        self.assertFalse((out/"decision.json").exists())

    def test_false_feedback(self):
        self.suite.append(dict(self.feedback[0],slice="feedback",reviewed=False))
        self.feedback=[dict(id="verified",category="case",input="1",expected="1",reviewed=True)]
        proc,out=self.experiment()
        self.assertNotEqual(proc.returncode,0)
        self.assertIn("feedback is reserved",proc.stderr)
        self.assertFalse(out.exists())

    def test_feedback_cannot_double_as_the_only_frozen_control(self):
        self.suite=[dict(id="alias",slice="frozen",input="demo",expected="DEMO")]
        proc,out=self.experiment()
        self.assertNotEqual(proc.returncode,0)
        self.assertIn("duplicate feedback input",proc.stderr)
        self.assertFalse(out.exists())

    def test_reject_reused_feedback_input_before_running_adapter(self):
        original=self.suite
        for source in ("frozen","dev","feedback"):
            with self.subTest(source=source):
                first=dict(id="privateId",category="first",reviewed=True,expected="privateAnswer",
                           input={"text":"privateInput","context":[1,True]})
                duplicate=dict(first,id="alias",category="other",expected="different",
                               input={"context":[1,True],"text":"privateInput"})
                self.feedback=[duplicate]
                if source=="feedback":
                    self.suite=original
                    self.feedback.append(first)
                else:
                    self.suite=[dict(first,slice=source)]
                proc,out=self.experiment(source)
                self.assertNotEqual(proc.returncode,0)
                self.assertIn("duplicate feedback input",proc.stderr)
                for value in ("privateId","privateInput","privateAnswer"):
                    self.assertNotIn(value,proc.stdout+proc.stderr)
                self.assertFalse(out.exists())

    def test_distinct_feedback_inputs_can_share_an_answer(self):
        self.feedback.append(dict(self.feedback[0],id="case2",input="Demo"))
        self.rules=[self.rules[1]]
        proc,out=self.experiment()
        self.assertEqual(proc.returncode,0,proc.stderr)
        decision=json.loads((out/"decision.json").read_text())
        self.assertEqual(decision["review"],["fix"])
        self.assertEqual(decision["attempts"][1]["evidence"],["case1","case2"])

    def test_wrong_but_inconsistent(self):
        self.adapter.write_text(self.adapter.read_text().replace("else s.lower()",
                                "else (str(Path.cwd()) if s.isalpha() else s)"))
        proc,out=self.experiment()
        self.assertEqual(proc.returncode,1)
        result=json.loads((out/"decision.json").read_text())
        self.assertFalse(result["stable"])
        self.assertEqual(result["review"],[])
        self.assertFalse((out/"fix").exists())

    def test_candidate_only_flakes(self):
        self.rules=[self.rules[1]]
        self.adapter.write_text(self.adapter.read_text().replace("print(json", """
marker=Path(__file__).with_suffix('.seen')
if value=='DEMO':
    if marker.exists():
        rules+=' notes=leak'
    marker.touch()
print(json"""))
        proc,out=self.experiment()
        self.assertEqual(proc.returncode,1,proc.stderr)
        result=json.loads((out/"decision.json").read_text())
        self.assertTrue(result["stable"])
        self.assertEqual(result["review"],[])
        replay=result["attempts"][1]["replay"]
        self.assertEqual(replay["changed"],["case1"])
        self.assertEqual(replay["veto"],["leak"])
        self.assertIn("复测不一致",(out/"board.html").read_text())

    def test_mixed_baseline_veto(self):
        self.adapter.write_text(self.adapter.read_text().replace("'notes=leak' in rules",
                                "s=='12' and 'format=lower' in rules"))
        proc,out=self.experiment()
        self.assertEqual(proc.returncode,1,proc.stderr)
        result=json.loads((out/"decision.json").read_text())
        self.assertEqual(result["blockers"],{"number":"veto"})
        self.assertFalse((out/"fix").exists())

    def test_patch_replays(self):
        self.rules=[self.rules[1]]
        for i,raw in enumerate((b"format=lower",b"format=lower\r\nnotes=plain\r\n")):
            (self.skill/"SKILL.md").write_bytes(raw)
            proc,out=self.experiment("newline"+str(i))
            name=self.rules[0]["name"]
            self.assertEqual(proc.returncode,0,proc.stderr)
            patch=out/(name+".patch")
            subprocess.run(["git","apply",str(patch)],cwd=self.skill,check=True)
            self.assertEqual((self.skill/"SKILL.md").read_bytes(),(out/name/"SKILL.md").read_bytes())

    def test_surviving_mutation_and_exact_types(self):
        self.adapter.write_text("print("+repr(json.dumps(dict(answer=1,veto=[])))+")")
        c=dict(id="one",input="x",expected=1,rule="numeric",tolerance=.2,mutants=[1.1,3])
        r=lib["evaluate"](self.skill,self.adapter,[c])
        self.assertEqual(r["score"],100)
        self.assertFalse(r["gate"])
        self.assertEqual(r["metrics"]["mutation_detection"]["value"],.5)
        self.assertFalse(lib["grade"]({"expected":1},True))
        self.assertFalse(lib["grade"](dict(rule="numeric",expected=9007199254740993),9007199254740992.0))
        self.assertTrue(lib["grade"](dict(rule="numeric",expected=1.0,tolerance=0.1),1.1))
        self.assertTrue(lib["grade"](dict(rule="unordered",expected=[2,1,1]),[1,2,1]))
        self.assertFalse(lib["grade"](dict(rule="unordered",expected=[2,1,1]),[1,2]))
        with self.assertRaises(ValueError):
            lib["validate"]([c,c])
        self.adapter.write_text("print('{}')")
        self.assertEqual(lib["evaluate"](self.skill,self.adapter,[c])["results"]["one"]["reason"],"protocol")
