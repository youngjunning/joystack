"""Forward legacy executable paths to the installed worktree skill."""
import os
from pathlib import Path
import sys


def launch(name):
    configured = os.environ.get("JOYSTACK_WORKTREE_SKILL_DIR")
    if configured:
        root = Path(configured).expanduser()
        if not root.is_absolute():
            raise SystemExit("JOYSTACK_WORKTREE_SKILL_DIR requires an absolute skill directory")
    else:
        root = Path(__file__).absolute().parents[2] / "joy-worktree"
        if not root.is_dir():
            root = Path(__file__).resolve().parents[2] / "joy-worktree"
    script = root / "scripts" / name
    if not (root / "SKILL.md").is_file() or not script.is_file():
        raise SystemExit("Install joy-worktree alongside joy-git or set JOYSTACK_WORKTREE_SKILL_DIR to its installed directory")
    if script.samefile(Path(__file__).with_name(name)):
        raise SystemExit("Select the joy-worktree implementation, not the joy-git compatibility entry")
    os.execv(sys.executable, [sys.executable, str(script), *sys.argv[1:]])
