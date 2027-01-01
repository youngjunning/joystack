"""Move Spotlight's private archive into JoyStack and update its SQLite paths."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile

import state_layout


def relocate_path(value, source, destination):
    resolved = Path(value).resolve()
    try:
        relative = resolved.relative_to(source.resolve())
    except ValueError as exc:
        raise ValueError("Spotlight record points outside the archive")
    return str(destination / relative)


def rewrite_sidecars(archive, source, destination):
    updated = 0
    for sidecar in archive.rglob("*.json"):
        try:
            data = json.loads(sidecar.read_text(encoding="utf-8"))
        except (UnicodeError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict) or not isinstance(data.get("image"), str):
            continue
        if not Path(data["image"]).resolve().is_relative_to(source.resolve()):
            continue
        data["image"] = relocate_path(data["image"], source, destination)
        fd, name = tempfile.mkstemp(prefix=sidecar.name + ".", dir=sidecar.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as output:
                json.dump(data, output, ensure_ascii=False, indent=2)
                output.write("\n")
                output.flush()
                os.fsync(output.fileno())
            os.chmod(name, 0o600)
            os.replace(name, sidecar)
        finally:
            Path(name).unlink(missing_ok=True)
        updated += 1
    return updated


def migrate(checked_path, apply=False):
    home = state_layout.global_home().resolve()
    raw_source = Path.home() / ".joyally/spotlight"
    raw_staging = Path.home() / ".joyally/spotlight-staging"
    raw_private = Path.home() / ".joyally/spotlight-private"
    if any(path.is_symlink() for path in (raw_source, raw_staging, raw_private)):
        raise ValueError("Spotlight migration source must not be a symlink")
    source = raw_source.resolve()
    destination = home / "spotlight"
    old_staging = raw_staging.resolve()
    old_private = raw_private.resolve()
    staging = home / "spotlight-staging"
    private = staging / "legacy-private"
    database = state_layout.state_dir() / state_layout.DATABASE
    for path in (source, destination, old_staging, staging, old_private, private, database):
        checked_path(path, "Spotlight migration path")
        if path.is_symlink():
            raise ValueError(f"Spotlight migration path must not be a symlink: {path}")
    empty_destination = destination.is_dir() and not any(destination.iterdir())
    if source.exists() and destination.exists() and not empty_destination:
        raise ValueError("Both Spotlight archive locations contain data. Reconcile them before migration")
    if old_staging.exists() and staging.exists():
        collisions = {item.name for item in old_staging.iterdir()} & {item.name for item in staging.iterdir()}
        if collisions:
            raise ValueError(f"Spotlight staging packet name collision: {sorted(collisions)}")
    if old_private.exists() and private.exists():
        raise ValueError("Both Spotlight private packet locations exist. Reconcile them before migration")
    import_instruction = "Initialize the shared Spotlight index first: ledger.py spotlight --root OLD_ARCHIVE import-index"
    if not database.is_file():
        raise ValueError(import_instruction)
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        if not db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='imported_archives'").fetchone():
            raise ValueError(import_instruction)
        old_imported = bool(db.execute(
            "SELECT 1 FROM imported_archives WHERE root=?", (str(source),)).fetchone())
        for archive_root in (source, destination):
            imported = bool(db.execute(
                "SELECT 1 FROM imported_archives WHERE root=?", (str(archive_root),)).fetchone())
            recovering = archive_root == destination and not source.exists() and old_imported
            if (archive_root / "spotlight.sqlite3").is_file() and not (imported or recovering):
                raise ValueError(
                    f"Import the legacy Spotlight index under {archive_root} before moving it: "
                    "ledger.py spotlight --root OLD_ARCHIVE import-index")
        rows = db.execute("SELECT capture_id, image_path, sidecar_path FROM captures WHERE archive_root=?",
                          (str(source),)).fetchall()
        conflicts = db.execute("SELECT count(*) FROM captures WHERE archive_root=?", (str(destination),)).fetchone()[0]
        if conflicts and rows:
            raise ValueError("Destination archive already has indexed captures")
        for _, image, sidecar in rows:
            relocated_image = Path(relocate_path(image, source, destination))
            relocated_sidecar = Path(relocate_path(sidecar, source, destination))
            if source.is_dir():
                present = Path(image).is_file() and Path(sidecar).is_file()
            else:
                present = relocated_image.is_file() and relocated_sidecar.is_file()
            if not present:
                raise ValueError(f"Spotlight capture or sidecar is missing: {image}")
    result = {"from": str(source), "to": str(destination), "captures": len(rows),
              "staging_from": str(old_staging), "staging_to": str(staging),
              "private_from": str(old_private), "private_to": str(private),
              "applied": apply}
    if not apply:
        return result
    if source.exists():
        destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if empty_destination:
            destination.rmdir()
        source.rename(destination)
    if rows or old_imported:
        with closing(sqlite3.connect(database, timeout=30)) as db:
            # Changing both sides of composite foreign keys requires an offline
            # transaction. Verify the final graph before committing it.
            db.execute("PRAGMA foreign_keys=OFF")
            with db:
                for table in ("captures", "capture_topics", "capture_relations",
                              "article_usages", "captures_fts"):
                    db.execute(f"UPDATE {table} SET archive_root=? WHERE archive_root=?", (str(destination), str(source)))
                db.execute("INSERT OR IGNORE INTO imported_archives(root) "
                           "SELECT ? FROM imported_archives WHERE root=?", (str(destination), str(source)))
                db.execute("DELETE FROM imported_archives WHERE root=?", (str(source),))
                for _, image, sidecar in rows:
                    db.execute("UPDATE captures SET image_path=?,sidecar_path=? WHERE archive_root=? AND image_path=?",
                               (relocate_path(image, source, destination),
                                relocate_path(sidecar, source, destination), str(destination), image))
                if db.execute("PRAGMA foreign_key_check").fetchone():
                    raise ValueError("Spotlight relocation broke a foreign key")
    if destination.is_dir():
        result["sidecars_updated"] = rewrite_sidecars(destination, source, destination)
    if old_staging.exists():
        if staging.exists():
            for packet in old_staging.iterdir():
                packet.rename(staging / packet.name)
            old_staging.rmdir()
        else:
            old_staging.rename(staging)
    if old_private.exists():
        staging.mkdir(mode=0o700, parents=True, exist_ok=True)
        old_private.rename(private)
    return result
