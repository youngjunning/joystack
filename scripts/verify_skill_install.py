"""Check an isolated GitHub CLI installation against the tracked JoyStack skills."""

import json
from pathlib import Path
import subprocess
import sys

import yaml


ROOT = Path(__file__).resolve().parents[1]


def skill_contents(data, *, installed=False):
    header, separator, body = data.partition(b"\n---\n")
    if not header.startswith(b"---\n") or not separator:
        raise ValueError("missing skill frontmatter")
    fields = yaml.safe_load(header)
    if installed:
        # Local and remote installs add provenance to the authored metadata.
        metadata = fields.get("metadata", {})
        for key in ("local-path", "github-repo", "github-repo-id", "github-ref",
                    "github-tree-sha", "github-path", "github-pinned"):
            metadata.pop(key, None)
    return fields, body.strip(b"\n")


def verify(destination):
    catalog = json.loads((ROOT / "catalog.json").read_text())
    expected = {module["name"] for module in catalog}
    actual = {p.name for p in destination.iterdir() if p.is_dir()}
    if actual != expected:
        raise ValueError(f"module mismatch: missing={expected - actual}, unexpected={actual - expected}")
    checked = 0
    for module in catalog:
        source = ROOT / module["path"]
        files = subprocess.check_output(["git", "ls-files", "-z", "--", "."], cwd=source)
        for name in files.decode().split("\0"):
            if not name:
                continue
            original = (source / name).read_bytes()
            installed = (destination / module["name"] / name).read_bytes()
            if name == "SKILL.md":
                original = skill_contents(original)
                installed = skill_contents(installed, installed=True)
            if original != installed:
                raise ValueError(f"installed content differs: {module['name']}/{name}")
            checked += 1
    print(f"Verified {len(expected)} installed modules and {checked} tracked files.")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
