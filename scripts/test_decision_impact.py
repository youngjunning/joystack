import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


CLI = Path(__file__).resolve().parents[1] / "skills/joy-stack/scripts/decision_impact.py"
ADR = "docs/adr/0001-cache.md"


class DecisionImpact(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.org")
        self.git("config", "commit.gpgsign", "false")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def write(self, name, content="initial"):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def freeze(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "snapshot")
        return self.git("rev-parse", "HEAD")

    def scan(self, *args, error=False):
        result = subprocess.run([sys.executable, CLI, "--repo", self.repo, *args],
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 2 if error else 0, result.stderr)
        if not error:
            return json.loads(result.stdout)

    def test_planned_then_staged_unstaged_untracked_paths(self):
        self.write(ADR, "# Cache\n- Watch: `src/client.py` caller\n- Watch: `config/` retries\n")
        self.write("src/client.py")
        self.write(".gitignore", "config/private\n")
        self.freeze()
        self.assertEqual(self.scan()["matches"], [])
        planned = self.scan("--path", "./src/client.py")["matches"]
        self.assertEqual(planned, [dict(record=ADR, version="worktree", line=2, premise="src/client.py",
                                        kind="watch", path="src/client.py", sources=["planned"])])
        self.write("src/client.py", "staged")
        self.git("add", "src/client.py")
        self.write("src/client.py", "initial")
        for name in ("config/子目录/key a", "config/private", "config2/key", "src/client.py.bak"):
            self.write(name)
        before = self.git("status", "--porcelain")
        report = self.scan()
        self.assertEqual(self.git("status", "--porcelain"), before)
        self.assertEqual(report["gaps"], [])
        self.assertEqual([(m["path"], m["sources"]) for m in report["matches"]],
                         [("src/client.py", ["staged", "unstaged"]), ("config/子目录/key a", ["untracked"])])

    def test_rename_and_deleted_record_in_exact_range(self):
        self.write(ADR, "- Watch: `old name`\n")
        self.write("old name")
        before = self.freeze()
        self.git("mv", "old name", "new name")
        self.git("rm", "-q", ADR)
        self.write("docs/adr/0002.md", "Use `new name`")
        after = self.freeze()
        self.write("docs/adr/0002.md", "dirty")
        report = self.scan("--base", before, "--head", after)
        self.assertEqual({(m["path"], m["version"]) for m in report["matches"]},
                         {("old name", before), ("new name", after)})
        self.assertEqual(report["gaps"][0]["reason"], "no_explicit_watch")
        self.assertEqual(self.scan("--base", before)["counts"]["unstaged"], 1)

    def test_local_rewrites_cannot_hide_old_watch(self):
        self.write(ADR, "- Watch: `a`")
        original = self.freeze()
        self.write(ADR, "- Watch: `b`")
        self.git("add", ADR)
        self.write(ADR, "- Watch: `c`")
        for path in "abc":
            self.write(path)
        self.assertEqual({(m["path"], m["version"]) for m in self.scan()["matches"]},
                         {("a", original), ("b", "index"), ("c", "worktree")})

    def test_nonstandard_directory_legacy_records_and_gaps(self):
        self.write("decisions/policy.md", "See src/retry.py.\n- Watch: `../secret`")
        self.write("src/retry.py")
        self.write("secret", "private value")
        (self.repo / "decisions/link.md").symlink_to(self.repo / "secret")
        (self.repo / "decisions/bad.md").write_bytes(b"\xff")
        self.assertEqual(self.scan()["records"], 0)
        report = self.scan("--adr", "decisions", "--adr", "docs/adr")
        self.assertEqual(report["matches"][0]["kind"], "mention")
        self.assertNotIn("private value", str(report))
        self.assertEqual({g["reason"] for g in report["gaps"]},
                         {"no_explicit_watch", "not_regular_file", "invalid_watch", "not_utf8"})

    def test_conflicting_records_link_back_to_each_index_stage(self):
        self.write(ADR, "Watch: `common`\n")
        self.freeze()
        self.git("branch", "other")
        self.write(ADR, "Watch: `ours`\n")
        ours = self.freeze()
        self.git("checkout", "-q", "other")
        self.write(ADR, "Watch: `theirs`\n")
        self.freeze()
        self.git("checkout", "-q", "--detach", ours)
        conflict = subprocess.run(["git", "merge", "other"], cwd=self.repo, capture_output=True)
        self.assertEqual(conflict.returncode, 1)
        report = self.scan("--path", "common", "--path", "ours", "--path", "theirs")
        versions = {m["version"]: m["path"] for m in report["matches"]
                    if m["version"].startswith("index")}
        self.assertEqual(versions, {"index:1": "common", "index:2": "ours", "index:3": "theirs"})
        for version, path in versions.items():
            self.assertEqual(self.git("show", f":{version[-1]}:{ADR}"), f"Watch: `{path}`")

    def test_sparse_checkout_reads_omitted_record_from_index(self):
        self.write(ADR, "Watch: `src/`")
        self.write("src/client.py")
        self.freeze()
        self.git("sparse-checkout", "init", "--cone")
        self.git("sparse-checkout", "set", "src")
        self.assertFalse((self.repo / ADR).exists())
        self.write("src/client.py", "changed")
        report = self.scan()
        self.assertEqual([m["version"] for m in report["matches"]], ["index"])
        self.assertFalse((self.repo / ADR).exists())

    def test_unborn_repo_and_invalid_baselines(self):
        self.write(ADR, "- Watch: `spec/`")
        self.git("add", ADR)
        self.assertEqual(self.scan("--path", "spec/input")["matches"][0]["kind"], "watch")
        self.freeze()
        for args in (("--head", "HEAD"), ("--base", "no-such-ref"), ("--base", "--all"),
                     ("--adr", "../"), ("--path", "/tmp/outside")):
            with self.subTest(args=args):
                self.scan(*args, error=True)

    def test_custom_roots_and_distinct_versions_for_deleted_decisions(self):
        self.write("design/a.md", "Watch: `config/` inputs")
        self.write(ADR, "Watch: `config/client.yml`")
        self.write("config/client.yml")
        before = self.freeze()
        self.git("rm", "-q", "design/a.md")
        self.write("config/client.yml", "changed")
        self.freeze()
        self.write(ADR, "Watch: `unrelated`")
        self.write("unrelated")
        report = self.scan("--base", before, "--adr", "docs/adr", "--adr", "design")
        self.assertEqual({m["path"] for m in report["matches"]}, {"config/client.yml", "unrelated"})
        self.assertEqual({m["version"] for m in report["matches"]}, {"index", "worktree", before})
        self.assertEqual(report["records"], 2)
