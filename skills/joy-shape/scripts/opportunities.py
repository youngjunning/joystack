"""Triage evidence supplied by the agent. Never authorizes or executes product changes."""
import argparse
import json
from pathlib import Path
import sys

IMPACT = ("harm", "blocked", "rework", "comfort")
BASIS = ("reproduced", "observed", "hypothesis")
COST = ("small", "large")


def require_text(record, *keys):
    if not isinstance(record, dict):
        raise ValueError("expected an object")
    for key in keys:
        value = record.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"missing text: {key}")
        if value.strip() != value:
            raise ValueError(f"unexpected outer whitespace: {key}")


def triage(report):
    require_text(report, "baseline")
    items = report.get("items")
    history = report.get("history", {})
    if not isinstance(items, list) or not isinstance(history, dict):
        raise ValueError("expected items list and optional history object")
    if any(not key.strip() or key.strip() != key or state not in ("done", "declined")
           for key, state in history.items()):
        raise ValueError("invalid history")

    groups = {name: [] for name in ("available", "priorities", "verify", "excluded")}
    seen = set()
    for item in items:
        require_text(item, "id", "kind", "outcome", "basis", "evidence",
                     "impact", "cost", "pass", "guard")
        key = item["id"]
        if key in seen:
            raise ValueError(f"merge duplicate id: {key}")
        seen.add(key)
        for field, options in (("kind", ("use", "fix", "extend")), ("impact", IMPACT),
                               ("basis", BASIS), ("cost", COST)):
            if item[field] not in options:
                raise ValueError(f"{key}: invalid {field}")
        if item["kind"] == "extend":
            require_text(item, "reuse", "missing")
        if "changed" in item:
            require_text(item, "changed")
        if key in history and "changed" not in item:
            groups["excluded"].append({"id": key, "reason": history[key]})
        elif item["basis"] == "hypothesis" or (item["kind"] == "use" and item["basis"] != "reproduced"):
            groups["verify"].append(item)
        elif item["kind"] == "use":
            groups["available"].append(item)
        else:
            groups["priorities"].append(item)

    for group in ("priorities", "verify"):
        groups[group].sort(key=lambda x: (IMPACT.index(x["impact"]), BASIS.index(x["basis"]),
                                          COST.index(x["cost"]), x["id"]))
    return {"baseline": report["baseline"], **groups}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        result = triage(json.loads(args.file.read_text(encoding="utf-8")))
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
