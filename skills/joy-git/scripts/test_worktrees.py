"""Integration tests use disposable native Git repositories, never user worktrees."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
import os
import sqlite3
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import worktrees


SCRIPT = Path(__file__).with_name("worktrees.py")


class WorktreeTests(unittest.TestCase):
    def setUp(self):
        boundary = os.environ.get("JOYSTACK_WORKSPACE")
        temporary_root = Path.cwd() if boundary else None
        if boundary and not Path.cwd().resolve().is_relative_to(Path(boundary).expanduser().resolve()):
            raise RuntimeError("Run restricted-platform tests from inside JOYSTACK_WORKSPACE")
        self.temporary = tempfile.TemporaryDirectory(prefix="joy-git-test-", dir=temporary_root)
        self.root = Path(self.temporary.name).resolve()
        self.repo = self.root / "repo"
        self.index = self.root / "state" / "index.sqlite3"
        self.env = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                    "GIT_TERMINAL_PROMPT": "0", "JOYSTACK_HOME": str(self.root / ".joystack"),
                    "CODEX_HOME": str(self.root / ".codex"),
                    "GIT_CEILING_DIRECTORIES": str(self.root)}
        for name in worktrees.GIT_PATH_OVERRIDES:
            self.env.pop(name, None)
        self.original_workspace = worktrees.WORKSPACE
        worktrees.WORKSPACE = None
        self.init_repo(self.repo)

    def tearDown(self):
        worktrees.WORKSPACE = self.original_workspace
        self.temporary.cleanup()

    def init_repo(self, path):
        path.mkdir(parents=True)
        self.run_git(path, "init", "-b", "main")
        self.run_git(path, "config", "user.name", "Test User")
        self.run_git(path, "config", "user.email", "test@example.com")
        self.run_git(path, "config", "commit.gpgsign", "false")
        (path / "file.txt").write_text("base\n")
        (path / ".gitignore").write_text("cache/\n")
        self.run_git(path, "add", "file.txt", ".gitignore")
        self.run_git(path, "commit", "-m", "initial")

    def run_git(self, path, *args):
        return subprocess.run(["git", "-C", str(path), *args], env=self.env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout.decode().strip()

    def cli(self, *args, ok=True, cwd=None):
        result = subprocess.run([sys.executable, str(SCRIPT), "--index", str(self.index), *map(str, args)],
                                cwd=cwd or self.repo, env=self.env, capture_output=True, text=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        return result

    def native(self, name="feature", path=None, detached=False):
        path = path or self.root / name
        args = ("--detach",) if detached else ("-b", name)
        self.run_git(self.repo, "worktree", "add", *args, str(path), "main")
        return path

    def register(self, path, target="main"):
        return self.cli("register", "--path", path, "--task", "Fix search",
                        "--reason", "Keep search changes isolated", "--session", "test-session",
                        "--target", target, "--cleanup-when", "adopted and no occupancy")

    def delivery_link(self, kind="change-request", identifier="CR-42", status="open",
                      observed_at="2026-12-11T08:00:00+00:00", provider="delivery-system"):
        return json.dumps({"provider": provider, "kind": kind, "id": identifier,
                           "url": f"https://delivery.example.test/{identifier}",
                           "status": status, "observed_at": observed_at})

    def rows(self, *extra):
        return self.cli("list", "--repo", self.repo, "--json", *extra)["worktrees"]

    def row(self, path):
        return next(row for row in self.rows() if row["path"] == str(path))

    def create_args(self, branch="task/search", **overrides):
        values = {"repo": str(self.repo), "root": str(self.root / "managed"), "branch": branch,
                  "task": "Fix search", "reason": "Keep search changes isolated",
                  "admission": "explicit-requirement",
                  "admission-evidence": "The test user explicitly requested a new worktree",
                  "root-reason": "Test fixture root",
                  "session": "test-session", "target": "main",
                  "cleanup-when": "adopted and no occupancy", **overrides}
        return ["create", *[item for key, value in values.items() for item in ("--" + key, value)]]

    def derived_create_args(self, admission="project-required-isolation", dispositions=(), **overrides):
        args = self.create_args(admission=admission,
                                **{"admission-evidence": "The project rule requires an isolated checkout",
                                   "in-place-blocker": "The current checkout is occupied by an incompatible active task",
                                   **overrides})
        alternatives = {
            "explicit-path-staging": (
                "The task and active work both modify the same inseparable repository paths",
                "Path or hunk staging cannot keep the two independently verifiable"),
            "current-checkout-task-branch": (
                "The current checkout contains an active task on its working branch",
                "Switching or branching here would disturb the active task state"),
            "patch-transfer": (
                "The active task has coupled staged and unstaged edits without a stable patch boundary",
                "Transferring a patch would omit or duplicate required task state"),
            "wait-for-current-checkout": (
                "The requested task must proceed before the active checkout can be released",
                "Waiting would miss the explicit delivery window for this task"),
        }
        for kind, (observed, failure_reason) in alternatives.items():
            alternative = json.dumps({"kind": kind, "observed": observed,
                                      "failure_reason": failure_reason})
            args.extend(("--in-place-alternative", alternative))
        for disposition in dispositions:
            args.extend(("--worktree-disposition", json.dumps(disposition)))
        return args

    def confirm_args(self, args, plan=None):
        plan = plan or self.cli(*args)
        return [*args, "--human-confirmed", "--confirmation-evidence",
                "The test user approved this worktree creation plan",
                "--expected-plan-id", plan["plan_id"]]

    def confirmed_create_args(self, branch="task/search", **overrides):
        return self.confirm_args(self.create_args(branch=branch, **overrides))

    def test_list_is_read_only_and_unknown_is_not_idle(self):
        path = self.native()
        before = (self.repo / ".git/index").read_bytes()
        row = self.row(path)
        self.assertEqual(row["state"], "unknown")
        self.assertIn("purpose-unknown", row["cleanup_blockers"])
        self.assertFalse(self.index.parent.exists())
        self.assertEqual(before, (self.repo / ".git/index").read_bytes())

    def test_default_inventory_discovers_grouped_managed_worktrees(self):
        managed = self.root / ".codex" / "worktrees"
        grouped = self.native(name="grouped", path=managed / ("repo-" + worktrees.repository(self.repo)["id"]) / "grouped-task")
        other = self.root / "other-repo"
        self.init_repo(other)
        other_path = managed / ("other-repo-" + worktrees.repository(other)["id"]) / "other-task"
        self.run_git(other, "worktree", "add", "-b", "other-task", str(other_path), "main")
        flat_repo = self.root / "flat-only-repo"
        self.init_repo(flat_repo)
        flat = self.root / ".joystack/worktrees/legacy-flat"
        self.run_git(flat_repo, "worktree", "add", "-b", "flat-task", str(flat), "main")
        legacy_grouped = self.native(name="legacy-grouped", path=self.root / ".joystack/worktrees" /
                                     ("repo-" + worktrees.repository(self.repo)["id"]) / "old-task")
        host_repo = self.root / "host-repo"
        self.init_repo(host_repo)
        host = managed / "host-session" / "checkout"
        self.run_git(host_repo, "worktree", "add", "--detach", str(host), "main")
        unresolved = self.root / ".joystack/worktrees/orphaned"
        unresolved.mkdir(parents=True)
        report = self.cli("list", "--json")
        paths = {row["path"] for row in report["worktrees"]}
        self.assertIn(str(grouped), paths)
        self.assertIn(str(other_path), paths)
        self.assertIn(str(host), paths)
        self.assertIn(str(legacy_grouped), paths)
        self.assertNotIn(str(flat), paths)
        self.assertEqual(len(report["repositories"]), 3)
        self.assertEqual(self.row(grouped)["state"], "unknown")
        self.assertIn(str(unresolved), report["unresolved_managed_paths"])
        self.assertEqual(report["coverage"], "known-repositories-plus-managed-root-and-current-if-git")
        self.assertFalse(self.index.exists())

    def test_scan_saves_observed_json_without_claiming_unknown_task(self):
        managed = self.root / ".codex" / "worktrees"
        path = self.native(name="scan-task", path=managed / ("repo-" + worktrees.repository(self.repo)["id"]) / "scan-task")
        report = self.cli("scan", "--json")
        snapshot = Path(report["snapshot_path"])
        saved = json.loads(snapshot.read_text())
        row = next(item for item in saved["worktrees"] if item["path"] == str(path))
        self.assertEqual(saved["version"], 1)
        self.assertEqual(row["state"], "unknown")
        self.assertIn("purpose-unknown", row["cleanup_blockers"])
        self.assertFalse(self.index.exists())
        self.assertEqual(snapshot.stat().st_mode & 0o777, 0o600)

    def test_create_plan_has_no_filesystem_or_git_side_effects(self):
        plan = self.cli(*self.create_args())
        self.assertFalse(plan["applied"])
        self.assertFalse(Path(plan["path"]).parent.exists())
        self.assertFalse(self.index.parent.exists())
        self.assertEqual(len(worktrees.worktrees(self.repo)), 1)
        self.assertIn("Fix-search", plan["path"])
        self.assertEqual(plan["reason"], "Keep search changes isolated")
        self.assertEqual(plan["admission"], "explicit-requirement")
        self.assertIn("explicitly requested", plan["admission_evidence"].lower())
        self.assertEqual(len(plan["inventory_snapshot"]), 1)
        self.assertTrue(plan["inventory_snapshot"][0]["primary"])
        self.assertEqual(plan["worktree_dispositions"], [])
        self.assertEqual(plan["in_place_alternatives"], [])
        self.assertEqual(plan["handback_preflight"]["primary_checkout"], str(self.repo))
        self.assertEqual(plan["handback_preflight"]["primary_target_relation"], "same")
        self.assertEqual(plan["handback_preflight"]["expected_route"],
                         "adopt-task-then-fast-forward-primary")
        self.assertEqual(Path(plan["path"]).parent.name,
                         "repo-" + worktrees.repository(self.repo)["id"])

    def test_create_apply_requires_explicit_human_confirmation(self):
        plan = self.cli(*self.create_args())
        self.assertTrue(plan["human_confirmation_required"])
        self.assertFalse(plan["human_confirmed"])
        self.assertRegex(plan["plan_id"], r"^[0-9a-f]{64}$")
        denied = self.cli(*self.create_args(), "--apply", ok=False)
        self.assertIn("human confirmation", denied.stderr)
        self.assertFalse(Path(plan["path"]).parent.exists())
        self.assertFalse(self.index.exists())

    def test_create_apply_rejects_unbound_or_changed_plan_before_write(self):
        args = self.create_args()
        plan = self.cli(*args)
        unbound = self.cli(*args, "--apply", "--human-confirmed", "--confirmation-evidence",
                           "Claimed approval without a preview receipt", ok=False)
        self.assertIn("expected-plan-id", unbound.stderr)
        changed = self.create_args(reason="A different isolation reason")
        denied = self.cli(*self.confirm_args(changed, plan), "--apply", ok=False)
        self.assertIn("plan changed", denied.stderr.lower())
        self.assertFalse(Path(plan["path"]).parent.exists())
        self.assertFalse(self.index.exists())
        self.assertEqual(len(worktrees.worktrees(self.repo)), 1)

    def test_create_apply_rejects_ref_drift_after_preview(self):
        args = self.create_args()
        plan = self.cli(*args)
        (self.repo / "file.txt").write_text("target moved\n")
        self.run_git(self.repo, "commit", "-am", "move target after preview")
        denied = self.cli(*self.confirm_args(args, plan), "--apply", ok=False)
        self.assertIn("plan changed", denied.stderr.lower())
        self.assertFalse(Path(plan["path"]).parent.exists())
        self.assertFalse(self.index.exists())
        self.assertEqual(len(worktrees.worktrees(self.repo)), 1)

    def test_create_apply_rejects_worktree_state_drift_after_preview(self):
        linked = self.native(name="existing-task")
        disposition = {"path": str(linked), "status": "not-reusable",
                       "observed": "The linked checkout belongs to another active task and branch"}
        args = self.derived_create_args(dispositions=(disposition,))
        plan = self.cli(*args)
        (linked / "new-local-state.txt").write_text("changed after review\n")
        denied = self.cli(*self.confirm_args(args, plan), "--apply", ok=False)
        self.assertIn("plan changed", denied.stderr.lower())
        self.assertFalse(Path(plan["path"]).parent.exists())

    def test_agent_plan_rejects_inventory_drift_after_preview(self):
        args = self.derived_create_args()
        plan = self.cli(*args)
        linked = self.native(name="later-task")
        disposition = json.dumps({
            "path": str(linked), "status": "not-reusable",
            "observed": "The later worktree belongs to another active task and branch",
        })
        changed = [*args, "--worktree-disposition", disposition]
        denied = self.cli(*self.confirm_args(changed, plan), "--apply", ok=False)
        self.assertIn("plan changed", denied.stderr.lower())
        self.assertFalse(Path(plan["path"]).parent.exists())
        self.assertFalse(self.index.exists())

    def test_agent_plan_rejects_admission_evidence_drift(self):
        args = self.derived_create_args()
        plan = self.cli(*args)
        index = args.index("--in-place-alternative")
        changed_alternative = json.loads(args[index + 1])
        changed_alternative["failure_reason"] = (
            "The active task changed and this branch operation would now overwrite its state")
        changed = list(args)
        changed[index + 1] = json.dumps(changed_alternative)
        denied = self.cli(*self.confirm_args(changed, plan), "--apply", ok=False)
        self.assertIn("plan changed", denied.stderr.lower())
        self.assertFalse(self.index.exists())

    def test_create_detects_parallel_base_and_stale_local_trunk(self):
        self.run_git(self.repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        self.run_git(self.repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
        self.run_git(self.repo, "checkout", "-b", "parallel")
        self.run_git(self.repo, "commit", "--allow-empty", "-m", "parallel change")
        for args in [dict(base="HEAD"), dict(target="parallel")]:
            self.assertIn("--base-reason", self.cli(*self.create_args(**args), ok=False).stderr)
        plan = self.cli(*self.create_args())
        self.assertEqual(plan["base_commit"], self.run_git(self.repo, "rev-parse", "origin/main"))
        alt = self.create_args(**{"base-reason": "Project requires the frozen maintenance branch"})
        approved = self.confirm_args(alt)
        self.run_git(self.repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        self.assertIn("--base-reason", self.cli(*self.create_args(), ok=False).stderr)
        self.assertIn("plan changed", self.cli(*approved, "--apply", ok=False).stderr)
        self.assertFalse((self.root / "managed").exists())

    def test_create_unverified_remote_requires_basis(self):
        self.run_git(self.repo, "remote", "add", "origin", str(self.repo))
        for dangling in (False, True):
            if dangling:
                self.run_git(self.repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/old")
            self.assertIn("--base-reason", self.cli(*self.create_args(), ok=False).stderr)
            plan = self.cli(*self.create_args(**{"base-reason": "Project specifies main"}))
            self.assertTrue(plan["default_unverified"])
            self.assertEqual(bool(plan["cached_default"]), dangling)

    def test_create_applies_and_registers_exact_base(self):
        plan = self.cli(*self.confirmed_create_args(), "--apply")
        path = Path(plan["path"])
        self.assertTrue(plan["applied"])
        self.assertEqual(self.run_git(path, "rev-parse", "HEAD"), plan["base_commit"])
        self.assertEqual(plan["record"]["base_commit"], plan["base_commit"])
        self.assertEqual(plan["record"]["source"], "joy-git")
        self.assertEqual(plan["record"]["reason"], "Keep search changes isolated")
        self.assertEqual(plan["record"]["admission"], "explicit-requirement")
        self.assertEqual(len(plan["record"]["inventory_snapshot"]), 1)
        self.assertEqual(plan["record"]["worktree_dispositions"], [])
        self.assertEqual(plan["record"]["in_place_alternatives"], [])
        self.assertEqual(plan["record"]["conflict_paths"], [])
        self.assertTrue(plan["record"]["human_confirmed"])
        self.assertIn("test user approved", plan["record"]["confirmation_evidence"].lower())
        self.assertEqual(plan["record"]["confirmed_plan_id"], plan["plan_id"])
        self.assertIsNotNone(plan["record"]["confirmed_at"])
        self.assertIsNotNone(plan["record"]["created_at"])
        self.assertEqual(self.row(path)["task"], "Fix search")
        self.assertEqual(self.row(path)["record"]["root_reason"], "Test fixture root")
        if os.name != "nt":
            self.assertEqual(self.index.stat().st_mode & 0o777, 0o600)

    def test_adoption_preserves_path_and_unknown_creation_time(self):
        path = self.native(path=self.root / "host-owned" / "odd-directory")
        before = self.run_git(path, "rev-parse", "HEAD")
        record = self.register(path)
        self.assertIsNone(record["created_at"])
        self.assertIsNone(record["base_commit"])
        self.assertEqual(record["source"], "adopted")
        self.assertEqual(record["reason"], "Keep search changes isolated")
        self.assertEqual(before, self.run_git(path, "rev-parse", "HEAD"))
        self.assertTrue(path.exists())

    def test_repeat_register_preserves_retention_and_state(self):
        path = self.native()
        old = self.register(path)
        self.cli("update", "--path", path, "--state", "verify", "--keep-reason", "device validation")
        new = self.register(path)
        self.assertEqual(new["id"], old["id"])
        self.assertEqual(new["state"], "verify")
        self.assertEqual(new["keep_reason"], "device validation")

    def test_delivery_links_follow_the_worktree_and_keep_latest_observation(self):
        path = self.native()
        record = self.cli("register", "--path", path, "--task", "Fix search",
                          "--reason", "Keep search changes isolated", "--session", "test-session",
                          "--target", "main", "--cleanup-when", "adopted and no occupancy",
                          "--delivery-link", self.delivery_link())
        self.assertEqual(record["delivery_links"][0]["status"], "open")
        mr = self.delivery_link("merge-request", "MR-9", "reviewing",
                                "2026-12-11T08:05:00+00:00", "code-host")
        updated_cr = self.delivery_link(status="approved", observed_at="2026-12-11T08:10:00+00:00")
        record = self.cli("update", "--path", path,
                          "--delivery-link", updated_cr, "--delivery-link", mr)
        self.assertEqual([(item["kind"], item["status"]) for item in record["delivery_links"]],
                         [("merge-request", "reviewing"), ("change-request", "approved")])
        self.assertEqual(self.row(path)["record"]["delivery_links"], record["delivery_links"])
        filtered = self.cli("list", "--repo", self.repo, "--search", "mr-9", "--state", "active", "--json")
        self.assertEqual([row["path"] for row in filtered["worktrees"]], [str(path)])
        self.assertEqual(filtered["filter"]["total"], 2)
        empty = self.cli("list", "--repo", self.repo, "--search", "mr-9", "--state", "done", "--json")
        self.assertEqual(empty["worktrees"], [])
        self.assertEqual(empty["filter"]["matched"], 0)

        stale = self.cli("update", "--path", path, "--delivery-link",
                         self.delivery_link(status="open", observed_at="2026-12-11T08:01:00+00:00"),
                         ok=False)
        self.assertIn("older than the recorded snapshot", stale.stderr)
        self.assertEqual(self.row(path)["record"]["delivery_links"], record["delivery_links"])

        removal = json.dumps({"provider": "code-host", "kind": "merge-request", "id": "MR-9",
                              "observed_at": "2026-12-11T08:05:00+00:00"})
        record = self.cli("update", "--path", path, "--remove-delivery-link", removal)
        self.assertEqual([item["id"] for item in record["delivery_links"]], ["CR-42"])

        stale_removal = json.dumps({"provider": "delivery-system", "kind": "change-request",
                                    "id": "CR-42", "observed_at": "2026-12-11T08:00:00+00:00"})
        denied = self.cli("update", "--path", path, "--remove-delivery-link", stale_removal, ok=False)
        self.assertIn("changed since the removal was reviewed", denied.stderr)
        self.assertEqual(self.row(path)["record"]["delivery_links"], record["delivery_links"])

    def test_delivery_link_validation_rejects_ambiguous_or_untrusted_status(self):
        path = self.native()
        self.register(path)
        invalid_cases = [
            json.dumps({"provider": "x", "kind": "issue", "id": "1", "url": "",
                        "status": "open", "observed_at": "2026-12-11T08:00:00+00:00"}),
            json.dumps({"provider": "x", "kind": "merge-request", "id": "1", "url": "file:///tmp/x",
                        "status": "open", "observed_at": "2026-12-11T08:00:00+00:00"}),
            json.dumps({"provider": "x", "kind": "merge-request", "id": "1", "url": "https:///path",
                        "status": "open", "observed_at": "2026-12-11T08:00:00+00:00"}),
            json.dumps({"provider": "x", "kind": "merge-request", "id": "1", "url": "http://?x",
                        "status": "open", "observed_at": "2026-12-11T08:00:00+00:00"}),
            json.dumps({"provider": "x", "kind": "merge-request", "id": "1",
                        "url": "https://user:secret@example.test/path",
                        "status": "open", "observed_at": "2026-12-11T08:00:00+00:00"}),
            json.dumps({"provider": "x", "kind": "merge-request", "id": "1", "url": "",
                        "status": "open", "observed_at": "2026-12-11T08:00:00"}),
        ]
        for value in invalid_cases:
            denied = self.cli("update", "--path", path, "--delivery-link", value, ok=False)
            self.assertRegex(denied.stderr, r"kind|HTTP|timezone")
        missing = json.dumps({"provider": "x", "kind": "merge-request", "id": "missing",
                              "observed_at": "2026-12-11T08:00:00+00:00"})
        denied = self.cli("update", "--path", path, "--remove-delivery-link", missing, ok=False)
        self.assertIn("unrecorded delivery link", denied.stderr)

    def test_create_plan_binds_delivery_links_before_human_confirmation(self):
        args = [*self.create_args(), "--delivery-link", self.delivery_link()]
        plan = self.cli(*args)
        self.assertEqual(plan["delivery_links"][0]["id"], "CR-42")
        changed = [*self.create_args(), "--delivery-link",
                   self.delivery_link(status="approved", observed_at="2026-12-11T08:10:00+00:00")]
        denied = self.cli(*self.confirm_args(changed, plan), "--apply", ok=False)
        self.assertIn("plan changed", denied.stderr.lower())
        self.assertFalse(self.index.exists())

    def test_adoption_can_record_reviewed_initial_state(self):
        path = self.native()
        stale = self.cli("register", "--path", path, "--task", "Verify release",
                         "--reason", "Keep validation isolated", "--session", "owlet-manual-test",
                         "--target", "main", "--cleanup-when", "After validation",
                         "--expected-head", "0" * 40, ok=False)
        self.assertIn("HEAD changed since", stale.stderr)
        self.assertFalse(self.index.exists())
        record = self.cli("register", "--path", path, "--task", "Verify release",
                          "--reason", "Keep validation isolated", "--session", "owlet-manual-test",
                          "--target", "main", "--cleanup-when", "After validation",
                          "--state", "verify", "--keep-reason", "Awaiting device review",
                          "--expected-head", self.run_git(path, "rev-parse", "HEAD"))
        self.assertEqual(record["state"], "verify")
        self.assertEqual(record["keep_reason"], "Awaiting device review")
        self.assertEqual(self.row(path)["reason"], "Keep validation isolated")

    def test_primary_and_subdirectory_cannot_be_registered(self):
        path = self.native()
        (path / "sub").mkdir()
        for wrong in (self.repo, path / "sub"):
            result = self.cli("register", "--path", wrong, "--task", "task",
                              "--reason", "Isolate task", "--session", "session",
                              "--target", "main", "--cleanup-when", "done", ok=False)
            self.assertIn("exact linked worktree", result.stderr)

    def test_empty_task_metadata_is_rejected(self):
        result = self.cli(*self.create_args(task="  "), "--apply", ok=False)
        self.assertIn("must not be empty", result.stderr)
        self.assertFalse(self.index.exists())

    def test_creation_reason_is_required_and_legacy_records_remain_readable(self):
        result = self.cli(*self.create_args(reason="  "), "--apply", ok=False)
        self.assertIn("--reason must not be empty", result.stderr)
        path = self.native()
        self.register(path)
        data = worktrees.load_index(self.index)
        del data["worktrees"][str(path)]["reason"]
        worktrees.save_index(self.index, data)
        row = self.row(path)
        self.assertIsNone(row["reason"])
        self.assertEqual(row["task"], "Fix search")

    def test_creation_requires_structured_admission_evidence(self):
        args = self.create_args()
        for flag in ("--admission", "--admission-evidence"):
            stripped = list(args)
            index = stripped.index(flag)
            del stripped[index:index + 2]
            result = self.cli(*stripped, ok=False)
            self.assertIn("required", result.stderr)
        derived = self.derived_create_args()
        for flag in ("--in-place-blocker", "--in-place-alternative"):
            stripped = list(derived)
            index = stripped.index(flag)
            del stripped[index:index + 2]
            result = self.cli(*stripped, ok=False)
            self.assertRegex(result.stderr, r"requires|concrete observed fact")
        self.assertFalse(self.index.exists())

    def test_agent_creation_requires_every_reuse_path_to_be_checked(self):
        args = self.derived_create_args()
        index = args.index("--in-place-alternative")
        del args[index:index + 2]
        denied = self.cli(*args, ok=False)
        self.assertIn("every reuse path", denied.stderr)
        self.assertIn("explicit-path-staging", denied.stderr)

    def test_in_place_alternatives_must_be_distinct(self):
        args = self.derived_create_args()
        index = args.index("--in-place-alternative")
        duplicate = args[index + 1]
        result = self.cli(*args, "--in-place-alternative", duplicate, ok=False)
        self.assertIn("kinds must be distinct", result.stderr)
        self.assertFalse(self.index.exists())

    def test_explicit_human_request_is_independent_from_technical_admission(self):
        plan = self.cli(*self.create_args())
        self.assertEqual(plan["admission"], "explicit-requirement")
        self.assertIsNone(plan["in_place_blocker"])
        self.assertEqual(plan["worktree_dispositions"], [])
        self.assertEqual(plan["in_place_alternatives"], [])
        denied = self.cli(*self.create_args(), "--in-place-blocker",
                          "A fabricated technical blocker should not be accepted here", ok=False)
        self.assertIn("do not invent technical blockers", denied.stderr)

    def test_project_isolation_requires_exact_non_reusable_worktree_dispositions(self):
        linked = self.native(name="existing-task")
        missing = self.cli(*self.derived_create_args(), ok=False)
        self.assertIn("cover every observed non-primary worktree exactly", missing.stderr)
        base = {"path": str(linked),
                "observed": "The linked checkout is assigned to another active task and branch"}
        reusable = self.cli(*self.derived_create_args(dispositions=({**base, "status": "reusable"},)),
                            ok=False)
        self.assertIn("existing worktree is reusable or unknown", reusable.stderr)
        unknown = self.cli(*self.derived_create_args(dispositions=({**base, "status": "unknown"},)),
                           ok=False)
        self.assertIn("existing worktree is reusable or unknown", unknown.stderr)
        plan = self.cli(*self.derived_create_args(
            dispositions=({**base, "status": "not-reusable"},)))
        self.assertEqual(plan["worktree_dispositions"][0]["path"], str(linked))

    def test_agent_admission_rejects_placeholder_evidence(self):
        denied = self.cli(*self.derived_create_args(**{"admission-evidence": "x"}), ok=False)
        self.assertIn("not a placeholder", denied.stderr)
        denied = self.cli(*self.derived_create_args(**{"in-place-blocker": "y"}), ok=False)
        self.assertIn("not a placeholder", denied.stderr)
        args = self.derived_create_args()
        index = args.index("--in-place-alternative")
        alternative = json.loads(args[index + 1])
        alternative["observed"] = "z"
        args[index + 1] = json.dumps(alternative)
        denied = self.cli(*args, ok=False)
        self.assertIn("not a placeholder", denied.stderr)

    def test_path_overlap_admission_names_exact_conflict_paths(self):
        missing = self.cli(*self.derived_create_args(admission="task-path-overlap"), ok=False)
        self.assertIn("requires at least one --conflict-path", missing.stderr)
        args = [*self.derived_create_args(admission="task-path-overlap"),
                "--conflict-path", "content/plan-handoffs.json"]
        unrelated = self.repo / "unrelated-draft.md"
        unrelated.write_text("Other task\n")
        denied = self.cli(*args, ok=False)
        self.assertIn("No observed uncommitted overlap", denied.stderr)
        conflict = self.repo / "content" / "plan-handoffs.json"
        conflict.parent.mkdir()
        conflict.write_text("{}\n")
        plan = self.cli(*args)
        self.assertEqual(plan["conflict_paths"], ["content/plan-handoffs.json"])
        conflict.unlink()
        denied = self.cli(*self.confirm_args(args, plan), "--apply", ok=False)
        self.assertIn("No observed uncommitted overlap", denied.stderr)
        self.assertFalse(Path(plan["path"]).exists())
        self.assertFalse(self.index.exists())
        misplaced = self.cli(*self.create_args(), "--conflict-path", "README.md", ok=False)
        self.assertIn("only valid with", misplaced.stderr)
        for unsafe in ("  ", "/tmp/outside", "../other-task.md", "."):
            rejected = self.cli(*self.derived_create_args(admission="task-path-overlap"),
                                "--conflict-path", unsafe, ok=False)
            self.assertIn("repository-relative", rejected.stderr)

    def test_existing_branch_is_rejected_during_preview(self):
        self.native("task/search")
        denied = self.cli(*self.create_args(), ok=False)
        self.assertIn("Branch already exists", denied.stderr)
        self.assertFalse(self.index.exists())

    def test_done_is_only_an_occupancy_review_candidate(self):
        path = self.native()
        self.register(path)
        self.cli("update", "--path", path, "--state", "done")
        result = self.cli("cleanup-plan", "--repo", self.repo, "--json")
        row = next(row for row in result["worktrees"] if row["path"] == str(path))
        self.assertEqual(row["cleanup"], "needs-occupancy-review")
        self.assertFalse(result["deletion_authorized"])
        self.assertTrue(path.exists())

    def test_close_previews_then_removes_only_completed_adopted_worktree(self):
        path = self.native()
        self.register(path)
        self.cli("update", "--path", path, "--state", "done")
        preview = self.cli("close", "--path", path)
        self.assertEqual(preview["cleanup"], "needs-occupancy-review")
        self.assertEqual(preview["task"], "Fix search")
        self.assertEqual(preview["session"], "test-session")
        self.assertFalse(preview["applied"])
        self.assertEqual(preview["head"], self.run_git(path, "rev-parse", "HEAD"))
        self.assertEqual(preview["target_commit"], self.run_git(self.repo, "rev-parse", "main"))
        self.assertTrue(path.exists())
        stale = self.cli("close", "--path", path, "--apply", "--sessions-clear",
                         "--expected-head", "0" * 40, ok=False)
        self.assertIn("changed since the reviewed", stale.stderr)
        self.assertTrue(path.exists())
        wrong_owner = self.cli("close", "--path", path, "--apply", "--sessions-clear",
                               "--expected-task", "Another task", ok=False)
        self.assertIn("changed since the reviewed", wrong_owner.stderr)
        self.assertTrue(path.exists())
        denied = self.cli("close", "--path", path, "--apply", ok=False)
        self.assertIn("--sessions-clear", denied.stderr)
        unreviewed = self.cli("close", "--path", path, "--apply", "--sessions-clear", ok=False)
        self.assertIn("requires --expected-head", unreviewed.stderr)
        with patch.object(worktrees, "occupied_cwd", return_value=False):
            result = self.cli("close", "--path", path, "--apply", "--sessions-clear",
                              "--external-ownership-confirmed",
                              "--expected-head", preview["head"],
                              "--expected-target-commit", preview["target_commit"],
                              "--expected-task", preview["task"], "--expected-session", preview["session"])
        self.assertTrue(result["applied"])
        self.assertTrue(result["branch_retained"])
        self.assertFalse(path.exists())
        self.assertNotIn(str(path), worktrees.load_index(self.index)["worktrees"])
        self.assertEqual(self.run_git(self.repo, "show-ref", "--verify", "refs/heads/feature") != "", True)

    def test_codex_managed_completion_does_not_require_local_handoff_and_cannot_be_closed(self):
        path = self.native(path=self.root / "host-owned" / "codex-chat")
        self.run_git(path, "commit", "--allow-empty", "-m", "Task result")
        self.cli("register", "--path", path, "--task", "Fix search",
                 "--reason", "Codex chat isolation", "--session", "codex-chat",
                 "--target", "main", "--cleanup-when", "Codex controls cleanup",
                 "--source", "codex-managed")
        self.cli("update", "--path", path, "--keep-reason", "Keep chat worktree")
        self.assertEqual(self.cli("show", "--path", path, "--json")["worktree"]["handback_action"],
                         "adopt-into-target")
        self.cli("update", "--path", path, "--target", "feature", "--state", "done")
        row = self.cli("show", "--path", path, "--json")["worktree"]
        self.assertEqual(row["state"], "done")
        self.assertEqual(row["handback_action"], "host-managed")
        self.assertIn("host-managed-lifecycle", row["cleanup_blockers"])
        self.assertNotIn("primary-checkout-missing-target", row["cleanup_blockers"])
        denied = self.cli("close", "--path", path, "--apply", "--sessions-clear",
                          "--external-ownership-confirmed", ok=False)
        self.assertIn("must be removed by Codex", denied.stderr)
        self.assertTrue(path.exists())

    def test_adopted_worktree_close_needs_ownership_confirmation(self):
        path = self.native()
        self.register(path)
        self.cli("update", "--path", path, "--state", "done")
        preview = self.cli("close", "--path", path)
        denied = self.cli("close", "--path", path, "--apply", "--sessions-clear",
                          "--expected-head", preview["head"],
                          "--expected-target-commit", preview["target_commit"],
                          "--expected-task", preview["task"], "--expected-session", preview["session"],
                          ok=False)
        self.assertIn("ownership is unknown", denied.stderr)
        self.assertTrue(path.exists())

    def test_close_rejects_retention_dirty_and_occupied_worktrees(self):
        path = self.native()
        self.register(path)
        self.cli("update", "--path", path, "--state", "done", "--keep-reason", "pending review")
        denied = self.cli("close", "--path", path, "--apply", "--sessions-clear", ok=False)
        self.assertIn("explicit-retention", denied.stderr)
        self.cli("update", "--path", path, "--keep-reason", "")
        (path / "unsaved.txt").write_text("keep")
        denied = self.cli("close", "--path", path, "--apply", "--sessions-clear", ok=False)
        self.assertIn("uncommitted-or-untracked", denied.stderr)
        (path / "unsaved.txt").unlink()
        preview = self.cli("close", "--path", path)
        with patch.object(worktrees, "occupied_cwd", return_value=True):
            args = worktrees.parser().parse_args(["--index", str(self.index), "close", "--path", str(path),
                                                  "--apply", "--sessions-clear", "--external-ownership-confirmed",
                                                  "--expected-head", preview["head"],
                                                  "--expected-target-commit", preview["target_commit"],
                                                  "--expected-task", preview["task"],
                                                  "--expected-session", preview["session"]])
            with self.assertRaisesRegex(worktrees.Error, "A process is using"):
                worktrees.closeout(args, self.index)
        self.assertTrue(path.exists())

    def test_clean_active_task_is_not_a_candidate(self):
        path = self.native()
        self.register(path)
        self.assertIn("task-not-done", self.row(path)["cleanup_blockers"])

    def test_pushed_task_branch_is_not_adoption_into_target(self):
        path = self.native()
        self.register(path)
        (path / "file.txt").write_text("feature\n")
        self.run_git(path, "commit", "-am", "feature")
        self.run_git(self.repo, "update-ref", "refs/remotes/origin/feature", self.run_git(path, "rev-parse", "HEAD"))
        denied = self.cli("update", "--path", path, "--state", "done", ok=False)
        self.assertIn("not adopted by the target", denied.stderr)
        self.cli("update", "--path", path, "--state", "merge")
        self.assertIn("head-not-in-target-history", self.row(path)["cleanup_blockers"])
        self.run_git(self.repo, "merge", "--ff-only", "feature")
        self.cli("update", "--path", path, "--state", "done")
        self.assertEqual(self.row(path)["cleanup"], "needs-occupancy-review")

    def test_done_requires_adopted_target_in_primary_checkout(self):
        path = self.native()
        self.run_git(self.repo, "update-ref", "refs/remotes/origin/main",
                     self.run_git(self.repo, "rev-parse", "main"))
        self.register(path, "refs/remotes/origin/main")
        (path / "file.txt").write_text("feature\n")
        self.run_git(path, "commit", "-am", "feature")
        head = self.run_git(path, "rev-parse", "HEAD")
        self.run_git(self.repo, "update-ref", "refs/remotes/origin/main", head)
        denied = self.cli("update", "--path", path, "--state", "done", ok=False)
        self.assertIn("keep state merge", denied.stderr)
        self.assertEqual(self.row(path)["state"], "active")
        self.assertIn("primary-checkout-missing-target", self.row(path)["cleanup_blockers"])
        self.run_git(self.repo, "remote", "add", "origin", str(self.repo))
        self.run_git(self.repo, "remote", "add", "other", str(self.repo))
        self.run_git(self.repo, "update-ref", "refs/remotes/other/main", head)
        self.run_git(self.repo, "branch", "--set-upstream-to=other/main", "main")
        self.assertEqual(self.cli("show", "--path", path, "--json")["worktree"]["handback_action"], "verify-primary-branch")
        self.run_git(self.repo, "branch", "--unset-upstream", "main")
        view = self.cli("show", "--path", path, "--json")["worktree"]
        self.assertEqual(view["handback_action"], "fast-forward-primary")
        self.run_git(view["primary_checkout"], "merge", "--ff-only", "--no-overwrite-ignore", view["target_commit"])
        record = self.cli("update", "--path", path, "--state", "done")
        self.assertEqual(record["state"], "done")

    def test_handoff_guides_adoption_then_primary_sync(self):
        path = self.native()
        self.run_git(self.repo, "remote", "add", "origin", str(self.repo))
        target = "refs/remotes/origin/main"
        self.run_git(self.repo, "update-ref", target, self.run_git(self.repo, "rev-parse", "HEAD"))
        self.run_git(self.repo, "branch", "--set-upstream-to=origin/main", "main")
        self.register(path, target)

        def show():
            return self.cli("show", "--path", path, "--json")["worktree"]

        (path / "file.txt").write_text("ready for handback\n")
        denied = self.cli("update", "--path", path, "--state", "done", ok=False)
        self.assertIn("unfinished changes", denied.stderr)
        self.assertEqual(show()["handback_action"], "blocked")
        self.run_git(path, "commit", "-am", "task")
        self.cli("update", "--path", path, "--state", "merge")
        self.assertEqual(show()["handback_action"], "adopt-into-target")
        adopted = self.run_git(path, "rev-parse", "HEAD")
        self.run_git(self.repo, "update-ref", target, adopted)
        self.run_git(self.repo, "checkout", "-b", "unrelated")
        self.run_git(self.repo, "branch", "--set-upstream-to=origin/main", "unrelated")
        self.assertEqual(show()["handback_action"], "verify-primary-branch")
        self.run_git(self.repo, "merge", "--ff-only", adopted)
        self.assertEqual(show()["handback_action"], "verify-primary-branch")
        self.cli("update", "--path", path, "--state", "done", ok=False)
        self.run_git(self.repo, "checkout", "main")
        self.run_git(self.repo, "commit", "--allow-empty", "-m", "local work")
        self.assertEqual(show()["handback_action"], "reconcile-primary")
        self.run_git(self.repo, "merge", "--no-edit", adopted)
        self.assertEqual(show()["handback_action"], "already-in-primary")
        self.assertEqual(self.cli("update", "--path", path, "--state", "done")["state"], "done")

    def test_done_rejects_primary_checkout_with_git_operation(self):
        path = self.native()
        self.register(path)
        gitdir = Path(self.run_git(self.repo, "rev-parse", "--absolute-git-dir"))
        (gitdir / "MERGE_HEAD").write_text(self.run_git(self.repo, "rev-parse", "HEAD") + "\n")
        denied = self.cli("update", "--path", path, "--state", "done", ok=False)
        self.assertIn("in-progress Git operation", denied.stderr)
        self.assertIn("primary-checkout-git-operation-in-progress", self.row(path)["cleanup_blockers"])

    def test_done_allows_unrelated_dirty_primary_checkout(self):
        path = self.native()
        self.register(path)
        (self.repo / "local-note.txt").write_text("unrelated local work\n")
        record = self.cli("update", "--path", path, "--state", "done")
        row = self.row(path)
        self.assertEqual(record["state"], "done")
        self.assertTrue(row["primary_dirty"])
        self.assertEqual(row["primary_dirty_paths"], ["local-note.txt"])
        self.assertNotIn("primary-checkout-dirty", row["cleanup_blockers"])
        self.assertEqual(row["cleanup"], "needs-occupancy-review")

    def test_handback_allows_unrelated_dirty_primary_and_blocks_overlap(self):
        (self.repo / "staged-note.txt").write_text("base staged note\n")
        (self.repo / "unstaged-note.txt").write_text("base unstaged note\n")
        self.run_git(self.repo, "add", "staged-note.txt", "unstaged-note.txt")
        self.run_git(self.repo, "commit", "-m", "add local note fixtures")
        path = self.native()
        self.run_git(self.repo, "remote", "add", "origin", str(self.repo))
        target = "refs/remotes/origin/main"
        self.run_git(self.repo, "update-ref", target, self.run_git(self.repo, "rev-parse", "HEAD"))
        self.run_git(self.repo, "branch", "--set-upstream-to=origin/main", "main")
        self.register(path, target)
        (path / "file.txt").write_text("task result\n")
        self.run_git(path, "commit", "-am", "task")
        task_head = self.run_git(path, "rev-parse", "HEAD")
        self.run_git(self.repo, "update-ref", target, task_head)
        (self.repo / "staged-note.txt").write_text("staged local work\n")
        self.run_git(self.repo, "add", "staged-note.txt")
        (self.repo / "unstaged-note.txt").write_text("unstaged local work\n")
        (self.repo / "local-note.txt").write_text("unrelated local work\n")
        view = self.cli("show", "--path", path, "--json")["worktree"]
        self.assertEqual(view["handback_action"], "fast-forward-primary")
        self.assertTrue(view["primary_handback_safe_with_local_changes"])
        self.assertEqual(view["primary_handback_overlap_paths"], [])
        self.assertEqual(view["primary_dirty_paths"],
                         ["local-note.txt", "staged-note.txt", "unstaged-note.txt"])
        self.run_git(self.repo, "merge", "--ff-only", "--no-overwrite-ignore", task_head)
        self.assertEqual((self.repo / "local-note.txt").read_text(), "unrelated local work\n")
        self.assertEqual((self.repo / "staged-note.txt").read_text(), "staged local work\n")
        self.assertEqual((self.repo / "unstaged-note.txt").read_text(), "unstaged local work\n")

        other = self.native(name="second-task")
        self.register(other, target)
        (other / "file.txt").write_text("second task\n")
        self.run_git(other, "commit", "-am", "second task")
        second_head = self.run_git(other, "rev-parse", "HEAD")
        self.run_git(self.repo, "update-ref", target, second_head)
        (self.repo / "file.txt").write_text("overlapping local work\n")
        blocked = self.cli("show", "--path", other, "--json")["worktree"]
        self.assertEqual(blocked["handback_action"], "blocked")
        self.assertIn("primary-checkout-handback-overlap", blocked["cleanup_blockers"])
        self.assertIn("file.txt", blocked["primary_handback_overlap_paths"])

    def test_handback_blocks_ignored_target_collision_without_scanning_all_ignored_files(self):
        path = self.native()
        self.run_git(self.repo, "remote", "add", "origin", str(self.repo))
        target = "refs/remotes/origin/main"
        self.run_git(self.repo, "update-ref", target, self.run_git(self.repo, "rev-parse", "HEAD"))
        self.run_git(self.repo, "branch", "--set-upstream-to=origin/main", "main")
        self.register(path, target)
        (path / "cache").mkdir()
        (path / "cache/result.txt").write_text("task result\n")
        self.run_git(path, "add", "-f", "cache/result.txt")
        self.run_git(path, "commit", "-m", "track formerly ignored task result")
        task_head = self.run_git(path, "rev-parse", "HEAD")
        self.run_git(self.repo, "update-ref", target, task_head)
        (self.repo / "cache").mkdir()
        (self.repo / "cache/result.txt").write_text("valuable local cache\n")
        view = self.cli("show", "--path", path, "--json")["worktree"]
        self.assertEqual(view["handback_action"], "blocked")
        self.assertEqual(view["primary_ignored_collision_paths"], ["cache/result.txt"])
        self.assertIn("cache/result.txt", view["primary_handback_overlap_paths"])

    def test_handback_does_not_treat_tracked_ignored_path_as_local_collision(self):
        (self.repo / "cache").mkdir()
        (self.repo / "cache/result.txt").write_text("tracked base\n")
        self.run_git(self.repo, "add", "-f", "cache/result.txt")
        self.run_git(self.repo, "commit", "-m", "track ignored fixture")
        path = self.native()
        self.run_git(self.repo, "remote", "add", "origin", str(self.repo))
        target = "refs/remotes/origin/main"
        self.run_git(self.repo, "update-ref", target, self.run_git(self.repo, "rev-parse", "HEAD"))
        self.run_git(self.repo, "branch", "--set-upstream-to=origin/main", "main")
        self.register(path, target)
        (path / "cache/result.txt").write_text("tracked task result\n")
        self.run_git(path, "commit", "-am", "update tracked ignored file")
        task_head = self.run_git(path, "rev-parse", "HEAD")
        self.run_git(self.repo, "update-ref", target, task_head)
        view = self.cli("show", "--path", path, "--json")["worktree"]
        self.assertEqual(view["primary_dirty_paths"], [])
        self.assertEqual(view["primary_ignored_collision_paths"], [])
        self.assertEqual(view["handback_action"], "fast-forward-primary")

    def test_uncommitted_untracked_and_ignored_files_block_candidates(self):
        path = self.native()
        self.register(path)
        self.cli("update", "--path", path, "--state", "done")
        (path / "file.txt").write_text("unsaved\n")
        (path / "untracked.txt").write_text("unsaved\n")
        (path / "cache").mkdir()
        (path / "cache/local-state").write_text("valuable\n")
        row = self.row(path)
        self.assertTrue(row["dirty"])
        self.assertTrue(row["ignored_files"])
        self.assertIn("uncommitted-or-untracked", row["cleanup_blockers"])
        self.assertIn("ignored-files-need-review", row["cleanup_blockers"])

    def test_locked_worktree_is_retained(self):
        path = self.native()
        self.register(path)
        self.run_git(self.repo, "worktree", "lock", "--reason", "external drive", str(path))
        self.cli("update", "--path", path, "--state", "done")
        self.assertIn("git-locked", self.row(path)["cleanup_blockers"])

    def test_in_progress_operation_is_retained(self):
        path = self.native()
        self.register(path)
        self.cli("update", "--path", path, "--state", "done")
        gitdir = Path(self.run_git(path, "rev-parse", "--absolute-git-dir"))
        (gitdir / "CHERRY_PICK_HEAD").write_text(self.run_git(path, "rev-parse", "HEAD") + "\n")
        row = self.row(path)
        self.assertIn("git-operation-in-progress", row["cleanup_blockers"])
        self.assertIn("CHERRY_PICK_HEAD", row["operations"])

    def test_old_record_only_requests_review(self):
        path = self.native()
        self.register(path)
        data = worktrees.load_index(self.index)
        data["worktrees"][str(path)]["updated_at"] = (datetime.now(timezone.utc) - timedelta(days=90)).isoformat()
        worktrees.save_index(self.index, data)
        row = self.row(path)
        self.assertTrue(row["review_due"])
        self.assertEqual(row["cleanup"], "blocked")
        self.assertTrue(path.exists())

    def test_explicit_retention_blocks_done(self):
        path = self.native()
        self.register(path)
        self.cli("update", "--path", path, "--state", "done", "--keep-reason", "keep validation environment")
        self.assertIn("explicit-retention", self.row(path)["cleanup_blockers"])
        self.cli("update", "--path", path, "--keep-reason", "")
        self.assertEqual(self.row(path)["cleanup"], "needs-occupancy-review")

    def test_detached_head_and_newline_paths_remain_exact(self):
        path = self.native(path=self.root / "space\n目录", detached=True)
        record = self.register(path)
        self.assertIsNone(record["branch"])
        row = self.row(path)
        self.assertEqual(row["path"], str(path))
        self.assertTrue(row["detached"])

    def test_branch_change_does_not_inherit_cleanup_permission(self):
        path = self.native()
        self.register(path)
        self.cli("update", "--path", path, "--state", "done")
        self.run_git(path, "checkout", "-b", "another-task")
        self.assertIn("branch-changed", self.row(path)["cleanup_blockers"])
        self.cli("update", "--path", path, "--state", "done", ok=False)
        record = self.register(path)
        self.assertEqual(record["state"], "active")

    def test_missing_target_blocks_cleanup(self):
        path = self.native()
        self.run_git(self.repo, "tag", "adoption-target")
        self.register(path, "adoption-target")
        self.cli("update", "--path", path, "--state", "done")
        self.run_git(self.repo, "tag", "-d", "adoption-target")
        self.assertIn("inspection-failed", self.row(path)["cleanup_blockers"])

    def test_squash_is_conservatively_blocked(self):
        path = self.native()
        self.register(path)
        (path / "file.txt").write_text("feature\n")
        self.run_git(path, "commit", "-am", "feature")
        self.run_git(self.repo, "merge", "--squash", "feature")
        self.run_git(self.repo, "commit", "-m", "squashed feature")
        denied = self.cli("update", "--path", path, "--state", "done", ok=False)
        self.assertIn("not adopted by the target", denied.stderr)
        self.assertIn("head-not-in-target-history", self.row(path)["cleanup_blockers"])
        result_commit = self.run_git(self.repo, "rev-parse", "HEAD")
        record = self.cli("update", "--path", path, "--state", "done",
                          "--adopted-commit", result_commit,
                          "--adoption-evidence", "PR 123 squash result commit")
        self.assertEqual(record["adopted_commit"], result_commit)
        self.assertEqual(record["state"], "done")
        row = self.row(path)
        self.assertEqual(row["adoption_source"], result_commit)
        self.assertNotIn("head-not-in-target-history", row["cleanup_blockers"])
        self.assertEqual(row["cleanup"], "needs-occupancy-review")

        self.run_git(path, "commit", "--allow-empty", "-m", "next task increment")
        self.assertIn("head-not-in-target-history", self.row(path)["cleanup_blockers"])
        self.assertEqual(self.cli("show", "--path", path, "--json")["worktree"]["handback_action"], "adopt-into-target")
        self.cli("update", "--path", path, "--state", "done", ok=False)

    def test_adoption_mapping_requires_commit_and_evidence_together(self):
        path = self.native()
        self.register(path)
        denied = self.cli("update", "--path", path, "--state", "done",
                          "--adopted-commit", self.run_git(self.repo, "rev-parse", "HEAD"), ok=False)
        self.assertIn("must be provided together", denied.stderr)

    def test_forget_requires_both_native_removal_and_path_disappearance(self):
        path = self.native(name="ledger-branch", path=self.root / "linked")
        self.register(path)
        self.cli("forget", "--path", path, ok=False)
        self.run_git(self.repo, "worktree", "remove", str(path))
        row = self.row(path)
        self.assertIn("not-registered-in-git", row["cleanup_blockers"])
        self.assertEqual(self.rows("--search", "LEDGER-BRANCH"), [row])
        result = self.cli("forget", "--path", path)
        self.assertFalse(result["worktree_deleted"])
        self.assertFalse(worktrees.load_index(self.index)["worktrees"])

    def test_missing_but_git_registered_path_is_not_forgotten(self):
        path = self.native()
        self.register(path)
        moved = self.root / "manually-moved"
        path.rename(moved)
        self.assertIn("missing-or-prunable", self.row(path)["cleanup_blockers"])
        self.cli("forget", "--path", path, ok=False)
        self.assertTrue(moved.exists())

    def test_forget_after_repository_move_and_native_removal(self):
        path = self.native()
        entry = self.register(path)
        self.run_git(self.repo, "worktree", "remove", str(path))
        data = worktrees.load_index(self.index)
        data["repositories"][entry["repository_id"]]["common_dir"] = str(self.root / "moved-repository" / ".git")
        worktrees.save_index(self.index, data)
        denied = self.cli("forget", "--path", path, ok=False)
        self.assertIn("--replacement-repo", denied.stderr)
        result = self.cli("forget", "--path", path, "--replacement-repo", self.repo)
        self.assertTrue(result["old_common_dir_missing"])
        saved = worktrees.load_index(self.index)
        self.assertFalse(saved["worktrees"])
        self.assertNotIn(entry["repository_id"], saved["repositories"])

    def test_forget_after_repository_move_rejects_still_registered_path(self):
        path = self.native()
        entry = self.register(path)
        path.rename(self.root / "moved-worktree")
        data = worktrees.load_index(self.index)
        data["repositories"][entry["repository_id"]]["common_dir"] = str(self.root / "old-repository" / ".git")
        worktrees.save_index(self.index, data)
        denied = self.cli("forget", "--path", path, "--replacement-repo", self.repo, ok=False)
        self.assertIn("Git still registers it", denied.stderr)

    def test_corrupt_index_is_not_replaced(self):
        self.index.parent.mkdir()
        self.index.write_text("corrupt original")
        result = self.cli("list", "--repo", self.repo, "--json", ok=False)
        self.assertIn("preserve it", result.stderr)
        self.assertEqual(self.index.read_text(), "corrupt original")
        self.cli(*self.confirmed_create_args(), "--apply", ok=False)
        self.assertFalse((self.root / "managed").exists())

    def test_show_one_worktree_before_registration_and_after_removal(self):
        path = self.native()
        unknown = self.cli("show", "--path", path, "--json")
        self.assertFalse(unknown["deletion_authorized"])
        self.assertEqual(unknown["worktree"]["state"], "unknown")
        self.assertFalse(self.index.exists())
        self.register(path)
        self.cli("update", "--path", path, "--delivery-link", self.delivery_link())
        row = self.cli("show", "--path", path, "--json")["worktree"]
        self.assertEqual(row["record"]["delivery_links"][0]["id"], "CR-42")
        sub = path / "subdirectory"
        sub.mkdir()
        self.assertIn("exact path", self.cli("show", "--path", sub, ok=False).stderr)
        self.run_git(self.repo, "worktree", "remove", str(path))
        stale = self.cli("show", "--path", path, "--json")["worktree"]
        self.assertEqual(stale["record"], row["record"])
        self.assertEqual(stale["cleanup_blockers"], ["not-registered-in-git"])
        self.init_repo(path)
        reused = self.cli("show", "--path", path, "--json", ok=False)
        self.assertIn("different repository", reused.stderr)
        self.assertNotIn("Fix search", reused.stdout)

    def test_legacy_migration_preserves_records_links_and_retries(self):
        path = self.native()
        self.register(path)
        self.cli("update", "--path", path, "--delivery-link", self.delivery_link())
        expected = worktrees.load_index(self.index)
        source = self.index.with_name("worktrees.json")
        db = source.with_suffix(".sqlite3")
        original = json.dumps(expected).encode()
        source.write_bytes(original)
        self.index = source  # old --index and the new default select the same database
        self.assertEqual(self.row(path)["record"], expected["worktrees"][str(path)])
        self.assertFalse(db.exists())
        self.assertEqual(self.cli("init")["index"], str(db))
        self.assertEqual(worktrees.load_index(db), expected)
        self.assertEqual(Path(str(source) + ".pre-sqlite").read_bytes(), original)
        self.assertEqual(self.cli("init")["records"], 1)
        with sqlite3.connect(db) as sql:
            self.assertEqual(sql.execute("SELECT id,status FROM delivery_links").fetchall(), [("CR-42","open")])
            self.assertEqual(sql.execute("PRAGMA integrity_check").fetchone(), ("ok",))
        self.cli("update", "--path", path, "--state", "review")
        self.assertEqual(worktrees.load_index(db)["worktrees"][str(path)]["state"], "review")
        desktop = json.loads(source.read_bytes())
        self.assertEqual(desktop["version"], 1)
        self.assertEqual(desktop["worktrees"][str(path)]["state"], "review")
        self.assertNotIn("id", next(iter(desktop["repositories"].values())))
        alias = self.root / "ledger-alias"
        os.link(db, alias)
        for target in (source, db, alias, db.with_name(db.name.upper()), Path(str(source) + ".pre-sqlite")):
            self.cli("scan", "--repo", self.repo, "--output", target, ok=False)
        db.unlink()
        self.assertIn("missing", self.cli("init", ok=False).stderr)
        self.assertFalse(db.exists())

    def test_custom_json_index_migrates_in_place(self):
        self.index = self.root / "custom-ledger"
        source = json.dumps(worktrees.empty_index()).encode()
        self.index.write_bytes(source)
        self.cli("init")
        self.assertEqual(self.index.read_bytes()[:16], b"SQLite format 3\x00")
        self.assertEqual(Path(str(self.index) + ".pre-sqlite").read_bytes(), source)
        self.index.unlink()
        self.assertIn("missing", self.cli("init", ok=False).stderr)

    def test_default_migration_stops_before_conflicting_backup_and_fences_old_writers(self):
        self.index = self.root / "worktrees.sqlite3"
        legacy = self.index.with_suffix(".json")
        legacy.write_text(json.dumps(worktrees.empty_index()))
        backup = Path(str(legacy) + ".pre-sqlite")
        backup.write_text("different original")
        self.assertIn("backup", self.cli("init", ok=False).stderr)
        self.assertFalse(self.index.exists())
        legacy.unlink()
        backup.unlink()
        self.cli("init")
        self.assertNotEqual(json.loads(legacy.read_bytes())["version"], 1)

    def test_failed_command_does_not_freeze_legacy_ledger(self):
        self.index = self.root / "worktrees.sqlite3"
        legacy = self.index.with_suffix(".json")
        original = worktrees.empty_index()
        legacy.write_text(json.dumps(original))
        self.cli("update", "--path", self.root / "absent", "--state", "review", ok=False)
        self.assertFalse(self.index.exists())
        self.assertFalse(Path(str(legacy) + ".pre-sqlite").exists())
        repo = worktrees.repository(self.repo)
        original["repositories"][repo["id"]] = repo
        legacy.write_text(json.dumps(original))
        self.cli("init")
        self.assertEqual(worktrees.load_index(self.index), original)

    def test_writer_recovers_interrupted_sqlite_transaction(self):
        self.cli("init")
        script = """
import os, sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute("PRAGMA cache_size=2")
db.execute("BEGIN IMMEDIATE")
for i in range(64):
    db.execute("INSERT INTO repositories VALUES (?,?)", (str(i), 'x' * 8192))
os._exit(0)
"""
        subprocess.run([sys.executable, "-c", script, str(self.index)], check=True)
        self.assertTrue(Path(str(self.index) + "-journal").exists())
        self.assertEqual(self.cli("init")["records"], 0)
        self.assertEqual(worktrees.load_index(self.index), worktrees.empty_index())

    def test_same_named_repositories_have_distinct_destination_roots(self):
        other = self.root / "another" / "repo"
        self.init_repo(other)
        first = self.cli(*self.create_args())
        second = self.cli(*self.create_args(repo=str(other)))
        self.assertNotEqual(Path(first["path"]).parent, Path(second["path"]).parent)

    def test_project_local_root_requires_ignore_rule(self):
        result = self.cli(*self.create_args(root=str(self.repo / "worktrees")), ok=False)
        self.assertIn("must already be ignored", result.stderr)
        (self.repo / ".gitignore").write_text("cache/\nworktrees/\n")
        plan = self.cli(*self.create_args(root=str(self.repo / "worktrees")))
        self.assertFalse(plan["applied"])
        self.assertFalse((self.repo / "worktrees").exists())

    def test_default_root_is_grouped_and_override_requires_reason(self):
        args = self.create_args()
        root_index = args.index("--root")
        del args[root_index:root_index + 2]
        reason_index = args.index("--root-reason")
        del args[reason_index:reason_index + 2]
        plan = self.cli(*args)
        expected_root = self.root / ".codex" / "worktrees"
        self.assertTrue(Path(plan["path"]).is_relative_to(expected_root))
        self.assertEqual(Path(plan["path"]).parent.name,
                         "repo-" + worktrees.repository(self.repo)["id"])
        self.assertIsNone(plan["root_reason"])
        created = self.cli(*self.confirm_args(args, plan), "--apply")
        self.assertEqual(created["path"], plan["path"])
        self.assertEqual(self.row(Path(created["path"]))["record"]["session"], "test-session")
        denied = self.cli(*self.create_args(root=str(self.root / "sibling"), **{"root-reason": ""}), ok=False)
        self.assertIn("requires --root-reason", denied.stderr)
        self.assertFalse((self.root / "sibling").exists())

    def test_git_metadata_is_not_a_destination(self):
        result = self.cli(*self.create_args(root=str(self.repo / ".git")), ok=False)
        self.assertIn("metadata directory", result.stderr)

    def test_concurrent_registrations_preserve_both_tasks(self):
        paths = [self.native("one"), self.native("two")]
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(self.register, paths))
        data = worktrees.load_index(self.index)
        self.assertEqual(set(data["worktrees"]), {str(p) for p in paths})

    def test_known_repository_inventory_works_outside_git(self):
        path = self.native()
        self.register(path)
        nongit = self.root / "not-a-repository"
        nongit.mkdir()
        result = self.cli("list", "--json", cwd=nongit)
        self.assertEqual(len(result["repositories"]), 1)
        self.assertEqual(len(result["worktrees"]), 2)

    def test_git_creation_survives_index_save_failure(self):
        args = worktrees.parser().parse_args(self.confirmed_create_args() + ["--apply"])
        with patch.dict(os.environ, self.env), patch.object(worktrees, "save_index", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(worktrees.Error, "Worktree created.*registration failed"):
                worktrees.create(args, self.index)
        self.assertEqual(len(worktrees.worktrees(self.repo)), 2)
        self.assertFalse(self.index.exists())

    def test_register_cannot_take_over_a_completed_task(self):
        path = self.native()
        self.register(path)
        self.cli("update", "--path", path, "--state", "done")
        before = self.index.read_bytes()
        result = self.cli("register", "--path", path, "--task", "New task",
                          "--reason", "Isolate new task", "--session", "new-session",
                          "--target", "main", "--cleanup-when", "done", ok=False)
        self.assertIn("ownership changed", result.stderr)
        self.assertEqual(self.index.read_bytes(), before)

    def test_update_handoff_requires_explicit_state(self):
        path = self.native()
        self.register(path)
        self.cli("update", "--path", path, "--state", "done")
        self.cli("update", "--path", path, "--task", "New task", "--session", "new-session", ok=False)
        record = self.cli("update", "--path", path, "--task", "New task", "--session", "new-session", "--state", "active")
        self.assertEqual(record["state"], "active")
        self.assertIn("task-not-done", self.row(path)["cleanup_blockers"])

    @unittest.skipIf(os.name == "nt", "Executable POSIX Git hook; Windows is not exercised")
    def test_failing_checkout_hook_reports_existing_worktree_without_claiming(self):
        hook = self.repo / ".git/hooks/post-checkout"
        hook.write_text("#!/bin/sh\nprintf hook-ran > hook-marker\nexit 1\n")
        hook.chmod(0o755)
        plan = self.cli(*self.create_args())
        result = self.cli(*self.confirmed_create_args(), "--apply", ok=False)
        path = Path(plan["path"])
        self.assertIn("Matching worktree present", result.stderr)
        self.assertIn("ownership is unconfirmed; not registered", result.stderr)
        self.assertTrue(path.exists())
        self.assertTrue((path / "hook-marker").exists())
        self.assertFalse(self.index.exists())
        self.assertEqual(len(worktrees.worktrees(self.repo)), 2)

    def test_invalid_current_repository_is_reported_not_empty_success(self):
        path = self.native()
        self.register(path)
        (self.repo / ".git/config").write_text("invalid config line\n")
        result = self.cli("list", "--json", ok=False)
        self.assertEqual(result.returncode, 1)
        data = json.loads(result.stdout)
        self.assertTrue(data["repository_errors"])
        self.assertTrue(any("config" in e["error"] for e in data["repository_errors"]))
        self.assertTrue(path.exists())

    def test_invalid_explicit_repo_keeps_other_repository_results(self):
        path = self.native()
        result = self.cli("list", "--repo", self.repo, "--repo", self.root / "missing", "--json", ok=False)
        self.assertEqual(result.returncode, 1)
        data = json.loads(result.stdout)
        self.assertEqual(len(data["worktrees"]), 2)
        self.assertEqual(len(data["repository_errors"]), 1)
        self.assertTrue(path.exists())

    def test_global_defaults_share_joystack_home(self):
        with patch.dict(os.environ, {"JOYSTACK_HOME": str(self.root / ".joystack"), "XDG_STATE_HOME": str(self.root / "unused")}):
            args = worktrees.parser().parse_args(self.create_args())
        self.assertEqual(Path(args.index), self.root / ".joystack/state/joystack.sqlite3")
        values = self.create_args()
        root_flag = values.index("--root")
        del values[root_flag:root_flag + 2]
        with patch.dict(os.environ, {"JOYSTACK_HOME": str(self.root / ".joystack"),
                                         "CODEX_HOME": str(self.root / ".codex")}):
            args = worktrees.parser().parse_args(values)
        self.assertEqual(Path(args.root), self.root / ".codex/worktrees")
        self.assertFalse((self.root / ".joystack").exists())

    def test_init_is_idempotent_and_preserves_existing_records(self):
        path = self.native()
        self.register(path)
        before = self.index.read_bytes()
        first = self.cli("init")
        second = self.cli("init")
        self.assertEqual(first["records"], 1)
        self.assertEqual(second["records"], 1)
        self.assertEqual(self.index.read_bytes(), before)
        self.assertTrue((self.root / ".codex/worktrees").is_dir())

    def test_init_and_creation_use_global_defaults_without_overrides(self):
        args = self.create_args()
        root_flag = args.index("--root")
        del args[root_flag:root_flag + 2]
        def run(*commands):
            result = subprocess.run([sys.executable, str(SCRIPT), *commands], cwd=self.repo,
                                    env=self.env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        home = self.root / ".joystack"
        planned = run(*args)
        self.assertFalse(home.exists())
        initialized = run("init")
        self.assertEqual(initialized["index"], str(home / "state/joystack.sqlite3"))
        created = run(*self.confirm_args(args, planned), "--apply")
        self.assertTrue(Path(created["path"]).is_relative_to(self.root / ".codex/worktrees"))
        self.assertEqual(len(worktrees.load_index(home / "state/joystack.sqlite3")["worktrees"]), 1)
        self.assertFalse(self.index.exists())

    def test_failed_add_does_not_claim_an_external_worktree_at_destination(self):
        other = self.root / "other-repo"
        self.init_repo(other)
        (other / "file.txt").write_text("different repository\n")
        self.run_git(other, "commit", "-am", "different base")
        self.run_git(self.repo, "checkout", "-b", "alternate-base")
        (self.repo / "file.txt").write_text("different head\n")
        self.run_git(self.repo, "commit", "-am", "alternate base")
        self.run_git(self.repo, "checkout", "main")
        original_git = worktrees.git
        for case in ("repository", "branch", "head"):
            with self.subTest(identity=case):
                args = worktrees.parser().parse_args(self.confirmed_create_args(branch="task/" + case, slug=case) + ["--apply"])
                destination = []
                def interleaved(repo, *commands, **kwargs):
                    if commands[:2] == ("worktree", "add"):
                        path = commands[-2]
                        external_repo = other if case == "repository" else self.repo
                        branch = args.branch if case == "head" else "external/" + case
                        base = "alternate-base" if case == "head" else "main"
                        self.run_git(external_repo, "worktree", "add", "-b", branch, path, base)
                        destination.append(Path(path))
                    return original_git(repo, *commands, **kwargs)
                with patch.dict(os.environ, self.env), patch.object(worktrees, "git", side_effect=interleaved):
                    with self.assertRaisesRegex(worktrees.Error, "Path conflict or creation unconfirmed.*no task registered"):
                        worktrees.create(args, self.index)
                self.assertFalse(self.index.exists())
                self.assertEqual(len(destination), 1)
                self.assertTrue(destination[0].exists())
                self.assertTrue(self.run_git(destination[0], "branch", "--show-current").startswith(("external/", "task/head")))

    def test_failed_add_with_all_coordinates_matching_still_does_not_claim_ownership(self):
        args = worktrees.parser().parse_args(self.confirmed_create_args() + ["--apply"])
        original_git = worktrees.git
        destination = []
        def interleaved(repo, *commands, **kwargs):
            if commands[:2] == ("worktree", "add"):
                path, base = commands[-2:]
                self.run_git(self.repo, "worktree", "add", "-b", args.branch, path, base)
                destination.append(Path(path))
            return original_git(repo, *commands, **kwargs)
        with patch.dict(os.environ, self.env), patch.object(worktrees, "git", side_effect=interleaved):
            with self.assertRaisesRegex(worktrees.Error, "Matching worktree present.*ownership is unconfirmed; not registered"):
                worktrees.create(args, self.index)
        self.assertFalse(self.index.exists())
        self.assertTrue(destination[0].exists())
        self.assertEqual(self.run_git(destination[0], "branch", "--show-current"), args.branch)

    def restricted(self, *args, ok=True, env=None, cwd=None, index=None):
        environment = {**self.env, "JOYSTACK_WORKSPACE": str(self.root), **(env or {})}
        result = subprocess.run([sys.executable, str(SCRIPT), "--index", str(index or self.index), *map(str, args)],
                                cwd=cwd or self.repo, env=environment, capture_output=True, text=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        return result

    def test_home_is_resolved_from_environment_not_workspace(self):
        environment = {**self.env, "HOME": str(self.root / "environment-home"),
                       "JOYSTACK_HOME": "", "JOYSTACK_WORKSPACE": str(self.root)}
        with patch.dict(os.environ, environment), patch.object(sys, "argv", [str(SCRIPT)]):
            args = worktrees.parser().parse_args(["init"])
            self.assertEqual(worktrees.global_home(), self.root / "environment-home/.joystack")
            self.assertEqual(Path(args.index), self.root / "environment-home/.joystack/state/joystack.sqlite3")
            self.assertNotEqual(worktrees.global_home(), self.root / ".joystack")

    def test_restricted_workspace_does_not_silently_relocate_external_home(self):
        result = self.restricted("init", ok=False,
                                 env={"JOYSTACK_HOME": str(self.root.parent / "unapproved-home/.joystack")})
        self.assertIn("JoyStack home resolves outside", result.stderr)
        self.assertFalse(self.index.parent.exists())

    def test_restricted_init_and_create_stay_inside_approved_workspace(self):
        self.restricted("init")
        created = self.restricted(*self.confirmed_create_args(), "--apply")
        path = Path(created["path"])
        self.assertTrue(path.is_relative_to(self.root))
        rows = self.restricted("list", "--repo", self.repo, "--json")
        self.assertEqual(rows["workspace"], str(self.root))
        self.assertEqual(len(rows["worktrees"]), 2)
        self.assertTrue(self.index.exists())

    def test_restricted_external_index_and_root_rejected_before_write(self):
        outside = self.root.parent / (self.root.name + "-outside")
        result = self.restricted("init", index=outside / "state/index.json", ok=False)
        self.assertIn("task index resolves outside", result.stderr)
        result = self.restricted(*self.confirmed_create_args(root=str(outside)), "--apply", ok=False)
        self.assertIn("worktree root resolves outside", result.stderr)
        self.assertFalse(outside.exists())
        self.assertFalse(self.index.exists())
        self.assertEqual(len(worktrees.worktrees(self.repo)), 1)

    @unittest.skipIf(os.name == "nt", "POSIX symlinks; Windows is not exercised")
    def test_restricted_symlink_index_lock_root_and_marker_escape_rejected(self):
        # External targets stay in this disposable test fixture, outside the selected boundary.
        scope = self.root / "restricted-scope"
        scope.mkdir()
        env = {"JOYSTACK_WORKSPACE": str(scope), "JOYSTACK_HOME": str(scope / ".joystack")}
        repo = scope / "repo"
        self.init_repo(repo)
        outside = self.root / "outside"
        outside.mkdir()
        index = scope / "state/index.json"
        index.parent.mkdir()
        (outside / "index.json").write_text(json.dumps(worktrees.empty_index()))
        index.symlink_to(outside / "index.json")
        self.restricted("init", cwd=repo, env=env, index=index, ok=False)
        index.unlink()
        lock = Path(str(index) + ".lock")
        (outside / "lock").write_text("preserve")
        lock.symlink_to(outside / "lock")
        self.restricted("init", cwd=repo, env=env, index=index, ok=False)
        self.assertEqual((outside / "lock").read_text(), "preserve")
        lock.unlink()
        root = scope / "escaped-root"
        root.symlink_to(outside, target_is_directory=True)
        result = self.restricted(*self.confirmed_create_args(repo=str(repo), root=str(root)), "--apply", cwd=repo, env=env, index=index, ok=False)
        self.assertIn("worktree root resolves outside", result.stderr)
        # Entire Git metadata as a symlink must also be rejected before native Git.
        (repo / ".git").rename(outside / "git")
        (repo / ".git").symlink_to(outside / "git", target_is_directory=True)
        before = (outside / "git/index").read_bytes()
        result = self.restricted("list", "--repo", repo, "--json", cwd=repo, env=env, index=index, ok=False)
        self.assertIn("Git marker resolves outside", result.stdout)
        self.assertEqual((outside / "git/index").read_bytes(), before)

    def test_restricted_linked_worktree_with_external_common_dir_rejected(self):
        scope = self.root / "restricted-scope"
        scope.mkdir()
        path = self.native(path=scope / "linked")
        before = (self.repo / ".git/index").read_bytes()
        result = self.restricted("register", "--path", path, "--task", "task",
                                 "--reason", "Isolate task", "--session", "session",
                                 "--target", "main", "--cleanup-when", "done", cwd=path,
                                 env={"JOYSTACK_WORKSPACE": str(scope), "JOYSTACK_HOME": str(scope / ".joystack")},
                                 index=scope / "state/index.json", ok=False)
        self.assertIn("Git directory resolves outside", result.stderr)
        self.assertFalse((scope / "state/index.json").exists())
        self.assertEqual((self.repo / ".git/index").read_bytes(), before)

    def test_restricted_explicit_external_repository_is_an_error(self):
        scope = self.root / "restricted-scope"
        scope.mkdir()
        result = self.restricted("list", "--repo", self.repo, "--json", cwd=scope,
                                 env={"JOYSTACK_WORKSPACE": str(scope), "JOYSTACK_HOME": str(scope / ".joystack")},
                                 index=scope / "state/index.json", ok=False)
        self.assertEqual(result.returncode, 1)
        self.assertTrue(json.loads(result.stdout)["repository_errors"])
        self.assertFalse((scope / "state").exists())

    def test_restricted_git_environment_redirects_rejected(self):
        for name in worktrees.GIT_PATH_OVERRIDES:
            with self.subTest(variable=name):
                result = self.restricted("list", "--repo", self.repo, "--json",
                                         env={name: str(self.root / "other-git-path")}, ok=False)
                self.assertIn("inherited " + name, result.stdout)
                self.assertEqual(result.returncode, 1)

    def test_restricted_external_current_directory_rejected(self):
        scope = self.root / "restricted-scope"
        scope.mkdir()
        result = self.restricted("init", cwd=self.repo,
                                 env={"JOYSTACK_WORKSPACE": str(scope), "JOYSTACK_HOME": str(scope / ".joystack")},
                                 index=scope / "state/index.json", ok=False)
        self.assertIn("current working directory resolves outside", result.stderr)
        self.assertFalse((scope / ".joystack").exists())

    def test_restricted_internal_gitdir_with_external_commondir_rejected(self):
        scope = self.root / "restricted-scope"
        scope.mkdir()
        path = self.native(path=scope / "linked")
        source_gitdir = Path(self.run_git(path, "rev-parse", "--absolute-git-dir"))
        inside_gitdir = scope / "gitdir"
        source_gitdir.rename(inside_gitdir)
        # The gitfile is in scope, but commondir points to the source repo outside it.
        (path / ".git").write_text("gitdir: " + str(inside_gitdir) + "\n")
        (inside_gitdir / "commondir").write_text(str(self.repo / ".git") + "\n")
        result = self.restricted("list", "--repo", path, "--json", cwd=path,
                                 env={"JOYSTACK_WORKSPACE": str(scope), "JOYSTACK_HOME": str(scope / ".joystack")},
                                 index=scope / "state/index.json", ok=False)
        self.assertIn("Git common-dir resolves outside", result.stdout)
        self.assertFalse((scope / "state").exists())

    def test_restricted_external_recorded_paths_are_not_followed(self):
        scope = self.root / "restricted-scope"
        scope.mkdir()
        path = self.native()
        self.register(path)
        index = scope / "index.json"
        index.write_bytes(self.index.read_bytes())
        before = index.read_bytes()
        result = self.restricted("list", "--json", cwd=scope,
                                 env={"JOYSTACK_WORKSPACE": str(scope), "JOYSTACK_HOME": str(scope / ".joystack")},
                                 index=index, ok=False)
        self.assertIn("recorded Git common-dir resolves outside", result.stderr)
        self.assertEqual(index.read_bytes(), before)

    @unittest.skipIf(os.name == "nt", "POSIX symlinks; Windows is not exercised")
    def test_restricted_branch_ref_and_reflog_symlinks_rejected_before_creation(self):
        scope = self.root / "restricted-scope"
        scope.mkdir()
        outside = self.root / "outside"
        outside.mkdir()
        env = {"JOYSTACK_WORKSPACE": str(scope), "JOYSTACK_HOME": str(scope / ".joystack")}
        for number, relative in enumerate(("refs/heads", "logs/refs/heads", "refs/heads/task", "logs/refs/heads/task")):
            with self.subTest(metadata=relative):
                repo = scope / ("repo-" + str(number))
                self.init_repo(repo)
                marker = repo / ".git" / relative
                external = outside / ("metadata-" + str(number))
                if marker.exists():
                    marker.rename(external)
                else:
                    external.mkdir()
                    marker.parent.mkdir(parents=True, exist_ok=True)
                marker.symlink_to(external, target_is_directory=True)
                before = sorted(p.name for p in external.iterdir())
                result = self.restricted(*self.confirmed_create_args(repo=str(repo), root=str(scope / "managed"), branch="task/new"),
                                         "--apply", cwd=repo, env=env, index=scope / "state/index.json", ok=False)
                self.assertIn("Workspace boundary", result.stderr)
                self.assertEqual(sorted(p.name for p in external.iterdir()), before)
                self.assertFalse((scope / "state/index.json").exists())

    def test_fixture_clears_inherited_git_path_redirects(self):
        (self.repo / "file.txt").write_text("preserve pending data\n")
        before_head = self.run_git(self.repo, "rev-parse", "HEAD")
        before_index = (self.repo / ".git/index").read_bytes()
        before_config = (self.repo / ".git/config").read_bytes()
        cwd = Path.cwd()
        nested = WorktreeTests("runTest")
        initialized = False
        try:
            os.chdir(self.root)
            inherited = {name: str(self.repo / ".git") for name in worktrees.GIT_PATH_OVERRIDES}
            inherited["GIT_WORK_TREE"] = str(self.repo)
            inherited["JOYSTACK_WORKSPACE"] = str(self.root)
            with patch.dict(os.environ, inherited):
                nested.setUp()
                initialized = True
                self.assertTrue(nested.root.is_relative_to(self.root))
                self.assertFalse(any(name in nested.env for name in worktrees.GIT_PATH_OVERRIDES))
        finally:
            if initialized:
                nested.tearDown()
            os.chdir(cwd)
        self.assertEqual(self.run_git(self.repo, "rev-parse", "HEAD"), before_head)
        self.assertEqual((self.repo / ".git/index").read_bytes(), before_index)
        self.assertEqual((self.repo / ".git/config").read_bytes(), before_config)
        self.assertEqual((self.repo / "file.txt").read_text(), "preserve pending data\n")

    def checkout_shorthand(self):
        self.run_git(self.repo, "checkout", "-b", "task/previous")
        self.run_git(self.repo, "checkout", "main")
        self.run_git(self.repo, "branch", "-d", "task/previous")
        self.assertEqual(self.run_git(self.repo, "check-ref-format", "--branch", "@{-1}"), "task/previous")

    def test_checkout_shorthand_uses_normalized_branch_for_plan_and_creation(self):
        self.checkout_shorthand()
        plan = self.cli(*self.create_args(branch="@{-1}"))
        self.assertEqual(plan["branch"], "task/previous")
        created = self.cli(*self.confirmed_create_args(branch="@{-1}"), "--apply")
        self.assertEqual(created["branch"], "task/previous")
        self.assertEqual(created["record"]["branch"], "task/previous")

    @unittest.skipIf(os.name == "nt", "POSIX symlinks; Windows is not exercised")
    def test_restricted_checkout_shorthand_checks_normalized_ref_path(self):
        scope = self.root / "restricted-scope"
        scope.mkdir()
        repo = scope / "repo"
        self.init_repo(repo)
        self.run_git(repo, "checkout", "-b", "task/previous")
        self.run_git(repo, "checkout", "main")
        self.run_git(repo, "branch", "-d", "task/previous")
        outside = self.root / "external-refs"
        outside.mkdir()
        task_refs = repo / ".git/refs/heads/task"
        task_refs.symlink_to(outside, target_is_directory=True)
        result = self.restricted(*self.confirmed_create_args(repo=str(repo), root=str(scope / "managed"), branch="@{-1}"),
                                 "--apply", cwd=repo,
                                 env={"JOYSTACK_WORKSPACE": str(scope), "JOYSTACK_HOME": str(scope / ".joystack")},
                                 index=scope / "state/index.json", ok=False)
        self.assertIn("new branch metadata resolves outside", result.stderr)
        self.assertFalse(list(outside.iterdir()))
        self.assertFalse((scope / "state/index.json").exists())


if __name__ == "__main__":
    unittest.main()
