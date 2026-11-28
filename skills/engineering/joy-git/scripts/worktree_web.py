#!/usr/bin/env python3
"""Explicitly launched, loopback-only web view for the JoyStack worktree ledger."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import subprocess
import sys
from urllib.parse import parse_qs, urlsplit
import webbrowser


SCRIPT = Path(__file__).with_name("worktrees.py")
PAGE = Path(__file__).with_name("worktree_web.html")
FIELDS = {"task", "reason", "session", "target", "cleanup-when", "keep-reason", "state"}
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
            self._headers(status, "application/json; charset=utf-8")
            self.wfile.write(json.dumps(value, ensure_ascii=False).encode())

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
                    data = run_cli(index, workspace, "list", (["--repo", repo] if repo else []) + ["--json"])
                    self._json(200, data)
                except (ValueError, subprocess.TimeoutExpired) as exc:
                    self._json(400, {"error": str(exc)})
            elif request.path == "/api/session":
                self._json(200, {"token": token})
            else:
                self._json(404, {"error": "Not found"})

        def do_POST(self):
            if not self._allowed() or self.headers.get("Origin") != f"http://127.0.0.1:{self.server.server_port}":
                self._json(403, {"error": "Invalid origin"})
                return
            if self.headers.get("X-JoyStack-Token") != token or self.headers.get("Content-Type") != "application/json":
                self._json(403, {"error": "Invalid session or content type"})
                return
            command = self.path.removeprefix("/api/")
            if command not in ("register", "update"):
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
                options = []
                for key, value in payload.items():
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", help="Override the default JoyStack ledger path")
    parser.add_argument("--workspace", help="Platform-approved path boundary")
    parser.add_argument("--no-open", action="store_true", help="Do not open the browser")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), handler_for(args.index, args.workspace)) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"JoyStack worktree ledger: {url}", flush=True)
        if not args.no_open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
