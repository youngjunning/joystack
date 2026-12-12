"""Spotlight schema and upgrade path in the shared JoyStack SQLite ledger."""
from pathlib import Path
import os
import sqlite3

import worktree_store
import state_layout

SCHEMA_VERSION = 1


def private_directory(path: Path) -> None:
    checked_path(path, "private directory")
    if path.is_symlink():
        raise ValueError(f"archive directory must not be a symlink: {path}")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not path.is_dir():
        raise ValueError(f"archive path is not a directory: {path}")
    path.chmod(0o700)


def create_schema(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS ledger_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS imported_archives (root TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS captures (
            archive_root TEXT NOT NULL,
            capture_id TEXT NOT NULL,
            record_version INTEGER NOT NULL,
            captured_at TEXT NOT NULL,
            archived_at TEXT NOT NULL,
            project TEXT NOT NULL,
            task TEXT NOT NULL,
            step TEXT NOT NULL,
            environment TEXT NOT NULL,
            outcome TEXT NOT NULL CHECK (outcome IN ('before', 'success', 'failure', 'pending')),
            source_url TEXT NOT NULL,
            note TEXT NOT NULL,
            privacy TEXT NOT NULL,
            image_path TEXT NOT NULL,
            sidecar_path TEXT NOT NULL,
            width INTEGER NOT NULL,
            height INTEGER NOT NULL,
            sha256 TEXT NOT NULL,
            repository TEXT NOT NULL,
            branch TEXT NOT NULL,
            commit_sha TEXT NOT NULL,
            page_title TEXT NOT NULL,
            viewport TEXT NOT NULL,
            capture_group_id TEXT NOT NULL,
            state TEXT NOT NULL CHECK (state IN ('before', 'choice', 'result', 'failure')),
            sequence_index INTEGER,
            what_visible TEXT NOT NULL,
            what_proves TEXT NOT NULL,
            why_captured TEXT NOT NULL,
            known_gaps TEXT NOT NULL,
            suggested_caption TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (archive_root, capture_id),
            UNIQUE (archive_root, image_path),
            UNIQUE (archive_root, sidecar_path)
        );
        CREATE INDEX IF NOT EXISTS captures_project_time ON captures(project, captured_at DESC);
        CREATE INDEX IF NOT EXISTS captures_group_sequence
            ON captures(capture_group_id, sequence_index, captured_at);
        CREATE TABLE IF NOT EXISTS capture_topics (
            archive_root TEXT NOT NULL,
            capture_id TEXT NOT NULL,
            topic TEXT NOT NULL,
            PRIMARY KEY (archive_root, capture_id, topic),
            FOREIGN KEY (archive_root, capture_id) REFERENCES captures(archive_root, capture_id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS capture_topics_topic ON capture_topics(topic);
        CREATE TABLE IF NOT EXISTS capture_relations (
            archive_root TEXT NOT NULL,
            relation_id TEXT NOT NULL,
            source_capture_id TEXT NOT NULL,
            target_capture_id TEXT NOT NULL,
            relation_type TEXT NOT NULL CHECK (
                relation_type IN ('before', 'after', 'choice', 'result', 'failure', 'supports', 'variant')
            ),
            note TEXT NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY (archive_root, relation_id),
            UNIQUE (archive_root, source_capture_id, target_capture_id, relation_type),
            FOREIGN KEY (archive_root, source_capture_id) REFERENCES captures(archive_root, capture_id) ON DELETE CASCADE,
            FOREIGN KEY (archive_root, target_capture_id) REFERENCES captures(archive_root, capture_id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS article_usages (
            archive_root TEXT NOT NULL,
            usage_id TEXT NOT NULL,
            capture_id TEXT NOT NULL,
            article_id TEXT NOT NULL,
            article_path TEXT NOT NULL,
            placement TEXT NOT NULL,
            caption TEXT NOT NULL,
            note TEXT NOT NULL,
            used_at TEXT NOT NULL,
            PRIMARY KEY (archive_root, usage_id),
            UNIQUE (archive_root, capture_id, article_id, placement),
            FOREIGN KEY (archive_root, capture_id) REFERENCES captures(archive_root, capture_id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS article_usages_article ON article_usages(article_id, used_at DESC);
        """
    )
    try:
        connection.execute(
            """CREATE VIRTUAL TABLE IF NOT EXISTS captures_fts USING fts5(
                archive_root UNINDEXED, capture_id UNINDEXED, project, task, step, environment, note, page_title,
                what_visible, what_proves, why_captured, known_gaps, suggested_caption,
                article_topics, tokenize='trigram'
            )"""
        )
        tokenizer = "trigram"
    except sqlite3.OperationalError:
        connection.execute(
            """CREATE VIRTUAL TABLE IF NOT EXISTS captures_fts USING fts5(
                archive_root UNINDEXED, capture_id UNINDEXED, project, task, step, environment, note, page_title,
                what_visible, what_proves, why_captured, known_gaps, suggested_caption,
                article_topics, tokenize='unicode61'
            )"""
        )
        tokenizer = "unicode61"
    connection.execute(
        "INSERT OR REPLACE INTO ledger_meta(key, value) VALUES('schema_version', ?)",
        (str(SCHEMA_VERSION),),
    )
    connection.execute(
        "INSERT OR REPLACE INTO ledger_meta(key, value) VALUES('fts_tokenizer', ?)",
        (tokenizer,),
    )


def checked_path(path, label):
    location = Path(path).expanduser().resolve()
    workspace = os.environ.get("JOYSTACK_WORKSPACE")
    if workspace and not location.is_relative_to(Path(workspace).expanduser().resolve()):
        raise ValueError(f"Workspace boundary: {label} outside the approved directory")
    return location


def import_archive(db, root, source):
    # Keep the source untouched. Read its committed WAL through SQLite and
    # commit the rows, search projection and completion marker together.
    db.execute("ATTACH DATABASE ? AS old", (source.as_uri() + "?mode=ro",))
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM imported_archives WHERE root=?", (str(root),)).fetchone():
                return
            if db.execute("PRAGMA old.user_version").fetchone()[0] != SCHEMA_VERSION:
                raise ValueError("unsupported legacy Spotlight schema")
            for table in ("captures", "capture_topics", "capture_relations", "article_usages", "captures_fts"):
                db.execute(f"INSERT INTO main.{table} SELECT ?, legacy.* FROM old.{table} legacy", (str(root),))
                if db.execute(f"SELECT ?, legacy.* FROM old.{table} legacy "
                              f"EXCEPT SELECT * FROM main.{table} WHERE archive_root=? LIMIT 1",
                              (str(root), str(root))).fetchone():
                    raise ValueError(f"Spotlight import readback failed for {table}")
            db.execute("INSERT INTO imported_archives VALUES (?)", (str(root),))
    finally:
        db.execute("DETACH DATABASE old")


def open_database(root):
    checked_path(root, "archive root")
    private_directory(root)
    root = root.resolve()
    path = worktree_store.default_index().absolute()
    state_layout.ensure_current(checked_path(path.parent, "ledger directory"))
    source = root / "spotlight.sqlite3"
    for file in (path, source):
        checked_path(file, "ledger")
        for suffix in ("", "-wal", "-shm", "-journal"):
            if Path(str(file) + suffix).is_symlink():
                raise ValueError("ledger files must not be symlinks")
    private_directory(path.parent)
    if not path.exists():
        ledger = worktree_store.WorktreeLedger(checked_path)
        try:
            with ledger.locked_index(path) as data:
                if not path.exists():
                    ledger.save_index(path, data)
        except worktree_store.Error as exc:
            raise sqlite3.DatabaseError(str(exc)) from exc
    path.chmod(0o600)
    db = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=10)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        if [row[0] for row in db.execute("SELECT version FROM ledger")] != [1]:
            raise ValueError("unsupported JoyStack worktree schema")
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='ledger_meta'").fetchone():
            with db:
                create_schema(db)
        else:
            version = db.execute("SELECT value FROM ledger_meta WHERE key='schema_version'").fetchone()
            if version is None:
                # DDL from a concurrent or interrupted first open may already exist.
                with db:
                    create_schema(db)
            elif version[0] != str(SCHEMA_VERSION):
                raise ValueError("unsupported JoyStack Spotlight schema")
        if source.exists() and not db.execute(
                "SELECT 1 FROM imported_archives WHERE root=?", (str(root),)).fetchone():
            import_archive(db, root, source)
        db.create_function("archive_root", 0, lambda: str(root))
        db.execute("""CREATE TEMP VIEW archive_captures AS SELECT * FROM captures
                      WHERE archive_root=archive_root()""")
        return db
    except BaseException:
        db.close()
        raise
