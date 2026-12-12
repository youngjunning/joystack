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
    actual = {p.name for p in destination.iterdir()}
    if actual != expected:
        raise ValueError(f"module mismatch: missing={expected - actual}, unexpected={actual - expected}")
    checked = 0
    for module in catalog:
        source = ROOT / module["path"]
        files = subprocess.check_output(["git", "ls-files", "-z", "--", "."], cwd=source)
        tracked = set(files.decode().split("\0")) - {""}
        package = destination / module["name"]
        if package.is_symlink() or not package.is_dir():
            raise ValueError(f"expected installed module directory: {package.name}")
        contents = set()
        for entry in package.rglob("*"):
            if entry.is_symlink() or not (entry.is_dir() or entry.is_file()):
                raise ValueError(f"unexpected installed file type: {entry.relative_to(destination)}")
            if entry.is_file():
                contents.add(entry.relative_to(package).as_posix())
        if contents != tracked:
            raise ValueError(f"{package.name}: missing={sorted(tracked - contents)}, "
                             f"unexpected={sorted(contents - tracked)}")
        for name in sorted(tracked):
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
