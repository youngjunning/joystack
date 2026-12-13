"""The board keeps standalone tasks and registered worktree stages in one read view."""
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import work_board


class BoardTests(unittest.TestCase):
    def test_create_update_and_optimistic_conflict(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {"JOYSTACK_HOME": home}):
            self.assertEqual(work_board.list_board()["source"], "uninitialized")
            self.assertFalse((Path(home) / "state/joystack.sqlite3").exists())
            with self.assertRaisesRegex(ValueError, "does not exist"):
                work_board.save_task({"stage": "review"}, task_id="missing",
                                     expected_updated_at="2026-12-13T00:00:00Z")
            self.assertFalse((Path(home) / "state/joystack.sqlite3").exists())
            first = work_board.save_task({"title": "Ship board", "project": "JoyStack",
                                          "stage": "active", "next_action": "Review"})
            self.assertEqual(work_board.list_board()["counts"]["active"], 1)
            updated = work_board.save_task({"stage": "review"}, task_id=first["id"],
                                           expected_updated_at=first["updated_at"])
            self.assertEqual(updated["stage"], "review")
            with self.assertRaisesRegex(ValueError, "changed"):
                work_board.save_task({"stage": "done"}, task_id=first["id"],
                                     expected_updated_at=first["updated_at"])
            self.assertEqual(work_board.list_board(stage="review", search="Ship")["tasks"][0]["id"], first["id"])
            with self.assertRaisesRegex(ValueError, "Invalid task stage"):
                work_board.save_task({"title": "Bad", "project": "JoyStack", "stage": "unknown"})

    def test_registered_worktree_is_projected_without_mutation(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {"JOYSTACK_HOME": home}):
            work_board.save_task({"title": "Standalone", "project": "JoyStack", "stage": "backlog"})
            database = Path(home) / "state/joystack.sqlite3"
            with sqlite3.connect(database) as db:
                db.execute("INSERT INTO repositories VALUES (?, ?)",
                           ("repo-1", '{"name":"Project","common_dir":"/tmp/repo/.git"}'))
                db.execute("INSERT INTO worktrees VALUES (?, ?, ?, ?, ?)",
                           ("/tmp/repo/task", "repo-1", "Review feature", "verify",
                            '{"registered_at":"2026-12-13T00:00:00Z", "updated_at":"2026-12-13T01:00:00Z", "keep_reason":"Check release"}'))
            result = work_board.list_board()
            self.assertEqual(result["counts"]["verify"], 1)
            row = next(task for task in result["tasks"] if task["source"] == "worktree")
            self.assertEqual((row["project"], row["next_action"], row["note"]),
                             ("Project", "", "Check release"))
            self.assertEqual(work_board.list_board(search="Review")["tasks"][0]["stage"], "verify")


if __name__ == "__main__":
    unittest.main()
