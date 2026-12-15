"""The web server uses disposable Git data and the existing CLI ledger."""
from http.server import ThreadingHTTPServer
import json
from datetime import datetime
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
                    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_TERMINAL_PROMPT": "0",
                    "CODEX_HOME": str(self.root / ".codex")}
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
                return response.status, json.loads(response.read()) if path.startswith("/api/") and not path.startswith("/api/evidence-image") else response.read()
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
        second = self.root / "second"
        subprocess.run(["git", "-C", str(self.repo), "worktree", "add", "-b", "feature-2", str(second)],
                       env=self.env, check=True, capture_output=True)
        second_row = next(item for item in self.fetch("/api/inventory?repo=" + str(self.repo))[1]["worktrees"]
                          if item["path"] == str(second))
        self.assertEqual(self.fetch("/api/register", "POST", {
            **body, "path": str(second), "expected-head": second_row["head"], "task": "Follow-up",
            "delivery-links": [{"provider": "delivery-system", "kind": "change-request",
                                "id": "CR-43", "url": "https://delivery.example.test/CR-43",
                                "status": "open", "observed_at": "2026-12-11T08:14:00+00:00"}]
        })[0], 200)
        folder = self.root / ".codex/sessions" / datetime.now().strftime("%Y/%m/%d")
        folder.mkdir(parents=True)
        with (folder / "rollout-test.jsonl").open("w") as stream:
            for entry in [
                {"type": "session_meta", "payload": {"cwd": str(self.linked)}},
                {"type": "response_item", "timestamp": "2026-12-11T08:11:00Z",
                 "payload": {"type": "message", "id": "u1", "role": "user",
                             "content": [{"type": "input_text", "text": "Check CR"}]}},
                {"type": "response_item", "timestamp": "2026-12-11T08:12:00Z",
                 "payload": {"type": "message", "id": "a1", "role": "assistant",
                             "content": [{"type": "output_text", "text": "CR checked"}]}},
                {"type": "response_item", "timestamp": "2026-12-11T08:13:00Z",
                 "payload": {"type": "message", "id": "d1", "role": "developer",
                             "content": [{"type": "input_text", "text": "secret instruction"}]}},
                {"type": "response_item", "timestamp": "2026-12-11T08:14:00Z",
                 "payload": {"type": "message", "id": "u2", "role": "user",
                             "content": [{"type": "input_text", "text": "# AGENTS.md instructions hidden"}]}},
                {"type": "response_item", "timestamp": "2026-12-11T08:15:00Z",
                 "payload": {"type": "message", "id": "u3", "role": "user",
                             "content": [{"type": "input_text", "text": "## Files mentioned by the user: private path ## My request: Show the timeline <image name=x>"}]}}
            ]:
                stream.write(json.dumps(entry) + "\n")
        with sqlite3.connect(worktree_web.ledger_path(str(self.index))) as db:
            worktree_web.work_board.ensure_table(db)
            db.execute("""INSERT INTO board_tasks
                (id,title,project,owner,stage,next_action,created_at,updated_at,
                 application_kind,application_key,changes_json,changes_observed_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                ("app-1", "Application changes", "Repo", "", "active", "",
                 "2026-12-11T08:00:00+00:00", "2026-12-11T08:00:00+00:00",
                 "application", "app-1", json.dumps([{"id": "CR-44", "title": "Deploy",
                    "status": "running", "url": "https://delivery.example.test/CR-44"},
                    {"id": "CR-45", "title": "Verify", "status": "waiting",
                     "url": "https://delivery.example.test/CR-45"}]),
                 "2026-12-11T08:16:00+00:00"))
        project_list = self.fetch("/api/timeline")[1]["projects"]
        repo_project = next(item for item in project_list if item["label"] == "repo")
        project_key = repo_project["key"]
        timeline_status, timeline = self.fetch("/api/timeline?project=" + project_key)
        self.assertEqual(timeline_status, 200)
        self.assertEqual([item["label"] for item in timeline["projects"]], ["repo"])
        self.assertEqual({event["project_key"] for event in timeline["events"]}, {project_key})
        conversations = [event for event in timeline["events"] if event["kind"] == "conversation"]
        self.assertEqual(len(conversations), 1)
        self.assertEqual(conversations[0]["detail"], "3 条对话消息")
        self.assertEqual(conversations[0]["message_count"], 3)
        self.assertEqual(conversations[0]["started_at"], "2026-12-11T08:11:00Z")
        self.assertEqual(conversations[0]["at"], "2026-12-11T08:15:00Z")
        self.assertEqual(conversations[0]["title"], "Show the timeline")
        self.assertIn("Show the timeline", [item["text"] for item in conversations[0]["messages"]])
        self.assertNotIn("AGENTS.md", str(timeline["events"]))
        self.assertEqual({event["title"] for event in timeline["events"] if event["kind"] == "delivery"},
                         {"delivery-system · CR-42", "delivery-system · CR-43", "Aone · CR-44", "Aone · CR-45"})
        board_changes = [event for event in timeline["events"] if event["title"].startswith("Aone ·")]
        self.assertEqual({event["group"] for event in board_changes}, {"board:app-1"})
        self.assertEqual({event["status"] for event in board_changes}, {"running", "waiting"})
        self.assertEqual([event["kind"] for event in timeline["events"]].count("worktree"), 2)
        worktree_events = {event["path"]: event for event in timeline["events"] if event["kind"] == "worktree"}
        self.assertEqual(worktree_events[str(self.linked)]["linked_count"], 1)
        self.assertEqual(worktree_events[str(second)]["linked_count"], 1)
        self.assertEqual(worktree_events[str(self.linked)]["possible_changes"], [
            {"provider": "Aone", "id": "CR-44", "title": "Deploy", "status": "running",
             "url": "https://delivery.example.test/CR-44"},
            {"provider": "Aone", "id": "CR-45", "title": "Verify", "status": "waiting",
             "url": "https://delivery.example.test/CR-45"}])
        with sqlite3.connect(worktree_web.ledger_path(str(self.index))) as db:
            db.execute("""INSERT INTO delivery_links
                (path,provider,kind,id,status,observed_at,position,details)
                VALUES (?,?,?,?,?,?,?,?)""", (str(self.linked), "aone", "change-request", "CR-44",
                "running", "2026-12-11T08:16:00+00:00", 1,
                json.dumps({"url": "https://delivery.example.test/CR-44"})))
            db.execute("""INSERT INTO delivery_links
                (path,provider,kind,id,status,observed_at,position,details)
                VALUES (?,?,?,?,?,?,?,?)""", (str(self.linked), "aone", "merge-request", "CR-44",
                "open", "2026-12-11T08:16:00+00:00", 2, "{}"))
        linked_timeline = self.fetch("/api/timeline?project=" + project_key)[1]
        linked_event = next(event for event in linked_timeline["events"]
                            if event["kind"] == "worktree" and event["path"] == str(self.linked))
        self.assertEqual(linked_event["linked_count"], 3)
        self.assertEqual([change["id"] for change in linked_event["possible_changes"]], ["CR-45"])
        with sqlite3.connect(worktree_web.ledger_path(str(self.index))) as db:
            db.execute("DELETE FROM delivery_links WHERE path=? AND provider=? AND id=?",
                       (str(self.linked), "aone", "CR-44"))
        self.assertEqual(self.fetch("/api/timeline?project=other")[1]["events"], [])
        self.assertEqual(self.fetch("/api/timeline", token=False)[0], 403)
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

    def test_timeline_keeps_same_named_repositories_and_unassigned_board_separate(self):
        database = worktree_web.ledger_path(str(self.index))
        database.parent.mkdir(parents=True, exist_ok=True)
        other = self.root / "elsewhere" / "repo"
        other.mkdir(parents=True)
        with sqlite3.connect(database) as db:
            db.executescript(worktree_web.worktrees.worktree_store.SCHEMA)
            worktree_web.work_board.ensure_table(db)
            for repo_id, root, title in (("one", self.repo, "First worktree"),
                                         ("two", other, "Second worktree")):
                db.execute("INSERT INTO repositories VALUES (?,?)",
                           (repo_id, json.dumps({"name": "repo", "common_dir": str(root / ".git")})))
                db.execute("INSERT INTO worktrees VALUES (?,?,?,?,?)",
                           (str(root), repo_id, title, "active",
                            json.dumps({"updated_at": "2026-12-14T00:00:00+08:00"})))
            db.execute("""INSERT INTO board_tasks
                (id,title,project,owner,stage,next_action,created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,?)""",
                ("ambiguous", "Unassigned board task", "Repo", "", "active", "",
                 "2026-12-14T00:00:00+08:00", "2026-12-14T00:00:00+08:00"))
        timeline = worktree_web.timeline_overview(str(self.index))
        self.assertEqual({item["key"] for item in timeline["projects"]},
                         {"repo:one", "repo:two", "board:repo"})
        self.assertEqual({item["key"] for item in timeline["projects"] if "未指定仓库" in item["label"]},
                         {"board:repo"})
        self.assertEqual({event["project_key"]: event["title"] for event in timeline["events"]},
                         {"repo:one": "First worktree", "repo:two": "Second worktree",
                          "board:repo": "Unassigned board task"})
        long_name = "ﬃ" * 120
        with sqlite3.connect(database) as db:
            db.execute("""INSERT INTO board_tasks
                (id,title,project,owner,stage,next_action,created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,?)""",
                ("long", "Long project", long_name, "", "active", "",
                 "2026-12-14T00:00:00+08:00", "2026-12-14T00:00:00+08:00"))
        self.assertEqual([event["title"] for event in
                          worktree_web.timeline_overview(str(self.index), "board:" + long_name.casefold())["events"]],
                         ["Long project"])

    def test_timeline_reads_older_and_large_top_level_sessions_but_not_subagents(self):
        database = worktree_web.ledger_path(str(self.index))
        database.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(database) as db:
            db.executescript(worktree_web.worktrees.worktree_store.SCHEMA)
            db.execute("INSERT INTO repositories VALUES (?,?)",
                       ("one", json.dumps({"name": "repo", "common_dir": str(self.repo / ".git")})))
        folder = self.root / ".codex/sessions" / datetime.now().strftime("%Y/%m/%d")
        folder.mkdir(parents=True)

        def write_session(name, meta, message):
            with (folder / ("rollout-" + name + ".jsonl")).open("w") as stream:
                stream.write(json.dumps({"type": "session_meta", "payload": {"cwd": str(self.repo), **meta}}) + "\n")
                stream.write(json.dumps({"type": "response_item", "timestamp": "2026-12-14T00:01:00Z",
                    "payload": {"type": "message", "role": "user", "id": name,
                                "content": [{"type": "input_text", "text": message}]}}) + "\n")

        for number in range(201):
            write_session(f"{number:03}", {}, "Request " + str(number))
        write_session("large", {}, "Large request " + "x" * 10_000_000)
        write_session("subagent", {"parent_thread_id": "parent", "agent_path": "/root/child"},
                      "Delegated request")
        write_session("synthetic", {}, "<user_action> <context>User initiated a review task. ## My request: Fake question")
        timeline = worktree_web.timeline_overview(str(self.index), "repo:one")
        conversations = [event for event in timeline["events"] if event["kind"] == "conversation"]
        self.assertEqual(len(conversations), 200)
        self.assertEqual(timeline["totals"]["conversation"], 202)
        self.assertEqual(timeline["truncated_kinds"], ["conversation"])
        self.assertIn("Large request", [event["title"][:13] for event in conversations])
        self.assertNotIn("Delegated request", str(conversations))
        self.assertNotIn("User initiated a review task", str(conversations))
        self.assertNotIn("Fake question", str(conversations))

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

    def test_gallery_reads_only_indexed_archive_image(self):
        archive = self.root / "spotlight"
        archive.mkdir()
        image = archive / "redacted.png"
        from PIL import Image
        Image.new("RGB", (800, 600), "#e9edf1").save(image)
        self.index.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.index.with_name("worktrees.sqlite3")) as db:
            db.execute("CREATE TABLE ledger (version INTEGER)")
            db.execute("""CREATE TABLE captures (archive_root TEXT, image_path TEXT, capture_id TEXT,
                        captured_at TEXT, archived_at TEXT, project TEXT, task TEXT, step TEXT,
                        outcome TEXT, environment TEXT, what_proves TEXT, known_gaps TEXT)""")
            db.execute("INSERT INTO captures VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                       (str(archive), str(image), "c1", "2026-12-13", "2026-12-13",
                        "Example", "Review", "Result", "success", "local", "Visible result", ""))
        row = self.fetch("/api/overview")[1]["recent_captures"][0]
        self.assertIsInstance(row["image_id"], int)
        self.assertNotIn("image_path", row)
        self.assertEqual(self.fetch(f'/api/evidence-image?id={row["image_id"]}', token=False)[0], 403)
        self.assertEqual(self.fetch("/api/evidence-image?id=not-an-id")[0], 404)
        self.assertEqual(self.fetch(f'/api/evidence-image?id={row["image_id"]}'),
                         (200, image.read_bytes()))
        status, thumbnail = self.fetch(f'/api/evidence-image?id={row["image_id"]}&size=thumb')
        self.assertEqual(status, 200)
        with Image.open(__import__('io').BytesIO(thumbnail)) as preview:
            self.assertLessEqual(preview.width, 480)
            self.assertLessEqual(preview.height, 360)
        with sqlite3.connect(self.index.with_name("worktrees.sqlite3")) as db:
            db.execute("UPDATE captures SET image_path=?", (str(self.root / "outside.png"),))
        (self.root / "outside.png").write_bytes(b"outside")
        self.assertEqual(self.fetch(f'/api/evidence-image?id={row["image_id"]}')[0], 404)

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
        self.assertIsNone(data["recent_decisions"][0]["purpose"])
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

    def test_local_model_page_counts_retry_calls_in_new_schema(self):
        shared = self.index.parent
        shared.mkdir(parents=True)
        with sqlite3.connect(shared / "worktrees.sqlite3") as db:
            db.execute("CREATE TABLE ledger (version INTEGER)")
            db.execute("""CREATE TABLE local_model_decisions (
                observed_at TEXT, task_kind TEXT, status TEXT, model TEXT, attempted INTEGER,
                review TEXT, prompt_eval_count INTEGER, eval_count INTEGER, total_duration_ms INTEGER,
                baseline_codex_tokens INTEGER, routed_codex_tokens INTEGER,
                cohort TEXT, final_quality_matched INTEGER, generation_attempts INTEGER,
                purpose TEXT)""")
            db.execute("""INSERT INTO local_model_decisions VALUES
                ('2026-12-14T10:00:00+08:00','source-digest','ok','qwen3.8:27b',1,
                 'accepted',1511,1395,96625,NULL,NULL,NULL,0,2,'归纳公开资料要点')""")
        data = self.fetch("/api/local-model")[1]
        self.assertEqual((data["decisions"], data["attempts"], data["accepted"]), (1, 2, 1))
        self.assertEqual((data["prompt_eval_count"], data["eval_count"]), (1511, 1395))
        self.assertEqual(data["recent_decisions"][0]["purpose"], "归纳公开资料要点")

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

    def test_previous_keepalive_requires_explicit_migration(self):
        instance = ("http://127.0.0.1:8765/", {
            "skill": "joy-worktree", "index": None, "workspace": None, "port": 8765,
        })
        with patch.dict(os.environ, self.env), \
                patch.object(worktree_web.sys, "argv", ["worktree_web.py", "--no-open"]), \
                patch.object(worktree_web.sys, "platform", "darwin"), \
                patch.object(worktree_web, "live_instance", return_value=instance), \
                patch.object(worktree_web, "service_controls_current_state", return_value=True), \
                patch.object(worktree_web, "urlopen") as request:
            with self.assertRaisesRegex(SystemExit, "Migrate the old workbench keepalive"):
                worktree_web.main()
        request.assert_not_called()

    def test_default_launcher_survives_parent_and_reuses_server(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        command = [os.sys.executable, str(Path(worktree_web.__file__)), "--no-open", "--port", str(port)]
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
            with patch.object(worktree_web.sys, "argv", ["worktree_web.py", "--port", str(port)]), \
                    patch.object(worktree_web.webbrowser, "open") as open_browser:
                worktree_web.main()
                open_browser.assert_not_called()
            occupied_env = {**self.env, "JOYSTACK_HOME": str(self.root / "other-home")}
            occupied = subprocess.run(command, env=occupied_env, cwd=self.repo,
                                      capture_output=True, text=True, timeout=10)
            self.assertNotEqual(occupied.returncode, 0)
            self.assertIn("unavailable", occupied.stderr)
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
