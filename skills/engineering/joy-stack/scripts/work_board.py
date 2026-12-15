"""Human and Agent task stages in the shared JoyStack ledger."""

import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
import sqlite3
from uuid import uuid4

import state_layout
import worktree_store
from spotlight_store import checked_path


STAGES = ("backlog", "active", "review", "merge", "verify", "paused", "done")
FIELDS = {"title": 200, "project": 120, "owner": 100, "next_action": 500,
          "application_kind": 32, "application_key": 120}


def board_path(path=None):
    location = checked_path(path or worktree_store.default_index(), "JoyStack ledger")
    worktree_store.WorktreeLedger(checked_path).check_sidecars(location)
    return location


def ensure_table(db):
    db.execute("""CREATE TABLE IF NOT EXISTS board_tasks (
        id TEXT PRIMARY KEY, title TEXT NOT NULL, project TEXT NOT NULL,
        owner TEXT NOT NULL, stage TEXT NOT NULL, next_action TEXT NOT NULL,
        application_kind TEXT NOT NULL DEFAULT '', application_key TEXT NOT NULL DEFAULT '',
        changes_json TEXT NOT NULL DEFAULT '[]', changes_observed_at TEXT NOT NULL DEFAULT '',
        finished_count INTEGER NOT NULL DEFAULT -1, closed_count INTEGER NOT NULL DEFAULT -1,
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL
    )""")
    columns = {row[1] for row in db.execute("PRAGMA table_info(board_tasks)")}
    for name in ("application_kind", "application_key", "changes_json", "changes_observed_at"):
        if name not in columns:
            default = "'[]'" if name == "changes_json" else "''"
            db.execute(f"ALTER TABLE board_tasks ADD COLUMN {name} TEXT NOT NULL DEFAULT {default}")
    for name in ("finished_count", "closed_count"):
        if name not in columns:
            db.execute(f"ALTER TABLE board_tasks ADD COLUMN {name} INTEGER NOT NULL DEFAULT -1")
    db.execute("CREATE INDEX IF NOT EXISTS board_tasks_stage_time ON board_tasks(stage, updated_at DESC)")


def validate_fields(values, *, creating):
    if not isinstance(values, dict) or set(values) - (set(FIELDS) | {"stage"}):
        raise ValueError("Invalid task fields")
    if creating and not {"title", "project", "stage"}.issubset(values):
        raise ValueError("Title, project and stage are required")
    for field, limit in FIELDS.items():
        if field in values and (not isinstance(values[field], str) or len(values[field]) > limit):
            raise ValueError(f"{field} must be text of at most {limit} characters")
    for field in ("title", "project"):
        if field in values and not values[field].strip():
            raise ValueError(f"{field} must not be empty")
    if "stage" in values and values["stage"] not in STAGES:
        raise ValueError("Invalid task stage")
    if "application_kind" in values and values["application_kind"] not in ("", "application", "function"):
        raise ValueError("Invalid application kind")
    if ("application_kind" in values or "application_key" in values) and (
            "application_kind" not in values or "application_key" not in values or
            bool(values["application_key"].strip()) != bool(values["application_kind"])):
        raise ValueError("Application kind and key must be set together")
    return {key: value.strip() if isinstance(value, str) else value for key, value in values.items()}


def list_board(path=None, *, search="", stage="", project="", owner=""):
    if (not isinstance(search, str) or len(search) > 120 or stage and stage not in STAGES or
            not isinstance(project, str) or len(project) > 120 or
            not isinstance(owner, str) or len(owner) > 100):
        raise ValueError("Invalid board filter")
    database = board_path(path)
    if not database.is_file():
        return {"tasks": [], "counts": {key: 0 for key in STAGES},
                "projects": [], "owners": [], "source": "uninitialized"}
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=3)) as db:
        db.row_factory = sqlite3.Row
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "ledger" not in tables:
            raise ValueError("Unrecognized JoyStack ledger")
        tasks = []
        if "board_tasks" in tables:
            for row in db.execute("SELECT * FROM board_tasks"):
                task = {"application_kind": "", "application_key": "", "changes_json": "[]",
                        "changes_observed_at": "", "finished_count": -1, "closed_count": -1,
                        **dict(row), "source": "board"}
                task["changes"] = json.loads(task.pop("changes_json"))
                tasks.append(task)
        repository_names = []
        if "repositories" in tables:
            for row in db.execute("SELECT details FROM repositories"):
                name = json.loads(row[0]).get("name", "")
                if isinstance(name, str) and name.strip():
                    repository_names.append(name.strip())
    tasks = [task for task in tasks if task["stage"] in STAGES]
    project_names = {task["project"].casefold(): task["project"] for task in tasks if task["project"]}
    for name in repository_names:
        project_names.setdefault(name.casefold(), name)
    projects = sorted(project_names.values(), key=str.casefold)
    owners = sorted({task["owner"] for task in tasks if task["owner"]}, key=str.casefold)
    if project:
        tasks = [task for task in tasks if task["project"] == project]
    if owner:
        tasks = [task for task in tasks if task["owner"] == owner]
    if search:
        needle = search.casefold()
        tasks = [task for task in tasks if any(needle in task[key].casefold()
                 for key in ("title", "project", "owner", "next_action", "application_key"))]
    counts = {key: sum(task["stage"] == key for task in tasks) for key in STAGES}
    if stage:
        tasks = [task for task in tasks if task["stage"] == stage]
    tasks.sort(key=lambda row: row["updated_at"], reverse=True)
    return {"tasks": tasks, "counts": counts, "projects": projects,
            "owners": owners, "source": "ledger"}


def save_task(values, *, task_id=None, expected_updated_at=None, path=None):
    values = validate_fields(values, creating=task_id is None)
    if task_id is not None and (not isinstance(task_id, str) or not task_id or
                               not isinstance(expected_updated_at, str) or not expected_updated_at):
        raise ValueError("Task ID and expected update time are required")
    database = board_path(path)
    if task_id is not None and not database.is_file():
        raise ValueError("Task changed or does not exist; refresh the board")
    ledger = worktree_store.WorktreeLedger(checked_path)
    with ledger.locked_index(database) as data:
        if not database.exists():
            ledger.save_index(database, data)
        with closing(sqlite3.connect(database.as_uri() + "?mode=rw", uri=True, timeout=10)) as db:
            with db:
                if task_id is not None and not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='board_tasks'").fetchone():
                    raise ValueError("Task changed or does not exist; refresh the board")
                ensure_table(db)
                now = datetime.now(timezone.utc).isoformat()
                if task_id is None:
                    task_id = str(uuid4())
                    record = {**{key: "" for key in FIELDS}, **values,
                              "id": task_id, "created_at": now, "updated_at": now}
                    db.execute("""INSERT INTO board_tasks
                        (id,title,project,owner,stage,next_action,application_kind,application_key,created_at,updated_at)
                        VALUES (:id,:title,:project,:owner,:stage,:next_action,:application_kind,:application_key,:created_at,:updated_at)""", record)
                else:
                    if not values:
                        raise ValueError("No task changes")
                    current = db.execute("SELECT application_kind,application_key FROM board_tasks WHERE id=?", (task_id,)).fetchone()
                    if current and (values.get("application_kind", current[0]), values.get("application_key", current[1])) != tuple(current):
                        values = {**values, "changes_json": "[]", "changes_observed_at": "",
                                  "finished_count": -1, "closed_count": -1}
                    assignments = ", ".join(f"{key}=?" for key in values)
                    cursor = db.execute(f"UPDATE board_tasks SET {assignments}, updated_at=? "
                                        "WHERE id=? AND updated_at=?",
                                        (*values.values(), now, task_id, expected_updated_at))
                    if cursor.rowcount != 1:
                        raise ValueError("Task changed or does not exist; refresh the board")
                db.row_factory = sqlite3.Row
                return dict(db.execute("SELECT * FROM board_tasks WHERE id=?", (task_id,)).fetchone())


def set_application_changes(task_id, changes, *, kind, key, observed_at,
                            finished_count=-1, closed_count=-1, path=None):
    if (not isinstance(task_id, str) or not task_id or kind not in ("application", "function") or
            not isinstance(key, str) or not key or not isinstance(observed_at, str) or not observed_at or
            not isinstance(changes, list) or len(changes) > 2000 or
            any(type(count) is not int or count < -1 for count in (finished_count, closed_count)) or
            (kind == "application" and (finished_count < 0 or closed_count < 0))):
        raise ValueError("Invalid application change snapshot")
    for change in changes:
        if (not isinstance(change, dict) or set(change) != {"id", "title", "status", "url"} or
                any(not isinstance(value, str) or len(value) > 500 for value in change.values())):
            raise ValueError("Invalid application change")
    database = board_path(path)
    ledger = worktree_store.WorktreeLedger(checked_path)
    with ledger.locked_index(database):
        with closing(sqlite3.connect(database.as_uri() + "?mode=rw", uri=True, timeout=10)) as db:
            with db:
                ensure_table(db)
                result = db.execute("UPDATE board_tasks SET changes_json=?,changes_observed_at=?,"
                                    "finished_count=?,closed_count=? "
                                    "WHERE id=? AND application_kind=? AND application_key=?",
                                    (json.dumps(changes, ensure_ascii=False), observed_at,
                                     finished_count, closed_count, task_id, kind, key))
                if result.rowcount != 1:
                    raise ValueError("Task application changed; refresh the board")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    listing = sub.add_parser("list", help="Read all task stages as JSON")
    listing.add_argument("--stage", choices=STAGES)
    listing.add_argument("--search", default="")
    listing.add_argument("--project", default="")
    listing.add_argument("--owner", default="")
    create = sub.add_parser("create", help="Register a task regardless of its worktree")
    update = sub.add_parser("update", help="Update a task with a checked version")
    update.add_argument("--id", required=True)
    update.add_argument("--expected-updated-at", required=True)
    for command in (create, update):
        for name in FIELDS:
            command.add_argument("--" + name.replace("_", "-"), required=name in ("title", "project") and command is create)
        command.add_argument("--stage", choices=STAGES, required=command is create)
    args = parser.parse_args(argv)
    try:
        if args.command == "list":
            result = list_board(search=args.search, stage=args.stage or "",
                                project=args.project, owner=args.owner)
        else:
            values = {key: getattr(args, key) for key in (*FIELDS, "stage") if getattr(args, key) is not None}
            result = save_task(values, task_id=args.id if args.command == "update" else None,
                               expected_updated_at=args.expected_updated_at if args.command == "update" else None)
        print(json.dumps(result, ensure_ascii=False))
    except (ValueError, OSError, sqlite3.Error, worktree_store.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
