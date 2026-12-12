"""SQLite storage for the local worktree ledger. The CLI owns the lifecycle lock."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile


SCHEMA = """
CREATE TABLE ledger (version INTEGER PRIMARY KEY, legacy_sha256 TEXT);
CREATE TABLE repositories (id TEXT PRIMARY KEY, details TEXT NOT NULL);
CREATE TABLE worktrees (
    path TEXT PRIMARY KEY, repository_id TEXT NOT NULL REFERENCES repositories(id),
    task TEXT NOT NULL, state TEXT NOT NULL, details TEXT NOT NULL
);
CREATE INDEX worktrees_repo_state ON worktrees(repository_id, state);
CREATE TABLE delivery_links (
    path TEXT NOT NULL REFERENCES worktrees(path) ON DELETE CASCADE,
    provider TEXT NOT NULL, kind TEXT NOT NULL, id TEXT NOT NULL,
    status TEXT NOT NULL, observed_at TEXT NOT NULL, position INTEGER NOT NULL,
    details TEXT NOT NULL, PRIMARY KEY (path, provider, kind, id)
);
CREATE INDEX delivery_link_id ON delivery_links(id);
"""


def is_database(path):
    with path.open("rb") as stream:
        return stream.read(16) == b"SQLite format 3\x00"


def sql_text(value):
    # Git paths and refs may contain undecodable filesystem bytes on Unix.
    try:
        value.encode("utf-8")
        return value
    except UnicodeEncodeError:
        return value.encode("utf-8", errors="surrogatepass")


def decode_row(cursor, row):
    return tuple(v.decode("utf-8", errors="surrogatepass") if isinstance(v, bytes) else v for v in row)


def unpack(db):
    data = {"version": 1, "repositories": {}, "worktrees": {}}
    for key, details in db.execute("SELECT id, details FROM repositories"):
        data["repositories"][key] = {**json.loads(details), "id": key}
    for path, repo, task, state, details in db.execute(
            "SELECT path, repository_id, task, state, details FROM worktrees"):
        data["worktrees"][path] = {**json.loads(details), "path": path, "repository_id": repo,
                                   "task": task, "state": state}
    for path, provider, kind, key, status, observed, details in db.execute(
            "SELECT path, provider, kind, id, status, observed_at, details FROM delivery_links ORDER BY path, position"):
        data["worktrees"][path]["delivery_links"].append(
            {**json.loads(details), "provider": provider, "kind": kind, "id": key,
             "status": status, "observed_at": observed})
    return data


def read(path, legacy_digest, *, writable=False):
    # Writers can recover a hot journal under the lifecycle lock.
    mode = "rw" if writable else "ro"
    with closing(sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True)) as db:
        db.row_factory = decode_row
        db.execute("BEGIN")
        rows = db.execute("SELECT version, legacy_sha256 FROM ledger").fetchall()
        if len(rows) != 1 or rows[0][0] != 1:
            raise ValueError("unsupported SQLite ledger schema")
        if legacy_digest is not None and rows[0][1] != legacy_digest:
            raise ValueError("legacy JSON changed after migration; reconcile the two copies")
        return unpack(db)


def synchronize(db, data):
    previous = unpack(db)
    for path in previous["worktrees"].keys() - data["worktrees"].keys():
        db.execute("DELETE FROM worktrees WHERE path=?", (sql_text(path),))
    for key in previous["repositories"].keys() - data["repositories"].keys():
        db.execute("DELETE FROM repositories WHERE id=?", (sql_text(key),))
    for key, repo in data["repositories"].items():
        if repo != previous["repositories"].get(key):
            details = {k: v for k, v in repo.items() if k != "id"}
            db.execute("INSERT INTO repositories VALUES (?,?) ON CONFLICT(id) DO UPDATE SET details=excluded.details",
                       (sql_text(key), json.dumps(details)))
    for path, entry in data["worktrees"].items():
        if entry == previous["worktrees"].get(path):
            continue
        details = dict(entry)
        columns = [sql_text(details.pop(k)) for k in ("path", "repository_id", "task", "state")]
        links = details.get("delivery_links", [])
        if "delivery_links" in details:
            details["delivery_links"] = []
        db.execute("DELETE FROM worktrees WHERE path=?", (sql_text(path),))
        db.execute("INSERT INTO worktrees VALUES (?,?,?,?,?)", (*columns, json.dumps(details)))
        for pos, link in enumerate(links):
            extra = dict(link)
            values = [sql_text(extra.pop(k)) for k in ("provider", "kind", "id", "status", "observed_at")]
            db.execute("INSERT INTO delivery_links VALUES (?,?,?,?,?,?,?,?)",
                       (sql_text(path), *values, pos, json.dumps(extra)))


def write(path, data, *, initialize, legacy_digest=None):
    target = path
    if initialize:
        fd, name = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
        os.close(fd)
        target = Path(name)
    try:
        with closing(sqlite3.connect(target.as_uri() + "?mode=rw", uri=True)) as db:
            db.row_factory = decode_row
            db.execute("PRAGMA foreign_keys=ON")
            if initialize:
                db.executescript(SCHEMA)
                db.execute("INSERT INTO ledger VALUES (1,?)", (legacy_digest,))
            with db:
                synchronize(db, data)
            if initialize and unpack(db) != data:
                raise ValueError("SQLite migration readback differs from input")
        if initialize:
            os.replace(target, path)
    finally:
        if initialize:
            target.unlink(missing_ok=True)
