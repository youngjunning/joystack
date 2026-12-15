"""Exercise the installed release against disposable data, outside the source tree."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def smoke(destination):
    core = destination.resolve() / "joy-stack/scripts/ledger.py"
    with tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as tmp:
        root = Path(tmp).resolve()
        home = root / "data"
        env = {**os.environ, "JOYSTACK_HOME": str(home), "JOYSTACK_WORKSPACE": str(root),
               "CODEX_HOME": str(root / "codex"), "PYTHONDONTWRITEBYTECODE": "1"}
        for key in ("JOYSTACK_CORE_SKILL_DIR", "JOYSTACK_WORKTREE_SKILL_DIR", "JOYSTACK_SPOTLIGHT_SKILL_DIR"):
            env.pop(key, None)

        def run(script, *args):
            output = subprocess.check_output([sys.executable, "-E", "-B", script, *args],
                                             cwd=root, env=env, text=True)
            return json.loads(output)

        if run(core, "status", "--json")["storage"] != "uninitialized" or home.exists():
            raise ValueError("reading status on first use must leave an empty home untouched")
        legacy = home / "state/worktrees.json"
        legacy.parent.mkdir(parents=True)
        repo = {"id": "example", "common_dir": str(root / "example.git"), "name": "example"}
        old = json.dumps({"version": 1, "repositories": {"example": repo}, "worktrees": {}}).encode()
        legacy.write_bytes(old)
        if run(core, "status", "--json")["storage"] != "legacy-json":
            raise ValueError("installed ledger cannot read the legacy index")
        run(core, "migrate-state", "--apply")
        worktrees = destination.resolve() / "joy-git/scripts/worktrees.py"
        run(worktrees, "init")
        run(core, "worktrees", "init")
        if (home / "state/backups/worktrees.json.pre-sqlite").read_bytes() != old:
            raise ValueError("migration backup differs from the legacy index")
        run(core, "spotlight", "--root", str(root / "archive"), "import-index")
        result = run(core, "status", "--json")
        if (result["storage"], result["repositories"], result["captures"]) != ("sqlite", 1, 0):
            raise ValueError(f"unexpected status after migration and Spotlight initialization: {result}")
    print("Verified installed entrypoints, shared storage and repeatable legacy migration.")


if __name__ == "__main__":
    smoke(Path(sys.argv[1]))
