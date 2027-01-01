import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().with_name("release_version.py")


class ReleaseVersionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = temp.name
        self.git("init", "--initial-branch=main")
        self.git("config", "user.name", "Release Test")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "commit.gpgsign", "false")
        self.commit("Initial history")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, title, body=None):
        args = ["commit", "--allow-empty", "-m", title]
        if body:
            args += ["-m", body]
        self.git(*args)

    def run_plan(self, *args):
        return subprocess.run([sys.executable, SCRIPT, *args], cwd=self.repo, capture_output=True, text=True)

    def assert_plan(self, tag, previous="", already_tagged=False):
        result = self.run_plan()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(dict(line.split("=", 1) for line in result.stdout.splitlines()), {
            "tag": tag, "previous_tag": previous, "already_tagged": str(already_tagged).lower(),
        })

    def test_first_release_ignores_prerelease_and_non_semver_tags(self):
        self.git("tag", "v5.0.0-rc.1")
        self.git("tag", "v08.0.0")
        self.commit("feat!: no previous release to break")
        self.assert_plan("v0.1.0")

    def test_plain_and_docs_only_commits_bump_patch(self):
        self.git("tag", "v0.1.0")
        self.commit("docs: reorganize readme")
        self.commit("Clarify examples")
        self.assert_plan("v0.1.1", "v0.1.0")

    def test_scoped_feature_beats_newer_fix(self):
        self.git("tag", "v0.1.9")
        self.commit("feat(stack): add a feature")
        self.commit("fix: correct a typo", "The text quotes feat: but is not a feature.")
        self.assert_plan("v0.2.0", "v0.1.9")

    def test_breaking_subject_takes_priority_over_features(self):
        self.git("tag", "v0.10.9")
        self.commit("refactor(stack)!: remove old flow")
        self.commit("feat: add migration guide")
        self.assert_plan("v1.0.0", "v0.10.9")

    def test_both_breaking_footer_spellings(self):
        self.git("tag", "v2.3.4")
        for footer in ("BREAKING CHANGE:", "BREAKING-CHANGE:"):
            with self.subTest(footer=footer):
                self.commit("fix: change interface", f"Explain the change.\n\n{footer} old interface removed")
                self.assert_plan("v3.0.0", "v2.3.4")
                self.git("reset", "--hard", "refs/tags/v2.3.4")

    def test_highest_tag_is_numeric_and_annotated_tag_at_head_is_idempotent(self):
        self.git("tag", "v0.9.9")
        self.commit("feat: add a feature")
        self.git("tag", "-a", "v0.10.0", "-m", "Release")
        self.assert_plan("v0.10.0", "v0.9.9", already_tagged=True)

    def test_notes_for_direct_push_include_only_current_range(self):
        self.commit("fix: already released")
        self.git("tag","v1.0.0")
        self.commit("fix: internal title","Release-Note: Retry safely.\nRelease-Note: Keep previous results.")
        self.commit("feat: preview changes")
        notes = subprocess.check_output(
            [sys.executable, SCRIPT.with_name("release_notes.py"), "v1.0.0", "HEAD"],
            cwd=self.repo, text=True)
        self.assertNotIn("already released", notes)
        self.assertNotIn("internal title", notes)
        self.assertIn("- Retry safely.\n- Keep previous results.", notes)
        self.assertIn("### 新增功能\n\n- feat: preview changes", notes)

    def test_divergent_highest_stable_tag_fails_closed(self):
        self.git("tag", "v0.1.0")
        self.git("checkout", "-b", "other")
        self.commit("feat: other branch")
        self.git("tag", "v0.2.0")
        self.git("checkout", "main")
        self.commit("fix: main")
        result = self.run_plan()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Latest stable tag v0.2.0 is not an ancestor of HEAD", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_superseded_run_can_resume_only_latest_tagged_commit(self):
        initial = self.git("rev-parse", "HEAD")
        self.git("tag", "v0.1.0")
        self.commit("fix: already advanced")
        self.git("tag", "v0.1.1")
        self.commit("fix: currently at the tip")
        self.git("checkout", "--detach", "v0.1.1")
        result = self.run_plan("--resume-only")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("tag=v0.1.1\n", result.stdout)
        self.assertIn("already_tagged=true", result.stdout)
        self.git("checkout", "--detach", initial)
        result = self.run_plan("--resume-only")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith("tag=\n"))


if __name__ == "__main__":
    unittest.main()
