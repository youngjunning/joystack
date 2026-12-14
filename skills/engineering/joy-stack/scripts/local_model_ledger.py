"""Metadata-only local model decisions in the shared JoyStack ledger."""

from datetime import datetime, timezone
import argparse
from contextlib import closing
import json
import sqlite3
import sys
from uuid import uuid4
import re

import state_layout
import worktree_store
from spotlight_store import checked_path


KINDS = ("semantic-grouping", "semantic-extraction", "bounded-draft", "bounded-rewrite",
         "test-boundaries", "code-candidate", "log-triage", "source-digest", "other")
REVIEWS = ("accepted", "rejected", "not-reviewed")
COUNTERS = ("prompt_eval_count", "eval_count", "prompt_eval_cached_count",
            "total_duration_ms", "load_duration_ms")


def integer(value, label):
    if value is not None and (type(value) is not int or value < 0):
        raise ValueError(f"{label} must be a nonnegative integer or null")
    return value


def database(create):
    path = checked_path(worktree_store.default_index(), "ledger")
    state_layout.ensure_current(checked_path(path.parent, "ledger directory"))
    ledger = worktree_store.WorktreeLedger(checked_path)
    ledger.check_sidecars(path)
    if create:
        with ledger.locked_index(path) as data:
            if not path.exists():
                ledger.save_index(path, data)
    if not path.exists():
        return None
    db = sqlite3.connect(path.as_uri() + "?mode=" + ("rw" if create else "ro"),
                         uri=True, timeout=10)
    try:
        if db.execute("SELECT version FROM ledger").fetchall() != [(1,)]:
            raise ValueError("unsupported JoyStack ledger schema")
        if create:
            with db:
                db.execute("""CREATE TABLE IF NOT EXISTS local_model_decisions (
                    id TEXT PRIMARY KEY,
                    observed_at TEXT NOT NULL,
                    task_kind TEXT NOT NULL,
                    cohort TEXT,
                    status TEXT NOT NULL,
                    model TEXT,
                    attempted INTEGER NOT NULL,
                    review TEXT NOT NULL,
                    prompt_eval_count INTEGER,
                    eval_count INTEGER,
                    prompt_eval_cached_count INTEGER,
                    total_duration_ms INTEGER,
                    load_duration_ms INTEGER,
                    baseline_codex_tokens INTEGER,
                    routed_codex_tokens INTEGER,
                    final_quality_matched INTEGER NOT NULL,
                    generation_attempts INTEGER NOT NULL DEFAULT 1,
                    purpose TEXT
                )""")
                columns = {row[1] for row in db.execute("PRAGMA table_info(local_model_decisions)")}
                if "generation_attempts" not in columns:
                    db.execute("""ALTER TABLE local_model_decisions ADD COLUMN
                                  generation_attempts INTEGER NOT NULL DEFAULT 1""")
                if "purpose" not in columns:
                    db.execute("ALTER TABLE local_model_decisions ADD COLUMN purpose TEXT")
                db.execute("""CREATE INDEX IF NOT EXISTS local_model_kind_time
                              ON local_model_decisions(task_kind, observed_at DESC)""")
        return db
    except BaseException:
        db.close()
        raise


def record(options):
    purpose = options.purpose.strip()
    if (not purpose or len(purpose) > 120 or
            any(ord(char) < 32 or ord(char) == 127 for char in purpose)):
        raise ValueError("purpose must be a single-line description of 1-120 characters")
    result = json.load(sys.stdin)
    if not isinstance(result, dict) or result.get("status") not in ("ready", "ok", "skipped"):
        raise ValueError("stdin must be one Ollama adapter JSON result")
    status = result["status"]
    attempted = result.get("attempted") is True
    if result.get("attempted") not in (None, True, False):
        raise ValueError("attempted must be boolean")
    if status == "ok" and not attempted:
        raise ValueError("completed generation must have attempted=true")
    if status == "ready" and attempted:
        raise ValueError("probe cannot be an attempted generation")
    generation_attempts = result.get("generation_attempts", 1 if attempted else 0)
    if (type(generation_attempts) is not int or generation_attempts < 0 or
            bool(generation_attempts) != attempted):
        raise ValueError("generation_attempts must match attempted generation")
    if options.review != "not-reviewed" and (status != "ok" or not attempted):
        raise ValueError("only a completed generation can be accepted or rejected")
    baseline = integer(options.baseline_codex_tokens, "baseline Codex tokens")
    routed = integer(options.routed_codex_tokens, "routed Codex tokens")
    if (baseline is None) != (routed is None):
        raise ValueError("Codex comparison requires both baseline and routed totals")
    if baseline is not None and not options.final_quality_matched:
        raise ValueError("Codex comparison requires a quality-matched final task result")
    if options.final_quality_matched and baseline is None:
        raise ValueError("quality-matched comparison requires both Codex totals")
    if baseline is not None and not options.cohort:
        raise ValueError("paired comparison requires an explicit experiment cohort")
    if options.cohort and not re.fullmatch(r"[A-Za-z0-9._:-]{1,80}", options.cohort):
        raise ValueError("cohort must be 1-80 letters, digits, dots, underscores, colons or hyphens")
    model = result.get("model")
    if model is not None and (not isinstance(model, str) or len(model) > 160):
        raise ValueError("invalid model name")
    values = {key: integer(result.get(key), key) for key in COUNTERS}
    entry = {"id": str(uuid4()), "observed_at": datetime.now(timezone.utc).isoformat(),
             "task_kind": options.kind, "cohort": options.cohort,
             "status": status, "model": model,
             "attempted": int(attempted), "review": options.review,
             **values, "baseline_codex_tokens": baseline, "routed_codex_tokens": routed,
             "final_quality_matched": int(options.final_quality_matched),
             "generation_attempts": generation_attempts, "purpose": purpose}
    with closing(database(True)) as db:
        with db:
            db.execute("""INSERT INTO local_model_decisions VALUES (
                :id, :observed_at, :task_kind, :cohort, :status, :model, :attempted, :review,
                :prompt_eval_count, :eval_count, :prompt_eval_cached_count,
                :total_duration_ms, :load_duration_ms,
                :baseline_codex_tokens, :routed_codex_tokens, :final_quality_matched,
                :generation_attempts, :purpose)""", entry)
    # Never echo or persist the model's response or prompt.
    print(json.dumps({"id": entry["id"], "status": status, "attempted": attempted,
                      "review": options.review, "codex_net_tokens":
                      baseline - routed if baseline is not None else None}))


def summary(options):
    db = database(False)
    if db is None:
        rows = []
    else:
        with closing(db):
            if not db.execute("""SELECT 1 FROM sqlite_master
                WHERE type='table' AND name='local_model_decisions'""").fetchone():
                rows = []
            else:
                db.row_factory = sqlite3.Row
                query = "SELECT * FROM local_model_decisions"
                filters, params = [], []
                if options.kind:
                    filters.append("task_kind=?")
                    params.append(options.kind)
                if options.cohort:
                    filters.append("cohort=?")
                    params.append(options.cohort)
                if options.model:
                    filters.append("model=?")
                    params.append(options.model)
                rows = db.execute(query + (" WHERE " + " AND ".join(filters) if filters else ""),
                                  params).fetchall()
    attempts = [r for r in rows if r["attempted"]]
    paired = [r for r in rows if r["baseline_codex_tokens"] is not None]
    known = {key: sum(r[key] for r in attempts if r[key] is not None) for key in COUNTERS}
    complete = {key: all(r[key] is not None for r in attempts) for key in COUNTERS}
    net = sum(r["baseline_codex_tokens"] - r["routed_codex_tokens"] for r in paired)
    homogeneous = len({r["model"] for r in paired if r["model"] is not None}) <= 1
    average = round(net / len(paired)) if (len(paired) >= 3 and options.kind and
                                              options.cohort and homogeneous and
                                              not options.model) else None
    generation_attempts = sum(r["generation_attempts"] if "generation_attempts" in r.keys()
                              else 1 for r in attempts)
    result = {"decisions": len(rows), "attempts": generation_attempts,
              "completed": sum(r["status"] == "ok" for r in attempts),
              "accepted": sum(r["review"] == "accepted" for r in attempts),
              "rejected": sum(r["review"] == "rejected" for r in attempts),
              "ollama_usage": {key: known[key] if complete[key] else None for key in COUNTERS},
              "codex_paired_samples": None if options.model else len(paired),
              "codex_measured_net_tokens": None if options.model or not paired else net,
              "codex_estimated_net_tokens_per_decision": average,
              "codex_projected_net_tokens": average * options.planned_slices if average is not None else None,
              "planned_slices": options.planned_slices, "cohort": options.cohort,
              "model": options.model,
              "estimate_status": "model-filter-usage-only" if options.model else
                  ("calibrated" if average is not None else
                   ("mixed-local-models" if not homogeneous else "insufficient-paired-samples"))}
    print(json.dumps(result, ensure_ascii=False))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("record", help="Read one adapter result from stdin; store metadata only")
    add.add_argument("--kind", choices=KINDS, required=True)
    add.add_argument("--purpose", required=True,
                     help="Short, non-sensitive description of what this decision was for")
    add.add_argument("--cohort", help="Stable ID for task, local/host models, settings and usage scope")
    add.add_argument("--review", choices=REVIEWS, default="not-reviewed")
    add.add_argument("--baseline-codex-tokens", type=int)
    add.add_argument("--routed-codex-tokens", type=int)
    add.add_argument("--final-quality-matched", action="store_true")
    report = sub.add_parser("summary", help="Aggregate attempts and quality-matched comparisons")
    report.add_argument("--kind", choices=KINDS)
    report.add_argument("--cohort")
    report.add_argument("--model", help="Filter recorded decisions for an exact installed model name")
    report.add_argument("--planned-slices", type=int, default=1)
    args = parser.parse_args(argv)
    try:
        if args.command == "summary" and args.planned_slices < 1:
            raise ValueError("planned slices must be positive")
        if args.command == "summary" and args.cohort and not re.fullmatch(r"[A-Za-z0-9._:-]{1,80}", args.cohort):
            raise ValueError("invalid cohort")
        (record if args.command == "record" else summary)(args)
    except (ValueError, OSError, sqlite3.Error, json.JSONDecodeError,
            worktree_store.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
