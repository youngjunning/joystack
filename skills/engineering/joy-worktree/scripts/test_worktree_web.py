"""The web server uses disposable Git data and the existing CLI ledger."""
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import socket
import subprocess
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

import worktree_web


class WebTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="joy-web-test-")
        self.root = Path(self.temp.name).resolve()
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.index = self.root / "state" / "worktrees.json"
        self.home = self.root / ".joystack"
        self.env = {**os.environ, "JOYSTACK_HOME": str(self.home), "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_TERMINAL_PROMPT": "0"}
        for args in (("init", "-b", "main"), ("config", "user.name", "Test"),
                     ("config", "user.email", "test@example.com"),
                     ("commit", "--allow-empty", "-m", "base")):
            subprocess.run(["git", "-C", str(self.repo), *args], env=self.env, check=True, capture_output=True)
        self.linked = self.root / "linked"
        subprocess.run(["git", "-C", str(self.repo), "worktree", "add", "-b", "feature", str(self.linked)],
                       env=self.env, check=True, capture_output=True)
        self.token = "test-secret"
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), worktree_web.handler_for(str(self.index), token=self.token))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        self.patch = patch.dict(os.environ, self.env)
        self.patch.start()

    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join()
        self.patch.stop(); self.temp.cleanup()

    def fetch(self, path, method="GET", body=None, token=True, origin=True):
        headers = {}
        if token: headers["X-JoyStack-Token"] = self.token
        if method == "POST":
            headers["Content-Type"] = "application/json"
            if origin: headers["Origin"] = self.url
        request = Request(self.url + path, method=method, headers=headers,
                          data=json.dumps(body).encode() if body is not None else None)
        try:
            with urlopen(request) as response:
                return response.status, json.loads(response.read()) if path.startswith("/api/") else response.read()
        except HTTPError as error:
            try:
                return error.code, json.loads(error.read())
            finally:
                error.close()

    def test_scan_register_update_and_reject_unsafe_requests(self):
        status, data = self.fetch("/api/inventory?repo=" + str(self.repo))
        self.assertEqual(status, 200)
        row = next((row for row in data["worktrees"] if row["path"] == str(self.linked)), None)
        self.assertIsNotNone(row, data)
        self.assertEqual(row["state"], "unknown")
        self.assertEqual(self.fetch("/api/inventory", token=False)[0], 403)
        body = {"path": str(self.linked), "expected-head": row["head"], "task": "Search",
                "reason": "Separate review", "session": "manual:test", "target": "main",
                "cleanup-when": "merged and verified", "state": "active",
                "delivery-links": [{"provider": "delivery-system", "kind": "change-request",
                                    "id": "CR-42", "url": "https://delivery.example.test/CR-42",
                                    "status": "open", "observed_at": "2026-12-11T08:00:00+00:00"}],
                "remove-delivery-links": []}
        self.assertEqual(self.fetch("/api/register", "POST", body, origin=False)[0], 403)
        self.assertEqual(self.fetch("/api/register", "POST", {**body, "unexpected": "x"})[0], 400)
        self.assertEqual(self.fetch("/api/register", "POST", body)[0], 200)
        self.assertEqual(self.fetch("/api/update", "POST", {"path": str(self.linked), "state": "verify",
                            "keep-reason": "Waiting for acceptance", "expected-head": row["head"],
                            "delivery-links": [{"provider": "delivery-system", "kind": "change-request",
                                                "id": "CR-42", "url": "https://delivery.example.test/CR-42",
                                                "status": "approved", "observed_at": "2026-12-11T08:10:00+00:00"}],
                            "remove-delivery-links": []})[0], 200)
        data = self.fetch("/api/inventory?repo=" + str(self.repo))[1]
        row = next(row for row in data["worktrees"] if row["path"] == str(self.linked))
        self.assertEqual(row["state"], "verify")
        self.assertEqual(row["record"]["keep_reason"], "Waiting for acceptance")
        self.assertEqual(row["record"]["delivery_links"][0]["status"], "approved")
        stale_removal = {"path": str(self.linked), "expected-head": row["head"],
                         "delivery-links": [],
                         "remove-delivery-links": [{"provider": "delivery-system",
                                                    "kind": "change-request", "id": "CR-42",
                                                    "observed_at": "2026-12-11T08:00:00+00:00"}]}
        self.assertEqual(self.fetch("/api/update", "POST", stale_removal)[0], 400)
        current = self.fetch("/api/inventory?repo=" + str(self.repo))[1]
        current_row = next(item for item in current["worktrees"] if item["path"] == str(self.linked))
        self.assertEqual(current_row["record"]["delivery_links"][0]["status"], "approved")
        exact_removal = {**stale_removal,
                         "remove-delivery-links": [{"provider": "delivery-system",
                                                    "kind": "change-request", "id": "CR-42",
                                                    "observed_at": "2026-12-11T08:10:00+00:00"}]}
        self.assertEqual(self.fetch("/api/update", "POST", exact_removal)[0], 200)
        old_page_unrelated_save = {"path": str(self.linked), "expected-head": row["head"],
                                   "keep-reason": "Waiting for follow-up", "delivery-links": [],
                                   "remove-delivery-links": []}
        self.assertEqual(self.fetch("/api/update", "POST", old_page_unrelated_save)[0], 200)
        current = self.fetch("/api/inventory?repo=" + str(self.repo))[1]
        current_row = next(item for item in current["worktrees"] if item["path"] == str(self.linked))
        self.assertEqual(current_row["record"]["delivery_links"], [])
        self.assertEqual(current_row["record"]["keep_reason"], "Waiting for follow-up")
        self.assertEqual(self.fetch("/api/update", "POST", {"path": str(self.linked),
                            "expected-head": "wrong", "state": "done"})[0], 400)
        self.assertTrue(self.linked.exists())

    def test_register_codex_managed_source_and_complete_without_local_handoff(self):
        subprocess.run(["git", "-C", str(self.linked), "commit", "--allow-empty", "-m", "result"],
                       env=self.env, check=True, capture_output=True)
        data = self.fetch("/api/inventory?repo=" + str(self.repo))[1]
        row = next(row for row in data["worktrees"] if row["path"] == str(self.linked))
        body = {"path": str(self.linked), "expected-head": row["head"], "task": "Codex task",
                "reason": "Parallel chat", "session": "codex:chat", "target": "feature",
                "cleanup-when": "Codex cleanup", "source": "codex-managed", "state": "active"}
        self.assertEqual(self.fetch("/api/register", "POST", {**body, "source": "joy-git"})[0], 400)
        self.assertEqual(self.fetch("/api/register", "POST", body)[0], 200)
        self.assertEqual(self.fetch("/api/update", "POST", {"path": str(self.linked),
                            "source": "adopted"})[0], 400)
        self.assertEqual(self.fetch("/api/update", "POST", {"path": str(self.linked),
                            "state": "done"})[0], 200)
        data = self.fetch("/api/inventory?repo=" + str(self.repo))[1]
        row = next(row for row in data["worktrees"] if row["path"] == str(self.linked))
        self.assertEqual(row["record"]["source"], "codex-managed")
        self.assertEqual(row["state"], "done")
        self.assertIn("host-managed-lifecycle", row["cleanup_blockers"])

    def test_page_assets_and_no_mutating_get(self):
        for path in ("/", "/app.js", "/app.css", "/workbench.css", "/delivery-links.mjs"):
            self.assertEqual(self.fetch(path)[0], 200)
        self.assertEqual(self.fetch("/api/close")[0], 404)
        self.assertEqual(self.fetch("/api/close", "POST", {})[0], 404)

    def test_board_read_and_edit_requires_session_and_fresh_version(self):
        self.assertEqual(self.fetch("/api/board", token=False)[0], 403)
        self.assertEqual(self.fetch("/api/board")[1]["tasks"], [])
        payload = {"mode": "create", "title": "Review board", "project": "JoyStack",
                   "stage": "active", "next_action": "Run checks", "owner": "Agent"}
        self.assertEqual(self.fetch("/api/board", "POST", payload, origin=False)[0], 403)
        self.assertEqual(self.fetch("/api/board", "POST", payload)[0], 200)
        task = self.fetch("/api/board")[1]["tasks"][0]
        self.assertEqual(task["title"], "Review board")
        update = {"mode": "update", "id": task["id"], "expected_updated_at": task["updated_at"],
                  "stage": "verify"}
        self.assertEqual(self.fetch("/api/board", "POST", update)[0], 200)
        self.assertEqual(self.fetch("/api/board", "POST", update)[0], 400)
        self.assertEqual(self.fetch("/api/board?stage=verify")[1]["counts"]["verify"], 1)
        self.assertEqual(self.fetch("/api/board?project=Elsewhere")[1]["tasks"], [])
        self.assertEqual(self.fetch("/api/board?owner=Agent")[1]["counts"]["verify"], 1)

    def test_workbench_reads_shared_evidence_index_without_writing(self):
        self.fetch("/api/inventory?repo=" + str(self.repo))
        self.assertEqual(self.fetch("/api/overview", token=False)[0], 403)
        self.assertEqual(self.fetch("/api/overview")[1]["captures"], 0)
        self.index.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.index.with_name("worktrees.sqlite3")) as db:
            db.execute("CREATE TABLE ledger (version INTEGER)")
            db.execute("""CREATE TABLE captures (capture_id TEXT, captured_at TEXT, archived_at TEXT,
                        project TEXT, task TEXT, step TEXT, outcome TEXT, environment TEXT,
                        what_proves TEXT, known_gaps TEXT)""")
            db.execute("""INSERT INTO captures VALUES ('c1','2026-12-13T10:00:00+08:00',
                        '2026-12-13T10:01:00+08:00','Example','Review','Result','success','local',
                        'Visible result','')""")
        status, data = self.fetch("/api/overview?search=Review")
        self.assertEqual(status, 200)
        self.assertEqual(data["captures"], 1)
        self.assertEqual(data["recent_captures"][0]["what_proves"], "Visible result")
        self.assertEqual(self.fetch("/api/overview?search=Missing")[1]["recent_captures"], [])
        self.assertEqual(self.fetch("/api/overview?search=" + "a" * 121)[0], 400)

    def test_local_model_page_reads_usage_and_keeps_raw_content_private(self):
        self.assertEqual(self.fetch("/api/local-model", token=False)[0], 403)
        self.assertEqual(self.fetch("/api/local-model")[1]["decisions"], 0)
        shared = self.index.parent
        shared.mkdir(parents=True)
        with sqlite3.connect(shared / "worktrees.sqlite3") as db:
            db.execute("CREATE TABLE ledger (version INTEGER)")
            db.execute("""CREATE TABLE local_model_decisions (
                observed_at TEXT, task_kind TEXT, status TEXT, model TEXT, attempted INTEGER,
                review TEXT, prompt_eval_count INTEGER, eval_count INTEGER, total_duration_ms INTEGER,
                baseline_codex_tokens INTEGER, routed_codex_tokens INTEGER,
                cohort TEXT, final_quality_matched INTEGER)""")
            db.execute("""INSERT INTO local_model_decisions VALUES
                ('2026-12-13T10:00:00+08:00','bounded-draft','ok','qwen3.8:27b',1,
                 'accepted',149,17,7904,NULL,NULL,NULL,0)""")
        status, data = self.fetch("/api/local-model")
        self.assertEqual(status, 200)
        self.assertEqual((data["decisions"], data["attempts"], data["accepted"]), (1, 1, 1))
        self.assertEqual((data["prompt_eval_count"], data["eval_count"]), (149, 17))
        self.assertIsNone(data["codex_measured_net_tokens"])
        self.assertEqual(data["recent_decisions"][0]["model"], "qwen3.8:27b")
        self.assertNotIn("prompt", data["recent_decisions"][0])
        self.assertIn(b"local-model-view", self.fetch("/")[1])
        with sqlite3.connect(shared / "worktrees.sqlite3") as db:
            db.execute("""INSERT INTO local_model_decisions VALUES
                ('2026-12-13T11:00:00+08:00','bounded-draft','ok','qwen3.8:27b',1,
                 'not-reviewed',NULL,9,1000,NULL,NULL,NULL,0)""")
        data = self.fetch("/api/local-model")[1]
        self.assertIsNone(data["prompt_eval_count"])
        self.assertEqual(data["eval_count"], 26)
        with sqlite3.connect(shared / "worktrees.sqlite3") as db:
            db.executemany("""INSERT INTO local_model_decisions VALUES
                (?, 'bounded-draft', 'ok', 'qwen3.8:27b', 1, 'accepted', 10, 5, 1000,
                 100, 80, 'sample:one', 1)""", [(f"2026-12-13T12:0{i}:00+08:00",) for i in range(3)])
        data = self.fetch("/api/local-model")[1]
        self.assertEqual(data["codex_paired_samples"], 3)
        self.assertEqual(data["codex_measured_net_tokens"], 60)
        self.assertEqual(data["calibrated_estimates"][0]["net_tokens_per_decision"], 20)

    def test_shared_legacy_index_alias_reads_current_database(self):
        shared = self.home / "state"
        shared.mkdir(parents=True)
        with sqlite3.connect(shared / "joystack.sqlite3") as db:
            db.execute("CREATE TABLE ledger (version INTEGER)")
            db.execute("""CREATE TABLE captures (capture_id TEXT, captured_at TEXT, archived_at TEXT,
                        project TEXT, task TEXT, step TEXT, outcome TEXT, environment TEXT,
                        what_proves TEXT, known_gaps TEXT)""")
            db.execute("""INSERT INTO captures VALUES ('c1','2026-12-13','2026-12-13',
                        'Example','Task','Step','success','local','proof','')""")
        result = worktree_web.ledger_overview(str(shared / "worktrees.json"))
        self.assertEqual(result["captures"], 1)
        self.assertEqual(result["recent_captures"][0]["task"], "Task")

    def test_service_remove_preserves_config_on_bootout_failure_and_checks_workspace(self):
        service = self.root / "Library" / "LaunchAgents" / "com.joystack.workbench.plist"
        service.parent.mkdir(parents=True)
        service.write_text("existing")
        args = SimpleNamespace(remove_service=True)
        with patch.object(worktree_web, "service_path", return_value=service), \
                patch.object(worktree_web.subprocess, "run", side_effect=[
                    SimpleNamespace(returncode=0), SimpleNamespace(returncode=1, stderr="bootout failed")]):
            with self.assertRaisesRegex(SystemExit, "bootout failed"):
                worktree_web.service_action(args, self.root / "state.json")
        self.assertTrue(service.exists())
        with patch.object(worktree_web, "service_path", return_value=service), \
                patch.object(worktree_web.worktrees, "WORKSPACE", self.repo):
            with self.assertRaisesRegex(worktree_web.worktrees.Error, "Workspace boundary"):
                worktree_web.service_action(args, self.root / "state.json")
        self.assertTrue(service.exists())

    def test_service_install_rejects_occupied_port_before_writing_config(self):
        service = self.root / "Library" / "LaunchAgents" / "com.joystack.workbench.plist"
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as occupied:
            occupied.bind(("127.0.0.1", 0))
            port = occupied.getsockname()[1]
            args = SimpleNamespace(remove_service=False, index=None, workspace=None, port=port)
            with patch.object(worktree_web, "service_path", return_value=service), \
                    patch.object(worktree_web, "live_instance", return_value=None):
                with self.assertRaisesRegex(SystemExit, "retry with --port"):
                    worktree_web.service_action(args, self.root / "state.json")
        self.assertFalse(service.exists())

    def test_failed_new_service_is_removed_only_after_launchd_stops(self):
        service = self.root / "com.joystack.workbench.plist"
        service.write_text("new")
        target = "gui/502/com.joystack.workbench"
        with patch.object(worktree_web.subprocess, "run", side_effect=[
                SimpleNamespace(returncode=0), SimpleNamespace(returncode=1, stderr="busy")]):
            with self.assertRaisesRegex(SystemExit, "still loaded"):
                worktree_web.undo_failed_service(service, target, True)
        self.assertTrue(service.exists())
        with patch.object(worktree_web.subprocess, "run", side_effect=[
                SimpleNamespace(returncode=0), SimpleNamespace(returncode=0),
                SimpleNamespace(returncode=1)]):
            worktree_web.undo_failed_service(service, target, True)
        self.assertFalse(service.exists())

    def test_service_health_requires_launchd_owned_pid_and_port(self):
        instance = ("http://127.0.0.1:8765/", {"pid": 42, "port": 8765})
        with patch.object(worktree_web.subprocess, "run", return_value=SimpleNamespace(
                returncode=0, stdout="state = running\n\tpid = 42\n")):
            self.assertTrue(worktree_web.service_owns_instance("gui/502/com.joystack.workbench", instance, 8765))
            self.assertFalse(worktree_web.service_owns_instance("gui/502/com.joystack.workbench", instance, 8766))
        with patch.object(worktree_web.subprocess, "run", return_value=SimpleNamespace(
                returncode=0, stdout="state = running\n\tpid = 99\n")):
            self.assertFalse(worktree_web.service_owns_instance("gui/502/com.joystack.workbench", instance, 8765))

    def test_default_launcher_survives_parent_and_reuses_server(self):
        command = [os.sys.executable, str(Path(worktree_web.__file__)), "--no-open"]
        first = subprocess.run(command, env=self.env, cwd=self.repo, check=True,
                               capture_output=True, text=True, timeout=10)
        url = first.stdout.strip().split()[-1]
        state = self.home / "state/runtime/worktree-web.json"
        try:
            self.assertTrue(state.exists())
            with urlopen(url, timeout=2) as response:
                self.assertEqual(response.status, 200)
            second = subprocess.run(command, env=self.env, cwd=self.repo, check=True,
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(second.stdout.strip().split()[-1], url)
            mismatch = subprocess.run([*command, "--index", str(self.index)], env=self.env,
                                      cwd=self.repo, capture_output=True, text=True, timeout=10)
            self.assertNotEqual(mismatch.returncode, 0)
            self.assertIn("different options", mismatch.stderr)
        finally:
            subprocess.run([*command, "--stop"], env=self.env, cwd=self.repo,
                           capture_output=True, text=True, timeout=10, check=True)
        for _ in range(40):
            if not state.exists():
                break
            time.sleep(0.05)
        self.assertFalse(state.exists())


if __name__ == "__main__":
    unittest.main()
