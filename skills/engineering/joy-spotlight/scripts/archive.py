#!/usr/bin/env python3
"""Keep private, searchable evidence screenshots from automated UI work."""

import argparse
from datetime import date, datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys
from urllib.parse import urlsplit
from uuid import uuid4

from PIL import Image


DEFAULT_ROOT = Path.home() / ".joyally" / "spotlight"
DATABASE_NAME = "spotlight.sqlite3"
SCHEMA_VERSION = 1
FORMATS = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp"}
CAPTURE_STATES = ("before", "choice", "result", "failure")
RELATION_TYPES = ("before", "after", "choice", "result", "failure", "supports", "variant")
CAPTURE_COLUMNS = (
    "capture_id", "record_version", "captured_at", "archived_at", "project", "task",
    "step", "environment", "outcome", "source_url", "note", "privacy", "image_path",
    "sidecar_path", "width", "height", "sha256", "repository", "branch", "commit_sha",
    "page_title", "viewport", "capture_group_id", "state", "sequence_index", "what_visible",
    "what_proves", "why_captured", "known_gaps", "suggested_caption", "created_at", "updated_at",
)


def private_directory(path: Path) -> None:
    if path.is_symlink():
        raise ValueError(f"archive directory must not be a symlink: {path}")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not path.is_dir():
        raise ValueError(f"archive path is not a directory: {path}")
    path.chmod(0o700)


def slug(value: str) -> str:
    return re.sub(r"[_\W]+", "-", value.lower(), flags=re.UNICODE).strip("-")[:40] or "capture"


def image_format(path: Path) -> tuple[str, int, int]:
    with Image.open(path) as image:
        fmt = image.format
        size = image.size
        image.verify()
    if fmt not in FORMATS:
        raise ValueError("screenshot must be PNG, JPEG, or WebP")
    return FORMATS[fmt], *size


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def arg(args: argparse.Namespace, name: str, default=None):
    return getattr(args, name, default)


def text_arg(args: argparse.Namespace, name: str) -> str:
    return str(arg(args, name, "") or "").strip()


def topics_arg(args: argparse.Namespace) -> list[str]:
    values = arg(args, "article_topic", []) or []
    return list(dict.fromkeys(value.strip() for value in values if value.strip()))


def default_state(outcome: str) -> str:
    return {"before": "before", "success": "result", "failure": "failure", "pending": "choice"}[outcome]


def database_path(root: Path) -> Path:
    return root / DATABASE_NAME


def create_schema(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS ledger_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS captures (
            capture_id TEXT PRIMARY KEY,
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
            image_path TEXT NOT NULL UNIQUE,
            sidecar_path TEXT NOT NULL UNIQUE,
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
            updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS captures_project_time ON captures(project, captured_at DESC);
        CREATE INDEX IF NOT EXISTS captures_group_sequence
            ON captures(capture_group_id, sequence_index, captured_at);
        CREATE TABLE IF NOT EXISTS capture_topics (
            capture_id TEXT NOT NULL REFERENCES captures(capture_id) ON DELETE CASCADE,
            topic TEXT NOT NULL,
            PRIMARY KEY (capture_id, topic)
        );
        CREATE INDEX IF NOT EXISTS capture_topics_topic ON capture_topics(topic);
        CREATE TABLE IF NOT EXISTS capture_relations (
            relation_id TEXT PRIMARY KEY,
            source_capture_id TEXT NOT NULL REFERENCES captures(capture_id) ON DELETE CASCADE,
            target_capture_id TEXT NOT NULL REFERENCES captures(capture_id) ON DELETE CASCADE,
            relation_type TEXT NOT NULL CHECK (
                relation_type IN ('before', 'after', 'choice', 'result', 'failure', 'supports', 'variant')
            ),
            note TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE (source_capture_id, target_capture_id, relation_type)
        );
        CREATE TABLE IF NOT EXISTS article_usages (
            usage_id TEXT PRIMARY KEY,
            capture_id TEXT NOT NULL REFERENCES captures(capture_id) ON DELETE CASCADE,
            article_id TEXT NOT NULL,
            article_path TEXT NOT NULL,
            placement TEXT NOT NULL,
            caption TEXT NOT NULL,
            note TEXT NOT NULL,
            used_at TEXT NOT NULL,
            UNIQUE (capture_id, article_id, placement)
        );
        CREATE INDEX IF NOT EXISTS article_usages_article ON article_usages(article_id, used_at DESC);
        """
    )
    try:
        connection.execute(
            """CREATE VIRTUAL TABLE IF NOT EXISTS captures_fts USING fts5(
                capture_id UNINDEXED, project, task, step, environment, note, page_title,
                what_visible, what_proves, why_captured, known_gaps, suggested_caption,
                article_topics, tokenize='trigram'
            )"""
        )
        tokenizer = "trigram"
    except sqlite3.OperationalError:
        connection.execute(
            """CREATE VIRTUAL TABLE IF NOT EXISTS captures_fts USING fts5(
                capture_id UNINDEXED, project, task, step, environment, note, page_title,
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
    connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def open_database(root: Path) -> sqlite3.Connection:
    private_directory(root)
    path = database_path(root)
    if path.is_symlink():
        raise ValueError("spotlight database must not be a symlink")
    connection = sqlite3.connect(path, timeout=5)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 5000")
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA synchronous = FULL")
    with connection:
        create_schema(connection)
    path.chmod(0o600)
    return connection


def legacy_capture_id(root: Path, sidecar: Path) -> str:
    try:
        identity = str(sidecar.relative_to(root))
    except ValueError:
        identity = str(sidecar)
    return "legacy_" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]


def normalize_record(record: dict, root: Path, sidecar: Path) -> dict:
    image = Path(record["image"])
    if not image.is_file() or image.parent != sidecar.parent or image.stem != sidecar.stem:
        raise ValueError("sidecar image is missing or does not match")
    outcome = str(record["outcome"])
    state = str(record.get("state") or default_state(outcome))
    if state not in CAPTURE_STATES:
        raise ValueError(f"invalid capture state: {state}")
    topics = record.get("article_topics", [])
    if not isinstance(topics, list) or any(not isinstance(item, str) for item in topics):
        raise ValueError("article_topics must be a string list")
    normalized = {
        "capture_id": str(record.get("capture_id") or legacy_capture_id(root, sidecar)),
        "version": int(record.get("version", 1)),
        "captured_at": str(record["captured_at"]),
        "archived_at": str(record.get("archived_at", record["captured_at"])),
        "project": str(record["project"]),
        "task": str(record["task"]),
        "step": str(record["step"]),
        "environment": str(record.get("environment", "")),
        "outcome": outcome,
        "source_url": str(record.get("source_url", "")),
        "note": str(record.get("note", "")),
        "privacy": str(record.get("privacy", "private; review before sharing")),
        "image": str(image),
        "width": int(record["width"]),
        "height": int(record["height"]),
        "sha256": str(record["sha256"]),
        "repository": str(record.get("repository", "")),
        "branch": str(record.get("branch", "")),
        "commit_sha": str(record.get("commit_sha", "")),
        "page_title": str(record.get("page_title", "")),
        "viewport": str(record.get("viewport", "")),
        "capture_group_id": str(record.get("capture_group_id", "")),
        "state": state,
        "sequence_index": record.get("sequence_index"),
        "what_visible": str(record.get("what_visible", "")),
        "what_proves": str(record.get("what_proves", "")),
        "why_captured": str(record.get("why_captured", "")),
        "known_gaps": str(record.get("known_gaps", "")),
        "suggested_caption": str(record.get("suggested_caption", "")),
        "article_topics": list(dict.fromkeys(item.strip() for item in topics if item.strip())),
    }
    if normalized["sequence_index"] is not None:
        normalized["sequence_index"] = int(normalized["sequence_index"])
    return normalized


def capture_values(record: dict, sidecar: Path, now: str) -> dict:
    return {
        "capture_id": record["capture_id"], "record_version": record["version"],
        "captured_at": record["captured_at"], "archived_at": record["archived_at"],
        "project": record["project"], "task": record["task"], "step": record["step"],
        "environment": record["environment"], "outcome": record["outcome"],
        "source_url": record["source_url"], "note": record["note"], "privacy": record["privacy"],
        "image_path": record["image"], "sidecar_path": str(sidecar), "width": record["width"],
        "height": record["height"], "sha256": record["sha256"],
        "repository": record["repository"], "branch": record["branch"],
        "commit_sha": record["commit_sha"], "page_title": record["page_title"],
        "viewport": record["viewport"], "capture_group_id": record["capture_group_id"],
        "state": record["state"], "sequence_index": record["sequence_index"],
        "what_visible": record["what_visible"], "what_proves": record["what_proves"],
        "why_captured": record["why_captured"], "known_gaps": record["known_gaps"],
        "suggested_caption": record["suggested_caption"], "created_at": now, "updated_at": now,
    }


def upsert_capture(connection: sqlite3.Connection, record: dict, sidecar: Path) -> None:
    now = datetime.now().astimezone().isoformat(timespec="microseconds")
    values = capture_values(record, sidecar, now)
    assignments = ", ".join(
        f"{column}=excluded.{column}" for column in CAPTURE_COLUMNS
        if column not in ("capture_id", "created_at")
    )
    columns = ", ".join(CAPTURE_COLUMNS)
    placeholders = ", ".join(f":{column}" for column in CAPTURE_COLUMNS)
    connection.execute(
        f"INSERT INTO captures({columns}) VALUES({placeholders}) "
        f"ON CONFLICT(capture_id) DO UPDATE SET {assignments}",
        values,
    )
    connection.execute("DELETE FROM capture_topics WHERE capture_id = ?", (record["capture_id"],))
    connection.executemany(
        "INSERT INTO capture_topics(capture_id, topic) VALUES(?, ?)",
        ((record["capture_id"], topic) for topic in record["article_topics"]),
    )
    connection.execute("DELETE FROM captures_fts WHERE capture_id = ?", (record["capture_id"],))
    connection.execute(
        """INSERT INTO captures_fts(
            capture_id, project, task, step, environment, note, page_title, what_visible,
            what_proves, why_captured, known_gaps, suggested_caption, article_topics
        ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            record["capture_id"], record["project"], record["task"], record["step"],
            record["environment"], record["note"], record["page_title"], record["what_visible"],
            record["what_proves"], record["why_captured"], record["known_gaps"],
            record["suggested_caption"], " ".join(record["article_topics"]),
        ),
    )


def index_record(root: Path, record: dict, sidecar: Path) -> None:
    connection = open_database(root)
    try:
        with connection:
            upsert_capture(connection, record, sidecar)
    finally:
        connection.close()


def save(args: argparse.Namespace) -> dict:
    source = args.input.expanduser().resolve(strict=True)
    if not source.is_file():
        raise ValueError("input must be a screenshot file")
    extension, width, height = image_format(source)
    if text_arg(args, "url") and (urlsplit(text_arg(args, "url")).query or urlsplit(text_arg(args, "url")).fragment):
        raise ValueError("source URL must omit query and fragment")
    root = args.root.expanduser()
    if root == DEFAULT_ROOT:
        private_directory(root.parent)
    private_directory(root)
    now = datetime.now().astimezone()
    captured_at = text_arg(args, "captured_at") or now.isoformat(timespec="microseconds")
    try:
        date.fromisoformat(captured_at[:10])
        if len(captured_at) > 10:
            datetime.fromisoformat(captured_at)
    except ValueError as error:
        raise ValueError("captured-at must be an ISO date or date-time") from error
    folder = root / now.strftime("%Y") / now.strftime("%m") / now.strftime("%d")
    for directory in (folder.parent.parent, folder.parent, folder):
        private_directory(directory)
    name = f"{now.strftime('%Y%m%dT%H%M%S%f')}-{slug(args.project)}-{slug(args.step)}-{uuid4().hex[:8]}"
    target = folder / f"{name}{extension}"
    sidecar = folder / f"{name}.json"
    record = {
        "version": 2, "capture_id": uuid4().hex, "captured_at": captured_at,
        "archived_at": now.isoformat(timespec="microseconds"), "project": args.project.strip(),
        "task": args.task.strip(), "step": args.step.strip(), "environment": args.environment.strip(),
        "outcome": args.outcome, "source_url": text_arg(args, "url"), "note": text_arg(args, "note"),
        "privacy": "private; review before sharing", "image": str(target), "width": width,
        "height": height, "sha256": digest(source), "repository": text_arg(args, "repository"),
        "branch": text_arg(args, "branch"), "commit_sha": text_arg(args, "commit_sha"),
        "page_title": text_arg(args, "page_title"), "viewport": text_arg(args, "viewport"),
        "capture_group_id": text_arg(args, "capture_group_id"),
        "state": text_arg(args, "state") or default_state(args.outcome),
        "sequence_index": arg(args, "sequence_index"), "what_visible": text_arg(args, "what_visible"),
        "what_proves": text_arg(args, "what_proves"), "why_captured": text_arg(args, "why_captured"),
        "known_gaps": text_arg(args, "known_gaps"),
        "suggested_caption": text_arg(args, "suggested_caption"),
        "article_topics": topics_arg(args),
    }
    try:
        with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as output:
            with source.open("rb") as original:
                shutil.copyfileobj(original, output)
        with os.fdopen(os.open(sidecar, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as output:
            json.dump(record, output, ensure_ascii=False, indent=2)
            output.write("\n")
        normalized = normalize_record(record, root, sidecar)
        index_record(root, normalized, sidecar)
    except BaseException:
        target.unlink(missing_ok=True)
        sidecar.unlink(missing_ok=True)
        raise
    return record


def migrate(args: argparse.Namespace) -> dict:
    root = args.root.expanduser()
    connection = open_database(root)
    inserted = 0
    updated = 0
    skipped = []
    try:
        for sidecar in root.glob("[0-9][0-9][0-9][0-9]/*/*/*.json"):
            try:
                record = normalize_record(json.loads(sidecar.read_text(encoding="utf-8")), root, sidecar)
                if args.verify and digest(Path(record["image"])) != record["sha256"]:
                    raise ValueError("hash mismatch")
                exists = connection.execute(
                    "SELECT 1 FROM captures WHERE capture_id = ? OR sidecar_path = ?",
                    (record["capture_id"], str(sidecar)),
                ).fetchone()
                with connection:
                    upsert_capture(connection, record, sidecar)
                updated += int(exists is not None)
                inserted += int(exists is None)
            except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
                skipped.append({"sidecar": str(sidecar), "error": str(error)})
    finally:
        total = connection.execute("SELECT COUNT(*) FROM captures").fetchone()[0]
        connection.close()
    return {"inserted": inserted, "updated": updated, "skipped": skipped, "total": total}


def record_from_row(connection: sqlite3.Connection, row: sqlite3.Row) -> dict:
    topics = [item[0] for item in connection.execute(
        "SELECT topic FROM capture_topics WHERE capture_id = ? ORDER BY topic", (row["capture_id"],)
    )]
    return {
        "version": row["record_version"], "capture_id": row["capture_id"],
        "captured_at": row["captured_at"], "archived_at": row["archived_at"],
        "project": row["project"], "task": row["task"], "step": row["step"],
        "environment": row["environment"], "outcome": row["outcome"],
        "source_url": row["source_url"], "note": row["note"], "privacy": row["privacy"],
        "image": row["image_path"], "width": row["width"], "height": row["height"],
        "sha256": row["sha256"], "repository": row["repository"], "branch": row["branch"],
        "commit_sha": row["commit_sha"], "page_title": row["page_title"],
        "viewport": row["viewport"], "capture_group_id": row["capture_group_id"],
        "state": row["state"], "sequence_index": row["sequence_index"],
        "what_visible": row["what_visible"], "what_proves": row["what_proves"],
        "why_captured": row["why_captured"], "known_gaps": row["known_gaps"],
        "suggested_caption": row["suggested_caption"], "article_topics": topics,
    }


def find(args: argparse.Namespace) -> list[dict]:
    root = args.root.expanduser()
    if not root.exists():
        return []
    connection = open_database(root)
    clauses = []
    parameters: list[object] = []
    if args.project:
        clauses.append("lower(c.project) LIKE lower(?)")
        parameters.append(f"%{args.project}%")
    if args.task:
        clauses.append("lower(c.task) LIKE lower(?)")
        parameters.append(f"%{args.task}%")
    if args.since:
        date.fromisoformat(args.since)
        clauses.append("substr(c.captured_at, 1, 10) >= ?")
        parameters.append(args.since)
    if args.capture_group_id:
        clauses.append("c.capture_group_id = ?")
        parameters.append(args.capture_group_id)
    if args.state:
        clauses.append("c.state = ?")
        parameters.append(args.state)
    if args.article_topic:
        clauses.append(
            "EXISTS (SELECT 1 FROM capture_topics t WHERE t.capture_id = c.capture_id AND lower(t.topic) LIKE lower(?))"
        )
        parameters.append(f"%{args.article_topic}%")
    if args.query:
        if len(args.query) >= 3:
            clauses.append("c.capture_id IN (SELECT capture_id FROM captures_fts WHERE captures_fts MATCH ?)")
            parameters.append('"' + args.query.replace('"', '""') + '"')
        else:
            searchable = (
                "c.project || ' ' || c.task || ' ' || c.step || ' ' || c.environment || ' ' || "
                "c.note || ' ' || c.page_title || ' ' || c.what_visible || ' ' || c.what_proves || ' ' || "
                "c.why_captured || ' ' || c.known_gaps || ' ' || c.suggested_caption"
            )
            clauses.append(f"lower({searchable}) LIKE lower(?)")
            parameters.append(f"%{args.query}%")
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    rows = connection.execute(
        "SELECT c.* FROM captures c" + where + " ORDER BY c.archived_at DESC LIMIT ?",
        (*parameters, args.limit),
    ).fetchall()
    matches = []
    try:
        for row in rows:
            record = record_from_row(connection, row)
            image = Path(record["image"])
            if not image.is_file():
                continue
            if args.verify and digest(image) != record["sha256"]:
                print(f"hash mismatch: {image}", file=sys.stderr)
                continue
            matches.append(record)
    finally:
        connection.close()
    return matches


def relate(args: argparse.Namespace) -> dict:
    connection = open_database(args.root.expanduser())
    now = datetime.now().astimezone().isoformat(timespec="microseconds")
    relation_id = uuid4().hex
    try:
        with connection:
            for capture_id in (args.source, args.target):
                if not connection.execute("SELECT 1 FROM captures WHERE capture_id = ?", (capture_id,)).fetchone():
                    raise ValueError(f"unknown capture id: {capture_id}")
            connection.execute(
                """INSERT INTO capture_relations(
                    relation_id, source_capture_id, target_capture_id, relation_type, note, created_at
                ) VALUES(?, ?, ?, ?, ?, ?)
                ON CONFLICT(source_capture_id, target_capture_id, relation_type)
                DO UPDATE SET note=excluded.note""",
                (relation_id, args.source, args.target, args.relation_type, args.note.strip(), now),
            )
        row = connection.execute(
            """SELECT relation_id, source_capture_id, target_capture_id, relation_type, note, created_at
               FROM capture_relations
               WHERE source_capture_id = ? AND target_capture_id = ? AND relation_type = ?""",
            (args.source, args.target, args.relation_type),
        ).fetchone()
        return dict(row)
    finally:
        connection.close()


def record_usage(args: argparse.Namespace) -> dict:
    connection = open_database(args.root.expanduser())
    now = datetime.now().astimezone().isoformat(timespec="microseconds")
    usage_id = uuid4().hex
    try:
        with connection:
            if not connection.execute("SELECT 1 FROM captures WHERE capture_id = ?", (args.capture_id,)).fetchone():
                raise ValueError(f"unknown capture id: {args.capture_id}")
            connection.execute(
                """INSERT INTO article_usages(
                    usage_id, capture_id, article_id, article_path, placement, caption, note, used_at
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(capture_id, article_id, placement)
                DO UPDATE SET article_path=excluded.article_path, caption=excluded.caption,
                              note=excluded.note, used_at=excluded.used_at""",
                (
                    usage_id, args.capture_id, args.article_id, args.article_path.strip(),
                    args.placement.strip(), args.caption.strip(), args.note.strip(), now,
                ),
            )
        row = connection.execute(
            """SELECT usage_id, capture_id, article_id, article_path, placement, caption, note, used_at
               FROM article_usages WHERE capture_id = ? AND article_id = ? AND placement = ?""",
            (args.capture_id, args.article_id, args.placement.strip()),
        ).fetchone()
        return dict(row)
    finally:
        connection.close()


def add_context_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--repository", default="")
    parser.add_argument("--branch", default="")
    parser.add_argument("--commit-sha", default="")
    parser.add_argument("--page-title", default="")
    parser.add_argument("--viewport", default="")
    parser.add_argument("--capture-group-id", default="")
    parser.add_argument("--state", choices=CAPTURE_STATES, default="")
    parser.add_argument("--sequence-index", type=int)
    parser.add_argument("--what-visible", default="")
    parser.add_argument("--what-proves", default="")
    parser.add_argument("--why-captured", default="")
    parser.add_argument("--known-gaps", default="")
    parser.add_argument("--suggested-caption", default="")
    parser.add_argument("--article-topic", action="append", default=[])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="private archive root")
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("save", help="archive one observed screenshot and index it in SQLite")
    add.add_argument("--input", required=True, type=Path)
    add.add_argument("--project", required=True)
    add.add_argument("--task", required=True)
    add.add_argument("--step", required=True)
    add.add_argument("--environment", default="")
    add.add_argument("--captured-at", default="", help="original ISO capture date/time for older images")
    add.add_argument("--outcome", choices=("before", "success", "failure", "pending"), required=True)
    add.add_argument("--url", default="")
    add.add_argument("--note", default="")
    add_context_arguments(add)
    search = sub.add_parser("find", help="find screenshots for a future article from SQLite")
    search.add_argument("--project", default="")
    search.add_argument("--task", default="")
    search.add_argument("--query", default="")
    search.add_argument("--since", default="", help="YYYY-MM-DD")
    search.add_argument("--capture-group-id", default="")
    search.add_argument("--state", choices=CAPTURE_STATES, default="")
    search.add_argument("--article-topic", default="")
    search.add_argument("--limit", type=int, default=20)
    search.add_argument("--verify", action="store_true", help="check stored SHA-256")
    search.add_argument("--json", action="store_true")
    migration = sub.add_parser("migrate", help="idempotently import JSON sidecars into SQLite")
    migration.add_argument("--verify", action="store_true", help="check each image SHA-256 while importing")
    relation = sub.add_parser("relate", help="link screenshots in a UI flow")
    relation.add_argument("--source", required=True)
    relation.add_argument("--target", required=True)
    relation.add_argument("--type", dest="relation_type", choices=RELATION_TYPES, required=True)
    relation.add_argument("--note", default="")
    usage = sub.add_parser("use", help="record where a screenshot is used in an article")
    usage.add_argument("--capture-id", required=True)
    usage.add_argument("--article-id", required=True)
    usage.add_argument("--article-path", default="")
    usage.add_argument("--placement", default="")
    usage.add_argument("--caption", default="")
    usage.add_argument("--note", default="")
    args = parser.parse_args()
    try:
        if args.command == "save":
            if not all((args.project.strip(), args.task.strip(), args.step.strip())):
                raise ValueError("project, task, and step must be nonempty")
            result = save(args)
        elif args.command == "find":
            if args.limit < 1:
                raise ValueError("limit must be positive")
            result = find(args)
            if not args.json:
                for record in result:
                    print(
                        f"{record['captured_at']}  {record['project']}  {record['task']}  "
                        f"{record['step']}  {record['outcome']}\n  {record['image']}"
                    )
                return 0
        elif args.command == "migrate":
            result = migrate(args)
        elif args.command == "relate":
            result = relate(args)
        else:
            result = record_usage(args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
