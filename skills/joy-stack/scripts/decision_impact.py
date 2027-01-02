"""Find decision records whose premises might be affected by Git changes."""
import argparse
import json
import os
import posixpath
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote


def git(repo, *args):
    return subprocess.check_output(
        ["git", "--no-optional-locks", "--literal-pathspecs", "-C", repo, *args])


def paths(repo, *args):
    return {os.fsdecode(p) for p in git(repo, *args).split(b"\0") if p}


def commit(repo, ref):
    return git(repo, "rev-parse", "--verify", "--end-of-options",
               ref + "^{commit}").decode().strip()


def relative(path):
    if path.startswith("./"):
        path = path[2:]
    if not path or any(part in ("", ".", "..", ".git") for part in path.split("/")):
        raise ValueError("expected a repository-relative path")
    return path


def changed(repo, base, head):
    options = ("diff", "--no-ext-diff", "--no-textconv", "--no-renames",
               "--ignore-submodules=none", "--name-only", "-z")
    changes = {}
    if base:
        changes["committed"] = paths(repo, *options, base, head or "HEAD", "--")
    if not head:
        changes["staged"] = paths(repo, *options, "--cached", "--")
        changes["unstaged"] = paths(repo, *options, "--")
        changes["untracked"] = paths(repo, "ls-files", "--others", "--exclude-standard", "-z")
    return changes


def records(repo, roots, base, head, changes):
    """Read the final snapshot plus earlier versions of edited or deleted records."""
    index_names = set(changes.get("unstaged", ()))
    if not head:
        names = paths(repo, "ls-files", "--cached", "--others", "--exclude-standard",
                      "-z", "--", *roots)
        for name in sorted(names):
            if not name.lower().endswith(".md"):
                continue
            path = repo / name
            if path.is_symlink() or any((repo / p).is_symlink() for p in Path(name).parents):
                yield name, "worktree", None
            elif path.is_file():
                yield name, "worktree", path.read_bytes()
            elif not path.exists():
                # A sparse checkout can omit tracked records without a deletion.
                index_names.add(name)
            else:
                yield name, "worktree", None

    snapshots = []
    if head:
        snapshots.append((head, None))
    else:
        if index_names:
            snapshots.append(("index", index_names))
        if changes["staged"]:
            # An unborn branch has no pre-index snapshot.
            ref = subprocess.run(["git", "-C", repo, "rev-parse", "--verify", "--quiet", "HEAD"],
                                 stdout=subprocess.PIPE, check=False)
            if ref.returncode == 0:
                snapshots.append((ref.stdout.decode().strip(), changes["staged"]))
            elif ref.returncode != 1:
                raise ValueError("cannot resolve HEAD")
    if base:
        snapshots.append((base, changes["committed"]))
    for revision, subset in snapshots:
        args = (("ls-files", "--stage", "-z") if revision == "index"
                else ("ls-tree", "-r", "-z", revision))
        for entry in git(repo, *args, "--", *roots).split(b"\0"):
            if not entry:
                continue
            meta, raw = entry.split(b"\t", 1)
            name = os.fsdecode(raw)
            if not name.lower().endswith(".md") or (subset is not None and name not in subset):
                continue
            mode, second, third = meta.split()
            version = revision
            if revision == "index":
                oid, stage = second, third
                if stage != b"0":
                    version = f"index:{stage.decode()}"
            else:
                oid = third
            content = git(repo, "cat-file", "blob", oid.decode()) if mode.startswith(b"100") else None
            yield name, version, content


WATCH = re.compile(r"^\s*(?:[-*]\s+)?Watch:\s*`([^`]+)`", re.I)
REFERENCE = re.compile(r"`([^`]+)`|[\w./@+-]+")
HINT = re.compile(r"\[[^\[\]]*\]\(([^()]*)\)|`([^`]+)`|[A-Za-z][\w+.-]*://\S+|[\w./@+-]+")


def tracked_files(repo, head):
    """Use only regular Git files from the target, never the comparison base."""
    args = ("ls-tree", "-rz", head) if head else ("ls-files", "--stage", "-z")
    files = set()
    for entry in git(repo, *args).split(b"\0"):
        if not entry:
            continue
        meta, raw = entry.split(b"\t", 1)
        mode, _, stage = meta.split()
        if mode.startswith(b"100") and (head or stage == b"0"):
            files.add(os.fsdecode(raw))
    if not head:
        files -= paths(repo, "ls-files", "--deleted", "-z")
    by_name = {}
    for path in files:
        by_name.setdefault(posixpath.basename(path), set()).add(path)
    return files, by_name


def recommend(repo, head, location, lines, inventory, watched):
    files, by_name = inventory
    record = location["record"]
    found = {}
    for number, line in enumerate(lines, 1):
        watch = WATCH.match(line)
        for token in HINT.finditer(line, watch.end() if watch else 0):
            if token[1] is not None:
                target = unquote(re.split(r"[?#]", token[1], maxsplit=1)[0])
                if not target or target.startswith("/") or ":" in target:
                    continue
                path = posixpath.normpath(posixpath.join(posixpath.dirname(record), target))
                evidence = "link"
            else:
                path = (token[2] or token[0]).removeprefix("./")
                if token[2] is None:
                    path = path.removesuffix(".")
                    if "/" not in path and "." not in path:
                        continue
                evidence = "path"
                if path not in files and token[2] and "/" not in token[2] and "." in path:
                    options = by_name.get(path, set())
                    if len(options) == 1:
                        path = next(iter(options))
                        evidence = "unique_filename"
            if (path not in files or path == record or path in watched
                    or any(path.startswith(w) for w in watched if w.endswith("/"))
                    or any(c in path for c in "`\r\n")):
                continue
            if not head:
                target = repo / path
                if (target.is_symlink() or any((repo / p).is_symlink() for p in Path(path).parents)
                        or not target.is_file()):
                    continue
            found.setdefault(path, set()).add((number, evidence))
    for path, refs in sorted(found.items()):
        yield dict(location, path=path, evidence=[dict(line=n, kind=k) for n, k in sorted(refs)],
                   proposal=f"- Watch: `{path}`")


def scan(args):
    repo = Path(os.fsdecode(git(args.repo, "rev-parse", "--show-toplevel").removesuffix(b"\n"))).resolve()
    roots = [relative(s.rstrip("/")) for s in args.adr or ["docs/adr"]]
    base = commit(repo, args.base) if args.base is not None else None
    head = commit(repo, args.head) if args.head is not None else None
    if head and not base:
        raise ValueError("--head requires --base")
    if head and args.path:
        raise ValueError("planned paths do not belong to a fixed commit comparison")
    changes = changed(repo, base, head)
    changes["planned"] = {relative(s) for s in args.path}
    # Exact paths and directory prefixes share a lookup without substring matches.
    lookup = {}
    for name in sorted(set().union(*changes.values())):
        lookup.setdefault(name, []).append(name)
        for parent in Path(name).parents:
            if parent != Path("."):
                lookup.setdefault(parent.as_posix() + "/", []).append(name)
    matches, gaps, scanned = [], [], set()
    inventory, suggestions = None, []
    for name, version, content in records(repo, roots, base, head, changes):
        scanned.add(name)
        location = dict(record=name, version=version)
        try:
            if content is None:
                gaps.append(dict(location, reason="not_regular_file"))
                continue
            lines = content.decode("utf-8-sig").splitlines()
        except UnicodeDecodeError:
            gaps.append(dict(location, reason="not_utf8"))
            continue
        watched = set()
        for number, line in enumerate(lines, 1):
            watch = WATCH.match(line)
            if watch:
                value = watch[1]
                try:
                    relative(value.removesuffix("/"))
                    watched.add(value.removeprefix("./"))
                except ValueError:
                    gaps.append(dict(location, line=number, reason="invalid_watch"))
            elif re.match(r"^\s*(?:[-*]\s+)?Watch:", line, re.I):
                gaps.append(dict(location, line=number, reason="invalid_watch"))
            seen = set()
            for token in REFERENCE.finditer(line):
                ref = (token[1] or token[0]).removeprefix("./")
                if not token[1] and ref not in lookup:
                    ref = ref.removesuffix(".")
                if ref in seen or ref not in lookup:
                    continue
                seen.add(ref)
                for path in lookup[ref]:
                    matches.append(dict(location, line=number, premise=ref, path=path,
                                        kind="watch" if watch and token.start() == watch.start(1) - 1
                                        else "mention",
                                        sources=[k for k, v in changes.items() if path in v]))
        if not watched:
            gaps.append(dict(location, reason="no_explicit_watch"))
        if version == (head or "worktree"):
            if inventory is None:
                inventory = tracked_files(repo, head)
            suggestions.extend(recommend(repo, head, location, lines, inventory, watched))
    return dict(base=base, head=head, directories=roots, records=len(scanned),
                counts={k: len(v) for k, v in changes.items()}, matches=matches, gaps=gaps,
                suggestions=suggestions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".")
    parser.add_argument("--adr", action="append", help="decision directory, repeatable")
    parser.add_argument("--path", action="append", default=[], help="additional planned file")
    parser.add_argument("--base", help="also compare this exact commit to HEAD")
    parser.add_argument("--head", help="compare only these two commits, excluding local edits")
    args = parser.parse_args()
    try:
        print(json.dumps(scan(args), indent=2))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
