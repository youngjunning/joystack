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

    def test_suggestions_on_clean_tree_and_after_confirmation(self):
        self.write(ADR, "See `src/app.py` and src/app.py.\n"
                        "[client](../../config/client%20a.yml#retry)\n"
                        "Keep `app.py` and `src/other.py`\n- Watch: `src/other.py`")
        for name in ("src/app.py", "config/client a.yml", "src/other.py"):
            self.write(name)
        self.freeze()
        report = self.scan()
        self.assertEqual(report["matches"], [])
        self.assertEqual(self.git("status", "--porcelain"), "")
        client, app = report["suggestions"]
        self.assertEqual(client["proposal"], "- Watch: `config/client a.yml`")
        self.assertEqual(client["evidence"], [{"line": 2, "kind": "link"}])
        self.assertEqual(app["path"], "src/app.py")
        self.assertEqual(app["evidence"], [{"line": 1, "kind": "path"},
                                           {"line": 3, "kind": "unique_filename"}])
        with (self.repo / ADR).open("a") as stream:
            stream.write("\n- Watch: `src/`\n" + client["proposal"])
        report = self.scan("--path", "src/app.py")
        self.assertEqual(report["suggestions"], [])
        self.assertTrue(any(m["kind"] == "watch" for m in report["matches"]))

    def test_no_guesses_or_obsolete_suggestions(self):
        self.write(ADR, "`lib.py` `deleted.py` `link.py` `local.py` `absent.py`\n"
                        "[url](https://example.org/src/a.py) [outside](../../../src/a.py)")
        for name in ("src/lib.py", "test/lib.py", "deleted.py", "src/a.py"):
            self.write(name)
        (self.repo / "link.py").symlink_to("src/a.py")
        self.freeze()
        (self.repo / "deleted.py").unlink()
        self.write("local.py")
        self.assertEqual(self.scan()["suggestions"], [])

    def test_explicit_relative_path_and_watch_explanation(self):
        self.write(ADR, "See `./app.py`\n- Watch: `src/a.yml` compare `src/client.py`")
        for name in ("src/a.yml", "src/app.py", "src/client.py"):
            self.write(name)
        self.freeze()
        self.assertEqual([s["path"] for s in self.scan()["suggestions"]], ["src/client.py"])

    def test_suggestions_respect_fixed_target(self):
        self.write(ADR, "`old.py`")
        self.write("old.py")
        base = self.freeze()
        self.write(ADR, "`new.py`")
        self.write("new.py")
        head = self.freeze()
        (self.repo / "new.py").unlink()
        self.write(ADR, "`old.py`")
        result = self.scan("--base", base, "--head", head)
        self.assertEqual([(s["path"], s["version"]) for s in result["suggestions"]], [("new.py", head)])

    def test_staged_and_historical_rename_chain(self):
        self.write(ADR, "Watch: `./old key` retry\nWatch: `old key` cost")
        self.write("old key", "unique value")
        base = self.freeze()
        self.git("mv", "old key", "新 key")
        before = self.git("status", "--porcelain")
        report = self.scan()
        self.assertEqual(self.git("status", "--porcelain"), before)
        item, = report["replacements"]
        self.assertEqual(item["lines"], [1, 2])
        self.assertEqual(item["proposal"], "- Watch: `新 key`")
        self.assertEqual(item["evidence"][0]["similarity"], 100)
        self.assertEqual(item["evidence"][0]["end"], "worktree")
        first = self.freeze()
        self.git("mv", "新 key", "final")
        last = self.freeze()
        self.write("extra")
        self.freeze()
        result, = self.scan()["replacements"]
        self.assertEqual(result["path"], "final")
        self.assertEqual([s["end"] for s in result["evidence"]], [first, last])
        self.write("old key", "restored")
        self.assertFalse(self.scan()["replacements"])
        fixed, = self.scan("--base", base, "--head", first)["replacements"]
        self.assertEqual(fixed["path"], "新 key")
        self.assertFalse(self.scan("--base", last, "--head", "HEAD")["replacements"])

    def test_history_does_not_jump_to_reused_intermediate_name(self):
        self.write(ADR, "Watch: `a`\nWatch: `x`")
        self.write("a", "first")
        self.write("x", "second")
        self.freeze()
        self.git("mv", "a", "b")
        self.git("mv", "x", "y")
        self.freeze()
        self.git("mv", "b", "c")
        self.git("rm", "y")
        self.freeze()
        self.write("b", "unrelated")
        self.write("y", "also unrelated")
        self.freeze()
        self.git("mv", "b", "d")
        self.freeze()
        result = self.scan()
        self.assertEqual([(s["old"], s["path"]) for s in result["replacements"]], [("a", "c")])
        self.assertEqual([g["path"] for g in result["gaps"]], ["x"])

    def test_rename_with_edits_and_directory_coverage(self):
        self.write(ADR, "Watch: `client`\nWatch: `src/`")
        self.write("client", "original line\n" * 20)
        base = self.freeze()
        self.git("mv", "client", "temp")
        self.write("src/client", "original line\n" * 20 + "change\n")
        (self.repo / "temp").unlink()
        head = self.freeze()
        item, = self.scan("--base", base, "--head", head)["replacements"]
        self.assertTrue(item["covered"])
        self.assertIsNone(item["proposal"])
        self.assertLess(item["evidence"][0]["similarity"], 100)

    def test_delete_copy_and_ambiguous_rename_do_not_guess(self):
        self.write(ADR, "Watch: `gone`\nWatch: `kept`\nWatch: `ambiguous`")
        for path in ("gone", "kept", "ambiguous"):
            self.write(path, path)
        self.freeze()
        self.git("rm", "gone", "ambiguous")
        self.write("copy", "kept")
        self.write("a", "ambiguous")
        self.write("b", "ambiguous")
        self.freeze()
        self.write("unrelated", "gone")
        self.freeze()
        report = self.scan()
        self.assertEqual(report["replacements"], [])
        self.assertEqual({g["path"] for g in report["gaps"]}, {"gone", "ambiguous"})

    def seed_directory(self):
        self.write(ADR, "Watch: `old/` scope")
        self.write("old/a", "first")
        self.write("old/sub/b", "second")
        self.write("older/a", "outside")
        return self.freeze()

    def test_directory_staged_history_and_fixed_range(self):
        base = self.seed_directory()
        self.git("mv", "old", "新 name")
        staged, = self.scan()["replacements"]
        self.assertEqual(staged["proposal"], "- Watch: `新 name/`")
        self.assertEqual(staged["moved"], 2)
        first = self.freeze()
        self.git("mv", "新 name", "final")
        self.write("final/extra")
        last = self.freeze()
        item, = self.scan()["replacements"]
        self.assertEqual(item["path"], "final/")
        self.assertEqual(item["extra_files"], 1)
        self.assertEqual([e["end"] for e in item["evidence"]], [first, last])
        self.assertEqual([f["old"] for f in item["evidence"][0]["files"]], ["old/a", "old/sub/b"])
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.write("old/restore")
        self.assertFalse(self.scan()["replacements"])
        fixed, = self.scan("--base", base, "--head", first)["replacements"]
        self.assertEqual(fixed["path"], "新 name/")

    def test_directory_split_partial_and_deletion(self):
        self.seed_directory()
        self.git("mv", "old/sub", "elsewhere")
        partial, = self.scan()["splits"]
        self.assertEqual(partial["retained"], ["old/a"])
        self.assertTrue(partial["keep_original"])
        self.assertEqual(partial["groups"][0]["proposals"], ["- Watch: `elsewhere/b`"])
        self.git("mv", "old", "new")
        split, = self.scan()["splits"]
        self.assertEqual([g["directory"] for g in split["groups"]], ["elsewhere/", "new/"])
        self.assertFalse(split["keep_original"])
        self.git("rm", "-rf", "elsewhere")
        report = self.scan()
        self.assertEqual(report["splits"][0]["unpaired"], ["old/sub/b"])
        self.assertFalse(report["replacements"])
        self.assertIn("unconfirmed_directory_move", [g["reason"] for g in report["gaps"]])

    def test_split_group_evidence_coverage_and_history(self):
        self.write(ADR, "Watch: `old/` inputs\nWatch: `shared/c`")
        for key in "abcdef":
            self.write("old/" + key, "unique " + key)
        self.write("shared/other")
        base = self.freeze()
        (self.repo / "专用 dir").mkdir()
        for key in "abcd":
            self.git("mv", "old/" + key, ("专用 dir/" if key in "ab" else "shared/") + key)
        self.git("rm", "old/e")
        head = self.freeze()
        report, = self.scan()["splits"]
        self.assertEqual(report["retained"], ["old/f"])
        self.assertEqual(report["unpaired"], ["old/e"])
        shared, dedicated = report["groups"]
        self.assertEqual(shared["extra_files"], 1)
        self.assertEqual(shared["proposals"], ["- Watch: `shared/d`"])
        self.assertEqual(dedicated["proposals"], ["- Watch: `专用 dir/`"])
        self.assertEqual(dedicated["files"][0]["evidence"][0]["end"], head)
        self.assertEqual(report["total"], sum(g["moved"] for g in report["groups"]) + 2)
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.git("mv", "shared/d", "shared/renamed")
        current, = self.scan()["splits"]
        self.assertEqual(current["groups"][0]["proposals"], ["- Watch: `shared/renamed`"])
        fixed, = self.scan("--base", base, "--head", head)["splits"]
        self.assertEqual(fixed["groups"], report["groups"])

    def test_split_preserves_nested_paths_moved_to_repository_root(self):
        self.seed_directory()
        self.write("old/third", "third")
        base = self.freeze()
        self.git("mv", "old/a", "a")
        self.git("mv", "old/sub", "sub")
        self.git("mv", "old/third", "third")
        self.assertFalse(self.scan()["splits"])
        (self.repo / "other").mkdir()
        self.git("mv", "third", "other/third")
        head = self.freeze()
        split, = self.scan("--base", base, "--head", head)["splits"]
        root, other = split["groups"]
        self.assertEqual(root["directory"], "./")
        self.assertEqual(root["proposals"], ["- Watch: `a`", "- Watch: `sub/b`"])
        self.assertEqual(other["directory"], "other/")

    def test_split_timeline_links_multiple_batches_and_watch_scopes(self):
        self.write(ADR, "Watch: `old/` inputs")
        for key in "abcd":
            self.write("old/" + key, "unique " + key)
        base = self.freeze()
        (self.repo / "alpha").mkdir()
        (self.repo / "beta").mkdir()
        self.git("mv", "old/a", "alpha/a")
        self.git("mv", "old/b", "beta/b")
        first = self.freeze()
        self.git("mv", "alpha/a", "alpha/final-a")
        self.git("mv", "old/c", "alpha/c")
        head = self.freeze()

        report = self.scan("--base", base, "--head", head)
        self.assertEqual(len(report["timelines"]), 1)
        timeline = report["timelines"][0]
        self.assertEqual([entry["commit"] for entry in timeline["entries"]], [first, head])
        first_entry, second_entry = timeline["entries"]
        self.assertEqual([(item["old"], item["new"]) for item in first_entry["moved"]],
                         [("old/a", "alpha/a"), ("old/b", "beta/b")])
        self.assertEqual(first_entry["watch_before"], ["old/"])
        self.assertEqual(first_entry["watch_after"], ["alpha/a", "beta/b", "old/"])
        self.assertEqual([(item["old"], item["new"]) for item in second_entry["moved"]],
                         [("old/a", "alpha/final-a"), ("old/c", "alpha/c")])
        self.assertEqual(second_entry["scope_changes"]["added"], ["alpha/"])
        self.assertEqual(timeline["final_scope"], ["alpha/", "beta/b", "old/"])
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_split_timeline_keeps_unpaired_files_in_scope(self):
        self.write(ADR, "Watch: `old/`")
        self.write("old/a", "unique a")
        self.write("old/b", "unique b")
        base = self.freeze()
        (self.repo / "new").mkdir()
        self.git("mv", "old/a", "new/a")
        self.git("rm", "old/b")
        head = self.freeze()
        timeline, = self.scan("--base", base, "--head", head)["timelines"]
        entry, = timeline["entries"]
        self.assertEqual(entry["unpaired"], ["old/b"])
        self.assertEqual(entry["watch_after"], ["new/a", "old/"])

    def test_split_ambiguous_files_and_root_destination(self):
        self.seed_directory()
        self.write("old/duplicate", "same")
        self.freeze()
        self.git("mv", "old/a", "a")
        self.git("mv", "old/sub", "lib")
        self.git("rm", "old/duplicate")
        self.write("lib/x", "same")
        self.write("lib/y", "same")
        self.freeze()
        item, = self.scan()["splits"]
        self.assertEqual(item["unpaired"], ["old/duplicate"])
        self.assertEqual(item["groups"][0]["proposals"], ["- Watch: `a`"])
        self.assertEqual(item["groups"][1]["proposals"], ["- Watch: `lib/b`"])

    def test_directory_history_skips_unrelated_deletions(self):
        self.seed_directory()
        self.git("mv", "old", "new")
        self.freeze()
        self.write("new/temporary", "unrelated")
        self.freeze()
        self.git("rm", "new/temporary")
        self.freeze()
        item, = self.scan()["replacements"]
        self.assertEqual((item["path"], item["extra_files"]), ("new/", 0))
        self.git("mv", "new", "final")
        self.freeze()
        item, = self.scan()["replacements"]
        self.assertEqual([step["new"] for step in item["evidence"]], ["new/", "final/"])

    def test_directory_staged_move_after_earlier_deletion(self):
        self.seed_directory()
        self.write("old/obsolete", "obsolete")
        self.freeze()
        self.git("rm", "old/obsolete")
        self.freeze()
        self.git("mv", "old", "current")
        item, = self.scan()["replacements"]
        self.assertEqual(item["path"], "current/")

    def test_directory_reused_after_deletion_and_ambiguous_files(self):
        self.seed_directory()
        self.git("mv", "old", "new")
        self.freeze()
        self.git("rm", "-r", "new")
        self.freeze()
        self.write("new/a", "different")
        self.write("new/sub/b", "also different")
        self.freeze()
        self.assertFalse(self.scan()["replacements"])
        self.write("old/a", "duplicate")
        self.write("old/b", "duplicate")
        self.freeze()
        self.git("mv", "old", "another")
        self.assertFalse(self.scan()["replacements"])

    def test_directory_existing_parent_watch_and_single_file(self):
        self.seed_directory()
        self.write(ADR, "Watch: `old/`\nWatch: `older/`\nWatch: `dest/`")
        (self.repo / "dest").mkdir()
        self.git("mv", "old", "dest/new")
        self.git("mv", "older", "single")
        item, = self.scan()["replacements"]
        self.assertTrue(item["covered"])
        self.assertIsNone(item["proposal"])
        self.assertEqual(item["path"], "dest/new/")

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
