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


def rename_map(repo, start, end):
    """Keep Git's pairings separate from the existing two-sided change inventory."""
    data = git(repo, "diff", "--no-ext-diff", "--no-textconv", "--raw", "--no-abbrev",
               "-z", "--find-renames=50%", "--diff-filter=ADR", start, *([end] if end else []), "--")
    fields = iter(data.split(b"\0"))
    pairs, removed, added = {}, {}, {}
    for header in fields:
        if not header:
            break
        before, after, old_id, new_id, status = header.split()
        old = os.fsdecode(next(fields))
        new = os.fsdecode(next(fields)) if status.startswith(b"R") else old
        if before.startswith(b":100"):
            removed[old_id] = removed.get(old_id, 0) + 1
        if after.startswith(b"100"):
            added[new_id] = added.get(new_id, 0) + 1
        if status.startswith(b"R") and before.startswith(b":100") and after.startswith(b"100"):
            pairs[old] = (new, int(status[1:]), old_id, new_id)
    return {old: (new, score) for old, (new, score, a, b) in pairs.items()
            if removed[a] == added[b] == 1}


def cached_pairs(repo, start, end, cache):
    if (start, end) not in cache:
        cache[start, end] = rename_map(repo, start, end)
    return cache[start, end]


def directory_move(repo, old, base, head, cache, files):
    """Require a complete prefix substitution, never a vote among a few files."""
    path, steps = old, []
    while True:
        start, end = base or commit(repo, "HEAD"), head
        if not base and (steps or not git(repo, "ls-tree", start, "--", path.rstrip("/"))):
            # Follow the first removal after each move so a reused name cannot
            # silently take over the original directory's identity.
            scope = ("--reverse", steps[-1]["end"] + "..HEAD") if steps else ("-1", "HEAD")
            history = git(repo, "log", "--first-parent", "--no-renames", "--diff-filter=DT",
                          "--format=%H %P", *scope, "--", path).decode().splitlines()
            moved = {item["new"] for item in steps[-1]["files"]} if steps else set()
            for row in history:
                if len(row.split()) < 2:
                    return None
                change, prior = row.split()[:2]
                if moved:
                    # Removing an unrelated file added after the move does
                    # not invalidate the identity of the original members.
                    removed = paths(repo, "diff", "--no-renames", "--diff-filter=DT",
                                    "--name-only", "-z", prior, change, "--", path)
                    if moved.isdisjoint(removed):
                        continue
                end, start = change, prior
                break
            else:
                if moved and moved <= files:
                    break
        members = paths(repo, "ls-tree", "-rz", "--name-only", start, "--", path)
        if len(members) < 2:
            return None
        pairs = cached_pairs(repo, start, end, cache)
        destination, evidence = None, []
        for source in sorted(members):
            if source not in pairs:
                return None
            new, score = pairs[source]
            suffix = source[len(path):]
            if not new.endswith("/" + suffix):
                return None
            prefix = new[:-len(suffix)]
            if destination is not None and prefix != destination:
                return None
            destination = prefix
            evidence.append(dict(old=source, new=new, similarity=score))
        if end and git(repo, "ls-tree", end, "--", path.rstrip("/")):
            return None
        steps.append(dict(old=path, new=destination, start=start, end=end or "worktree",
                          files=evidence))
        path = destination
        if base or not end:
            break
    if any(c in path for c in "`\r\n") or path == old:
        return None
    for item in steps[-1]["files"]:
        new = item["new"]
        if new not in files or (not head and ((repo / new).is_symlink()
                or any((repo / p).is_symlink() for p in Path(new).parents)
                or not (repo / new).is_file())):
            return None
    return path, steps


def trace_rename(repo, old, base, head, cache):

    steps = []
    path = old
    if not base:
        # On a clean checkout inspect the actual deletion commit, not a later
        # unrelated addition with a similar name or content.
        while True:
            # After the first move only the earliest subsequent transition
            # belongs to this file. The same name may be reused later.
            scope = ("--reverse", steps[-1]["end"] + "..HEAD") if steps else ("-1", "HEAD")
            history = git(repo, "log", "--first-parent", "--no-renames", "--diff-filter=ADT",
                          "--format=%H %P", *scope, "--", path).decode().splitlines()
            if not history or len(history[0].split()) < 2:
                break
            change, prior = history[0].split()[:2]
            pair = cached_pairs(repo, prior, change, cache).get(path)
            if not pair:
                if steps:
                    return []
                break
            new, score = pair
            steps.append(dict(old=path, new=new, similarity=score, start=prior, end=change))
            path = new
    start = base or commit(repo, "HEAD")
    pair = cached_pairs(repo, start, head, cache).get(path)
    if pair:
        new, score = pair
        steps.append(dict(old=path, new=new, similarity=score, start=start, end=head or "worktree"))
    return steps


def directory_split(repo, old, base, head, cache, files, watched, changes):
    """Account for a single source snapshot. Never infer a move from a basename."""
    start = base or commit(repo, "HEAD")
    historical = False
    if not base:
        local = changes["staged"] | changes["unstaged"]
        if not any(p.startswith(old) and p not in files for p in local):
            history = git(repo, "log", "--first-parent", "--no-renames", "--diff-filter=D",
                          "-1", "--format=%H %P", "HEAD", "--", old).decode().split()
            if len(history) < 2:
                return None
            start = history[1]
            historical = True
    members = paths(repo, "ls-tree", "-rz", "--name-only", start, "--", old)
    if len(members) < 2:
        return None
    grouped, retained, unpaired = {}, [], []
    for source in sorted(members):
        if source in files:
            retained.append(source)
            continue
        steps = trace_rename(repo, source, None if historical else start, head, cache)
        new = steps[-1]["new"] if steps else None
        if (new not in files or steps[0]["start"] != start or any(c in new for c in "`\r\n")
                or (not head and ((repo / new).is_symlink()
                    or any((repo / p).is_symlink() for p in Path(new).parents)
                    or not (repo / new).is_file()))):
            unpaired.append(source)
            continue
        suffix = source[len(old):]
        if new == suffix or new.endswith("/" + suffix):
            prefix = new[:-len(suffix)]
        else:
            prefix = new.rpartition("/")[0]
        directory = prefix.rstrip("/") + "/" if prefix else ""
        covered = new in watched or any(new.startswith(w) for w in watched if w.endswith("/"))
        grouped.setdefault(directory, []).append(dict(old=source, new=new, evidence=steps,
                                                       covered=covered))
    if not grouped or (len(grouped) == 1 and not retained and not unpaired):
        return None
    groups = []
    for directory, pairs in sorted(grouped.items()):
        extra = sum(f.startswith(directory) for f in files) - len(pairs)
        proposed = [pair["new"] for pair in pairs if not pair["covered"]]
        if directory and not extra and len(proposed) == len(pairs) >= 2:
            proposed = [directory]
        groups.append(dict(directory=directory or "./", files=pairs, moved=len(pairs),
                           extra_files=extra, proposals=[f"- Watch: `{p}`" for p in proposed]))
    return dict(start=start, end=head or "worktree", total=len(members), groups=groups,
                retained=retained, unpaired=unpaired)


def snapshot_files(repo, revision):
    return paths(repo, "ls-tree", "-rz", "--name-only", revision)


def scope_covers(scope, path):
    return scope == path or (scope.endswith("/") and path.startswith(scope))


def directory_timeline(repo, old, base, head, cache):
    """Link a split across first-parent commits and show scope changes per batch."""
    if not base or not head or base == head:
        return None
    members = sorted(paths(repo, "ls-tree", "-rz", "--name-only", base, "--", old))
    if len(members) < 2:
        return None
    commits = git(repo, "rev-list", "--first-parent", "--reverse", f"{base}..{head}")
    current = {source: source for source in members}
    scopes = {old}
    entries = []
    for change in commits.decode().splitlines():
        parents = git(repo, "rev-list", "--parents", "-n", "1", change).decode().split()
        if len(parents) < 2:
            continue
        parent = parents[1]
        pairs = cached_pairs(repo, parent, change, cache)
        present = snapshot_files(repo, change)
        moved, retained, unpaired, next_current = [], [], [], {}
        for source, path in sorted(current.items()):
            pair = pairs.get(path)
            if pair and pair[0] in present:
                new, similarity = pair
                moved.append(dict(old=source, new=new, similarity=similarity))
                next_current[source] = new
            elif path in present:
                retained.append(dict(old=source, path=path))
                next_current[source] = path
            else:
                unpaired.append(source)
        if not moved and not unpaired:
            current = next_current
            continue

        grouped = {}
        for pair in moved:
            source, new = pair["old"], pair["new"]
            suffix = source[len(old):] if source.startswith(old) else ""
            if suffix and new.endswith("/" + suffix):
                prefix = new[:-len(suffix)]
            else:
                prefix = new.rpartition("/")[0] + "/" if "/" in new else ""
            directory = prefix.rstrip("/") + "/" if prefix else "./"
            grouped.setdefault(directory, []).append(pair)

        groups = []
        scope_targets = []
        for directory, pairs_for_directory in sorted(grouped.items()):
            extra = (sum(path.startswith(directory) for path in present)
                     if directory != "./" else 0) - len(pairs_for_directory)
            proposal = ([directory] if directory != "./" and not extra
                        and len(pairs_for_directory) >= 2
                        else [pair["new"] for pair in pairs_for_directory])
            scope_targets.extend(proposal)
            groups.append(dict(directory=directory,
                               files=pairs_for_directory,
                               moved=len(pairs_for_directory),
                               extra_files=extra,
                               proposals=[f"- Watch: `{path}`" for path in proposal]))

        active_paths = list(next_current.values())
        next_scopes = {scope for scope in scopes
                       if any(scope_covers(scope, path) for path in active_paths)
                       or any(scope_covers(scope, source) for source in unpaired)}
        next_scopes.update(scope_targets)
        for path in active_paths:
            if not any(scope_covers(scope, path) for scope in next_scopes):
                next_scopes.add(path)
        watch_before = sorted(scopes)
        watch_after = sorted(next_scopes)
        entries.append(dict(commit=change,
                            parent=parent,
                            subject=git(repo, "show", "-s", "--format=%s", change).decode().rstrip("\n"),
                            moved=moved,
                            retained=retained,
                            unpaired=unpaired,
                            groups=groups,
                            watch_before=watch_before,
                            watch_after=watch_after,
                            scope_changes=dict(added=sorted(set(watch_after) - set(watch_before)),
                                               removed=sorted(set(watch_before) - set(watch_after)),
                                               retained=sorted(set(watch_before) & set(watch_after)))))
        scopes = next_scopes
        current = next_current
    if not entries:
        return None
    return dict(old=old, start=base, end=head, total=len(members), entries=entries,
                final_scope=sorted(scopes))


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
    inventory, suggestions, replacements, splits, timelines, cache = None, [], [], [], [], {}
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
        watched = {}
        for number, line in enumerate(lines, 1):
            watch = WATCH.match(line)
            if watch:
                value = watch[1]
                try:
                    relative(value.removesuffix("/"))
                    watched.setdefault(value.removeprefix("./"), []).append(number)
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
            files, _ = inventory
            targets = set()
            for old, numbers in watched.items():
                directory = old.endswith("/")
                if old in files or (not head and old in changes["untracked"]):
                    continue
                if not base and "has_head" not in cache:
                    cache["has_head"] = subprocess.run(
                        ["git", "-C", repo, "rev-parse", "--quiet", "--verify", "HEAD"],
                        stdout=subprocess.DEVNULL).returncode == 0
                if directory:
                    present = (any(f.startswith(old) for f in files)
                               or any(f.startswith(old) for f in changes.get("untracked", ()))
                               or bool(git(repo, "ls-tree", head, "--", old.rstrip("/")) if head
                                       else git(repo, "ls-files", "-z", "--", old.rstrip("/"))))
                    move = None
                    if (base or cache["has_head"]) and not present:
                        move = directory_move(repo, old, base, head, cache, files)
                    if not move:
                        if base or cache["has_head"]:
                            split = directory_split(repo, old, base, head, cache, files, watched, changes)
                            if split:
                                splits.append(dict(location, lines=numbers, old=old,
                                                   keep_original=present, **split))
                                timeline = directory_timeline(repo, old, base, head, cache)
                                if timeline:
                                    timelines.append(dict(location, lines=numbers, **timeline))
                                targets.update(p["new"] for group in split["groups"] for p in group["files"])
                                if not split["unpaired"]:
                                    continue
                        if present:
                            continue
                        gaps.append(dict(location, lines=numbers, path=old, reason="unconfirmed_directory_move"))
                        continue
                    new, steps = move
                    covered = any(new.startswith(w) for w in watched if w.endswith("/"))
                    count = len(steps[-1]["files"])
                    replacements.append(dict(location, lines=numbers, old=old, path=new, kind="directory",
                                             evidence=steps, moved=count, covered=covered,
                                             extra_files=sum(f.startswith(new) for f in files) - count,
                                             proposal=None if covered else f"- Watch: `{new}`"))
                    continue
                steps = trace_rename(repo, old, base, head, cache) if base or cache["has_head"] else []
                new = steps[-1]["new"] if steps else None
                if (new not in files or any(c in new for c in "`\r\n")
                        or (not head and ((repo / new).is_symlink()
                            or any((repo / p).is_symlink() for p in Path(new).parents)
                            or not (repo / new).is_file()))):
                    gaps.append(dict(location, lines=numbers, path=old, reason="missing_watch_target"))
                    continue
                covered = new in watched or any(new.startswith(w) for w in watched if w.endswith("/"))
                replacements.append(dict(location, lines=numbers, old=old, path=new, evidence=steps,
                                         covered=covered, proposal=None if covered else f"- Watch: `{new}`"))
                targets.add(new)
            suggestions.extend(s for s in recommend(repo, head, location, lines, inventory, watched)
                               if s["path"] not in targets)
    return dict(base=base, head=head, directories=roots, records=len(scanned),
                counts={k: len(v) for k, v in changes.items()}, matches=matches, gaps=gaps,
                suggestions=suggestions, replacements=replacements, splits=splits,
                timelines=timelines)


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
