"""Load the SQLite backend from the installed JoyStack core."""
import importlib.util
import os
import sys
from pathlib import Path


def load_store():
    configured = os.environ.get("JOYSTACK_CORE_SKILL_DIR")
    if configured:
        core = Path(configured).expanduser()
        if not core.is_absolute():
            raise SystemExit("JOYSTACK_CORE_SKILL_DIR must be an absolute joy-stack directory")
    else:
        core = Path(__file__).resolve().parents[2] / "joy-stack"
    source = core / "scripts/worktree_store.py"
    if not source.is_file() or not (core / "SKILL.md").is_file():
        raise SystemExit("Worktree storage requires joy-stack. Install it alongside joy-worktree "
                         "or set JOYSTACK_CORE_SKILL_DIR to its installed directory.")
    spec = importlib.util.spec_from_file_location("joystack_worktree_store", source)
    sys.path.insert(0, str(source.parent))
    store = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(store)
    return store


worktree_store = load_store()
