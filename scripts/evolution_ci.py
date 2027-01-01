"""Collect upstream review inputs and run public, reproducible JoyStack trials."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from upstream_diff import REGISTRY, github, review_range

ROOT = Path(__file__).resolve().parents[1]
CASES = {
    "joy-evolve": ("scripts/experiment.py", "references/experiments.md"),
    "joy-test": ("scripts/evaluate.py", "references/scoring.md"),
}


def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def sync(out):
    print("## Upstream review queue\n")
    results = {}
    ok = True
    for name, source in json.loads(REGISTRY.read_text()).items():
        row = results[name] = dict(source)
        try:
            row.update(review_range(source))
            count = row["repository_commits_ahead"]
            if count:
                span = row["base_commit"] + "..." + row["head_commit"]
                files = github(f"repos/{source['repository']}/compare/{span}?per_page=1",
                               "[.files[] | {filename, previous_filename, status}]")
                row["files"] = json.loads(files)
                row["possibly_truncated"] = len(row["files"]) >= 300
            row["status"] = "review" if count else "unchanged"
            print(f"- [{name}]({row['compare_url']}) · {row['status']} · {count} repository commits")
        except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
            ok = False
            row.update(status="blocked", reason=str(exc))
            print(f"- {name} · blocked ({type(exc).__name__})")
        save(out / "upstreams.json", results)
    return ok


def outcome(decision, baseline):
    if not decision["stable"] or decision["blockers"]:
        return "blocked"
    if decision["review"]:
        return "review"
    return "covered" if baseline["gate"] and all(
        case["passed"] for case in baseline["results"].values()) else "blocked"


def trial(out, module, target, control):
    folder = out / module
    folder.mkdir()
    suite = [dict(id="guide", input=control, expected="linked", mutants=["missing"], slice="frozen"),
             dict(id="absent", input="scripts/nonexistent.py", expected="missing",
                  mutants=["linked"], slice="frozen")]
    feedback = [dict(id="entry", category="link", reviewed=True, input=target,
                     expected="linked", mutants=["missing"])]
    old = "`" + target + "`"
    policy = [dict(name=name, category="link", file="SKILL.md", before=" " + old,
                   after=f" [{label}]({target})")
              for name, label in [("inline", old), ("plain", target)]]
    result = folder / "result"
    cmd = [sys.executable, "-B", ROOT / "skills/joy-evolve/scripts/experiment.py",
           "--engine", ROOT / "skills/joy-test/scripts/evaluate.py",
           "--adapter", ROOT / "scripts/link_adapter.py",
           "--out", result, "--seed", "41"]
    for key, data in [("suite", suite), ("feedback", feedback), ("policy", policy)]:
        path = folder / (key + ".json")
        save(path, data)
        cmd.extend(["--" + key, path])
    # joy-test is also the grader. Keep its trusted source outside the tested copy.
    with tempfile.TemporaryDirectory() as tmp:
        skill = shutil.copytree(ROOT / "skills" / module, Path(tmp) / module,
                                symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))
        proc = subprocess.run(cmd + ["--skill", skill], stdout=sys.stderr)
    decision = json.loads((result / "decision.json").read_text())
    status = outcome(decision, json.loads((result / "baseline.json").read_text()))
    if proc.returncode != (0 if status == "review" else 1):
        status = "blocked"
    print(f"- {module} · {status} · {', '.join(decision['review'])}")
    return status != "blocked"


def trials(out):
    print("## Direct script links · review only\n")
    ok = True
    for module, case in CASES.items():
        try:
            if not trial(out, module, *case):
                ok = False
        except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
            print(f"- {module} · blocked ({type(exc).__name__})")
            print(exc, file=sys.stderr)
            ok = False
    return ok


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["sync", "trial"])
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    sys.exit(0 if (sync if args.mode == "sync" else trials)(args.out) else 1)
