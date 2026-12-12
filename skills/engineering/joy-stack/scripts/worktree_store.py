"""JoyStack's SQLite backend for worktree tasks and their delivery links."""
from contextlib import closing, contextmanager
from datetime import datetime
import hashlib
import re
from urllib.parse import urlsplit
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import state_layout


class Error(Exception):
    pass


STATES = ("active", "review", "merge", "verify", "paused", "done")
ADMISSION_TYPES = ("explicit-requirement", "project-required-isolation", "task-path-overlap",
                   "active-checkout-use", "required-baseline", "unsafe-delivery-history")
IN_PLACE_KINDS = ("explicit-path-staging", "current-checkout-task-branch",
                  "patch-transfer", "wait-for-current-checkout")
WORKTREE_DISPOSITIONS = ("not-reusable", "reusable", "unknown")
DELIVERY_LINK_KINDS = ("change-request", "merge-request")


def delivery_identity(link):
    return link["provider"], link["kind"], link["id"]


def observed_time(value, error_type=Error):
    if not isinstance(value, str) or not value.strip():
        raise error_type("delivery link observed_at must be a non-empty ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise error_type("delivery link observed_at must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise error_type("delivery link observed_at must include a timezone offset")
    return parsed


def validate_delivery_link(link, error_type=Error):
    fields = {"provider", "kind", "id", "url", "status", "observed_at"}
    if not isinstance(link, dict) or set(link) != fields:
        raise error_type("delivery link must contain exactly: " + ", ".join(sorted(fields)))
    for field in fields:
        if not isinstance(link[field], str):
            raise error_type(f"delivery link {field} must be text")
    for field in ("provider", "id", "status"):
        link[field] = link[field].strip()
        if not link[field]:
            raise error_type(f"delivery link {field} must not be empty")
    if link["kind"] not in DELIVERY_LINK_KINDS:
        raise error_type("delivery link kind must be one of: " + ", ".join(DELIVERY_LINK_KINDS))
    link["url"] = link["url"].strip()
    if link["url"]:
        try:
            parsed = urlsplit(link["url"])
            _ = parsed.port
        except ValueError as exc:
            raise error_type("delivery link url must be empty or a valid absolute HTTP(S) URL") from exc
        if (parsed.scheme not in ("http", "https") or not parsed.hostname
                or parsed.username is not None or parsed.password is not None
                or any(character.isspace() for character in link["url"])):
            raise error_type("delivery link url must be empty or an absolute HTTP(S) URL without userinfo")
    observed_time(link["observed_at"], error_type)
    return link


def validate_delivery_links(links, error_type=Error):
    if not isinstance(links, list):
        raise error_type("delivery_links must be a list")
    identities = set()
    for link in links:
        validate_delivery_link(link, error_type)
        identity = delivery_identity(link)
        if identity in identities:
            raise error_type("delivery link identities must be distinct")
        identities.add(identity)
    return links


global_home = state_layout.global_home


def default_index():
    return state_layout.state_dir() / state_layout.DATABASE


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


def empty_index():
    return {"version": 1, "repositories": {}, "worktrees": {}}


def migration_source(legacy):
    raw = legacy.read_bytes()
    obj = json.loads(raw)
    if isinstance(obj, dict) and obj.get("sqlite_ledger") in (state_layout.DATABASE, state_layout.OLD_DATABASE):
        return None, None
    return hashlib.sha256(raw).hexdigest(), obj


def desktop_projection(data, database_name):
    # Existing desktop readers decode version 1 and these fields directly.
    # Omitting repository.id prevents the legacy CLI from accepting this export.
    repos = {key: {"common_dir": repo["common_dir"]} for key, repo in data["repositories"].items()}
    fields = ("task", "session", "reason", "state", "target", "keep_reason", "cleanup_when")
    rows = {path: {k: entry[k] for k in fields if k in entry} for path, entry in data["worktrees"].items()}
    return {"sqlite_ledger": database_name, "version": 1 if repos else 0,
            "repositories": repos, "worktrees": rows}


class WorktreeLedger:
    """Serialize CLI and web writers using the existing lock and migration protocol."""

    def __init__(self, checked_path):
        self.checked_path = checked_path

    def validate_index(self, data):
        if (data.get("version") != 1 or not isinstance(data.get("repositories"), dict)
                or not isinstance(data.get("worktrees"), dict)):
            raise ValueError("unsupported index schema")
        for key, repo in data["repositories"].items():
            if (repo["id"] != key or not isinstance(repo["common_dir"], str)
                    or not isinstance(repo["name"], str)):
                raise ValueError("invalid repository entry")
            self.checked_path(repo["common_dir"], "recorded Git common-dir")
        for key, entry in data["worktrees"].items():
            if (entry["path"] != key or entry["repository_id"] not in data["repositories"]
                    or entry["state"] not in STATES):
                raise ValueError("invalid worktree entry")
            self.checked_path(key, "recorded worktree")
            for field in ("task", "session", "target", "cleanup_when", "updated_at", "registered_at"):
                if not isinstance(entry[field], str) or not entry[field].strip():
                    raise ValueError(f"invalid worktree {field}")
            if not isinstance(entry.get("keep_reason", ""), str):
                raise ValueError("invalid retention reason")
            if entry.get("adopted_commit") is not None and not isinstance(entry["adopted_commit"], str):
                raise ValueError("invalid adopted_commit")
            if entry.get("adoption_evidence") is not None and not isinstance(entry["adoption_evidence"], str):
                raise ValueError("invalid adoption_evidence")
            if entry.get("reason") is not None and (not isinstance(entry["reason"], str) or not entry["reason"].strip()):
                raise ValueError("invalid isolation reason")
            if entry.get("admission") is not None and entry["admission"] not in ADMISSION_TYPES:
                raise ValueError("invalid worktree admission type")
            for field in ("admission_evidence", "in_place_blocker"):
                if entry.get(field) is not None and (not isinstance(entry[field], str) or not entry[field].strip()):
                    raise ValueError(f"invalid worktree {field}")
            strict_admission_fields = (entry.get("inventory_snapshot"),
                                       entry.get("worktree_dispositions"),
                                       entry.get("in_place_alternatives"))
            if any(value is not None for value in strict_admission_fields):
                if (not all(isinstance(value, list) for value in strict_admission_fields)
                        or not entry["inventory_snapshot"]
                        or any(not isinstance(value, dict) for field in strict_admission_fields
                               for value in field)):
                    raise ValueError("invalid strict worktree admission evidence")
                for item in entry["inventory_snapshot"]:
                    if (not {"path", "head", "branch", "primary", "bare", "detached"}.issubset(item)
                            or set(item) - {"path", "head", "branch", "primary", "bare", "detached",
                                     "locked", "prunable", "operations", "dirty_paths"}
                            or not isinstance(item.get("path"), str)
                            or not isinstance(item.get("primary"), bool)
                            or not isinstance(item.get("bare"), bool)
                            or not isinstance(item.get("detached"), bool)
                            or any(not isinstance(item.get(field, []), list)
                                   for field in ("operations", "dirty_paths"))
                            or any(not isinstance(value, str)
                                   for field in ("operations", "dirty_paths")
                                   for value in item.get(field, []))):
                        raise ValueError("invalid worktree inventory snapshot")
                for item in entry["worktree_dispositions"]:
                    if (set(item) != {"path", "status", "observed"}
                            or item.get("status") not in WORKTREE_DISPOSITIONS
                            or any(not isinstance(item.get(field), str) or not item[field].strip()
                                   for field in ("path", "observed"))):
                        raise ValueError("invalid worktree disposition")
                for item in entry["in_place_alternatives"]:
                    if (set(item) != {"kind", "observed", "failure_reason"}
                            or item.get("kind") not in IN_PLACE_KINDS
                            or any(not isinstance(item.get(field), str) or not item[field].strip()
                                   for field in ("observed", "failure_reason"))):
                        raise ValueError("invalid in-place alternative")
                if entry.get("admission") == "explicit-requirement":
                    if entry["worktree_dispositions"] or entry["in_place_alternatives"]:
                        raise ValueError("explicit requirement has technical admission evidence")
                elif not entry["in_place_alternatives"]:
                    raise ValueError("derived admission lacks in-place alternatives")
            preflight = entry.get("handback_preflight")
            if preflight is not None:
                fields = {"primary_checkout", "primary_head", "primary_branch",
                          "primary_branch_relation", "primary_operations", "primary_dirty_paths",
                          "base_target_relation", "primary_target_relation", "expected_route"}
                relations = {"same", "left-behind-right", "left-ahead-of-right", "diverged", "unrelated"}
                routes = {"adopt-task-then-fast-forward-primary",
                          "adopt-task-then-reconcile-primary",
                          "verify-primary-branch-before-handback"}
                if (not isinstance(preflight, dict) or set(preflight) != fields
                        or not isinstance(preflight.get("primary_checkout"), str)
                        or not isinstance(preflight.get("primary_head"), str)
                        or preflight.get("primary_branch") is not None
                        and not isinstance(preflight.get("primary_branch"), str)
                        or preflight.get("primary_branch_relation") not in {"matching", "mismatch", "revision"}
                        or preflight.get("base_target_relation") not in relations
                        or preflight.get("primary_target_relation") not in relations
                        or preflight.get("expected_route") not in routes
                        or any(not isinstance(preflight.get(field), list)
                               for field in ("primary_operations", "primary_dirty_paths"))
                        or any(not isinstance(value, str)
                               for field in ("primary_operations", "primary_dirty_paths")
                               for value in preflight.get(field, []))):
                    raise ValueError("invalid handback preflight")
                self.checked_path(preflight["primary_checkout"], "recorded primary checkout")
            confirmation_fields = (entry.get("human_confirmed"), entry.get("confirmation_evidence"),
                                   entry.get("confirmed_plan_id"), entry.get("confirmed_at"))
            if any(value is not None for value in confirmation_fields):
                if (entry.get("human_confirmed") is not True
                        or not isinstance(entry.get("confirmation_evidence"), str)
                        or not entry["confirmation_evidence"].strip()
                        or not isinstance(entry.get("confirmed_plan_id"), str)
                        or not re.fullmatch(r"[0-9a-f]{64}", entry["confirmed_plan_id"])
                        or not isinstance(entry.get("confirmed_at"), str)
                        or not entry["confirmed_at"].strip()):
                    raise ValueError("invalid worktree creation confirmation")
            if entry.get("conflict_paths") is not None and (not isinstance(entry["conflict_paths"], list)
                    or any(not isinstance(path, str) or not path.strip() for path in entry["conflict_paths"])):
                raise ValueError("invalid worktree conflict_paths")
            validate_delivery_links(entry.get("delivery_links", []), ValueError)

    def legacy_path(self, path):
        if path == default_index().resolve():
            return self.checked_path(path.parent / state_layout.PROJECTION, "desktop view")
        if path.name == "worktrees.sqlite3":
            return self.checked_path(path.with_name("worktrees.json"), "legacy task index")
        return None

    def index_lock(self, path):
        if path == default_index().resolve():
            return self.checked_path(path.parent / state_layout.LOCK, "ledger lock")
        return self.checked_path(str(self.legacy_path(path) or path) + ".lock", "task index lock")

    def check_sidecars(self, path):
        for suffix in ("-journal", "-wal", "-shm"):
            self.checked_path(str(path) + suffix, "SQLite sidecar")

    def backup_location(self, path):
        if path == (state_layout.state_dir() / state_layout.PROJECTION).resolve():
            return self.checked_path(state_layout.state_dir() / state_layout.JSON_BACKUP, "legacy task index backup")
        return self.checked_path(str(path) + ".pre-sqlite", "legacy task index backup")

    def backup_path(self, path):
        backup = self.backup_location(path)
        if backup.exists() and backup.read_bytes() != path.read_bytes():
            raise Error(f"Different pre-migration backup exists: {backup}")
        return backup

    def load_index(self, path, *, writable=False):
        if path == default_index().resolve():
            state_layout.ensure_current(path.parent)
        self.checked_path(path, "task index")
        self.check_sidecars(path)
        legacy = self.legacy_path(path)
        try:
            if path.exists() and is_database(path):
                digest = migration_source(legacy)[0] if legacy and legacy.exists() else None
                data = read(path, digest, writable=writable)
            elif path.exists():
                if legacy is not None:
                    raise ValueError("expected a SQLite database")
                data = json.loads(path.read_bytes())
            elif legacy and legacy.exists():
                _, data = migration_source(legacy)
                if data is None:
                    # The writer publishes the database before replacing the old JSON.
                    if not path.exists():
                        raise ValueError("migrated database is missing; restore the SQLite ledger")
                    data = read(path, None, writable=writable)
            else:
                if self.backup_location(legacy or path).exists():
                    raise ValueError("migrated database is missing; restore the SQLite ledger")
                return empty_index()
            self.validate_index(data)
            return data
        except (sqlite3.Error, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise Error(f"Invalid index {path}: {exc}; preserve it and repair explicitly") from exc

    @contextmanager
    def locked_index(self, path):
        # All writers serialize read-modify-write; reports never create an index/lock.
        self.checked_path(path, "task index")
        lock_path = self.index_lock(path)
        if path == default_index().resolve():
            state_layout.ensure_current(path.parent)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        lock_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with state_layout.exclusive_lock(lock_path):
            legacy = self.legacy_path(path)
            data = self.load_index(path, writable=True)
            if legacy and legacy.exists():
                if migration_source(legacy)[1] is not None:
                    self.backup_path(legacy)
            elif path.exists() and not is_database(path):
                self.backup_path(path)
            yield data
            if legacy and path.exists():
                try:
                    projection = desktop_projection(data, path.name)
                    if not legacy.exists() or json.loads(legacy.read_bytes()) != projection:
                        legacy.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                        self.save_json(legacy, projection)
                except (OSError, ValueError) as exc:
                    raise Error(f"SQLite ledger saved; desktop view refresh failed: {exc}. Retry init") from exc

    def save_index(self, path, data):
        """Caller holds the same lifecycle lock as legacy writers."""
        self.check_sidecars(path)
        initialize = not path.exists() or not is_database(path)
        legacy = self.legacy_path(path)
        digest = None
        source = legacy or path
        new_backup = None
        if initialize and source.exists():
            if legacy:
                digest = hashlib.sha256(legacy.read_bytes()).hexdigest()
            backup = self.backup_path(source)
            if not backup.exists():
                backup.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                os.link(source, backup)
                new_backup = backup
        try:
            write(path, data, initialize=initialize, legacy_digest=digest)
        except Exception:
            if new_backup and source.samefile(new_backup) and not (path.exists() and is_database(path)):
                new_backup.unlink()
            raise

    def save_json(self, path, data):
        self.checked_path(path, "JSON output")
        fd, temporary = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
        try:
            with os.fdopen(fd, "w") as stream:
                json.dump(data, stream, indent=2, ensure_ascii=True)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
