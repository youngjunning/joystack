#!/usr/bin/env python3
"""Manage the JoyStack engineering ledger. Pass worktrees --help for operations."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys

from spotlight_store import SCHEMA_VERSION as SPOTLIGHT_SCHEMA_VERSION, checked_path
import worktree_store


def status(as_json):
    path = checked_path(worktree_store.default_index(), "ledger")
    ledger = worktree_store.WorktreeLedger(checked_path)
    ledger.check_sidecars(path)
    if path.exists():
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            db.execute("BEGIN")
            if db.execute("SELECT version FROM ledger").fetchall() != [(1,)]:
                raise ValueError("unsupported ledger schema")
            spotlight_tables = {row[0] for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name IN ('ledger_meta','captures')")}
            if spotlight_tables:
                if spotlight_tables != {"ledger_meta", "captures"}:
                    raise ValueError("incomplete Spotlight schema")
                versions = db.execute("SELECT value FROM ledger_meta WHERE key='schema_version'").fetchall()
                if versions != [(str(SPOTLIGHT_SCHEMA_VERSION),)]:
                    raise ValueError("unsupported Spotlight schema")
            counts = {table: db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                      for table in ("repositories", "worktrees", "delivery_links")}
            counts["captures"] = db.execute("SELECT count(*) FROM captures").fetchone()[0] if spotlight_tables else 0
        storage = "sqlite"
    else:
        data = ledger.load_index(path)
        storage = "legacy-json" if ledger.legacy_path(path).exists() else "uninitialized"
        counts = {"repositories": len(data["repositories"]), "worktrees": len(data["worktrees"]),
                  "delivery_links": sum(len(row.get("delivery_links", [])) for row in data["worktrees"].values()),
                  "captures": 0}
    result = {"index": str(path), "storage": storage, **counts}
    print(json.dumps(result) if as_json else
          "{index} ({storage})\n{repositories} repositories, {worktrees} worktrees, "
          "{delivery_links} delivery links, {captures} captures".format(**result))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("domain", choices=["status", "worktrees", "spotlight"])
    cli.add_argument("arguments", nargs=argparse.REMAINDER)
    args = cli.parse_args()
    if args.domain == "status":
        options = argparse.ArgumentParser(prog="ledger.py status")
        options.add_argument("--json", action="store_true")
        try:
            status(options.parse_args(args.arguments).json)
        except (worktree_store.Error, OSError, ValueError, sqlite3.Error) as exc:
            cli.error(str(exc))
        return
    core = Path(__file__).resolve().parents[1]
    name, entry = ("worktree", "worktrees.py") if args.domain == "worktrees" else ("spotlight", "archive.py")
    variable = f"JOYSTACK_{name.upper()}_SKILL_DIR"
    configured = os.environ.get(variable)
    owner = Path(configured).expanduser() if configured else core.parent / f"joy-{name}"
    if not owner.is_absolute():
        cli.error(f"{variable} must be an absolute skill directory")
    script = owner / "scripts" / entry
    client = "ledger_client.py" if name == "worktree" else "spotlight_ledger_client.py"
    if not script.is_file() or not (owner / "SKILL.md").is_file() or not (script.parent / client).is_file():
        cli.error(f"Install the matching joy-{name} module or set {variable} to its directory")
    env = {**os.environ, "JOYSTACK_CORE_SKILL_DIR": str(core)}
    os.execve(sys.executable, [sys.executable, str(script), *args.arguments], env)


if __name__ == "__main__":
    main()
