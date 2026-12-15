#!/usr/bin/env python3
"""Explicitly launched, loopback-only web view for the JoyStack worktree ledger."""
import argparse
from collections import Counter, deque
from io import BytesIO
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import plistlib
import re
import secrets
import sqlite3
import socket
import subprocess
import sys
import threading
import time
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen
import webbrowser

import worktrees
import work_board


SCRIPT = Path(__file__).with_name("worktrees.py")
PAGE = Path(__file__).with_name("worktree_web.html")
FIELDS = {"task", "reason", "session", "target", "cleanup-when", "keep-reason", "state", "source",
          "delivery-links", "remove-delivery-links"}
STATES = {"active", "review", "merge", "verify", "paused", "done"}
SERVICE_LABEL = "com.joystack.workbench"
WORKBENCH_SKILL = "joy-git"


def ledger_path(index=None):
    database = worktrees.checked_path(Path(index).expanduser() if index else
        worktrees.state_layout.state_dir() / worktrees.state_layout.DATABASE, "JoyStack ledger")
    shared = worktrees.checked_path(worktrees.state_layout.state_dir(), "JoyStack state")
    aliases = {"worktrees.json", "worktrees.sqlite3", worktrees.state_layout.DATABASE}
    if database.parent == shared and database.name in aliases:
        database = shared / worktrees.state_layout.DATABASE
    elif database.name.casefold() == "worktrees.json":
        database = database.with_name("worktrees.sqlite3")
    return database


def ledger_overview(index=None, query="", offset=0):
    """Read the shared ledger without creating or changing it."""
    database = ledger_path(index)
    if not database.is_file():
        return {"captures": 0, "recent_captures": [], "storage": "empty"}
    if len(query) > 120:
        raise ValueError("Search is too long")
    if not 0 <= offset <= 100000:
        raise ValueError("Invalid offset")
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=3) as db:
        db.row_factory = sqlite3.Row
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "ledger" not in tables:
            raise ValueError("Unrecognized JoyStack ledger")
        if "captures" not in tables:
            return {"captures": 0, "recent_captures": [], "storage": "sqlite"}
        count = db.execute("SELECT count(*) FROM captures").fetchone()[0]
        pattern = "%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        has_images = {row[1] for row in db.execute("PRAGMA table_info(captures)")} >= {"image_path", "archive_root"}
        image_column = "rowid AS image_id," if has_images else "NULL AS image_id,"
        rows = db.execute(f"""SELECT {image_column} capture_id, captured_at, project, task, step, outcome,
                                    environment, what_proves, known_gaps
                             FROM captures
                             WHERE ? = '' OR (project LIKE ? ESCAPE '\\' OR task LIKE ? ESCAPE '\\'
                               OR step LIKE ? ESCAPE '\\' OR what_proves LIKE ? ESCAPE '\\')
                             ORDER BY archived_at DESC LIMIT 31 OFFSET ?""", (query, pattern, pattern, pattern, pattern, offset))
        captures = [dict(row) for row in rows]
        return {"captures": count, "recent_captures": captures[:30], "has_more": len(captures) > 30,
                "storage": "sqlite"}


def archived_image(index, image_id, thumbnail=False):
    """Resolve one indexed redacted image inside its private archive."""
    if not image_id.isdecimal():
        raise ValueError("Invalid image ID")
    with sqlite3.connect(ledger_path(index).as_uri() + "?mode=ro", uri=True, timeout=3) as db:
        row = db.execute("SELECT archive_root, image_path FROM captures WHERE rowid=?", (int(image_id),)).fetchone()
    if not row:
        raise FileNotFoundError("Image not found")
    root = Path(row[0])
    path = Path(row[1])
    if not root.is_absolute() or root.is_symlink() or not path.is_absolute() or path.is_symlink():
        raise ValueError("Unsafe archive path")
    if not path.resolve().is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError("Image is outside the archive")
    content_type = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}.get(path.suffix.lower())
    if not content_type or path.stat().st_size > 30_000_000:
        raise ValueError("Unsupported archive image")
    if thumbnail:
        from PIL import Image, ImageOps
        with Image.open(path) as source:
            if source.width * source.height > 60_000_000:
                raise ValueError("Archive image is too large")
            preview = ImageOps.exif_transpose(source)
            preview.thumbnail((480, 360))
            output = BytesIO()
            preview.convert("RGB").save(output, format="JPEG", quality=78)
            return output.getvalue(), "image/jpeg"
    return path.read_bytes(), content_type


def local_model_overview(index=None):
    """Expose only recorded local-model metadata, never prompts or responses."""
    database = ledger_path(index)
    empty = {"decisions": 0, "attempts": 0, "completed": 0, "accepted": 0,
             "prompt_eval_count": None, "eval_count": None,
             "codex_paired_samples": 0, "codex_measured_net_tokens": None,
             "calibrated_estimates": [], "recent_decisions": []}
    if not database.is_file():
        return empty
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=3) as db:
        db.row_factory = sqlite3.Row
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "ledger" not in tables:
            raise ValueError("Unrecognized JoyStack ledger")
        if "local_model_decisions" not in tables:
            return empty
        columns = {row[1] for row in db.execute("PRAGMA table_info(local_model_decisions)")}
        generation_column = ", generation_attempts" if "generation_attempts" in columns else ""
        purpose_column = ", purpose" if "purpose" in columns else ", NULL AS purpose"
        attempt_sum = ("SUM(CASE WHEN attempted=1 THEN generation_attempts ELSE 0 END)"
                       if generation_column else "SUM(attempted)")
        rows = db.execute(f"""SELECT observed_at, task_kind, status, model, attempted, review,
                                   prompt_eval_count, eval_count, total_duration_ms,
                                   baseline_codex_tokens, routed_codex_tokens{generation_column}{purpose_column}
                            FROM local_model_decisions ORDER BY observed_at DESC LIMIT 30""").fetchall()
        totals = db.execute(f"""SELECT COUNT(*) decisions, {attempt_sum} attempts,
                 SUM(CASE WHEN status='ok' AND attempted=1 THEN 1 ELSE 0 END) completed,
                 SUM(CASE WHEN review='accepted' AND attempted=1 THEN 1 ELSE 0 END) accepted,
                 SUM(CASE WHEN attempted=1 THEN prompt_eval_count END) prompt_eval_count,
                 SUM(CASE WHEN attempted=1 THEN eval_count END) eval_count,
                 SUM(CASE WHEN baseline_codex_tokens IS NOT NULL THEN 1 ELSE 0 END) codex_paired_samples,
                 SUM(CASE WHEN baseline_codex_tokens IS NOT NULL
                     THEN baseline_codex_tokens-routed_codex_tokens END) codex_measured_net_tokens
                 FROM local_model_decisions""").fetchone()
        result = {**empty, **dict(totals), "recent_decisions": [dict(row) for row in rows]}
        for key in ("attempts", "completed", "accepted", "codex_paired_samples"):
            result[key] = result[key] or 0
        # A partial aggregate must not look like complete measured usage.
        missing = db.execute("""SELECT
                     SUM(CASE WHEN prompt_eval_count IS NULL THEN 1 ELSE 0 END),
                     SUM(CASE WHEN eval_count IS NULL THEN 1 ELSE 0 END)
                     FROM local_model_decisions WHERE attempted=1""").fetchone()
        for key, count in zip(("prompt_eval_count", "eval_count"), missing):
            if count:
                result[key] = None
        groups = db.execute("""SELECT task_kind, cohort, COUNT(*) samples,
                            COUNT(DISTINCT model) models,
                            SUM(baseline_codex_tokens-routed_codex_tokens) net_tokens
                     FROM local_model_decisions
                     WHERE baseline_codex_tokens IS NOT NULL AND cohort IS NOT NULL
                       AND final_quality_matched=1
                     GROUP BY task_kind, cohort HAVING COUNT(*) >= 3 AND COUNT(DISTINCT model) <= 1
                     ORDER BY task_kind, cohort""").fetchall()
        result["calibrated_estimates"] = [
            {"task_kind": row["task_kind"], "cohort": row["cohort"],
             "samples": row["samples"], "net_tokens_per_decision": round(row["net_tokens"] / row["samples"])}
            for row in groups]
        return result


def timeline_overview(index=None, project=""):
    """Build a project timeline from recorded snapshots, without claiming event history."""
    if not isinstance(project, str) or len(project) > 512:
        raise ValueError("Invalid project filter")
    database = ledger_path(index)
    if not database.is_file():
        return {"projects": [], "events": []}
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=3) as db:
        db.row_factory = sqlite3.Row
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "ledger" not in tables:
            raise ValueError("Unrecognized JoyStack ledger")
        repositories = {row["id"]: json.loads(row["details"])
                        for row in db.execute("SELECT id, details FROM repositories")}
        names = {key: details.get("name", "") for key, details in repositories.items()}
        matches_by_name = {}
        for repo_id, name in names.items():
            if name:
                matches_by_name.setdefault(name.casefold(), []).append(repo_id)
        projects = {}
        for repo_id, name in names.items():
            if not name:
                continue
            common = Path(repositories[repo_id].get("common_dir", ""))
            location = str(common.parent if common.name == ".git" else common)
            projects[f"repo:{repo_id}"] = name + (f" · {location}" if len(matches_by_name[name.casefold()]) > 1 else "")

        def board_key(name):
            candidates = matches_by_name.get(name.casefold(), []) if name else []
            if len(candidates) == 1:
                return f"repo:{candidates[0]}"
            key = "board:" + name.casefold()
            if name:
                projects.setdefault(key, name + (" · 未指定仓库" if candidates else ""))
            return key

        roots = []
        for row in db.execute("SELECT path,repository_id FROM worktrees"):
            roots.append((Path(row["path"]), f'repo:{row["repository_id"]}', row["path"]))
        for repo_id, details in repositories.items():
            common = Path(details.get("common_dir", ""))
            if common.name == ".git":
                roots.append((common.parent, f"repo:{repo_id}", ""))
        events = []
        application_changes = {}

        def add(kind, key, title, detail, stamp, path="", url="", lane="", messages=None,
                status="", group="", started_at="", message_count=0):
            if key not in projects or not stamp or (project and key != project):
                return
            try:
                moment = datetime.fromisoformat(stamp)
                if moment.tzinfo is None:
                    return
            except (TypeError, ValueError):
                return
            events.append({"kind": kind, "project": projects[key], "project_key": key, "title": title,
                           "detail": detail, "at": stamp, "path": path, "url": url, "lane": lane,
                           "messages": messages or [], "status": status, "group": group,
                           "started_at": started_at, "message_count": message_count,
                           "sort_at": moment.astimezone(timezone.utc).isoformat()})

        if "board_tasks" in tables:
            for row in db.execute("SELECT title,project,stage,created_at,updated_at FROM board_tasks"):
                add("task", board_key(row["project"]), row["title"],
                    "任务阶段：" + row["stage"], row["updated_at"], status=row["stage"])
            columns = {row[1] for row in db.execute("PRAGMA table_info(board_tasks)")}
            if {"application_kind", "changes_json", "changes_observed_at"} <= columns:
                for row in db.execute("SELECT id,project,application_kind,changes_json,changes_observed_at FROM board_tasks"):
                    if row["application_kind"] not in {"application", "function"}:
                        continue
                    for change in json.loads(row["changes_json"] or "[]"):
                        provider = "Aone" if row["application_kind"] == "application" else "FaaS"
                        key = board_key(row["project"])
                        application_changes.setdefault(key, []).append({
                            "provider": provider, "id": change["id"], "title": change["title"],
                            "status": change["status"], "url": change["url"]})
                        add("delivery", key, f'{provider} · {change["id"]}',
                            f'{change["title"]} · 状态快照：{change["status"]}',
                            row["changes_observed_at"], url=change["url"],
                            status=change["status"], group=f'board:{row["id"]}')
        for row in db.execute("SELECT path,repository_id,task,state,details FROM worktrees"):
            details = json.loads(row["details"])
            add("worktree", f'repo:{row["repository_id"]}', row["task"],
                "工作树状态：" + row["state"],
                details.get("updated_at") or details.get("registered_at"), row["path"],
                lane=row["path"], status=row["state"])
            if events and events[-1]["kind"] == "worktree" and events[-1]["path"] == row["path"]:
                links = db.execute("SELECT provider,id FROM delivery_links WHERE path=?", (row["path"],)).fetchall()
                linked = {(link["provider"].casefold(), link["id"].casefold()) for link in links}
                events[-1]["possible_changes"] = [change for change in
                    application_changes.get(f'repo:{row["repository_id"]}', [])
                    if (change["provider"].casefold(), str(change["id"]).casefold()) not in linked]
                events[-1]["linked_count"] = len(links)
        for row in db.execute("SELECT path,provider,kind,id,status,observed_at,details FROM delivery_links"):
            repo = db.execute("SELECT repository_id FROM worktrees WHERE path=?", (row["path"],)).fetchone()
            extra = json.loads(row["details"])
            add("delivery", f'repo:{repo["repository_id"]}' if repo else "",
                f'{row["provider"]} · {row["id"]}',
                f'{row["kind"]} · 状态快照：{row["status"]}', row["observed_at"],
                row["path"], extra.get("url", ""), row["path"], status=row["status"])
    codex_home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
    sessions = codex_home / "sessions"
    today = datetime.now().date()
    files = []
    for offset in range(7):
        day = today - timedelta(days=offset)
        folder = sessions / day.strftime("%Y/%m/%d")
        if folder.is_dir():
            files.extend(folder.glob("rollout-*.jsonl"))
    for source in sorted(files, reverse=True):
        try:
            with source.open(encoding="utf-8") as stream:
                first = json.loads(stream.readline())
                if first.get("type") != "session_meta":
                    continue
                meta = first.get("payload", {})
                if meta.get("parent_thread_id") or meta.get("agent_path"):
                    continue
                cwd = Path(meta.get("cwd", ""))
                matches = [(len(str(root)), key, lane) for root, key, lane in roots
                           if key in projects and cwd.is_relative_to(root)]
                if not matches:
                    continue
                _, key, lane = max(matches)
                if project and key != project:
                    continue
                seen = set()
                messages = deque(maxlen=50)
                message_count = 0
                first_at = ""
                latest_request = ""
                for line in stream:
                    row = json.loads(line)
                    payload = row.get("payload", {})
                    if row.get("type") != "response_item" or payload.get("type") != "message":
                        continue
                    role = payload.get("role")
                    if role not in {"user", "assistant"} or payload.get("id") in seen:
                        continue
                    seen.add(payload.get("id"))
                    parts = [part.get("text", "") for part in payload.get("content", [])
                             if part.get("type") == ("input_text" if role == "user" else "output_text")]
                    message = " ".join(part.strip() for part in parts if isinstance(part, str) and part.strip())
                    if role == "user":
                        if message.startswith(("# AGENTS.md instructions", "<send_user_message_question_reply>",
                                               "<user_action>", "<context>")):
                            continue
                        if "## My request:" in message:
                            message = message.split("## My request:", 1)[1].split("<image", 1)[0].strip()
                    elif message.startswith("::browser-complete{"):
                        continue
                    if message:
                        message_count += 1
                        first_at = first_at or row.get("timestamp")
                        if role == "user":
                            latest_request = message[:90]
                        messages.append({"role": role, "at": row.get("timestamp"), "text": message[:320]})
                if messages and latest_request:
                    add("conversation", key, latest_request or "Codex 会话", f'{message_count} 条对话消息',
                        messages[-1]["at"], str(cwd), lane=lane, messages=list(messages),
                        started_at=first_at, message_count=message_count)
        except (OSError, UnicodeError, ValueError, TypeError):
            continue
    project_latest = {}
    for event in events:
        key = event["project_key"]
        if key not in project_latest or event["sort_at"] > project_latest[key]["sort_at"]:
            project_latest[key] = {"at": event["at"], "sort_at": event["sort_at"]}
    totals = Counter(event["kind"] for event in events)
    events.sort(key=lambda event: event["sort_at"], reverse=True)
    kept = Counter()
    limited = []
    for event in events:
        if kept[event["kind"]] >= 200:
            continue
        kept[event["kind"]] += 1
        del event["sort_at"]
        limited.append(event)
    return {"projects": [{"key": key, "label": label, "latest_at": project_latest.get(key, {}).get("at", "")}
                         for key, label in sorted(projects.items(), key=lambda item: item[1].casefold())],
            "events": limited, "totals": dict(totals),
            "truncated_kinds": [kind for kind, count in totals.items() if count > kept[kind]]}


def run_cli(index, workspace, command, options=()):
    argv = [sys.executable, str(SCRIPT)]
    if workspace:
        argv += ["--workspace", workspace]
    if index:
        argv += ["--index", index]
    argv += [command, *options]
    result = subprocess.run(argv, cwd=Path.cwd(), capture_output=True, text=True, timeout=120)
    if result.returncode and not (command == "list" and result.returncode == 1):
        raise ValueError(result.stderr.strip() or "JoyStack command failed")
    return json.loads(result.stdout)


def handler_for(index=None, workspace=None, token=None):
    token = token or secrets.token_urlsafe(32)

    class Handler(BaseHTTPRequestHandler):
        server_version = "JoyStackLocal/1"

        def _headers(self, status, content_type):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'self'; script-src 'self'; img-src blob:; connect-src 'self'; base-uri 'none'; form-action 'none'")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()

        def _json(self, status, value):
            body = json.dumps(value, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'self'; script-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(body)

        def _discard_small_body(self):
            try:
                size = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return
            if 0 < size <= 16384:
                self.rfile.read(size)

        def _allowed(self):
            host = self.headers.get("Host", "")
            return host == f"127.0.0.1:{self.server.server_port}"

        def do_GET(self):
            if not self._allowed():
                self._json(403, {"error": "Invalid host"})
                return
            request = urlsplit(self.path)
            if request.path == "/":
                self._headers(200, "text/html; charset=utf-8")
                self.wfile.write(PAGE.read_bytes())
            elif request.path == "/app.js":
                self._headers(200, "text/javascript; charset=utf-8")
                self.wfile.write(Path(__file__).with_name("worktree_web.js").read_bytes())
            elif request.path == "/delivery-links.mjs":
                self._headers(200, "text/javascript; charset=utf-8")
                self.wfile.write(Path(__file__).with_name("worktree_delivery_links.mjs").read_bytes())
            elif request.path == "/app.css":
                self._headers(200, "text/css; charset=utf-8")
                self.wfile.write(Path(__file__).with_name("worktree_web.css").read_bytes())
            elif request.path == "/workbench.css":
                self._headers(200, "text/css; charset=utf-8")
                self.wfile.write(Path(__file__).with_name("worktree_workbench.css").read_bytes())
            elif request.path == "/api/inventory":
                if self.headers.get("X-JoyStack-Token") != token:
                    self._json(403, {"error": "Invalid session"})
                    return
                values = parse_qs(request.query)
                repo = values.get("repo", [""])[0].strip()
                try:
                    options = ["--json"]
                    if repo:
                        options.append("--repo=" + repo)
                    for key in ("search", "state"):
                        if values.get(key):
                            options.append("--" + key + "=" + values[key][0])
                    data = run_cli(index, workspace, "list", options)
                    self._json(200, data)
                except (ValueError, subprocess.TimeoutExpired) as exc:
                    self._json(400, {"error": str(exc)})
            elif request.path == "/api/overview":
                if self.headers.get("X-JoyStack-Token") != token:
                    self._json(403, {"error": "Invalid session"})
                    return
                try:
                    query = parse_qs(request.query).get("search", [""])[0].strip()
                    offset = int(parse_qs(request.query).get("offset", ["0"])[0])
                    self._json(200, ledger_overview(index, query, offset))
                except (ValueError, sqlite3.Error, OSError) as exc:
                    self._json(400, {"error": str(exc)})
            elif request.path == "/api/evidence-image":
                if self.headers.get("X-JoyStack-Token") != token:
                    self._json(403, {"error": "Invalid session"})
                    return
                try:
                    values = parse_qs(request.query)
                    body, content_type = archived_image(index, values.get("id", [""])[0],
                                                        values.get("size", [""])[0] == "thumb")
                    self.send_response(200)
                    self.send_header("Content-Type", content_type)
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.send_header("Referrer-Policy", "no-referrer")
                    self.end_headers()
                    self.wfile.write(body)
                except (ValueError, sqlite3.Error, OSError) as exc:
                    self._json(404, {"error": str(exc)})
            elif request.path == "/api/local-model":
                if self.headers.get("X-JoyStack-Token") != token:
                    self._json(403, {"error": "Invalid session"})
                    return
                try:
                    self._json(200, local_model_overview(index))
                except (ValueError, sqlite3.Error, OSError) as exc:
                    self._json(400, {"error": str(exc)})
            elif request.path == "/api/board":
                if self.headers.get("X-JoyStack-Token") != token:
                    self._json(403, {"error": "Invalid session"})
                    return
                try:
                    values = parse_qs(request.query)
                    self._json(200, work_board.list_board(ledger_path(index),
                        search=values.get("search", [""])[0], stage=values.get("stage", [""])[0],
                        project=values.get("project", [""])[0], owner=values.get("owner", [""])[0]))
                except (ValueError, sqlite3.Error, OSError) as exc:
                    self._json(400, {"error": str(exc)})
            elif request.path == "/api/timeline":
                if self.headers.get("X-JoyStack-Token") != token:
                    self._json(403, {"error": "Invalid session"})
                    return
                try:
                    project = parse_qs(request.query).get("project", [""])[0]
                    self._json(200, timeline_overview(index, project))
                except (ValueError, sqlite3.Error, OSError) as exc:
                    self._json(400, {"error": str(exc)})
            elif request.path == "/api/session":
                self._json(200, {"token": token})
            elif request.path == "/api/health":
                if self.headers.get("X-JoyStack-Token") != token:
                    self._json(403, {"error": "Invalid session"})
                    return
                self._json(200, {"pid": os.getpid()})
            else:
                self._json(404, {"error": "Not found"})

        def do_POST(self):
            if not self._allowed() or self.headers.get("Origin") != f"http://127.0.0.1:{self.server.server_port}":
                self._discard_small_body()
                self._json(403, {"error": "Invalid origin"})
                return
            if self.headers.get("X-JoyStack-Token") != token or self.headers.get("Content-Type") != "application/json":
                self._discard_small_body()
                self._json(403, {"error": "Invalid session or content type"})
                return
            command = self.path.removeprefix("/api/")
            if command == "stop":
                self._discard_small_body()
                self._json(200, {"stopping": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            if command == "board":
                try:
                    size = int(self.headers.get("Content-Length", "0"))
                    if not 0 < size <= 16384:
                        raise ValueError("Invalid request size")
                    payload = json.loads(self.rfile.read(size))
                    if not isinstance(payload, dict) or set(payload) - ({"mode", "id", "expected_updated_at"} | set(work_board.FIELDS) | {"stage"}):
                        raise ValueError("Invalid task fields")
                    mode = payload.pop("mode", None)
                    if mode not in ("create", "update"):
                        raise ValueError("Invalid task mode")
                    task_id = payload.pop("id", None)
                    expected = payload.pop("expected_updated_at", None)
                    if mode == "create" and (task_id is not None or expected is not None):
                        raise ValueError("Create cannot update an existing task")
                    self._json(200, work_board.save_task(payload, task_id=task_id,
                        expected_updated_at=expected, path=ledger_path(index)))
                except (ValueError, sqlite3.Error, OSError, json.JSONDecodeError, worktrees.Error) as exc:
                    self._json(400, {"error": str(exc)})
                return
            if command not in ("register", "update"):
                self._discard_small_body()
                self._json(404, {"error": "Not found"})
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 16384:
                    raise ValueError("Invalid request size")
                payload = json.loads(self.rfile.read(size))
                if not isinstance(payload, dict) or set(payload) - (FIELDS | {"path", "expected-head"}):
                    raise ValueError("Invalid fields")
                if not isinstance(payload.get("path"), str) or not payload["path"].strip():
                    raise ValueError("Worktree path is required")
                required = {"task", "reason", "session", "target", "cleanup-when"} if command == "register" else set()
                if not required.issubset(payload):
                    raise ValueError("Required task fields are missing")
                if "source" in payload and (command != "register" or payload["source"] not in ("adopted", "codex-managed")):
                    raise ValueError("Invalid lifecycle source")
                options = []
                for field, flag in (("delivery-links", "--delivery-link"),
                                    ("remove-delivery-links", "--remove-delivery-link")):
                    values = payload.get(field, [])
                    if not isinstance(values, list) or len(values) > 50 or any(not isinstance(value, dict) for value in values):
                        raise ValueError(f"Invalid {field}")
                    if command == "register" and field == "remove-delivery-links" and values:
                        raise ValueError("Register cannot remove delivery links")
                    for value in values:
                        options += [flag, json.dumps(value, ensure_ascii=False)]
                for key, value in payload.items():
                    if key in ("delivery-links", "remove-delivery-links"):
                        continue
                    if not isinstance(value, str) or (key in required and not value.strip()):
                        raise ValueError(f"Invalid {key}")
                    if key == "state" and value not in STATES:
                        raise ValueError("Invalid state")
                    if value or key in required or (command == "update" and key == "keep-reason"):
                        options += ["--" + key, value]
                result = run_cli(index, workspace, command, options)
                self._json(200, result)
            except (ValueError, json.JSONDecodeError, subprocess.TimeoutExpired) as exc:
                self._json(400, {"error": str(exc)})

    return Handler


def state_path(workspace):
    worktrees.WORKSPACE = Path(workspace).expanduser().resolve() if workspace else None
    worktrees.checked_path(Path.cwd(), "current working directory")
    return worktrees.checked_path(worktrees.state_layout.state_dir() / worktrees.state_layout.WEB_STATE, "web server state")


def service_path():
    if sys.platform != "darwin":
        raise SystemExit("Keepalive service requires macOS launchd")
    return Path.home() / "Library" / "LaunchAgents" / (SERVICE_LABEL + ".plist")


def service_controls_current_state():
    path = service_path()
    if not path.exists():
        return False
    if path.is_symlink():
        raise SystemExit("Unexpected launchd service symlink")
    try:
        config = plistlib.loads(path.read_bytes())
        service_home = config.get("EnvironmentVariables", {}).get("JOYSTACK_HOME")
    except (OSError, ValueError, TypeError) as exc:
        raise SystemExit(f"Cannot read launchd service config: {exc}") from exc
    current_home = os.environ.get("JOYSTACK_HOME")
    default = Path.home() / ".joystack"
    return Path(service_home or default).expanduser().resolve() == Path(current_home or default).expanduser().resolve()


def service_action(args, state):
    path = worktrees.checked_path(service_path(), "launchd service")
    domain = f"gui/{os.getuid()}"
    target = f"{domain}/{SERVICE_LABEL}"
    if args.remove_service:
        if not path.exists():
            print("JoyStack workbench service is not installed")
            return
        loaded = subprocess.run(["launchctl", "print", target], capture_output=True)
        if loaded.returncode == 0:
            result = subprocess.run(["launchctl", "bootout", target], capture_output=True, text=True)
            if result.returncode:
                raise SystemExit(result.stderr.strip() or "launchd bootout failed; service config preserved")
            if subprocess.run(["launchctl", "print", target], capture_output=True).returncode == 0:
                raise SystemExit("launchd service is still loaded; service config preserved")
        path.unlink()
        print("JoyStack workbench keepalive removed")
        return
    port = args.port or DEFAULT_PORT
    instance = live_instance(state)
    if not path.exists() and (not instance or instance[1]["port"] != port):
        check_available_port(port)
    command = [sys.executable, str(Path(__file__).resolve()), "--foreground", "--no-open",
               "--port", str(port)]
    for name in ("index", "workspace"):
        value = getattr(args, name)
        if value:
            command += ["--" + name, value]
    log = worktrees.checked_path(worktrees.state_layout.state_dir() / worktrees.state_layout.WEB_LOG,
                                 "web server log")
    log.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    config = {"Label": SERVICE_LABEL, "ProgramArguments": command, "RunAtLoad": True,
              "KeepAlive": True, "WorkingDirectory": str(Path.cwd()),
              "StandardOutPath": str(log), "StandardErrorPath": str(log)}
    if os.environ.get("JOYSTACK_HOME"):
        config["EnvironmentVariables"] = {"JOYSTACK_HOME": os.environ["JOYSTACK_HOME"]}
    data = plistlib.dumps(config)
    created = not path.exists()
    if not created:
        if path.is_symlink() or path.read_bytes() != data:
            raise SystemExit(f"Service config differs; remove the existing service first: {path}")
    else:
        if instance:
            url, details = instance
            request = Request(url + "api/stop", data=b"{}", method="POST",
                              headers={"Origin": url.rstrip("/"), "Content-Type": "application/json",
                                       "X-JoyStack-Token": details["token"]})
            with urlopen(request, timeout=3):
                pass
            for _ in range(100):
                if not live_instance(state):
                    break
                time.sleep(0.05)
            else:
                raise SystemExit("Existing web server did not stop")
            check_available_port(port)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    loaded = subprocess.run(["launchctl", "print", target], capture_output=True)
    if loaded.returncode:
        result = subprocess.run(["launchctl", "bootstrap", domain, str(path)], capture_output=True, text=True)
        if result.returncode:
            undo_failed_service(path, target, created)
            raise SystemExit(result.stderr.strip() or "launchd bootstrap failed")
    for _ in range(100):
        instance = live_instance(state)
        if service_owns_instance(target, instance, port):
            print(f"JoyStack workbench keepalive: {instance[0]}")
            return
        time.sleep(0.05)
    undo_failed_service(path, target, created)
    raise SystemExit(f"Service did not become healthy; check port {port} and {log}")


def check_available_port(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind(("127.0.0.1", port))
        except OSError as exc:
            raise SystemExit(f"Loopback port {port} is unavailable; retry with --port NUMBER") from exc


def service_owns_instance(target, instance, port):
    if not instance or instance[1].get("port") != port:
        return False
    result = subprocess.run(["launchctl", "print", target], capture_output=True, text=True)
    match = re.search(r"(?m)^\s*pid = (\d+)\s*$", result.stdout) if result.returncode == 0 else None
    return bool(match and int(match.group(1)) == instance[1].get("pid"))


def undo_failed_service(path, target, created):
    if not created:
        return
    if subprocess.run(["launchctl", "print", target], capture_output=True).returncode == 0:
        result = subprocess.run(["launchctl", "bootout", target], capture_output=True, text=True)
        if result.returncode or subprocess.run(["launchctl", "print", target], capture_output=True).returncode == 0:
            raise SystemExit(f"Service startup failed and launchd is still loaded; remove it with --remove-service: {path}")
    path.unlink()


live_instance = worktrees.state_layout.live_web_instance
DEFAULT_PORT = 8765


def serve(args, state):
    token = secrets.token_urlsafe(32)
    with ThreadingHTTPServer(("127.0.0.1", args.port or DEFAULT_PORT), handler_for(args.index, args.workspace, token)) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        state.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        worktrees.save_json(state, {"skill": WORKBENCH_SKILL, "pid": os.getpid(), "port": server.server_port,
                                    "token": token, "index": args.index, "workspace": args.workspace})
        print(f"JoyStack worktree ledger: {url}", flush=True)
        if args.foreground and not args.no_open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            try:
                if json.loads(state.read_text()).get("pid") == os.getpid():
                    state.unlink()
            except (OSError, ValueError):
                pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", help="Override the default JoyStack ledger path")
    parser.add_argument("--workspace", help="Platform-approved path boundary")
    parser.add_argument("--port", type=int, help="Loopback port; defaults to 8765")
    parser.add_argument("--no-open", action="store_true", help="Do not open the browser")
    parser.add_argument("--foreground", action="store_true", help="Keep the server in this terminal")
    parser.add_argument("--stop", action="store_true", help="Stop this local web server")
    parser.add_argument("--install-service", action="store_true", help="Install macOS login keepalive service")
    parser.add_argument("--remove-service", action="store_true", help="Remove macOS login keepalive service")
    parser.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.port is not None and not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if sum((args.stop, args.install_service, args.remove_service, args.foreground)) > 1:
        parser.error("Choose only one service control option")
    state = state_path(args.workspace)
    old_state = worktrees.checked_path(worktrees.state_layout.state_dir() / "worktree-web.json", "legacy web server state")
    if old_state.exists():
        if not args.stop:
            raise SystemExit("Stop the old worktree web service, then run ledger.py migrate-state --apply")
        state = old_state
    elif not args.stop:
        worktrees.state_layout.ensure_current(worktrees.state_layout.state_dir())
    if args.install_service or args.remove_service:
        service_action(args, state)
        return
    if args.stop and sys.platform == "darwin" and service_controls_current_state():
        raise SystemExit("Keepalive is installed; use --remove-service to stop it")
    if args.serve:
        serve(args, state)
        return
    existing = live_instance(state)
    if existing and not args.stop and (existing[1].get("index") != args.index or
                                       existing[1].get("workspace") != args.workspace or
                                       (args.port is not None and existing[1].get("port") != args.port)):
        raise SystemExit("A JoyStack web server is already running with different options; stop it first")
    # Restart an older server so it serves assets from the current skill directory.
    previous_server = existing and existing[1].get("skill") != WORKBENCH_SKILL
    if previous_server and not args.stop and sys.platform == "darwin" and service_controls_current_state():
        raise SystemExit("Migrate the old workbench keepalive with --remove-service and --install-service")
    if args.stop or previous_server:
        if not existing:
            print("JoyStack worktree ledger is not running")
            return
        url, data = existing
        request = Request(url + "api/stop", data=b"{}", method="POST",
                          headers={"Origin": url.rstrip("/"), "Content-Type": "application/json",
                                   "X-JoyStack-Token": data["token"]})
        with urlopen(request, timeout=3):
            pass
        if args.stop:
            print("JoyStack worktree ledger stopped")
            return
        for _ in range(100):
            existing = live_instance(state)
            if not existing or existing[1]["pid"] != data["pid"]:
                break
            time.sleep(0.05)
        else:
            raise SystemExit("Previous web server is still stopping; retry the launcher")
        if existing:
            raise SystemExit("Another web server started during upgrade; retry the launcher")
    if args.foreground and existing:
        raise SystemExit("A JoyStack web server is already running; stop it before foreground mode")
    if not existing:
        check_available_port(args.port or DEFAULT_PORT)
    if args.foreground:
        serve(args, state)
        return
    if existing:
        url = existing[0]
    else:
        command = [sys.executable, str(Path(__file__).resolve()), "--serve"]
        for name in ("index", "workspace"):
            value = getattr(args, name)
            if value:
                command += ["--" + name, value]
        if args.port is not None:
            command += ["--port", str(args.port)]
        log = worktrees.checked_path(worktrees.state_layout.state_dir() / worktrees.state_layout.WEB_LOG, "web server log")
        log.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        state.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with log.open("ab") as output:
            child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=output,
                                     stderr=subprocess.STDOUT, start_new_session=True)
        url = None
        for _ in range(100):
            instance = live_instance(state)
            if instance and instance[1]["pid"] == child.pid:
                url = instance[0]
                break
            if child.poll() is not None:
                break
            time.sleep(0.05)
        if not url:
            raise SystemExit(f"JoyStack web server failed to start; see {log}")
    print(f"JoyStack worktree ledger: {url}", flush=True)
    if not args.no_open and not existing:
        webbrowser.open(url)


if __name__ == "__main__":
    main()
