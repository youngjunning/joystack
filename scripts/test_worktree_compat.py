"""Exercise the installed CLI paths without touching the user's registry."""
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest


SKILLS = Path(__file__).resolve().parents[1] / "skills" / "engineering"


class InstalledWorktreeTests(unittest.TestCase):
    def test_status_refuses_incomplete_and_future_spotlight_schema_without_changing_it(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as tmp:
            root = Path(tmp).resolve()
            env = {**os.environ, "JOYSTACK_HOME": str(root)}
            index = root / "state/worktrees.sqlite3"
            index.parent.mkdir()
            with sqlite3.connect(index) as db:
                db.executescript("""
                    CREATE TABLE ledger(version); INSERT INTO ledger VALUES (1);
                    CREATE TABLE ledger_meta(key, value);
                    INSERT INTO ledger_meta VALUES ('schema_version', '999');
                """)
            for create, error in [(False, "incomplete Spotlight"), (True, "unsupported Spotlight")]:
                if create:
                    with sqlite3.connect(index) as db:
                        db.execute("CREATE TABLE captures(id)")
                before = index.read_bytes()
                result = subprocess.run([sys.executable, SKILLS / "joy-stack/scripts/ledger.py",
                                         "status", "--json"], env=env, capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(error, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertEqual(index.read_bytes(), before)

    def test_shared_core_old_paths_and_independent_mounts(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd() if os.getenv("JOYSTACK_WORKSPACE") else None) as tmp:
            root = Path(tmp).resolve()
            env = {**os.environ, "JOYSTACK_HOME": str(root / "data"), "CODEX_HOME": str(root / "codex")}
            env.pop("JOYSTACK_WORKTREE_SKILL_DIR", None)
            env.pop("JOYSTACK_CORE_SKILL_DIR", None)
            def install(name, dest):
                return shutil.copytree(SKILLS / name, dest, ignore=shutil.ignore_patterns("__pycache__"))
            def run(skill, script, *args):
                return subprocess.run([sys.executable, str(skill / "scripts" / script), *args],
                                      cwd=root, env=env, capture_output=True, text=True)

            owner = install("joy-worktree", root / "joy-worktree")
            missing_core = run(owner, "worktrees.py", "init")
            self.assertNotEqual(missing_core.returncode, 0)
            self.assertIn("JOYSTACK_CORE_SKILL_DIR", missing_core.stderr)
            core = install("joy-stack", root / "joy-stack")
            empty = run(core, "ledger.py", "status", "--json")
            self.assertEqual(empty.returncode, 0, empty.stderr)
            self.assertEqual(json.loads(empty.stdout)["storage"], "uninitialized")
            self.assertFalse((root / "data").exists())
            first = run(owner, "worktrees.py", "init")
            self.assertEqual(first.returncode, 0, first.stderr)
            legacy = install("joy-git", root / "joy-git")
            second = run(legacy, "worktrees.py", "init")
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(json.loads(first.stdout), json.loads(second.stdout))
            owner = owner.rename(root / "separate-mount")
            missing = run(legacy, "worktree_web.py", "--help")
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn("JOYSTACK_WORKTREE_SKILL_DIR", missing.stderr)
            env["JOYSTACK_WORKTREE_SKILL_DIR"] = str(owner)
            core = core.rename(root / "separate-core")
            status = run(core, "ledger.py", "status", "--json")
            self.assertEqual(status.returncode, 0, status.stderr)
            self.assertEqual(json.loads(status.stdout)["storage"], "sqlite")
            self.assertEqual(json.loads(status.stdout)["index"], json.loads(first.stdout)["index"])
            routed = run(core, "ledger.py", "worktrees", "init")
            self.assertEqual(routed.returncode, 0, routed.stderr)
            self.assertEqual(json.loads(routed.stdout), json.loads(first.stdout))
            env["JOYSTACK_CORE_SKILL_DIR"] = str(core)
            self.assertEqual(run(legacy, "worktree_web.py", "--help").returncode, 0)
            explicit = run(legacy, "worktrees.py", "init")
            self.assertEqual(explicit.returncode, 0, explicit.stderr)
            self.assertEqual(json.loads(first.stdout), json.loads(explicit.stdout))
