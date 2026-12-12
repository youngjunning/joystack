"""Locate the shared SQLite backend for the Spotlight domain CLI."""
import os
from pathlib import Path
import sys


# Standard suite installations share a parent. Independently mounted hosts
# supply the discovered core directory explicitly.
core = Path(os.environ.get("JOYSTACK_CORE_SKILL_DIR") or Path(__file__).resolve().parents[2] / "joy-stack").expanduser()
if not core.is_absolute() or not (core / "scripts/spotlight_store.py").is_file():
    raise SystemExit("Install joy-stack alongside joy-spotlight or set JOYSTACK_CORE_SKILL_DIR to its absolute directory")
sys.path.insert(0, str(core / "scripts"))
from spotlight_store import open_database, private_directory, worktree_store
