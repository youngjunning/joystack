#!/usr/bin/env python3
"""Explicitly launched, loopback-only web view for the JoyStack worktree ledger."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import time
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen
import webbrowser

import worktrees


SCRIPT = Path(__file__).with_name("worktrees.py")
PAGE = Path(__file__).with_name("worktree_web.html")
FIELDS = {"task", "reason", "session", "target", "cleanup-when", "keep-reason", "state", "source",
          "delivery-links", "remove-delivery-links"}
STATES = {"active", "review", "merge", "verify", "paused", "done"}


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
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'self'; script-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'")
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


live_instance = worktrees.state_layout.live_web_instance


def serve(args, state):
    token = secrets.token_urlsafe(32)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler_for(args.index, args.workspace, token)) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        state.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        worktrees.save_json(state, {"skill": "joy-worktree", "pid": os.getpid(), "port": server.server_port,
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
    parser.add_argument("--no-open", action="store_true", help="Do not open the browser")
    parser.add_argument("--foreground", action="store_true", help="Keep the server in this terminal")
    parser.add_argument("--stop", action="store_true", help="Stop this local web server")
    parser.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    state = state_path(args.workspace)
    old_state = worktrees.checked_path(worktrees.state_layout.state_dir() / "worktree-web.json", "legacy web server state")
    if old_state.exists():
        if not args.stop:
            raise SystemExit("Stop the old worktree web service, then run ledger.py migrate-state --apply")
        state = old_state
    elif not args.stop:
        worktrees.state_layout.ensure_current(worktrees.state_layout.state_dir())
    if args.serve:
        serve(args, state)
        return
    existing = live_instance(state)
    if existing and not args.stop and (existing[1].get("index") != args.index or
                                       existing[1].get("workspace") != args.workspace):
        raise SystemExit("A JoyStack web server is already running with different options; stop it first")
    # The previous server reads static assets from the retired joy-git directory.
    if args.stop or (existing and existing[1].get("skill") != "joy-worktree"):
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
    if not args.no_open:
        webbrowser.open(url)


if __name__ == "__main__":
    main()
