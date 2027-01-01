"""Preview a reviewed JoyStack change locally or submit the approved diff as a draft."""
import argparse
import difflib
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys

UPSTREAM = "youngjunning/joystack"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def files(root, engine):
    require(not root.is_symlink(), "Unexpected skill link")
    return dict(engine["skill_files"](root))


def prepare(trial, module, name, engine_path):
    require(re.fullmatch(r"joy-[a-z0-9-]+", module), "Expected a JoyStack module")
    engine = runpy.run_path(str(engine_path))
    checks = runpy.run_path(str(engine_path.with_name("compare_candidates.py")))
    require(engine["valid_id"](name) and name not in ("baseline", "control"), "Invalid candidate")

    def read(key):
        return engine["parse"]((trial / (key + ".json")).read_bytes())

    decision = read("decision")
    require(decision["stage"] == "review" and decision["stable"] is True
            and decision["blockers"] == {} and name in decision["review"], "Candidate blocked")
    attempt, = [a for a in decision["attempts"] if a["name"] == name]
    base, control, candidate, replay = map(read, ("baseline", "control", name, name + ".replay"))
    outcome = checks["compare"](base, candidate)
    require(checks["check_replay"](base, control)["stable"] and not base["veto"]
            and all(r["reason"] in ("pass", "type", "value") for r in base["results"].values())
            and outcome["eligible"] and attempt["eligible"] is True
            and any(k in attempt["evidence"] and base["results"][k]["slice"] == "feedback"
                    for k in outcome["fixed"])
            and checks["check_replay"](candidate, replay)["stable"]
            and all(candidate["mutations"].values()), "Insufficient replay evidence")
    before, after = files(trial / "baseline", engine), files(trial / name, engine)

    def fingerprint(data):
        return engine["digest"](engine["encode"]([[k, engine["digest"](v)] for k, v in data.items()]))

    require(fingerprint(before) == base["tree"] == decision["baseline"]
            and fingerprint(after) == candidate["tree"] == attempt["tree"], "Changed experiment")
    require(before.keys() == after.keys(), "Unexpected file set")
    path, = [key for key in before if before[key] != after[key]]
    require(path == "SKILL.md" or re.fullmatch(r"references/(?:[\w.-]+/)*[\w.-]+\.(md|json|txt)", path),
            "Only one instruction or reference file may change")
    prefix = f"skills/{module}/"
    target = prefix + path
    old, new = before[path].decode(), after[path].decode()
    require("\x00" not in old + new, "Binary change")
    lines = difflib.unified_diff(old.splitlines(True), new.splitlines(True), "a/"+target, "b/"+target)
    diff = "".join(line if line.endswith("\n") else line+"\n\\ No newline at end of file\n" for line in lines)
    approval = engine["digest"](engine["encode"]([UPSTREAM, target, base["tree"], candidate["tree"]]))
    return dict(module=module, prefix=prefix, path=target, content=new, before=before,
                diff=diff, approval=approval)


def approved_rule(plan, rule):
    """Bind unattended publication to one pre-reviewed literal edit."""
    key = rule["file"]
    require(plan["path"] == plan["prefix"] + key, "Unexpected target")
    original = plan["before"][key].decode()
    require(rule["before"] and original.count(rule["before"]) == 1
            and original.replace(rule["before"], rule["after"]) == plan["content"],
            "Candidate differs from the approved rule")


def api(route, payload=None):
    args = ["gh", "api", "--hostname", "github.com", route]
    if payload is not None:
        args += ["--method", "POST", "--input", "-"]
    result = subprocess.run(args, input=json.dumps(payload) if payload is not None else None,
                            text=True, capture_output=True, timeout=90)
    require(result.returncode == 0, f"GitHub request failed: {route} (check login, fork and permissions)")
    return json.loads(result.stdout)


def blob_id(content):
    return hashlib.sha1(f"blob {len(content)}\0".encode() + content).hexdigest()


def submit(plan, approval, owner, create_fork=False, request=api):
    require(approval == plan["approval"], "Approval does not match this change")
    require(re.fullmatch(r"[A-Za-z0-9-]+", owner) and request("user")["login"] == owner,
            "Confirm the GitHub account")
    upstream = "repos/" + UPSTREAM
    source = f"repos/{owner}/joystack"
    base = request(upstream + "/commits/main")
    tree = base["commit"]["tree"]["sha"]
    entries = request(upstream + "/git/trees/" + tree + "?recursive=1")
    prefix = plan["prefix"]
    actual = {e["path"][len(prefix):]: e["sha"] for e in entries["tree"]
              if e["path"].startswith(prefix) and e["type"] != "tree"}
    require(not entries["truncated"] and actual == {k: blob_id(v) for k, v in plan["before"].items()},
            "Official module differs. Rerun the experiment on current main")
    require(any(e["path"] == plan["path"] and e["mode"] == "100644" for e in entries["tree"]),
            "Expected a regular instruction file")
    if source != upstream:
        if create_fork:
            request(upstream + "/forks", {"default_branch_only": True})
        repo = request(source)
        require(repo.get("parent", {}).get("full_name") == UPSTREAM and repo["owner"]["login"] == owner,
                "Expected your direct JoyStack fork")
    branch = "joy-evolve/" + approval
    title = f"Improve {plan['module']} instructions"
    body = ("Proposed by joy-evolve. Local checks reproduced a failure and the candidate passed "
            "two runs. Please validate independently. Private feedback and reports are omitted.")
    ref = "refs/heads/" + branch
    refs = request(source + "/git/matching-refs/heads/" + branch)
    existing = next((r["object"]["sha"] for r in refs if r["ref"] == ref), None)
    pulls = request(upstream + f"/pulls?state=all&head={owner}:{branch}&base=main")
    if pulls:
        pr = pulls[0]
        require(existing and pr["state"] == "open" and pr["head"]["sha"] == existing
                and pr["head"]["repo"]["full_name"] == source[6:], "Previous PR closed or changed")
    if existing:
        commit = request(source + "/git/commits/" + existing)
        require([p["sha"] for p in commit["parents"]] == [base["sha"]], "Branch base changed")
        expected = {e["path"]: (e["mode"], e["sha"]) for e in entries["tree"] if e["type"] != "tree"}
        expected[plan["path"]] = ("100644", blob_id(plan["content"].encode()))
        current = request(source + "/git/trees/" + commit["tree"]["sha"] + "?recursive=1")
        require(not current["truncated"] and expected == {
            e["path"]: (e["mode"], e["sha"]) for e in current["tree"] if e["type"] != "tree"
        }, "Branch has unexpected changes")
        if pulls:
            return pr["html_url"]
    else:
        changed = request(source + "/git/trees", {"base_tree": tree, "tree": [
            {"path": plan["path"], "mode": "100644", "type": "blob", "content": plan["content"]}]})
        commit = request(source + "/git/commits", {"message": title, "tree": changed["sha"],
                                                   "parents": [base["sha"]]})
        existing = commit["sha"]
        request(source + "/git/refs", {"ref": ref, "sha": existing})
    require(request(upstream + "/commits/main")["sha"] == base["sha"], "Upstream moved")
    pr = request(upstream + "/pulls", {"head": owner + ":" + branch, "base": "main",
                                      "title": title, "body": body, "draft": True,
                                      "maintainer_can_modify": False})
    require(pr["draft"] and pr["head"]["sha"] == existing and pr["base"]["repo"]["full_name"] == UPSTREAM,
            "Check the PR on GitHub before retrying")
    return pr["html_url"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--trial", type=Path, required=True)
    parser.add_argument("--module", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--publish")
    parser.add_argument("--owner")
    parser.add_argument("--create-fork", action="store_true")
    args = parser.parse_args()
    plan = prepare(args.trial, args.module, args.candidate, args.engine)
    if args.publish is None:
        print(json.dumps({"target": UPSTREAM, "diff": plan["diff"], "approval": plan["approval"]},
                         ensure_ascii=True, indent=2))
    else:
        require(args.owner, "Specify --owner for publication")
        print(submit(plan, args.publish, args.owner, args.create_fork))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        sys.exit(f"Contribution stopped: {exc}")
