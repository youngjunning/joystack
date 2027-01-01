"""Compare two independent skill evaluations. Never execute candidate-supplied commands."""
import argparse
import json
from pathlib import Path


def unique(pairs):
    obj = {}
    for key,value in pairs:
        if key in obj:
            raise ValueError("Duplicate field")
        obj[key] = value
    return obj


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"),object_pairs_hook=unique)


def evidence_blockers(old, new):
    """Audit supplied observations even when a summary claims success."""
    reasons = set()
    if old.get("mutations", {}).keys() != new.get("mutations", {}).keys():
        reasons.add("changed_probes")
    for report in (old, new):
        if report["veto"]:
            reasons.add("veto")
        if any(value is not True for value in report.get("mutations", {}).values()):
            reasons.add("missed_probe")
        failed = []
        for uid, row in report["results"].items():
            if not row["passed"]:
                failed.append(uid)
            if row.get("veto") or row.get("risks"):
                reasons.add("veto")
            if report["mode"] == "adapter":
                if row.get("reason") not in ("pass", "value", "type"):
                    reasons.add("execution_error")
                if (row.get("veto") != [] or not row.get("observed") or
                        (row.get("reason") == "pass") != row["passed"]):
                    reasons.add("invalid_observation")
        if "failed" in report and sorted(report["failed"]) != sorted(failed):
            reasons.add("inconsistent_failures")
        if report["gate"] and failed:
            reasons.add("inconsistent_gate")
        if report["mode"] == "adapter" and "score" in report:
            count = len(report["results"])
            if report["score"] != round(100 * (count - len(failed)) / count, 2):
                reasons.add("inconsistent_score")
    if old["mode"] == "adapter":
        for uid, before in old["results"].items():
            after = new["results"][uid]
            if before["passed"] != after["passed"] and before.get("observed") == after.get("observed"):
                reasons.add("unchanged_output")
        if not old.get("tree") or not new.get("tree") or old["tree"] == new["tree"]:
            reasons.add("no_skill_change")
        if "mutations" not in old or "mutations" not in new:
            reasons.add("missing_probes")
    return sorted(reasons)


def compare(old,new):
    for report in (old,new):
        if not isinstance(report.get("results"),dict) or not report["results"]:
            raise ValueError("Missing results")
        if not isinstance(report.get("veto"),list) or type(report.get("gate")) is not bool:
            raise ValueError("Missing safety observations")
        if not isinstance(report.get("mutations", {}), dict):
            raise ValueError("Invalid mutation observations")
        for result in report["results"].values():
            if not result.get("fingerprint") or type(result.get("passed")) is not bool:
                raise ValueError("Incomplete case")
    for k in ("mode","runner","grader","seed","packages","python"):
        if old.get(k)!=new.get(k) or (k in ("mode","runner","grader") and not old.get(k)):
            raise ValueError("Incomparable "+k)
    before,after = old["results"],new["results"]
    if set(before)!=set(after):
        raise ValueError("Replay both candidates on identical cases")
    fixed,regressed,failed = [],[],[]
    for key in sorted(before):
        a,b = before[key],after[key]
        if a["fingerprint"]!=b["fingerprint"]:
            raise ValueError("Changed task "+key)
        if not b["passed"]:
            failed.append(key)
        if a["passed"]!=b["passed"]:
            (regressed if a["passed"] else fixed).append(key)
    blockers = evidence_blockers(old, new)
    eligible = bool(fixed and not failed and not blockers and new["gate"])
    return dict(eligible=eligible,fixed=fixed,regressed=regressed,failed=failed,veto=new["veto"],
                blockers=blockers)


def check_replay(first,repeat):
    """Check paired adapter runs, excluding timing and cost telemetry."""
    compare(first,repeat)
    if first["mode"]!="adapter" or not first.get("tree") or first["tree"]!=repeat.get("tree"):
        raise ValueError("Replay requires the same adapter-mode skill tree")
    for report in (first,repeat):
        if any("observed" not in row or "reason" not in row or "veto" not in row
               for row in report["results"].values()):
            raise ValueError("Incomplete replay observations")
    changed=sorted(uid for uid,row in first["results"].items() if row!=repeat["results"][uid])
    stable=not changed and all(first[k]==repeat[k] for k in ("gate","veto","mutations"))
    return dict(stable=stable,changed=changed,veto=repeat["veto"],gate=repeat["gate"])


def assess_many(baseline,candidates):
    if not candidates:
        raise ValueError("No candidates")
    trials=[]
    for index,candidate in enumerate(candidates,1):
        outcome=compare(baseline,candidate)
        measurements={}
        for metric in ("tokens_per_success","mean_seconds"):
            measurements[metric]=candidate.get("metrics",{}).get(metric,{}).get("value")
        trials.append(dict(outcome,index=index,measurements=measurements))
    return dict(attempts=trials,review=[t["index"] for t in trials if t["eligible"]])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline")
    parser.add_argument("candidate",nargs="+")
    args=parser.parse_args()
    reports=[load(p) for p in args.candidate]
    result=(compare(load(args.baseline),reports[0]) if len(reports)==1
            else assess_many(load(args.baseline),reports))
    print(json.dumps(result,ensure_ascii=False,indent=2))
    raise SystemExit(0 if result.get("eligible",result.get("review")) else 1)
