"""Exercise a state upgrade using only temporary ledgers and archive metadata."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest


CLI = Path(__file__).resolve().parents[1] / "skills/engineering/joy-stack/scripts/ledger.py"


class StateLayoutTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.state = self.root / "state"
        self.state.mkdir()

    def cli(self, *args, ok=True):
        result = subprocess.run([sys.executable, str(CLI), *args], cwd=self.root,
                                env={**os.environ, "JOYSTACK_HOME": str(self.root),
                                     "CODEX_HOME": str(self.root / "codex")},
                                capture_output=True, text=True)
        if not ok:
            self.assertNotEqual(result.returncode, 0)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_moves_only_owned_files_and_preserves_database_and_ids(self):
        self.cli("worktrees", "init")
        new = self.state / "joystack.sqlite3"
        old = self.state / "worktrees.sqlite3"
        new.rename(old)
        (self.state / "exports/worktrees.json").rename(self.state / "worktrees.json")
        (self.state / "runtime/ledger.lock").rename(self.state / "worktrees.json.lock")
        with sqlite3.connect(old) as db:
            db.execute("CREATE TABLE example_captures (id TEXT PRIMARY KEY)")
            db.execute("INSERT INTO example_captures VALUES ('original')")
        db.close()
        for name in ("worktrees.json.before-test", "worktree-inventory.json", "private-note"):
            (self.state / name).write_text(name)
        self.assertFalse(self.cli("migrate-state")["applied"])
        self.assertTrue(old.is_file())
        self.assertIn("migrate-state", self.cli("worktrees", "init", ok=False))
        self.cli("migrate-state", "--apply")
        self.assertFalse(old.exists())
        self.assertFalse((self.state / "worktrees.json").exists())
        self.assertEqual((self.state / "private-note").read_text(), "private-note")
        self.assertEqual((self.state / "backups/worktrees.json.before-test").read_text(), "worktrees.json.before-test")
        self.assertTrue((self.state / "exports/worktree-inventory.json").is_file())
        self.assertEqual(json.loads((self.state / "exports/worktrees.json").read_text())["sqlite_ledger"], new.name)
        with sqlite3.connect(new) as db:
            self.assertEqual(db.execute("SELECT id FROM example_captures").fetchone(), ("original",))
        db.close()
        self.assertEqual(self.cli("migrate-state", "--apply")["moves"], [])
        for alias in (old, self.state / "worktrees.json", self.state / "exports/worktrees.json",
                      self.state / "JOYSTACK.SQLITE3", self.state / "exports/WORKTREES.JSON"):
            self.assertEqual(self.cli("worktrees", "--index", str(alias), "init")["index"], str(new))
        self.assertFalse((self.state / "JOYSTACK.SQLITE3.lock").exists())

    def test_only_matching_web_service_blocks_migration(self):
        class Health(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"pid": 123}')

            def log_message(self, *args):
                pass

        with HTTPServer(("127.0.0.1", 0), Health) as server:
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                state = self.state / "worktree-web.json"
                data = {"port": server.server_port, "pid": 123, "token": "test"}
                state.write_text(json.dumps(data))
                self.assertIn("Stop the worktree web service", self.cli("migrate-state", "--apply", ok=False))
                state.write_text(json.dumps({**data, "pid": 456}))
                self.cli("migrate-state", "--apply")
                self.assertTrue((self.state / "runtime/worktree-web.json").is_file())
            finally:
                server.shutdown()
                thread.join()

    def test_destination_conflict_is_reported_before_any_move(self):
        (self.state / "backups").mkdir()
        for name in ("worktree-inventory.json", "worktrees.json.before-test", "backups/worktrees.json.before-test"):
            (self.state / name).write_text(name)
        self.assertIn("occupied", self.cli("migrate-state", "--apply", ok=False))
        self.assertFalse((self.state / "runtime").exists())
        self.assertTrue((self.state / "worktree-inventory.json").is_file())

    def test_json_only_upgrade_keeps_original_bytes(self):
        payload = b'{"version":1,"repositories":{},"worktrees":{}}'
        (self.state / "worktrees.json").write_bytes(payload)
        self.cli("migrate-state", "--apply")
        self.cli("worktrees", "init")
        self.assertEqual((self.state / "backups/worktrees.json.pre-sqlite").read_bytes(), payload)
