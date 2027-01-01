"""Paths and offline migration for the shared JoyStack state directory."""
from contextlib import closing, contextmanager
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import sqlite3


DATABASE = "joystack.sqlite3"
OLD_DATABASE = "worktrees.sqlite3"
PROJECTION = "exports/worktrees.json"
INVENTORY = "exports/worktree-inventory.json"
WEB_STATE = "runtime/worktree-web.json"
WEB_LOG = "logs/worktree-web.log"
LOCK = "runtime/ledger.lock"
JSON_BACKUP = "backups/worktrees.json.pre-sqlite"


def global_home():
    configured = os.environ.get("JOYSTACK_HOME")
    return Path(configured).expanduser() if configured else Path.home() / ".joystack"


def state_dir():
    return global_home() / "state"


def ensure_current(root):
    markers = (OLD_DATABASE, "worktrees.json", "worktrees.json.lock", "worktrees.json.pre-sqlite",
               OLD_DATABASE + "-wal", OLD_DATABASE + "-shm", OLD_DATABASE + "-journal")
    if any(os.path.lexists(root / name) for name in markers):
        raise ValueError("Legacy state present. Stop ledger clients and run ledger.py migrate-state --apply")


def live_web_instance(state):
    try:
        data = json.loads(state.read_text())
        port, token = data["port"], data["token"]
        if type(port) is not int or not 0 < port < 65536 or not isinstance(token, str):
            return None
        with closing(HTTPConnection("127.0.0.1", port, timeout=1)) as client:
            client.request("GET", "/api/health", headers={"X-JoyStack-Token": token})
            response = client.getresponse()
            if response.status == 200 and json.loads(response.read(4096))["pid"] == data["pid"]:
                return f"http://127.0.0.1:{port}/", data
    except (OSError, ValueError, KeyError, TypeError, HTTPException):
        pass
    return None


@contextmanager
def exclusive_lock(lock_path):
    with open(lock_path, "a+b") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(0)
            lock.write(b"\0")
            lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == "nt":
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def migration(checked_path, apply):
    root = checked_path(state_dir(), "JoyStack state")
    moves = []

    def schedule(name, destination):
        src, dst = root / name, root / destination
        if not os.path.lexists(src):
            return
        checked_path(src, "migration source")
        checked_path(dst, "migration destination")
        same_lock = (destination == LOCK and dst.is_file() and not dst.is_symlink() and src.samefile(dst))
        if src.is_symlink() or dst.parent.resolve() != dst.parent or (os.path.lexists(dst) and not same_lock):
            raise ValueError(f"Unsafe or occupied migration destination/source: {src} -> {dst}")
        if not (src.is_dir() if name == "worktree-recovery" else src.is_file()):
            raise ValueError(f"Unexpected migration source type: {src}")
        moves.append((src, dst))

    schedule("worktrees.json.lock", LOCK)
    schedule("worktree-inventory.json", INVENTORY)
    schedule("worktree-web.log", WEB_LOG)
    schedule("worktree-web.json", WEB_STATE)
    schedule("worktree-recovery", "recovery/worktrees")
    for pattern in ("closed-worktrees-*.json", "worktrees.json.before-*"):
        for src in sorted(root.glob(pattern)):
            schedule(src.name, "backups/" + src.name)
    schedule("worktrees.json.pre-sqlite", JSON_BACKUP)
    schedule("worktrees.json", PROJECTION)
    schedule(OLD_DATABASE, DATABASE)
    for suffix in ("-wal", "-shm", "-journal"):
        if os.path.lexists(root / (OLD_DATABASE + suffix)) and not (root / OLD_DATABASE).exists():
            raise ValueError("Legacy SQLite sidecar without its database. Preserve it for recovery")
        if (root / OLD_DATABASE).exists() and os.path.lexists(root / (DATABASE + suffix)):
            raise ValueError("SQLite sidecar already exists at the destination")
    if apply and moves:
        state = root / "worktree-web.json"
        if live_web_instance(state):
            raise ValueError("Stop the worktree web service with worktree_web.py --stop before migration")
        lock = root / LOCK
        checked_path(lock, "migration lock")
        if lock.is_symlink() or lock.parent.resolve() != lock.parent:
            raise ValueError("Unexpected ledger lock symlink")
        lock.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        old_lock = root / "worktrees.json.lock"
        if old_lock.exists() and not lock.exists():
            os.link(old_lock, lock)
        with exclusive_lock(lock):
            if old_lock.exists() and not old_lock.samefile(lock):
                raise ValueError("Conflicting ledger locks")
            move_files(root, moves, checked_path)
        if old_lock.exists() and old_lock.samefile(lock):
            old_lock.unlink()
    return {"state": str(root), "applied": apply, "moves": [
        {"from": str(a.relative_to(root)), "to": str(b.relative_to(root))} for a, b in moves]}


def move_files(root, moves, checked_path):
    old = root / OLD_DATABASE
    if old.exists():
        for suffix in ("-wal", "-shm", "-journal"):
            sidecar = Path(str(old) + suffix)
            checked_path(sidecar, "SQLite sidecar")
            if sidecar.is_symlink():
                raise ValueError(f"Unexpected SQLite sidecar symlink: {sidecar}")
        # Recover committed WAL pages and hot journals before moving a closed database.
        with closing(sqlite3.connect(old.as_uri() + "?mode=rw", uri=True, timeout=2)) as db:
            if db.execute("SELECT version FROM ledger").fetchall() != [(1,)]:
                raise ValueError("Unrecognized JoyStack database")
            if db.execute("PRAGMA journal_mode=DELETE").fetchone()[0] != "delete":
                raise ValueError("Close SQLite clients before migration")
            db.execute("BEGIN EXCLUSIVE")
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or db.execute("PRAGMA foreign_key_check").fetchone():
                raise ValueError("SQLite integrity check failed")
        if any(os.path.lexists(str(old) + s) for s in ("-wal", "-shm", "-journal")):
            raise ValueError("Close SQLite clients before migration")
    for src, dst in moves:
        if dst == root / LOCK:
            continue
        dst.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if os.path.lexists(dst):
            raise ValueError(f"Migration destination now exists: {dst}")
        src.rename(dst)
