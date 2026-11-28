"""The web server uses disposable Git data and the existing CLI ledger."""
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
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
                "cleanup-when": "merged and verified", "state": "active"}
        self.assertEqual(self.fetch("/api/register", "POST", body, origin=False)[0], 403)
        self.assertEqual(self.fetch("/api/register", "POST", {**body, "unexpected": "x"})[0], 400)
        self.assertEqual(self.fetch("/api/register", "POST", body)[0], 200)
        self.assertEqual(self.fetch("/api/update", "POST", {"path": str(self.linked), "state": "verify",
                            "keep-reason": "Waiting for acceptance", "expected-head": row["head"]})[0], 200)
        data = self.fetch("/api/inventory?repo=" + str(self.repo))[1]
        row = next(row for row in data["worktrees"] if row["path"] == str(self.linked))
        self.assertEqual(row["state"], "verify")
        self.assertEqual(row["record"]["keep_reason"], "Waiting for acceptance")
        self.assertEqual(self.fetch("/api/update", "POST", {"path": str(self.linked),
                            "expected-head": "wrong", "state": "done"})[0], 400)
        self.assertTrue(self.linked.exists())

    def test_page_assets_and_no_mutating_get(self):
        for path in ("/", "/app.js", "/app.css"):
            self.assertEqual(self.fetch(path)[0], 200)
        self.assertEqual(self.fetch("/api/close")[0], 404)
        self.assertEqual(self.fetch("/api/close", "POST", {})[0], 404)


if __name__ == "__main__":
    unittest.main()
