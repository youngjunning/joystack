"""The board counts tasks independently of worktree inventory."""
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import work_board


class BoardTests(unittest.TestCase):
    def test_application_association_is_searchable_and_survives_stage_update(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {"JOYSTACK_HOME": home}):
            task = work_board.save_task({"title": "Track release", "project": "Example", "stage": "active",
                                         "application_kind": "function", "application_key": "example-function"})
            found = work_board.list_board(search="example-function")["tasks"]
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0]["application_kind"], "function")
            updated = work_board.save_task({"stage": "verify"}, task_id=task["id"],
                                           expected_updated_at=task["updated_at"])
            self.assertEqual(updated["application_key"], "example-function")
            work_board.set_application_changes(task["id"],
                [{"id": "123", "title": "Pending release", "status": "ongoing", "url": ""}],
                kind="function", key="example-function", observed_at="2026-12-14T00:00:00Z")
            snapshot = work_board.list_board(search="example-function")["tasks"][0]
            self.assertEqual(snapshot["changes"][0]["id"], "123")
            self.assertEqual(snapshot["changes_observed_at"], "2026-12-14T00:00:00Z")
            self.assertEqual(snapshot["finished_count"], -1)
            changed = work_board.save_task({"application_kind": "application", "application_key": "42"},
                                           task_id=task["id"], expected_updated_at=updated["updated_at"])
            self.assertEqual(work_board.list_board(search="42")["tasks"][0]["changes"], [])
            self.assertEqual(changed["application_key"], "42")
            work_board.set_application_changes(task["id"], [], kind="application", key="42",
                                               observed_at="2026-12-14T01:00:00Z",
                                               finished_count=3, closed_count=2)
            counted = work_board.list_board(search="42")["tasks"][0]
            self.assertEqual((counted["finished_count"], counted["closed_count"]), (3, 2))
            with self.assertRaisesRegex(ValueError, "Application kind and key"):
                work_board.save_task({"title": "Broken", "project": "Example", "stage": "active",
                                      "application_kind": "application", "application_key": ""})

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
            second = work_board.save_task({"title": "Other task", "project": "Elsewhere",
                                           "owner": "Human", "stage": "review"})
            filtered = work_board.list_board(project="JoyStack", owner="Human")
            self.assertEqual(filtered["tasks"], [])
            filtered = work_board.list_board(project="Elsewhere", owner="Human")
            self.assertEqual(filtered["tasks"][0]["id"], second["id"])
            self.assertEqual(filtered["counts"]["review"], 1)
            self.assertEqual(filtered["projects"], ["Elsewhere", "JoyStack"])
            self.assertEqual(filtered["owners"], ["Human"])
            with self.assertRaisesRegex(ValueError, "Invalid task stage"):
                work_board.save_task({"title": "Bad", "project": "JoyStack", "stage": "unknown"})

    def test_registered_worktree_does_not_become_a_task(self):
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
            self.assertEqual(result["counts"]["backlog"], 1)
            self.assertEqual(result["counts"]["verify"], 0)
            self.assertEqual(len(result["tasks"]), 1)
            self.assertEqual(result["tasks"][0]["title"], "Standalone")
            self.assertEqual(result["projects"], ["JoyStack", "Project"])
            self.assertEqual(work_board.list_board(project="Project")["tasks"], [])
            self.assertEqual(work_board.list_board(search="Review")["tasks"], [])

    def test_project_options_match_exact_project_filters(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {"JOYSTACK_HOME": home}):
            first = work_board.save_task({"title": "First task", "project": "JoyStack", "stage": "backlog"})
            second = work_board.save_task({"title": "Second task", "project": "joystack", "stage": "backlog"})
            self.assertEqual(work_board.list_board()["projects"], ["JoyStack", "joystack"])
            for task in (first, second):
                filtered = work_board.list_board(project=task["project"])
                self.assertEqual([row["id"] for row in filtered["tasks"]], [task["id"]])


if __name__ == "__main__":
    unittest.main()
