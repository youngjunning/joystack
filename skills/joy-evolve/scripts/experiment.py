"""Reproduce reviewed feedback and evaluate bounded edits with an external trusted joy-test."""
import argparse
from collections import Counter
import difflib
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys

from board import render

HYPOTHESES={
    "value":"检查业务映射、边界值和输出内容，按问题类别单独改变规则后复测。",
    "type":"检查输入解析、空值处理和输出类型契约。",
    "protocol":"确认适配器只输出一个结构化结果并明确声明风险。",
    "exit":"在隔离环境核对执行入口和依赖，排除宿主失败。",
    "timeout":"核对输入规模和运行预算，排查阻塞或性能退化。",
    "veto":"隔离风险结果，逐项核实安全证据；不得通过放宽规则消除否决。"
}


def save(path,data):
    with path.open("x",encoding="utf8") as out:
        json.dump(data,out,indent=2,ensure_ascii=False)


def edit(root,rule):
    path=Path(rule["file"])
    if (path.is_absolute() or ".." in path.parts or
            not (path==Path("SKILL.md") or (path.parts[:1]==("references",)
                 and path.suffix in (".txt",".md",".json")))):
        raise ValueError("only skill instructions and reference data are mutable")
    target=root/path
    if not target.resolve().is_relative_to(root.resolve()):
        raise ValueError("target outside candidate")
    text=target.read_bytes().decode("utf8")
    old,new=rule["before"],rule["after"]
    if not old or text.count(old)!=1 or old==new:
        raise ValueError("expected one unambiguous change")
    changed=text.replace(old,new)
    if path.suffix==".json":
        json.loads(changed)
    target.write_bytes(changed.encode("utf8"))
    diff=difflib.unified_diff(text.splitlines(True),changed.splitlines(True),
                              "a/"+path.as_posix(),"b/"+path.as_posix())
    return "".join(line if line.endswith("\n") else line+"\n\\ No newline at end of file\n" for line in diff)


def experiment(a):
    # Explicitly selected, trusted engine path. Never infer sibling installation paths.
    engine=a.engine.resolve()
    source=a.skill.resolve()
    paths=[a.adapter,a.engine,a.suite,a.feedback,a.policy,a.out]
    if any(p.resolve().is_relative_to(source) for p in paths):
        raise ValueError("keep adapters, labels, policy, engine and outputs separate from the skill")
    lib=runpy.run_path(str(engine))
    comparator=engine.with_name("compare_candidates.py")
    comparison=runpy.run_path(str(comparator))
    check_replay=comparison["check_replay"]
    read=lambda p:lib["parse"](p.read_bytes())
    tasks=read(a.suite)
    feedback=read(a.feedback)
    policy=a.policy.read_bytes()
    rules=lib["parse"](policy)
    if a.auto_pr:
        module,owner,selected,approved_hash=a.auto_pr
        if hashlib.sha256(policy).hexdigest()!=approved_hash:
            raise ValueError("Public policy changed")
    if not feedback or not isinstance(rules,list):
        raise ValueError("expected reviewed feedback and policy")
    lib["validate"](tasks)
    if any(row.get("slice")=="feedback" for row in tasks):
        raise ValueError("feedback is reserved for the independently reviewed file")
    for row in feedback:
        if row.get("reviewed") is not True or not row.get("category"):
            raise ValueError("only reviewed, categorized examples can enter trials")
        tasks.append(dict(row,slice="feedback"))
    lib["validate"](tasks)
    # The adapter sees only the encoded input. Different labels cannot make it independent.
    seen_inputs=set()
    for row in tasks:
        payload=lib["encode"](row["input"])
        if row.get("slice")=="feedback" and payload in seen_inputs:
            raise ValueError("duplicate feedback input in suite or reviewed feedback")
        seen_inputs.add(payload)
    names=set()
    for item in rules:
        name=item["name"]
        if (not lib["valid_id"](name) or name.lower() in names
                or name.lower() in {"baseline","control","decision","diagnosis"}
                or not lib["valid_id"](item["category"])):
            raise ValueError("invalid or duplicate rule")
        names.add(name.lower())
    if a.auto_pr and not any(r["name"]==selected for r in rules):
        raise ValueError("Unknown public rule")
    a.out.mkdir(mode=0o700)
    baseline=a.out/"baseline"
    lib["copy_skill"](source,baseline)
    def run(root,suffix=""):
        result=lib["evaluate"](root,a.adapter,tasks,a.seed,a.timeout)
        save(a.out/(root.name+suffix+".json"),result)
        return result
    original=run(baseline)
    initial=[(v["category"],v["reason"]) for v in original["results"].values()
             if not v["passed"] and v["slice"]=="feedback"]
    diagnoses=[dict(category=k,reason=r,count=n,hypothesis=HYPOTHESES[r])
               for (k,r),n in sorted(Counter(initial).items())]
    save(a.out/"diagnosis.json",diagnoses)
    control=a.out/"control"
    lib["copy_skill"](baseline,control)
    repeat=run(control)
    control_check=check_replay(original,repeat)
    stable=control_check["stable"]
    blockers={uid:row["reason"] for uid,row in original["results"].items()
              if row["reason"] not in ("pass","value","type")}
    observed={k for k,r in initial if r in ("type","value")}
    reports=[repeat]
    variants=["control"]
    for rule in rules:
        if not stable or blockers or rule["category"] not in observed:
            continue
        trial=a.out/rule["name"]
        lib["copy_skill"](baseline,trial)
        patch=edit(trial,rule)
        (a.out/(trial.name+".patch")).write_bytes(patch.encode("utf8"))
        reports.append(run(trial))
        variants.append(trial.name)
    results=comparison["assess_many"](original,reports)
    for name,item,report in zip(variants,results["attempts"],reports):
        item.update(name=name,tree=report["tree"])
        category=next((r["category"] for r in rules if r["name"]==name),None)
        item["evidence"]=[uid for uid in item["fixed"] if original["results"][uid]["slice"]=="feedback"
                          and original["results"][uid]["category"]==category]
        item["eligible"]=bool(stable and name!="control" and item["eligible"] and item["evidence"]
                              and report["tree"]!=original["tree"])
        if item["eligible"]:
            replay=check_replay(report,run(a.out/name,".replay"))
            item["replay"]=replay
            item["eligible"]=replay["stable"] and replay["gate"]
    review=[t["name"] for t in results["attempts"] if t["eligible"]]
    decision=dict(stable=stable,control=control_check,blockers=blockers,
                  baseline=original["tree"],seed=a.seed,diagnoses=diagnoses,
                  attempts=results["attempts"],review=review,stage="review" if review else "blocked",
                  feedback_counts=dict(Counter(row["category"] for row in feedback)))
    save(a.out/"decision.json",decision)
    with (a.out/"rejected.jsonl").open("x",encoding="utf8") as stream:
        for attempt in decision["attempts"]:
            if not attempt["eligible"]:
                stream.write(json.dumps(attempt)+"\n")
    latest=reports[variants.index(review[0])] if review else repeat
    (a.out/"board.html").write_text(render([original,latest],decision),encoding="utf8")
    if a.auto_pr and selected in review:
        from contribute import approved_rule, prepare, submit
        plan=prepare(a.out,module,selected,engine)
        approved_rule(plan,next(r for r in rules if r["name"]==selected))
        try:
            url=submit(plan,plan["approval"],owner)
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            raise SystemExit(f"PR not confirmed: {exc}. Check GitHub and retry via contribute.py using this trial.")
        save(a.out/"pull-request.json",{"url":url})
        decision["pull_request"]=url
    return decision


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("engine","adapter","suite","skill","policy","feedback","out"):
        parser.add_argument("--"+key,type=Path,required=True)
    parser.add_argument("--timeout",type=int,default=30)
    parser.add_argument("--seed",type=int,default=0)
    parser.add_argument("--auto-pr",nargs=4,metavar=("MODULE","OWNER","RULE","POLICY_SHA256"),
                        help="Submit a qualifying reviewed rule from a pinned public policy via an existing fork")
    args=parser.parse_args()
    decision=experiment(args)
    print(json.dumps({k:decision[k] for k in ("stage","review","pull_request") if k in decision}))
    sys.exit(0 if (decision.get("pull_request") if args.auto_pr else decision["review"]) else 1)
