#!/usr/bin/env python3
"""Plan a JoyStack release using stable Git tags and commit messages."""

import argparse
import re
import subprocess
import sys


STABLE_TAG = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
BREAKING_SUBJECT = re.compile(r"^[A-Za-z][A-Za-z0-9-]*(?:\([^()\n]+\))?!:")
BREAKING_BODY = re.compile(r"^BREAKING[ -]CHANGE:", re.MULTILINE)
FEATURE = re.compile(r"^feat(?:\([^()\n]+\))?:")


def git(*args):
    return subprocess.check_output(["git", *args], text=True, encoding="utf-8", errors="replace")


def bump_for(message):
    subject, _, body = message.partition("\n")
    if BREAKING_SUBJECT.match(subject) or BREAKING_BODY.search(body):
        return 2
    return 1 if FEATURE.match(subject) else 0


def release_plan(resume_only=False):
    versions = []
    for tag in git("tag", "--list", "v*").splitlines():
        if match := STABLE_TAG.fullmatch(tag):
            versions.append((tuple(map(int, match.groups())), tag))
    if not versions:
        return "" if resume_only else "v0.1.0", "", False

    (major, minor, patch), previous = max(versions)
    previous_ref = f"refs/tags/{previous}"
    if git("rev-parse", f"{previous_ref}^{{commit}}") == git("rev-parse", "HEAD"):
        earlier = [item for item in versions if item[1] != previous]
        return previous, max(earlier)[1] if earlier else "", True
    if resume_only:
        return "", "", False

    ancestor = subprocess.run(["git", "merge-base", "--is-ancestor", previous_ref, "HEAD"])
    if ancestor.returncode == 1:
        raise ValueError(f"Latest stable tag {previous} is not an ancestor of HEAD; refusing to publish.")
    ancestor.check_returncode()

    messages = git("log", "-z", "--format=%B", f"{previous_ref}..HEAD").rstrip("\0").split("\0")
    bump = max(map(bump_for, messages))
    if bump == 2:
        major, minor, patch = major + 1, 0, 0
    elif bump == 1:
        minor, patch = minor + 1, 0
    else:
        patch += 1
    return f"v{major}.{minor}.{patch}", previous, False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume-only", action="store_true", help="Use only the latest stable tag already at HEAD.")
    try:
        tag, previous, already_tagged = release_plan(parser.parse_args().resume_only)
    except (ValueError, subprocess.CalledProcessError) as exc:
        print(exc, file=sys.stderr)
        sys.exit(1)
    print(f"tag={tag}\nprevious_tag={previous}\nalready_tagged={str(already_tagged).lower()}")
