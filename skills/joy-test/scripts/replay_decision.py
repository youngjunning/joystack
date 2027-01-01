"""Audit a finite pointwise preference. Read paired observations, never run supplied code."""
import argparse
import json
from pathlib import Path


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)


def identifiers(items):
    return (isinstance(items, list) and all(isinstance(x, str) and x.strip() for x in items)
            and len(set(items)) == len(items))


def inspect_run(run):
    if not isinstance(run, dict):
        raise ValueError("expected a comparison object")
    pair, gates = run.get("pair"), run.get("gates")
    if not identifiers(pair) or len(pair) != 2:
        raise ValueError("expected two distinct frozen implementation IDs")
    if not isinstance(gates, list) or len(gates) != 2 or any(
            x is not None and type(x) is not bool for x in gates):
        raise ValueError("provide a boolean or null gate for each implementation")
    premises = run.get("premises")
    if not isinstance(premises, dict) or not premises or not all(
            isinstance(x, str) and x.strip() for item in premises.items() for x in item):
        raise ValueError("expected premise names and revisions")
    cases, scores = run.get("cases"), run.get("scores")
    if not identifiers(cases) or type(run.get("scope_verified")) is not bool:
        raise ValueError("declare distinct case IDs and scope_verified")
    if not isinstance(scores, dict) or scores.keys() - set(cases):
        raise ValueError("scores must be keyed by declared case IDs")
    wins, losses = [], []
    for case, values in sorted(scores.items()):
        if not isinstance(values, list) or len(values) != 2 or any(type(x) is not int for x in values):
            raise ValueError("expected two integer utilities per observation")
        a, b = values
        if a > b:
            wins.append(case)
        elif a < b:
            losses.append(case)
    missing = sorted(set(cases) - scores.keys())
    gaps = []
    if not run["scope_verified"]:
        gaps.append("unverified_scope")
    if not cases:
        gaps.append("empty_domain")
    if None in gates:
        gaps.append("unknown_gate")
    if missing:
        gaps.append("missing_scores")
    if False in gates:
        action = "reclassify"
    elif None in gates:
        action = "unresolved"
    elif losses:
        action = "reopen"
    elif gaps:
        action = "unresolved"
    elif wins:
        action = "record"
    else:
        action = "withdraw"
    examples = run.get("examples", [])
    if not identifiers(examples) or set(examples) - set(wins):
        raise ValueError("saved examples must be distinct wins in their snapshot")
    return dict(action=action, pair=pair, gates=gates, wins=wins, losses=losses,
                missing=missing, gaps=gaps)


def review(original, current=None, max_invalidated=0):
    if type(max_invalidated) is not int or max_invalidated < 0:
        raise ValueError("expected a nonnegative invalidation budget")
    old = inspect_run(original)
    saved = original.get("examples", [])
    result = old
    if current is None:
        if result["action"] in ("reopen", "withdraw"):
            result["action"] = "no_preference" if not result["losses"] else "counterexample"
    else:
        if old["action"] != "record":
            raise ValueError("original comparison does not establish the preference")
        result = inspect_run(current)
        if original["pair"] != current["pair"]:
            raise ValueError("changed or reversed implementations require a new baseline")
        before, after = original["premises"], current["premises"]
        result["changed_premises"] = sorted(
            key for key in before.keys() | after.keys() if before.get(key) != after.get(key))
        result["removed"] = sorted(set(original["cases"]) - set(current["cases"]))
        result["added"] = sorted(set(current["cases"]) - set(original["cases"]))
        surviving = sorted(set(saved) & set(result["wins"]))
        result["surviving_examples"] = surviving
        if result["action"] == "record":
            result["action"] = "keep" if surviving else "replace"
    if result["action"] in ("record", "keep", "replace"):
        # Protect a demonstration across one bounded edit. Never reduce the loss check.
        preferred = set(result.get("surviving_examples", saved))
        ordered = sorted(result["wins"], key=lambda case: case not in preferred)
        result["suggested_examples"] = ordered[:max_invalidated + 1]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original")
    parser.add_argument("current", nargs="?")
    parser.add_argument("--max-invalidated", type=int, default=0,
                        help="old observations one future edit may invalidate (examples only)")
    args = parser.parse_args()
    try:
        original = load(args.original)
        current = load(args.current) if args.current is not None else None
        if args.current is not None and current is None:
            raise ValueError("expected a current comparison object")
        result = review(original, current, args.max_invalidated)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["action"] in ("record", "keep", "replace") else 1


if __name__ == "__main__":
    raise SystemExit(main())
