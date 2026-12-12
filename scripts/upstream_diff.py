"""Report the read-only GitHub comparison since an upstream's last reviewed commit."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys


REGISTRY = Path(__file__).resolve().parents[1] / "skills/engineering/joy-stack/references/upstreams.json"


def full_sha(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{40}", value):
        raise ValueError(f"expected a full Git commit SHA, got {value!r}")
    return value


def github(endpoint, query):
    return subprocess.check_output(["gh", "api", endpoint, "--jq", query], text=True).strip()


def review_range(source, target=None):
    repo = source["repository"]
    base = full_sha(source["base_commit"])
    head = full_sha(target if target is not None else github(f"repos/{repo}/commits/HEAD", ".sha"))
    comparison = f"{base}...{head}"
    result = json.loads(github(f"repos/{repo}/compare/{comparison}?per_page=1",
                               "{status, ahead_by, merge_base: .merge_base_commit.sha}"))
    if result["status"] not in ("ahead", "identical") or result["merge_base"] != base:
        raise ValueError(f"{repo}: {head} does not continue reviewed base {base}; check upstream history")
    return {"repository": repo, "path": source.get("path", "."), "base_commit": base,
            "head_commit": head, "repository_commits_ahead": result["ahead_by"],
            "compare_url": f"https://github.com/{repo}/compare/{comparison}"}


if __name__ == "__main__":
    sources = json.loads(REGISTRY.read_text())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=sources)
    parser.add_argument("--head", help="compare against a fixed full SHA (default: upstream HEAD)")
    args = parser.parse_args()
    try:
        print(json.dumps(review_range(sources[args.source], args.head), indent=2))
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
