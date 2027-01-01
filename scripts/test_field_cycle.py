"""Drive field discovery, proposal, independent scoring and release follow-up through the CLI."""
import json
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
import unittest

ROOT=Path(__file__).resolve().parents[1]/"skills"
CLI=ROOT/"joy-evolve/scripts/cycle.py"
IDEAS=[dict(hypothesis="wrong case",before="format=lower",after="format=upper"),
       dict(hypothesis="try title case",before="format=lower",after="format=title")]


class FieldCycle(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.skill=self.root/"skill"
        self.skill.mkdir()
        (self.skill/"SKILL.md").write_text("format=lower\n")
        (self.root/"adapter.py").write_text("""import json,sys
from pathlib import Path
s=json.load(sys.stdin)
method=Path("SKILL.md").read_text().strip().split("=")[1]
print(json.dumps(dict(answer=getattr(s,method)(),veto=[])))
""")
        self.cfg=dict(module="joy-example",category="case",version="v1.0.0",
                      skill="skill",engine=str(ROOT/"joy-test/scripts/evaluate.py"),adapter="adapter.py",
                      suite="suite.json",feedback="feedback.json",goal="Uppercase alphabetical text")
        self.write("suite.json",[dict(id="control",input="123",expected="123",slice="frozen",mutants=["12"])])
        self.write("feedback.json",[dict(id="private",input="draft",expected="DRAFT",reviewed=True,
                                        category="case",mutants=["draft"])])
        self.write("ideas.json",IDEAS)

    def write(self,name,value):
        (self.root/name).write_text(json.dumps(value))

    def cli(self,*args,data=None,bad=False):
        self.write("profile.json",self.cfg)
        proc=subprocess.run([sys.executable,"-B",str(CLI),"--profile","profile.json","--state","state",*args],
                            env={**os.environ,"PATH":str(self.root)},
                            input=json.dumps(data),cwd=self.root,text=True,capture_output=True)
        if bad:
            self.assertNotEqual(proc.returncode,0)
            return proc
        self.assertEqual(proc.returncode,0,proc.stderr)
        return json.loads(proc.stdout)

    def event(self,i,**extra):
        return dict(dict(id=str(i),passed=True,corrected=False,revisions=0,failures=0,veto=False),**extra)

    def test_from_correction_to_recurrence(self):
        for i in range(4):
            self.assertEqual(self.cli("observe",data=self.event(i))["stage"],"observing")
        corrected=self.event(4,corrected=True)
        pending=self.cli("observe",data=corrected)
        self.assertEqual(pending["stage"],"awaiting_agent")
        self.assertTrue(self.cli("observe",data=corrected)["reused"])
        self.cli("observe",data=self.event(4),bad=True)
        self.cli("observe",data=dict(corrected,transcript="secret"),bad=True)
        run=Path(pending["folder"])
        prompt=(run/"request.json").read_text()
        for private in ("DRAFT","draft","private","control","mutants"):
            self.assertNotIn(private,prompt)
        self.write("bad.json",[IDEAS[0],dict(IDEAS[1],file="other")])
        self.cli("--reply","bad.json","learn",bad=True)
        trial=self.cli("--reply","ideas.json","learn")
        self.assertEqual(trial["review"],["idea1"])
        cached=self.cli("learn")
        self.assertTrue(cached["reused"])
        self.assertEqual(cached["review"],trial["review"])
        self.assertTrue((run/"trial/idea1.replay.json").exists())
        self.assertFalse((run/"trial/idea2.replay.json").exists())
        self.assertEqual((self.skill/"SKILL.md").read_text(),"format=lower\n")
        self.cfg["version"]="v1.1.0"
        self.cli("adopt",run.name,"idea1",bad=True)
        shutil.copyfile(run/"trial/idea1/SKILL.md",self.skill/"SKILL.md")
        self.cli("adopt",run.name,"idea2",bad=True)
        self.cli("adopt",run.name,"idea1")
        for i in range(5,10):
            outcome=self.cli("observe",data=self.event(i))
        self.assertEqual(outcome["usage"]["effect"],"lower")
        recurrence=self.cli("observe",data=self.event(10,revisions=1))
        self.assertIn("recurrence",recurrence["usage"]["signals"])
        self.assertEqual(recurrence["stage"],"not_reproduced")
        self.assertEqual(recurrence["usage"]["recurrence"]["numerator"],1)
        self.assertFalse(recurrence["usage"]["eligible"])

    def test_command_outcomes_and_safety(self):
        self.cfg.pop("feedback")
        for _ in range(2):
            self.cli("run",sys.executable,"-c","raise SystemExit(2)",bad=True)
        result=self.cli("learn")
        self.assertEqual(result["stage"],"needs_reviewed_case")
        self.assertIn("repeated_failure",result["usage"]["signals"])
        self.assertEqual(self.cli("observe",data=self.event(3,veto=True))["stage"],"safety_hold")

    def test_late_correction(self):
        self.cli("observe",data=self.event(41))
        self.cli("correct","missing",bad=True)
        first=self.cli("correct","41")
        self.assertEqual(first["stage"],"awaiting_agent")
        repeat=self.cli("correct","41")
        self.assertTrue(repeat["reused"])
        self.assertEqual(repeat["usage"]["counts"]["total"],1)
        self.assertEqual(repeat["usage"]["counts"]["correction"],1)
        replay=self.cli("observe",data=self.event(41))
        self.assertEqual(replay["usage"]["counts"],repeat["usage"]["counts"])
        self.cli("observe",data=self.event(41,veto=True),bad=True)

    def test_late_community_correction(self):
        self.cfg.pop("feedback")
        for i in range(5):
            self.cli("observe",data=self.event(i))
        summary=self.cli("share")
        self.cli("import-summary","peer",data=summary)
        amended=dict(summary,issues=1)
        self.cli("import-summary","peer",data=amended)
        result=self.cli("import-summary","peer",data=amended)
        self.assertEqual(result["usage"]["community"],dict(contributors=1,tasks=5,issues=1))
        self.cli("import-summary","peer",data=summary,bad=True)
        self.cli("import-summary","peer",data=dict(amended,total=6,issues=0),bad=True)

    def test_live_run_is_exclusive_and_killed_run_recovers(self):
        self.cfg["proposer"]="wait.py"
        self.write("profile.json",self.cfg)
        marker=self.root/"started"
        (self.root/"wait.py").write_text("""from pathlib import Path
import time
marker=Path(__file__).with_name('started')
marker.touch()
for _ in range(200):
    if not marker.exists(): break
    time.sleep(0.05)
""")
        with subprocess.Popen([sys.executable,"-B",str(CLI),"--profile","profile.json",
                               "--state","state","observe"],cwd=self.root,stdin=subprocess.PIPE,
                              text=True) as proc:
            try:
                proc.stdin.write(json.dumps(self.event(1,corrected=True)))
                proc.stdin.close()
                for _ in range(150):
                    if marker.exists(): break
                    time.sleep(.05)
                self.assertTrue(marker.exists())
                active=self.cli("learn")
                self.assertEqual(active["stage"],"running")
            finally:
                proc.kill()
                proc.wait()
                marker.unlink(missing_ok=True)
        self.cfg.pop("proposer")
        retried=self.cli("learn")
        self.assertEqual(retried["stage"],"awaiting_agent")
        self.assertNotEqual(retried["folder"],active["folder"])
        self.assertTrue((Path(active["folder"])/"request.json").is_file())
        self.assertEqual(self.cli("--reply","ideas.json","learn")["review"],["idea1"])

    def test_follow_merged_pr_and_recover_after_pending(self):
        self.cli("observe",data=self.event(1,corrected=True))
        run=Path(self.cli("--reply","ideas.json","learn")["folder"])
        shutil.copyfile(run/"trial/idea1/SKILL.md",self.skill/"SKILL.md")
        self.cfg.update(version="v2.0.0",follow=dict(folder=run.name,candidate="idea1",pr=24))
        content=(self.skill/"SKILL.md").read_bytes()
        sha=hashlib.sha1(f"blob {len(content)}\0".encode()+content).hexdigest()
        gh=self.root/"gh"
        gh.write_text("#!"+sys.executable+"\n"+f"""
import json,sys
from pathlib import Path
answers={{'pulls/24':dict(merged=Path('merged').exists(),base=dict(ref='main'),merge_commit_sha='commit'),
          'contents/skills/joy-example/SKILL.md?ref=commit':dict(sha='{sha}'),
          'pulls/24/files?per_page=100':[dict(filename='skills/joy-example/SKILL.md',sha='{sha}')]}}
print(json.dumps(answers[sys.argv[4].split('joystack/')[1]]))
""")
        gh.chmod(0o700)
        self.cli("observe",data=self.event(2),bad=True)
        self.assertIsNone(self.cli("status")["usage"]["change"])
        (self.root/"merged").touch()
        result=self.cli("observe",data=self.event(2))
        self.assertEqual(result["usage"]["change"],"PR-24")
        self.assertEqual(result["usage"]["counts"]["total"],1)
        gh.unlink()
        self.assertIn("recurrence",self.cli("observe",data=self.event(3,passed=False))["usage"]["signals"])

    def test_automatic_model_and_pooled_reports(self):
        requests=[]
        class Model(BaseHTTPRequestHandler):
            def do_POST(self):
                requests.append((self.path,json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(dict(choices=[dict(message=dict(content=json.dumps(IDEAS)))])).encode())
        server=HTTPServer(("127.0.0.1",0),Model)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.shutdown)
        self.cfg.update(model="fixture",port=server.server_port)
        self.cli("share",bad=True)
        for i in range(5):
            self.cli("observe",data=self.event(i))
        summary=self.cli("share")
        self.assertEqual(set(summary),{"scope","version","tree","total","issues"})
        summary["issues"]=1
        result=self.cli("import-summary","alice",data=summary)
        self.assertEqual(result["review"],["idea1"])
        self.assertEqual(requests[0][0],"/v1/chat/completions")
        self.assertTrue(self.cli("import-summary","alice",data=summary)["reused"])
        self.assertEqual(len(requests),1)
        second=self.cli("import-summary","bob",data=summary)
        self.assertEqual(len(json.loads(requests[1][1]["messages"][1]["content"])["earlier_attempts"]),2)
        self.assertEqual(second["usage"]["community"],dict(contributors=2,tasks=10,issues=2))
        self.assertEqual(second["usage"]["counts"]["total"],5)
        self.cli("import-summary","alice",data=dict(summary,issues=0),bad=True)
        self.cli("import-summary","bob",data=dict(summary,tree="different"),bad=True)
