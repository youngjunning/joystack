#!/usr/bin/env python3
"""Task-aware worktree inventory and guarded single-worktree closeout."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import uuid

from ledger_client import worktree_store

global_home = worktree_store.global_home
state_layout = worktree_store.state_layout

STATES = worktree_store.STATES
ADMISSION_TYPES = worktree_store.ADMISSION_TYPES
IN_PLACE_KINDS = worktree_store.IN_PLACE_KINDS
WORKTREE_DISPOSITIONS = worktree_store.WORKTREE_DISPOSITIONS
DELIVERY_LINK_KINDS = worktree_store.DELIVERY_LINK_KINDS
OPERATIONS = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge",
              "rebase-apply", "sequencer", "BISECT_LOG")
WORKSPACE = None
GIT_PATH_OVERRIDES = ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                      "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES")


Error = worktree_store.Error
empty_index = worktree_store.empty_index


class NotRepository(Error):
    pass


def managed_root():
    codex_home = os.environ.get("CODEX_HOME")
    return (Path(codex_home).expanduser() if codex_home else Path.home() / ".codex") / "worktrees"


def legacy_managed_root():
    return global_home() / "worktrees"


def checked_path(path, label="path"):
    resolved = Path(path).expanduser().resolve()
    if WORKSPACE is not None and not resolved.is_relative_to(WORKSPACE):
        raise Error(f"Workspace boundary: {label} resolves outside {WORKSPACE}: {resolved}")
    return resolved


def check_git_paths(repo):
    """Check gitfile/common-dir before invoking Git, not just checkout location."""
    path = checked_path(repo, "Git cwd")
    if WORKSPACE is None:
        return
    for name in GIT_PATH_OVERRIDES:
        if os.environ.get(name):
            raise Error(f"Workspace boundary: inherited {name} redirects Git paths; clear it first")
    for parent in (path, *path.parents):
        if not parent.is_relative_to(WORKSPACE):
            break
        marker = checked_path(parent / ".git", "Git marker")
        if marker.is_file():
            content = marker.read_text().strip()
            if not content.startswith("gitdir: "):
                raise Error("Workspace boundary: invalid .git pointer")
            gitdir = checked_path(parent / content[8:], "Git directory")
        elif marker.is_dir():
            gitdir = checked_path(marker, "Git directory")
        elif (parent / "HEAD").is_file() and ((parent / "objects").is_dir() or (parent / "commondir").is_file()):
            gitdir = checked_path(parent, "Git directory")
        else:
            continue
        common_file = checked_path(gitdir / "commondir", "Git common-dir pointer")
        common = checked_path(gitdir / common_file.read_text().strip(), "Git common-dir") if common_file.is_file() else gitdir
        # These Git paths may themselves be symlinks; inspect before native Git writes.
        for base, names in ((gitdir, ("HEAD", "index", "config.worktree", "logs")),
                            (common, ("config", "objects", "refs", "refs/heads", "logs", "logs/refs/heads", "worktrees"))):
            for name in names:
                checked_path(base / name, "Git metadata " + name)
        return
    raise NotRepository("No Git repository inside the workspace boundary")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def absolute(path):
    return str(Path(path).expanduser().resolve())


def git(repo, *args, check=True, timeout=30, input_bytes=None):
    check_git_paths(repo)
    result = subprocess.run(
        ["git", "-C", str(repo), *args], stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, env={**os.environ, "GIT_OPTIONAL_LOCKS": "0", "LC_ALL": "C"},
        timeout=timeout, input=input_bytes,
    )
    if check and result.returncode:
        raise Error(os.fsdecode(result.stderr).strip() or f"git {args[0]} failed")
    return result


def text(result):
    return os.fsdecode(result.stdout).rstrip("\n")


def revision(repo, ref):
    return text(git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}"))


def repository(path):
    discovery = git(path, "rev-parse", "--path-format=absolute", "--git-common-dir", check=False)
    if discovery.returncode:
        message = os.fsdecode(discovery.stderr).strip()
        if message.startswith("fatal: not a git repository"):
            raise NotRepository(message)
        raise Error(message or "Unable to discover Git repository")
    common = str(checked_path(text(discovery), "Git common-dir"))
    top = git(path, "rev-parse", "--path-format=absolute", "--show-toplevel", check=False)
    if top.returncode == 0:
        checked_path(text(top), "Git working tree")
    rows = worktrees(common)
    name = Path(rows[0]["path"]).name if rows else Path(common).name
    return {"id": hashlib.sha256(os.fsencode(common)).hexdigest()[:12],
            "common_dir": common, "name": name}


def worktrees(repo):
    # -z preserves spaces, tabs, newlines and non-ASCII path/branch names.
    rows, row = [], {}
    for token in os.fsdecode(git(repo, "worktree", "list", "--porcelain", "-z").stdout).split("\0"):
        if not token:
            if row:
                rows.append(row)
                row = {}
            continue
        key, _, value = token.partition(" ")
        if key == "worktree":
            row["path"] = absolute(value)
        elif key == "HEAD":
            row["head"] = value
        elif key == "branch":
            row["branch"] = value.removeprefix("refs/heads/")
        else:
            row[key] = value or True
    for i, item in enumerate(rows):
        item["primary"] = i == 0
    return rows


ledger = worktree_store.WorktreeLedger(checked_path)
save_json = ledger.save_json
load_index = ledger.load_index
locked_index = ledger.locked_index
save_index = ledger.save_index


def actual_worktree(path):
    path = str(checked_path(path, "worktree"))
    repo = repository(path)
    row = next((r for r in worktrees(repo["common_dir"]) if r["path"] == path), None)
    if not row or row.get("primary") or row.get("bare"):
        raise Error("Select an exact linked worktree path, not the main worktree or a subdirectory")
    return repo, row


def operation_names(path):
    gitdir = Path(text(git(path, "rev-parse", "--absolute-git-dir")))
    return [name for name in OPERATIONS if (gitdir / name).exists()]


def primary_changes(path):
    return [item for item in git(path, "status", "--porcelain=v1", "-z", "--untracked-files=all",
                                 "--ignore-submodules=none").stdout.split(b"\0") if item]


def nul_paths(result):
    return {os.fsdecode(item) for item in result.stdout.split(b"\0") if item}


def primary_dirty_paths(path):
    """Return exact tracked and untracked paths without treating unrelated dirt as a blocker."""
    paths = set()
    for args in (("diff", "--name-only", "-z", "--no-renames", "--ignore-submodules=none"),
                 ("diff", "--cached", "--name-only", "-z", "--no-renames", "--ignore-submodules=none"),
                 ("ls-files", "--others", "--exclude-standard", "-z")):
        paths.update(nul_paths(git(path, *args)))
    return sorted(paths)


def path_sets_overlap(left, right):
    """File/directory replacements conflict when either repository path contains the other."""
    overlap = set()
    for first in left:
        for second in right:
            if first == second or first.startswith(second + "/") or second.startswith(first + "/"):
                overlap.update((first, second))
    return sorted(overlap)


def target_delta_paths(repo, primary_head, target_commit):
    """Paths the target would introduce into the main worktree from their merge base."""
    contained = git(repo, "merge-base", "--is-ancestor", target_commit, primary_head, check=False)
    if contained.returncode == 0:
        return []
    if contained.returncode != 1:
        raise Error("Unable to compare the main worktree with the adoption target")
    base = git(repo, "merge-base", primary_head, target_commit, check=False)
    if base.returncode:
        raise Error("Primary checkout and adoption target have no verifiable merge base")
    return sorted(nul_paths(git(repo, "diff", "--name-only", "-z", "--no-renames",
                                "--ignore-submodules=none", text(base), target_commit)))


def ignored_collisions(path, target_paths):
    """Inspect only target paths, avoiding an expensive scan of every ignored build artifact."""
    candidates = [item for item in target_paths if (Path(path) / item).exists()
                  or (Path(path) / item).is_symlink()]
    if not candidates:
        return []
    tracked = set()
    for offset in range(0, len(candidates), 512):
        tracked.update(nul_paths(git(path, "ls-files", "-z", "--", *candidates[offset:offset + 512])))
    untracked = [item for item in candidates if item not in tracked]
    if not untracked:
        return []
    payload = b"\0".join(os.fsencode(item) for item in untracked) + b"\0"
    result = git(path, "check-ignore", "--no-index", "-z", "--stdin",
                 check=False, input_bytes=payload)
    if result.returncode not in (0, 1):
        raise Error(os.fsdecode(result.stderr).strip() or "Unable to inspect ignored target paths")
    return sorted(nul_paths(result))


def primary_handback(repo, primary, target_commit):
    target_paths = target_delta_paths(repo["common_dir"], primary["head"], target_commit)
    dirty_paths = primary_dirty_paths(primary["path"])
    ignored_paths = ignored_collisions(primary["path"], target_paths)
    overlap = path_sets_overlap(target_paths, [*dirty_paths, *ignored_paths])
    return {"target_paths": target_paths, "dirty_paths": dirty_paths,
            "ignored_collision_paths": ignored_paths, "overlap_paths": overlap,
            "safe_with_local_changes": not overlap}


def commit_relation(repo, left, right):
    if left == right:
        return "same"
    if git(repo, "merge-base", "--is-ancestor", left, right, check=False).returncode == 0:
        return "left-behind-right"
    if git(repo, "merge-base", "--is-ancestor", right, left, check=False).returncode == 0:
        return "left-ahead-of-right"
    base = git(repo, "merge-base", left, right, check=False)
    return "diverged" if base.returncode == 0 else "unrelated"


def creation_handback_preflight(repo, rows, base, target_ref, target_commit):
    primary = next((item for item in rows if item.get("primary") and not item.get("bare")), None)
    if not primary:
        raise Error("Creation requires a main worktree so its eventual handback can be planned")
    branch_relation = primary_branch_relation(primary["path"], target_ref)
    primary_target = commit_relation(repo["common_dir"], primary["head"], target_commit)
    if branch_relation == "matching" and primary_target in ("same", "left-behind-right"):
        route = "adopt-task-then-fast-forward-primary"
    elif branch_relation == "matching":
        route = "adopt-task-then-reconcile-primary"
    else:
        route = "verify-primary-branch-before-handback"
    return {"primary_checkout": primary["path"], "primary_head": primary["head"],
            "primary_branch": primary.get("branch"), "primary_branch_relation": branch_relation,
            "primary_operations": operation_names(primary["path"]),
            "primary_dirty_paths": primary_dirty_paths(primary["path"]),
            "base_target_relation": commit_relation(repo["common_dir"], base, target_commit),
            "primary_target_relation": primary_target, "expected_route": route}


def primary_branch_relation(path, target_ref):
    branch = git(path, "symbolic-ref", "--quiet", "HEAD", check=False)
    if branch.returncode == 1:
        return "mismatch"
    if branch.returncode:
        raise Error("Unable to identify the primary branch")
    name = text(git(path, "rev-parse", "--verify", "--symbolic-full-name", "--end-of-options", target_ref))
    if not name.startswith(("refs/heads/", "refs/remotes/")):
        return "revision"
    if name == text(branch):
        return "matching"
    # Tracking a remote target does not make a differently named task branch the daily branch.
    if not name.startswith("refs/remotes/"):
        return "mismatch"
    local_name = text(branch)[len("refs/heads/"):]
    remotes = text(git(path, "remote")).splitlines()
    if not any(name == f"refs/remotes/{remote}/{local_name}" for remote in remotes):
        return "mismatch"
    upstream = text(git(path, "for-each-ref", "--format=%(upstream)", "--", text(branch))).splitlines()
    return "matching" if not upstream or upstream == [name] else "mismatch"


def current_mapping(entry, row):
    # Older records lack a reviewed task HEAD. Native ancestry remains usable.
    if entry.get("adoption_task_head") == row["head"]:
        return entry.get("adopted_commit")
    return None


def require_primary_handoff(repo, row, target_ref, adopted_commit=None, adoption_evidence=None,
                            host_managed=False):
    """Verify adoption; require main worktree only for JoyStack-managed handback."""
    if operation_names(row["path"]) or primary_changes(row["path"]):
        raise Error("Task worktree has unfinished changes or an in-progress Git operation; verify before handback")
    target = revision(repo["common_dir"], target_ref)
    mapped = revision(repo["common_dir"], adopted_commit) if adopted_commit else None
    if mapped and not (adoption_evidence or "").strip():
        raise Error("--adopted-commit requires non-empty --adoption-evidence")
    adoption_source = mapped or row["head"]
    adopted = git(repo["common_dir"], "merge-base", "--is-ancestor", adoption_source, target, check=False)
    if adopted.returncode == 1:
        label = "Mapped adoption commit" if mapped else "Task HEAD"
        raise Error(label + " is not adopted by the target; keep state merge until it is merged")
    if adopted.returncode:
        raise Error("Unable to check task adoption into the target")
    if host_managed:
        return {"target_commit": target, "adopted_commit": mapped}
    primary = next((item for item in worktrees(repo["common_dir"])
                    if item.get("primary") and not item.get("bare")), None)
    if not primary:
        raise Error("Primary checkout is unavailable; keep state merge until handback can be verified")
    operations = operation_names(primary["path"])
    if operations:
        raise Error("Primary checkout has an in-progress Git operation (" + ", ".join(operations)
                    + "); preserve it and keep state merge")
    if primary_branch_relation(primary["path"], target_ref) == "mismatch":
        raise Error("Verify the main worktree branch for the adoption target; keep state merge")
    synced = git(repo["common_dir"], "merge-base", "--is-ancestor", target, primary["head"], check=False)
    if synced.returncode == 1:
        raise Error("Primary checkout does not contain the adopted target; reconcile it and keep state merge")
    if synced.returncode:
        raise Error("Unable to check main worktree handback")
    return {"path": primary["path"], "head": primary["head"], "target_commit": target,
            "adopted_commit": mapped}


def remember(data, repo, row, args, created=False):
    old = data["worktrees"].get(row["path"], {})
    if old and old["repository_id"] != repo["id"]:
        raise Error("Path belongs to a different recorded repository; reconcile the old entry first")
    if old and (old["task"] != args.task or old["session"] != args.session):
        raise Error("Task/session ownership changed; use update with an explicit --state for handoff")
    inventory_snapshot = (old.get("inventory_snapshot")
                          or getattr(args, "inventory_snapshot", None))
    worktree_dispositions = (old.get("worktree_dispositions")
                             or getattr(args, "worktree_disposition", None))
    in_place_alternatives = (old.get("in_place_alternatives")
                             or getattr(args, "in_place_alternative", None))
    handback_preflight = (old.get("handback_preflight")
                          or getattr(args, "handback_preflight", None))
    delivery_links = update_delivery_links(
        old.get("delivery_links", []), getattr(args, "delivery_link", []))
    entry = {**old, "id": old.get("id", str(uuid.uuid4())), "repository_id": repo["id"],
             "path": row["path"], "branch": row.get("branch"), "task": args.task,
             "reason": old.get("reason") or args.reason,
             "root_reason": old.get("root_reason") or getattr(args, "root_reason", None),
             "admission": old.get("admission") or getattr(args, "admission", None),
             "admission_evidence": old.get("admission_evidence") or getattr(args, "admission_evidence", None),
             "in_place_blocker": old.get("in_place_blocker") or getattr(args, "in_place_blocker", None),
             "conflict_paths": old.get("conflict_paths") or getattr(args, "conflict_path", None) or [],
             "session": args.session, "target": args.target, "cleanup_when": args.cleanup_when,
             "state": old.get("state", getattr(args, "state", "active"))
             if old.get("branch") == row.get("branch") else getattr(args, "state", "active"),
             "keep_reason": old.get("keep_reason", getattr(args, "keep_reason", "")), "updated_at": now(),
             "registered_at": old.get("registered_at", now()),
             "created_at": old.get("created_at", now() if created else None),
             "source": ("codex-managed" if not created and getattr(args, "source", None) == "codex-managed"
                        else old.get("source", "joy-git" if created else "adopted")),
             "delivery_links": delivery_links}
    if any(value is not None for value in (inventory_snapshot, worktree_dispositions,
                                           in_place_alternatives)):
        entry["inventory_snapshot"] = inventory_snapshot
        entry["worktree_dispositions"] = worktree_dispositions or []
        entry["in_place_alternatives"] = in_place_alternatives or []
    if handback_preflight is not None:
        entry["handback_preflight"] = handback_preflight
    if created:
        entry["human_confirmed"] = True
        entry["confirmation_evidence"] = args.confirmation_evidence
        entry["confirmed_plan_id"] = args.expected_plan_id
        entry["confirmed_at"] = now()
    if args.base:
        entry["base_commit"] = revision(repo["common_dir"], args.base)
    elif "base_commit" not in entry:
        entry["base_commit"] = None
    data["repositories"][repo["id"]] = repo
    data["worktrees"][row["path"]] = entry
    return entry


def slug(value):
    result = re.sub(r"[^\w.-]+", "-", value).strip(".-")[:80]
    if not result:
        raise Error("Task/slug needs a meaningful directory name")
    return result


def concrete(value, label):
    """Reject placeholders while keeping evidence language-agnostic."""
    if not isinstance(value, str):
        raise Error(f"{label} must be text containing a concrete observed fact")
    result = value.strip()
    if len(result) < 12:
        raise Error(f"{label} must contain a concrete observed fact, not a placeholder")
    return result


def structured_argument(value, label, keys):
    try:
        result = json.loads(value)
    except (json.JSONDecodeError, TypeError) as exc:
        raise Error(f"{label} must be a JSON object") from exc
    if not isinstance(result, dict) or set(result) != set(keys):
        raise Error(f"{label} must contain exactly: {', '.join(keys)}")
    return result


delivery_identity = worktree_store.delivery_identity
validate_delivery_links = worktree_store.validate_delivery_links
validate_delivery_link = worktree_store.validate_delivery_link
observed_time = worktree_store.observed_time


def parse_delivery_links(values):
    links = []
    for value in values or []:
        try:
            link = json.loads(value)
        except (json.JSONDecodeError, TypeError) as exc:
            raise Error("--delivery-link must be a JSON object") from exc
        links.append(validate_delivery_link(link))
    return validate_delivery_links(links)


def parse_delivery_removals(values):
    removals = []
    for value in values or []:
        identity = structured_argument(
            value, "--remove-delivery-link", ("provider", "kind", "id", "observed_at"))
        for field in identity:
            if not isinstance(identity[field], str) or not identity[field].strip():
                raise Error(f"--remove-delivery-link {field} must be non-empty text")
            identity[field] = identity[field].strip()
        if identity["kind"] not in DELIVERY_LINK_KINDS:
            raise Error("--remove-delivery-link kind must be one of: " + ", ".join(DELIVERY_LINK_KINDS))
        observed_time(identity["observed_at"])
        key = delivery_identity(identity)
        if any(delivery_identity(item) == key for item in removals):
            raise Error("--remove-delivery-link identities must be distinct")
        removals.append(identity)
    return removals


def update_delivery_links(existing, updates=(), removals=()):
    result = {delivery_identity(link): dict(link) for link in validate_delivery_links(list(existing))}
    removal_by_key = {delivery_identity(item): item for item in removals}
    removal_keys = set(removal_by_key)
    update_keys = {delivery_identity(item) for item in updates}
    overlap = removal_keys & update_keys
    if overlap:
        raise Error("A delivery link cannot be updated and removed in the same command")
    missing = removal_keys - set(result)
    if missing:
        raise Error("Cannot remove an unrecorded delivery link: "
                    + ", ".join("/".join(item) for item in sorted(missing)))
    stale = [key for key in removal_keys
             if result[key]["observed_at"] != removal_by_key[key]["observed_at"]]
    if stale:
        raise Error("Delivery link changed since the removal was reviewed: "
                    + ", ".join("/".join(item) for item in sorted(stale)))
    for key in removal_keys:
        del result[key]
    for link in updates:
        previous = result.get(delivery_identity(link))
        if previous:
            old_time = observed_time(previous["observed_at"])
            new_time = observed_time(link["observed_at"])
            if new_time < old_time:
                raise Error("Delivery status observation is older than the recorded snapshot")
            if new_time == old_time and link != previous:
                raise Error("Delivery status observation conflicts at the same observed_at timestamp")
        result[delivery_identity(link)] = dict(link)
    return sorted(result.values(), key=delivery_identity)


def creation_inventory(rows):
    """Return a stable live inventory snapshot that becomes part of plan_id."""
    snapshot = []
    for row in rows:
        item = {"path": row["path"], "head": row.get("head"),
                "branch": row.get("branch"), "primary": bool(row.get("primary")),
                "bare": bool(row.get("bare")), "detached": bool(row.get("detached"))}
        for field in ("locked", "prunable"):
            if field in row:
                item[field] = row[field]
        if not row.get("bare") and Path(row["path"]).is_dir():
            item["operations"] = operation_names(row["path"])
            item["dirty_paths"] = primary_dirty_paths(row["path"])
        snapshot.append(item)
    return sorted(snapshot, key=lambda item: item["path"])


def validate_create_admission(args, inventory_snapshot):
    """Separate direct human requests from evidence-bound agent proposals."""
    if args.admission == "task-path-overlap" and not args.conflict_path:
        raise Error("task-path-overlap requires at least one --conflict-path naming the overlapping task path")
    if args.admission != "task-path-overlap" and args.conflict_path:
        raise Error("--conflict-path is only valid with --admission task-path-overlap")
    normalized = []
    for value in args.conflict_path or []:
        path = Path(value.strip())
        if not value.strip() or path.is_absolute() or str(path) == "." or ".." in path.parts:
            raise Error("--conflict-path must be a non-empty repository-relative task path without '..'")
        normalized.append(path.as_posix())
    args.conflict_path = sorted(set(normalized))
    if args.admission == "task-path-overlap":
        current_path = absolute(text(git(args.repo, "rev-parse", "--show-toplevel")))
        current = next((item for item in inventory_snapshot if item["path"] == current_path), None)
        if current is None or "dirty_paths" not in current:
            raise Error("task-path-overlap requires an inspected worktree as --repo")
        unsupported = [
            path for path in args.conflict_path
            if not path_sets_overlap([path], current["dirty_paths"])
        ]
        if unsupported:
            raise Error("No observed uncommitted overlap in the selected worktree for: "
                        + ", ".join(unsupported))

    args.admission_evidence = concrete(args.admission_evidence, "--admission-evidence")
    if args.admission == "explicit-requirement":
        if args.in_place_blocker or args.in_place_alternative or args.worktree_disposition:
            raise Error("explicit-requirement accepts only current human new-worktree evidence; "
                        "do not invent technical blockers, alternatives, or dispositions")
        args.in_place_blocker = None
        args.in_place_alternative = []
        args.worktree_disposition = []
        return

    args.in_place_blocker = concrete(
        args.in_place_blocker, "--in-place-blocker")
    alternatives = []
    for value in args.in_place_alternative or []:
        alternative = structured_argument(
            value, "--in-place-alternative", ("kind", "observed", "failure_reason"))
        if alternative["kind"] not in IN_PLACE_KINDS:
            raise Error("--in-place-alternative kind must be one of: " + ", ".join(IN_PLACE_KINDS))
        alternative["observed"] = concrete(
            alternative["observed"], "--in-place-alternative observed")
        alternative["failure_reason"] = concrete(
            alternative["failure_reason"], "--in-place-alternative failure_reason")
        if any(item["kind"] == alternative["kind"] for item in alternatives):
            raise Error("--in-place-alternative kinds must be distinct")
        alternatives.append(alternative)
    missing_kinds = sorted(set(IN_PLACE_KINDS) - {item["kind"] for item in alternatives})
    if missing_kinds:
        raise Error("Agent- or project-derived admission requires a structured --in-place-alternative for "
                    "every reuse path; missing: " + ", ".join(missing_kinds))
    args.in_place_alternative = sorted(alternatives, key=lambda item: item["kind"])

    dispositions = []
    for value in args.worktree_disposition or []:
        disposition = structured_argument(
            value, "--worktree-disposition", ("path", "status", "observed"))
        if not isinstance(disposition["path"], str) or not disposition["path"].strip():
            raise Error("--worktree-disposition path must be a non-empty observed path")
        disposition["path"] = absolute(disposition["path"])
        if disposition["status"] not in WORKTREE_DISPOSITIONS:
            raise Error("--worktree-disposition status must be one of: "
                        + ", ".join(WORKTREE_DISPOSITIONS))
        disposition["observed"] = concrete(
            disposition["observed"], "--worktree-disposition observed")
        if any(item["path"] == disposition["path"] for item in dispositions):
            raise Error("--worktree-disposition paths must be distinct")
        dispositions.append(disposition)
    observed_paths = {item["path"] for item in inventory_snapshot
                      if not item["primary"] and not item["bare"]}
    disposition_paths = {item["path"] for item in dispositions}
    if disposition_paths != observed_paths:
        missing = sorted(observed_paths - disposition_paths)
        extra = sorted(disposition_paths - observed_paths)
        raise Error("--worktree-disposition must cover every observed non-primary worktree exactly; "
                    f"missing={missing}, extra={extra}")
    blocked = [item for item in dispositions if item["status"] != "not-reusable"]
    if blocked:
        summary = ", ".join(f"{item['path']}={item['status']}" for item in blocked)
        raise Error("Creation is not admissible while an existing worktree is reusable or unknown: " + summary)
    args.worktree_disposition = sorted(dispositions, key=lambda item: item["path"])


def validate_creation_confirmation(args):
    """Require an explicit human decision before the mutating create step."""
    evidence = (args.confirmation_evidence or "").strip()
    expected = (args.expected_plan_id or "").strip()
    supplied = (args.human_confirmed, bool(evidence), bool(expected))
    if args.apply and not all(supplied):
        raise Error("--apply requires human confirmation of a previewed creation plan: pass --human-confirmed, "
                    "non-empty --confirmation-evidence, and its --expected-plan-id")
    if any(supplied) and not all(supplied):
        raise Error("--human-confirmed, non-empty --confirmation-evidence, and --expected-plan-id must be provided together")
    if expected and not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise Error("--expected-plan-id must be the 64-character hexadecimal plan_id from create preview")
    args.confirmation_evidence = evidence or None
    args.expected_plan_id = expected or None


def creation_plan_id(plan):
    """Bind approval to the exact normalized creation decisions and observed refs."""
    encoded = json.dumps(plan, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    return hashlib.sha256(encoded).hexdigest()


def create(args, index):
    validate_creation_confirmation(args)
    repo = repository(args.repo)
    observed_worktrees = worktrees(repo["common_dir"])
    args.inventory_snapshot = creation_inventory(observed_worktrees)
    validate_create_admission(args, args.inventory_snapshot)
    base = revision(repo["common_dir"], args.base or args.target)
    target_commit = revision(repo["common_dir"], args.target)
    # Offline preview only. Bind the observed remote default to the plan so
    # a fetch between preview and apply cannot silently change the decision.
    default = git(repo["common_dir"], "symbolic-ref", "-q", "refs/remotes/origin/HEAD", check=False)
    if default.returncode not in (0, 1):
        raise Error("Cannot inspect cached origin/HEAD")
    trunk = text(default) or None
    tip = None
    if trunk:
        resolved = git(repo["common_dir"], "rev-parse", "--verify", "--quiet",
                       "--end-of-options", trunk + "^{commit}", check=False)
        if resolved.returncode not in (0, 1):
            raise Error("Cannot resolve cached default branch")
        tip = text(resolved) or None
    unknown = not tip and bool(trunk or text(git(repo["common_dir"], "remote")))
    reason = (args.base_reason or "").strip()
    if (unknown or base != target_commit or (tip and tip != target_commit)) and not reason:
        raise Error(f"New branch base {base}, target {target_commit}, cached default {trunk} {tip} "
                    "cannot be verified as equal. Refresh the intended trunk or document the basis with --base-reason")
    args.handback_preflight = creation_handback_preflight(
        repo, observed_worktrees, base, args.target, target_commit)
    # Git expands checkout shorthand such as @{-1}; check/write the same ref.
    args.branch = text(git(repo["common_dir"], "check-ref-format", "--branch", args.branch))
    root = checked_path(args.root, "worktree root")
    default_root = managed_root().expanduser().resolve()
    if root != default_root and not (args.root_reason or "").strip():
        raise Error("Non-default --root requires --root-reason from the project or user")
    path = root / (slug(repo["name"]) + "-" + repo["id"]) / slug(args.slug or args.task)
    path = checked_path(path, "worktree destination")
    if path.is_relative_to(Path(repo["common_dir"])):
        raise Error("Worktree destination must be outside Git's metadata directory")
    if path.exists() or path.is_symlink():
        raise Error(f"Destination already exists: {path}; inspect/adopt instead of retrying")
    for row in observed_worktrees:
        checkout = Path(row["path"])
        if path.is_relative_to(checkout) and not row.get("bare"):
            ignored = git(checkout, "check-ignore", "-q", "--", str(path), check=False)
            if ignored.returncode:
                raise Error("Project-local worktree destination must already be ignored; no automatic .gitignore edit")
    branch_ref = "refs/heads/" + args.branch
    if text(git(repo["common_dir"], "for-each-ref", "--format=%(refname)", branch_ref)):
        raise Error(f"Branch already exists or has descendants: {args.branch}; "
                    "inspect its worktree or choose a new branch before requesting confirmation")
    plan = {"action": "create", "applied": False, "repository_id": repo["id"],
            "repository_common_dir": repo["common_dir"], "admission_source": absolute(args.repo),
            "path": str(path), "branch": args.branch,
            "base_commit": base, "target": args.target, "target_commit": target_commit, "task": args.task,
            "cached_default": trunk, "cached_default_commit": tip, "base_reason": reason or None,
            "default_unverified": unknown,
            "reason": args.reason, "root_reason": args.root_reason, "session": args.session,
            "admission": args.admission, "admission_evidence": args.admission_evidence,
            "in_place_blocker": args.in_place_blocker,
            "inventory_snapshot": args.inventory_snapshot,
            "worktree_dispositions": args.worktree_disposition,
            "in_place_alternatives": args.in_place_alternative,
            "conflict_paths": args.conflict_path or [], "cleanup_when": args.cleanup_when,
            "delivery_links": args.delivery_link,
            "handback_preflight": args.handback_preflight}
    plan["plan_id"] = creation_plan_id(plan)
    plan.update({"human_confirmation_required": True,
            "human_confirmed": args.human_confirmed,
            "confirmation_evidence": args.confirmation_evidence})
    if not args.apply:
        return plan
    if args.expected_plan_id != plan["plan_id"]:
        raise Error("Creation plan changed after human review: expected plan_id "
                    f"{args.expected_plan_id}, observed {plan['plan_id']}; preview and confirm the new plan")
    with locked_index(index) as data:
        if str(path) in data["worktrees"]:
            raise Error("Destination has an existing task record; reconcile it before creation")
        path.parent.mkdir(parents=True, exist_ok=True)
        for relative in ("refs/heads/" + args.branch, "logs/refs/heads/" + args.branch):
            checked_path(Path(repo["common_dir"]) / relative, "new branch metadata")
        creation_error = None
        try:
            git(repo["common_dir"], "worktree", "add", "-b", args.branch, "--", str(path), base)
        except (Error, OSError, subprocess.TimeoutExpired) as exc:
            creation_error = exc
        try:
            observed_repo, row = actual_worktree(path)
        except (Error, OSError, subprocess.TimeoutExpired) as exc:
            raise Error(f"Creation failed or is unconfirmed at {path}: {creation_error or exc}. "
                        "Inspect Git and the destination before retrying; no task registered") from exc
        if (observed_repo["id"] != repo["id"] or row.get("branch") != args.branch
                or row.get("head") != base):
            raise Error(f"Path conflict or creation unconfirmed at {path}: observed repository, branch "
                        "or HEAD does not match this request. Preserve the directory; no task registered")
        if creation_error:
            # Matching coordinates do not prove this failed invocation created it.
            raise Error(f"Git creation/setup failed: {creation_error}. Matching worktree present at {path}, "
                        "but ownership is unconfirmed; not registered. Inspect hooks/setup and explicitly "
                        "register only after confirming ownership; do not recreate") from creation_error
        try:
            # Pin the base actually used, even if a ref moves while creation runs.
            args.base = base
            entry = remember(data, repo, row, args, created=True)
            save_index(index, data)
        except Exception as exc:
            raise Error(f"Worktree created at {path}, but registration failed: {exc}. "
                        "Inspect, then register; do not recreate") from exc
    return {**plan, "applied": True, "record": entry}


def mutate(args, index):
    with locked_index(index) as data:
        path = str(checked_path(args.path, "worktree"))
        if args.command == "forget":
            entry = data["worktrees"].get(path)
            if not entry:
                raise Error("No task record for this path")
            repo = data["repositories"][entry["repository_id"]]
            if Path(path).exists() or Path(path).is_symlink():
                raise Error("Path still exists or Git still registers it; preserve the record")
            common = Path(repo["common_dir"])
            if not common.exists():
                if not args.replacement_repo:
                    raise Error("Old Git common-dir is missing; pass --replacement-repo to verify native removal")
                replacement = repository(args.replacement_repo)
                observed = worktrees(replacement["common_dir"])
            else:
                observed = worktrees(common)
            if any(r["path"] == path for r in observed):
                raise Error("Path still exists or Git still registers it; preserve the record")
            del data["worktrees"][path]
            if not common.exists() and not any(
                row["repository_id"] == repo["id"] for row in data["worktrees"].values()
            ):
                del data["repositories"][repo["id"]]
            result = {"forgotten": path, "worktree_deleted": False,
                      "old_common_dir_missing": not common.exists()}
        else:
            repo, row = actual_worktree(path)
            if args.expected_head and row["head"] != args.expected_head:
                raise Error("Worktree HEAD changed since the reviewed task record")
            if args.command == "register":
                revision(repo["common_dir"], args.target)
                result = remember(data, repo, row, args)
                if result["state"] == "done":
                    require_primary_handoff(repo, row, result["target"],
                                            args.adopted_commit or current_mapping(result, row),
                                            args.adoption_evidence or result.get("adoption_evidence"),
                                            result.get("source") == "codex-managed")
                if args.adopted_commit is not None:
                    result["adopted_commit"] = revision(repo["common_dir"], args.adopted_commit)
                    result["adoption_evidence"] = args.adoption_evidence
                    result["adoption_task_head"] = row["head"]
            else:
                result = data["worktrees"].get(path)
                if not result or result["repository_id"] != repo["id"]:
                    raise Error("No matching task record; register it first")
                if result.get("branch") != row.get("branch"):
                    raise Error("Worktree branch changed; inspect and explicitly register its new purpose")
                handoff = any(getattr(args, key, None) not in (None, result[key]) for key in ("task", "session"))
                if handoff and args.state is None:
                    raise Error("Task/session handoff requires an explicit --state; completion is not inherited")
                target = args.target if args.target is not None else result["target"]
                if args.state == "done":
                    adopted_commit = args.adopted_commit or current_mapping(result, row)
                    adoption_evidence = (args.adoption_evidence if args.adoption_evidence is not None
                                         else result.get("adoption_evidence"))
                    require_primary_handoff(repo, row, target, adopted_commit, adoption_evidence,
                                            result.get("source") == "codex-managed")
                for key in ("state", "task", "reason", "session", "target", "cleanup_when", "keep_reason"):
                    value = getattr(args, key, None)
                    if value is not None:
                        if key == "target":
                            revision(repo["common_dir"], value)
                        result[key] = value
                if args.adopted_commit is not None:
                    result["adopted_commit"] = revision(repo["common_dir"], args.adopted_commit)
                    result["adoption_evidence"] = args.adoption_evidence
                    result["adoption_task_head"] = row["head"]
                if args.delivery_link or args.remove_delivery_link:
                    result["delivery_links"] = update_delivery_links(
                        result.get("delivery_links", []), args.delivery_link,
                        args.remove_delivery_link)
                result["updated_at"] = now()
        save_index(index, data)
        return result


def snapshot(repo, row, entry, review_days):
    result = {**row, "repository_id": repo["id"], "repository": repo["name"],
              "task": entry.get("task") if entry else None,
              "reason": entry.get("reason") if entry else None,
              "state": entry.get("state") if entry else "unknown",
              "record": entry, "ref_freshness": "local-only", "cleanup_blockers": []}
    blockers = result["cleanup_blockers"]
    try:
        checked_path(row["path"], "listed worktree")
    except Error as exc:
        result["inspection_error"] = str(exc)
        blockers.append("outside-workspace")
        result["cleanup"] = "blocked"
        return result
    if row.get("primary") or row.get("bare"):
        blockers.append("primary-or-bare")
    if not entry:
        blockers.append("purpose-unknown")
    else:
        if entry.get("source") == "codex-managed":
            blockers.append("host-managed-lifecycle")
        if entry["state"] != "done":
            blockers.append("task-not-done")
        if entry.get("keep_reason"):
            blockers.append("explicit-retention")
        if entry.get("branch") != row.get("branch"):
            blockers.append("branch-changed")
        try:
            updated = datetime.fromisoformat(entry["updated_at"])
            result["review_due"] = (datetime.now(timezone.utc) - updated).days >= review_days
        except (KeyError, ValueError, TypeError):
            result["review_due"] = None
    if row.get("locked"):
        blockers.append("git-locked")
    if row.get("prunable") or not Path(row["path"]).exists():
        blockers.append("missing-or-prunable")
    if not row.get("bare") and "missing-or-prunable" not in blockers:
        try:
            changes = git(row["path"], "status", "--porcelain=v1", "-z", "--untracked-files=all",
                          "--ignored=matching", "--ignore-submodules=none").stdout.split(b"\0")
            result["dirty"] = any(c and not c.startswith(b"!! ") for c in changes)
            result["ignored_files"] = any(c.startswith(b"!! ") for c in changes)
            if result["dirty"]:
                blockers.append("uncommitted-or-untracked")
            if result["ignored_files"]:
                blockers.append("ignored-files-need-review")
            result["operations"] = operation_names(row["path"])
            if result["operations"]:
                blockers.append("git-operation-in-progress")
            result["last_commit_at"] = text(git(row["path"], "log", "-1", "--format=%cI", "HEAD"))
            if entry:
                target = revision(repo["common_dir"], entry["target"])
                result["target_commit"] = target
                mapped = current_mapping(entry, row)
                adoption_source = revision(repo["common_dir"], mapped) if mapped else row["head"]
                result["adoption_source"] = adoption_source
                if mapped:
                    result["adopted_commit"] = adoption_source
                    result["adoption_evidence"] = entry.get("adoption_evidence")
                adopted = git(repo["common_dir"], "merge-base", "--is-ancestor",
                              adoption_source, target, check=False)
                if adopted.returncode == 1:
                    blockers.append("head-not-in-target-history")
                elif adopted.returncode:
                    raise Error("Unable to check target ancestry")
                primary = next((item for item in worktrees(repo["common_dir"])
                                if item.get("primary") and not item.get("bare")), None)
                if primary and entry.get("source") != "codex-managed":
                    result["primary_checkout"] = primary["path"]
                    result["primary_branch_relation"] = primary_branch_relation(primary["path"], entry["target"])
                    if result["primary_branch_relation"] == "mismatch":
                        blockers.append("primary-checkout-branch-mismatch")
                    result["primary_head"] = primary["head"]
                    result["primary_operations"] = operation_names(primary["path"])
                    if result["primary_operations"]:
                        blockers.append("primary-checkout-git-operation-in-progress")
                    handback = primary_handback(repo, primary, target)
                    result["primary_dirty_paths"] = handback["dirty_paths"]
                    result["primary_dirty"] = bool(handback["dirty_paths"])
                    result["primary_handback_paths"] = handback["target_paths"]
                    result["primary_ignored_collision_paths"] = handback["ignored_collision_paths"]
                    result["primary_handback_overlap_paths"] = handback["overlap_paths"]
                    result["primary_handback_safe_with_local_changes"] = handback["safe_with_local_changes"]
                    synced = git(repo["common_dir"], "merge-base", "--is-ancestor",
                                 target, primary["head"], check=False)
                    if synced.returncode == 1:
                        blockers.append("primary-checkout-missing-target")
                        if handback["overlap_paths"]:
                            blockers.append("primary-checkout-handback-overlap")
                    elif synced.returncode:
                        raise Error("Unable to check main worktree handback")
                elif entry.get("source") != "codex-managed":
                    blockers.append("primary-checkout-unavailable")
            upstream = git(row["path"], "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}", check=False)
            if upstream.returncode == 0:
                result["upstream"] = text(upstream)
                counts = text(git(row["path"], "rev-list", "--left-right", "--count", "HEAD...@{upstream}")).split()
                result["ahead"], result["behind"] = map(int, counts)
        except (Error, OSError, ValueError, subprocess.TimeoutExpired) as exc:
            result["inspection_error"] = str(exc)
            blockers.append("inspection-failed")
    result["cleanup"] = "needs-occupancy-review" if not blockers else "blocked"
    return result


def unregistered_row(repo, path, entry):
    return {"path": path, "repository_id": repo["id"], "repository": repo["name"],
            "task": entry["task"], "state": entry["state"], "record": entry,
            "cleanup": "blocked", "cleanup_blockers": ["not-registered-in-git"]}


def handback_action(view):
    """Next Git step once the task is verified. Reading a worktree never changes it."""
    if (view.get("record") or {}).get("source") == "codex-managed":
        blockers = set(view["cleanup_blockers"]) - {"host-managed-lifecycle", "task-not-done",
                                                    "ignored-files-need-review", "explicit-retention"}
        if blockers == {"head-not-in-target-history"}:
            return "adopt-into-target"
        return "host-managed" if not blockers else "blocked"
    pending = {"task-not-done", "explicit-retention", "ignored-files-need-review",
               "head-not-in-target-history", "primary-checkout-missing-target", "primary-checkout-branch-mismatch"}
    blockers = set(view["cleanup_blockers"])
    if blockers - pending or not view.get("target_commit"):
        return "blocked"
    if "head-not-in-target-history" in blockers:
        return "adopt-into-target"
    if "primary-checkout-branch-mismatch" in blockers:
        return "verify-primary-branch"
    if "primary-checkout-missing-target" not in blockers:
        return "already-in-primary"
    path = view["primary_checkout"]
    if view["primary_branch_relation"] != "matching":
        return "verify-primary-branch"
    relation = git(path, "merge-base", "--is-ancestor", view["primary_head"], view["target_commit"], check=False)
    if relation.returncode == 0:
        return "fast-forward-primary"
    return "reconcile-primary" if relation.returncode == 1 else "blocked"


def show_worktree(path, index):
    path = str(checked_path(path, "worktree"))
    data = load_index(index)
    entry = data["worktrees"].get(path)
    repo = data["repositories"][entry["repository_id"]] if entry else repository(path)
    current = None
    if entry and Path(path).is_dir():
        try:
            current = repository(path)
        except NotRepository:
            pass  # A removed worktree may leave an ordinary directory behind.
        if current and current["id"] != repo["id"] and any(
                item["path"] == path for item in worktrees(current["common_dir"])):
            raise Error("Directory belongs to a different repository; review the existing task record")
    try:
        observed = worktrees(repo["common_dir"])
    except (Error, OSError, subprocess.TimeoutExpired) as exc:
        if not entry:
            raise
        return {"path": path, "repository_id": repo["id"], "repository": repo["name"],
                "task": entry["task"], "state": entry["state"], "record": entry,
                "inspection_error": str(exc), "cleanup": "blocked", "cleanup_blockers": ["inspection-failed"],
                "handback_action": "blocked"}
    row = next((item for item in observed if item["path"] == path), None)
    if row:
        if entry and Path(path).is_dir() and (not current or current["id"] != repo["id"]):
            raise Error("Directory no longer matches the registered Git worktree")
        view = snapshot(repo, row, entry, review_days=7)
        view["handback_action"] = handback_action(view)
        return view
    if entry:
        return {**unregistered_row(repo, path, entry), "handback_action": "blocked"}
    raise Error("No Git worktree or task registered at this exact path")


def print_handoff(row):
    record = row.get("record") or {}
    fields = (("Directory", row["path"]), ("Repository", row["repository"]),
              ("Task", row.get("task") or "(unknown)"), ("State", row["state"]),
              ("Branch", row.get("branch")), ("Last registered branch", record.get("branch") if "branch" not in row else None),
              ("HEAD", row.get("head")), ("Reason", record.get("reason")), ("Session", record.get("session")),
              ("Target", record.get("target")), ("Keep reason", record.get("keep_reason")),
              ("Primary checkout", row.get("primary_checkout")), ("Handback action", row.get("handback_action")),
              ("Cleanup when", record.get("cleanup_when")), ("Cleanup", row["cleanup"]),
              ("Blockers", ", ".join(row["cleanup_blockers"])), ("Inspection error", row.get("inspection_error")))
    for key, value in fields:
        if value:
            print(key + ": " + json.dumps(value, ensure_ascii=False)[1:-1])
    for link in record.get("delivery_links", []):
        print("Delivery: " + json.dumps(link, ensure_ascii=False))


def inventory(args, index):
    data = load_index(index)
    repos, errors = {}, []
    unresolved_paths = []
    if args.repo:
        for path in args.repo:
            try:
                repo = repository(path)
                repos[repo["id"]] = repo
            except (Error, OSError, subprocess.TimeoutExpired) as exc:
                errors.append({"requested_path": absolute(path), "error": str(exc)})
    else:
        repos.update(data["repositories"])
        for root, allow_host_worktrees in ((checked_path(managed_root(), "managed worktree root"), True),
                                           (checked_path(legacy_managed_root(), "legacy worktree root"), False)):
            if not root.exists():
                continue
            try:
                for group in root.iterdir():
                    if not group.is_dir():
                        continue
                    if (group / ".git").exists():
                        if allow_host_worktrees:
                            try:
                                repo = repository(group)
                                repos[repo["id"]] = repo
                            except (Error, OSError, subprocess.TimeoutExpired) as exc:
                                errors.append({"requested_path": str(group), "error": str(exc)})
                        continue  # Legacy flat worktrees remain opt-in.
                    grouped = re.fullmatch(r".+-[0-9a-f]{12}", group.name) is not None
                    if not grouped and not allow_host_worktrees:
                        unresolved_paths.append(str(checked_path(group, "non-grouped managed directory")))
                        continue
                    candidates = [child for child in group.iterdir() if child.is_dir()]
                    if not candidates and not grouped:
                        unresolved_paths.append(str(checked_path(group, "unresolved managed directory")))
                    for candidate in candidates:
                        if not (candidate / ".git").exists():
                            if grouped:
                                unresolved_paths.append(str(checked_path(candidate, "unresolved managed directory")))
                            continue
                        try:
                            repo = repository(candidate)
                            repos[repo["id"]] = repo
                        except (Error, OSError, subprocess.TimeoutExpired) as exc:
                            errors.append({"requested_path": str(candidate), "error": str(exc)})
            except (Error, OSError) as exc:
                errors.append({"requested_path": str(root), "error": str(exc)})
        try:
            repo = repository(Path.cwd())
            repos[repo["id"]] = repo
        except NotRepository:
            pass  # Outside Git: only the explicitly registered repositories.
        except (Error, OSError, subprocess.TimeoutExpired) as exc:
            errors.append({"requested_path": str(Path.cwd()), "error": str(exc)})
    rows = []
    for repo in repos.values():
        try:
            observed = worktrees(repo["common_dir"])
            paths = {row["path"] for row in observed}
            for row in observed:
                entry = data["worktrees"].get(row["path"])
                if entry and entry["repository_id"] != repo["id"]:
                    entry = None
                rows.append(snapshot(repo, row, entry, args.review_days))
            for path, entry in data["worktrees"].items():
                if entry["repository_id"] == repo["id"] and path not in paths:
                    rows.append(unregistered_row(repo, path, entry))
        except (Error, OSError, subprocess.TimeoutExpired) as exc:
            errors.append({"repository_id": repo["id"], "common_dir": repo["common_dir"], "error": str(exc)})
    return {"observed_at": now(), "coverage": "explicit-repositories" if args.repo else "known-repositories-plus-managed-root-and-current-if-git",
            "workspace": str(WORKSPACE) if WORKSPACE else None,
            "index": str(index), "repositories": list(repos.values()), "worktrees": rows,
            "repository_errors": errors, "unresolved_managed_paths": sorted(set(unresolved_paths)),
            "deletion_authorized": False,
            "activity": "Session/process occupancy must be checked separately; commit/record age is not activity."}


def filter_inventory(report, query, state):
    needle = query.strip().casefold()
    def matches(row):
        record = row.get("record") or {}
        fields = [row.get(key) for key in ("repository", "task", "path", "branch")]
        fields.append(record.get("session"))
        if "not-registered-in-git" in row["cleanup_blockers"]:
            fields.append(record.get("branch"))
        fields.extend(link["id"] for link in record.get("delivery_links", []))
        return (not state or row["state"] == state) and (
            not needle or any(needle in field.casefold() for field in fields if field))

    rows = report["worktrees"]
    report["worktrees"] = [row for row in rows if matches(row)]
    report["filter"] = {"search": query, "state": state, "total": len(rows),
                        "matched": len(report["worktrees"])}


def closeout_snapshot(data, path):
    entry = data["worktrees"].get(path)
    if not entry:
        raise Error("No registered task for this exact worktree path")
    repo = data["repositories"][entry["repository_id"]]
    row = next((item for item in worktrees(repo["common_dir"]) if item["path"] == path), None)
    if not row:
        raise Error("Git no longer registers this path; inspect and use forget only after the directory is absent")
    return repo, entry, snapshot(repo, row, entry, review_days=0)


def occupied_cwd(path):
    if not shutil.which("lsof"):
        raise Error("lsof is unavailable; process occupancy cannot be checked automatically")
    result = subprocess.run(["lsof", "-n", "-P", "-d", "cwd", "-F0n"],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
    if result.returncode not in (0, 1):
        raise Error("lsof failed; process occupancy remains unknown")
    root = Path(path)
    for field in result.stdout.split(b"\0"):
        if field.startswith(b"n"):
            try:
                if Path(os.fsdecode(field[1:])).resolve().is_relative_to(root):
                    return True
            except (OSError, ValueError):
                raise Error("Unable to resolve a process working directory")
    return False


def closeout(args, index):
    path = str(checked_path(args.path, "worktree"))

    def plan(data):
        repo, entry, row = closeout_snapshot(data, path)
        return repo, entry, row, {"path": path, "branch": row.get("branch"),
                                  "head": row["head"], "task": entry["task"],
                                  "session": entry["session"], "target": entry["target"],
                                  "target_commit": row.get("target_commit"), "cleanup": row["cleanup"],
                                  "blockers": row["cleanup_blockers"], "applied": False,
                                  "branch_retained": True}

    if not args.apply:
        return plan(load_index(index))[3]
    if not args.sessions_clear:
        raise Error("--sessions-clear is required after checking caller sessions and other process use")
    with locked_index(index) as data:
        repo, entry, row, result = plan(data)
        if entry.get("source") == "codex-managed":
            raise Error("Codex-managed worktrees must be removed by Codex, not JoyStack close")
        if (args.expected_head and row["head"] != args.expected_head) or (
                args.expected_target_commit and row.get("target_commit") != args.expected_target_commit) or (
                args.expected_task and entry["task"] != args.expected_task) or (
                args.expected_session and entry["session"] != args.expected_session):
            raise Error("Worktree or target changed since the reviewed closeout plan")
        if row["cleanup"] != "needs-occupancy-review":
            raise Error("Closeout blocked: " + ", ".join(row["cleanup_blockers"]))
        if not all((args.expected_head, args.expected_target_commit,
                    args.expected_task, args.expected_session)):
            raise Error("Closeout requires --expected-head, --expected-target-commit, "
                        "--expected-task and --expected-session from a reviewed preview")
        if entry.get("source") != "joy-git" and not args.external_ownership_confirmed:
            raise Error("Adopted worktree ownership is unknown; confirm it is not host-managed before close")
        if Path.cwd().resolve().is_relative_to(Path(path)) or occupied_cwd(path):
            raise Error("A process is using this worktree as its working directory")
        # Re-read the target and worktree immediately before the native removal.
        _, _, fresh = closeout_snapshot(data, path)
        if fresh["cleanup"] != "needs-occupancy-review" or fresh["head"] != row["head"] \
                or fresh.get("target_commit") != row.get("target_commit"):
            raise Error("Worktree or target changed during closeout; review again")
        git(repo["common_dir"], "worktree", "remove", path, timeout=300)
        if Path(path).exists() or Path(path).is_symlink() \
                or any(item["path"] == path for item in worktrees(repo["common_dir"])):
            raise Error("Git removal did not fully clear the path; preserve the task record")
        del data["worktrees"][path]
        save_index(index, data)
        return {**result, "cleanup": "closed", "blockers": [], "applied": True,
                "record_forgotten": True}


def parser():
    global WORKSPACE
    scope = argparse.ArgumentParser(add_help=False)
    scope.add_argument("--workspace", default=os.environ.get("JOYSTACK_WORKSPACE"))
    preliminary, _ = scope.parse_known_args()
    WORKSPACE = Path(preliminary.workspace).expanduser().resolve() if preliminary.workspace else None
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--workspace", default=preliminary.workspace,
                     help="Platform-approved path boundary; does not change the environment's home directory")
    cli.add_argument("--index", default=str(worktree_store.default_index()))
    sub = cli.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="Initialize the JoyStack global worktrees/state directories; preserves existing records")
    command = sub.add_parser("show", help="Read the task handoff and Git state for one exact worktree")
    command.add_argument("--path", required=True)
    command.add_argument("--json", action="store_true")
    for name in ("list", "cleanup-plan", "scan"):
        command = sub.add_parser(name, help="Inventory worktrees; scan saves a JSON snapshot, never removes anything")
        command.add_argument("--repo", action="append", help="Restrict to these repositories (repeatable); default: known + managed root + current")
        command.add_argument("--json", action="store_true")
        if name == "list":
            command.add_argument("--search", default="", help="Match repository, task, branch, path, session or delivery ID (substring)")
            command.add_argument("--state", choices=(*STATES, "unknown"), help="Only return rows with this task state")
        command.add_argument("--review-days", type=int, default=7, help="Record-age review reminder, never a deletion deadline")
        if name == "scan":
            command.add_argument("--output", default=str(state_layout.state_dir() / state_layout.INVENTORY),
                                 help="Local JSON snapshot path; task records remain in SQLite")
    command = sub.add_parser("close", help="Preview or safely remove one registered, adopted worktree; retain its branch")
    command.add_argument("--path", required=True)
    command.add_argument("--apply", action="store_true")
    command.add_argument("--sessions-clear", action="store_true",
                         help="Caller reviewed task sessions and non-cwd process use; required with --apply")
    command.add_argument("--external-ownership-confirmed", action="store_true",
                         help="Caller verified this adopted worktree is not managed by Codex or another host")
    command.add_argument("--expected-head", help="Reject if HEAD changed since the reviewed plan")
    command.add_argument("--expected-target-commit", help="Reject if target changed since the reviewed plan")
    command.add_argument("--expected-task", help="Reject if task ownership changed since the reviewed plan")
    command.add_argument("--expected-session", help="Reject if session ownership changed since the reviewed plan")
    for name in ("create", "register"):
        command = sub.add_parser(name)
        command.add_argument("--task", required=True)
        command.add_argument("--reason", required=True, help="Why this task uses a separate worktree")
        command.add_argument("--session", required=True, help="Caller-supplied task/session identity, not inferred")
        command.add_argument("--target", required=True, help="Explicit adoption target ref; local cached refs only")
        command.add_argument("--cleanup-when", required=True)
        command.add_argument("--base", help="Known base ref/commit; unknown for adopted worktrees when omitted")
        command.add_argument("--adopted-commit", help="Reviewed squash/rebase result commit adopted by target")
        command.add_argument("--adoption-evidence", help="Why adopted-commit represents this task result")
        command.add_argument("--delivery-link", action="append", default=[],
                             help='Observed external object JSON: {"provider","kind","id","url","status","observed_at"}; repeatable')
        if name == "create":
            command.add_argument("--repo", required=True)
            command.add_argument("--branch", required=True)
            command.add_argument("--base-reason", help="Project or user requirement for a different base or target")
            command.add_argument("--admission", required=True, choices=ADMISSION_TYPES,
                                 help="Concrete condition that makes a separate checkout necessary")
            command.add_argument("--admission-evidence", required=True,
                                 help="Observed fact supporting the selected admission condition")
            command.add_argument("--in-place-blocker",
                                 help="Why the current checkout cannot safely carry an agent- or project-derived task")
            command.add_argument("--worktree-disposition", action="append",
                                 help='JSON {"path","status","observed"} for every linked non-primary worktree')
            command.add_argument("--in-place-alternative", action="append",
                                 help='JSON {"kind","observed","failure_reason"}; repeatable')
            command.add_argument("--conflict-path", action="append",
                                 help="Exact overlapping task path; repeatable and only valid for task-path-overlap")
            command.add_argument("--slug")
            command.add_argument("--root", default=str(managed_root()))
            command.add_argument("--root-reason", help="Project or user instruction for a non-default root")
            command.add_argument("--human-confirmed", action="store_true",
                                 help="A person approved this exact creation plan; required with --apply")
            command.add_argument("--confirmation-evidence",
                                 help="Minimal, non-sensitive evidence identifying the human approval")
            command.add_argument("--expected-plan-id",
                                 help="Exact plan_id returned by the creation preview that the person approved")
            command.add_argument("--apply", action="store_true", help="Create and register; otherwise only print the plan")
        else:
            command.add_argument("--path", required=True)
            command.add_argument("--source", choices=("adopted", "codex-managed"), default="adopted",
                                 help="Lifecycle owner; Codex-managed worktrees are never removed by JoyStack")
            command.add_argument("--state", choices=STATES, default="active",
                                 help="Initial state when adopting a new worktree")
            command.add_argument("--keep-reason", default="", help="Current reason to retain the adopted worktree")
            command.add_argument("--expected-head", help="Reject if HEAD changed since review")
    command = sub.add_parser("update", help="Change task metadata, not Git state")
    command.add_argument("--path", required=True)
    command.add_argument("--state", choices=STATES)
    command.add_argument("--expected-head", help="Reject if HEAD changed since review")
    command.add_argument("--adopted-commit", help="Reviewed squash/rebase result commit adopted by target")
    command.add_argument("--adoption-evidence", help="Why adopted-commit represents this task result")
    command.add_argument("--delivery-link", action="append", default=[],
                         help='Upsert an observed external object snapshot; repeatable')
    command.add_argument("--remove-delivery-link", action="append", default=[],
                         help='Remove reviewed JSON snapshot {"provider","kind","id","observed_at"}; repeatable')
    for key in ("task", "reason", "session", "target", "cleanup-when", "keep-reason"):
        command.add_argument("--" + key)
    command = sub.add_parser("forget", help="Remove metadata only after native Git removal and path disappearance")
    command.add_argument("--path", required=True)
    command.add_argument("--replacement-repo", help="Required when the recorded Git common-dir moved; verify the new repository no longer registers this path")
    return cli


def main():
    args = parser().parse_args()
    try:
        if WORKSPACE is not None:
            checked_path(Path.cwd(), "current working directory")
        index = checked_path(args.index, "task index")
        shared = checked_path(global_home(), "JoyStack home") / "state"
        # Compare existing file identities as well as names. On a case-insensitive
        # volume different spellings must acquire the same lock and update the same export.
        aliases = (state_layout.DATABASE, state_layout.OLD_DATABASE, state_layout.PROJECTION, "worktrees.json")
        for name in aliases:
            alias = shared / name
            same_parent = (index.parent == alias.parent or
                           (index.parent.exists() and alias.parent.exists() and index.parent.samefile(alias.parent)))
            if ((index.exists() and alias.exists() and index.samefile(alias)) or
                    (same_parent and index.name.casefold() == alias.name.casefold() and
                     (index.name == alias.name or not index.exists()))):
                index = checked_path(shared / state_layout.DATABASE, "task index")
                break
        lower_path = index.with_name(index.name.lower())
        if index.name.casefold() in ("worktrees.json", "worktrees.sqlite3") and (
                index == lower_path or not index.exists() or (lower_path.exists() and index.samefile(lower_path))):
            index = checked_path(index.with_name("worktrees.sqlite3"), "task index")
        if args.command == "show":
            row = show_worktree(args.path, index)
            if args.json:
                print(json.dumps({"observed_at": now(), "worktree": row, "deletion_authorized": False},
                                 indent=2, ensure_ascii=True))
            else:
                print_handoff(row)
            return 1 if row.get("inspection_error") else 0
        if args.command == "init":
            home = checked_path(global_home(), "JoyStack home")
            root = checked_path(managed_root(), "worktree root")
            home.mkdir(mode=0o700, parents=True, exist_ok=True)
            with locked_index(index) as data:
                root.mkdir(mode=0o700, parents=True, exist_ok=True)
                if not index.exists() or not worktree_store.is_database(index):
                    save_index(index, data)
            print(json.dumps({"home": str(home), "worktree_root": str(root),
                              "index": str(index), "records": len(data["worktrees"])}))
            return 0
        if bool(getattr(args, "adopted_commit", None)) != bool(getattr(args, "adoption_evidence", None)):
            raise Error("--adopted-commit and --adoption-evidence must be provided together")
        for key in ("task", "reason", "session", "target", "cleanup_when",
                    "admission_evidence", "in_place_blocker"):
            value = getattr(args, key, None)
            if value is not None and not value.strip():
                raise Error(f"--{key.replace('_', '-')} must not be empty")
        if args.command in ("create", "register", "update"):
            args.delivery_link = parse_delivery_links(args.delivery_link)
            args.remove_delivery_link = parse_delivery_removals(
                getattr(args, "remove_delivery_link", None))
        if args.command in ("list", "cleanup-plan", "scan"):
            if args.review_days < 0:
                raise Error("--review-days must be non-negative")
            result = inventory(args, index)
            if args.command == "list" and (args.search or args.state):
                filter_inventory(result, args.search, args.state)
            if args.command == "scan":
                output = checked_path(args.output, "inventory snapshot")
                reserved = {index, ledger.legacy_path(index), ledger.index_lock(index),
                            *(Path(str(index) + suffix) for suffix in ("-journal", "-wal", "-shm", ".pre-sqlite"))}
                if ledger.legacy_path(index):
                    reserved.add(ledger.backup_location(ledger.legacy_path(index)))
                reserved.update(shared / name for name in ("worktrees.json", state_layout.PROJECTION,
                                "worktrees.json.lock", state_layout.LOCK, state_layout.WEB_STATE, state_layout.WEB_LOG))
                for name in (state_layout.DATABASE, state_layout.OLD_DATABASE):
                    reserved.update(shared / (name + suffix) for suffix in ("", "-wal", "-shm", "-journal"))
                if any(storage is not None and (
                        str(output).casefold() == str(storage).casefold()
                        or (output.exists() and storage.exists() and output.samefile(storage)))
                       for storage in reserved):
                    raise Error("Inventory snapshot must be separate from the task ledger and its storage files")
                if output.exists():
                    if worktree_store.is_database(output):
                        raise Error("Cannot overwrite a database with an inventory snapshot")
                    try:
                        old = json.loads(output.read_bytes())
                    except ValueError:
                        old = None
                    if isinstance(old, dict) and isinstance(old.get("worktrees"), dict):
                        raise Error("Cannot overwrite a task ledger or its desktop view with an inventory snapshot")
                output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                ledger.save_json(output, {"version": 1, **result})
                result["snapshot_path"] = str(output)
            if args.json:
                print(json.dumps(result, indent=2, ensure_ascii=True))
            else:
                print("TASK\tSTATE\tBRANCH\tPATH\tCLEANUP / BLOCKERS")
                for row in result["worktrees"]:
                    branch = row.get("branch") or "(detached/bare)"
                    if "not-registered-in-git" in row["cleanup_blockers"]:
                        branch = "(last registered: {})".format(row["record"].get("branch") or "unknown")
                    values = (row.get("task") or "(unknown)", row["state"], branch,
                              row["path"], ", ".join(row["cleanup_blockers"]) or row["cleanup"])
                    print("\t".join(json.dumps(v, ensure_ascii=False)[1:-1] for v in values))
                for error in result["repository_errors"]:
                    print(json.dumps(error), file=sys.stderr)
                for path in result["unresolved_managed_paths"]:
                    print("UNRESOLVED MANAGED PATH: " + path, file=sys.stderr)
                print("Scope: known, managed-root, current, or explicit repositories. Candidates still require session/process and authorization checks.")
            return 1 if result["repository_errors"] else 0
        if args.command == "close":
            result = closeout(args, index)
            print(json.dumps(result, indent=2, ensure_ascii=True))
            return 0
        result = create(args, index) if args.command == "create" else mutate(args, index)
        print(json.dumps(result, indent=2, ensure_ascii=True))
        return 0
    except (Error, OSError, ValueError, sqlite3.Error, subprocess.TimeoutExpired) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
