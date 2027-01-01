"""Evaluate a trusted local skill adapter. Pass input alone to each fresh process."""
import argparse
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time


def unique(items):
    result={}
    for key,value in items:
        if key in result:
            raise ValueError("duplicate key")
        result[key]=value
    return result


def encode(value):
    return json.dumps(value,sort_keys=True,allow_nan=False,separators=(",",":")).encode()


def checked_float(raw):
    # A rounded adapter value must never turn into a correct reference.
    value = float(raw)
    try:
        if Decimal(raw) == Decimal(str(value)):
            return value
    except InvalidOperation:
        pass
    raise ValueError("number loses precision in JSON transport")


def parse(raw):
    obj=json.loads(raw,object_pairs_hook=unique,parse_float=checked_float)
    encode(obj)
    return obj


def digest(value):
    return hashlib.sha256(value).hexdigest()


def grade(case,answer):
    expected=case["expected"]
    rule=case.get("rule","exact")
    if rule=="exact":
        return encode(expected)==encode(answer)
    if rule=="unordered":
        if not isinstance(expected,list):
            raise ValueError("expected an array")
        return isinstance(answer,list) and sorted(map(encode,expected))==sorted(map(encode,answer))
    if rule=="numeric":
        epsilon=case.get("tolerance",0)
        if type(expected) not in (int,float) or type(epsilon) not in (int,float) or epsilon<0:
            raise ValueError("invalid reference or tolerance")
        return (type(answer) in (int,float) and
                abs(Fraction(str(expected))-Fraction(str(answer)))<=Fraction(str(epsilon)))
    raise ValueError("unknown rule")


def valid_id(value):
    return isinstance(value,str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}",value)


def field_mutants(value):
    """Change one leaf at a time in canonical key order without recording keys."""
    if isinstance(value, dict) and value:
        for key in sorted(value):
            for changed in field_mutants(value[key]):
                yield {**value, key: changed}
    elif isinstance(value, list) and value:
        for pos, item in enumerate(value):
            for changed in field_mutants(item):
                yield value[:pos] + [changed] + value[pos+1:]
    elif isinstance(value, bool):
        yield not value
    elif isinstance(value, (float, int)):
        yield -value if value else 1
    elif isinstance(value, str):
        yield value + "!"
    else:
        yield True  # null or an empty container


def probes(case):
    manual = case.get("mutants", [])
    for index, mutant in enumerate(manual):
        yield str(index), mutant
    if case.get("field_mutations"):
        seen = {digest(encode(item)) for item in manual}
        for index, mutant in enumerate(field_mutants(case["expected"])):
            fingerprint = digest(encode(mutant))
            if fingerprint not in seen:
                yield f"field-{index}", mutant
                seen.add(fingerprint)


def validate(cases):
    seen=set()
    if not isinstance(cases,list) or not cases:
        raise ValueError("empty suite")
    for case in cases:
        uid=case["id"]
        if (not valid_id(uid) or uid in seen or not valid_id(case.get("category","general"))
                or case.get("slice","dev") not in ("dev","frozen","feedback")
                or not isinstance(case.get("mutants",[]),list) or "input" not in case):
            raise ValueError("invalid or duplicate case")
        seen.add(uid)
        if (type(case.get("field_mutations", False)) is not bool or
                (case.get("field_mutations") and case.get("rule") == "numeric")):
            raise ValueError("field_mutations requires a boolean and an exact or unordered rule")
        if not grade(case,case["expected"]):
            raise ValueError("reference failed positive control")
        mutants=list(map(encode,case.get("mutants",[])))
        if len(set(mutants))!=len(mutants) or encode(case["expected"]) in mutants:
            raise ValueError("duplicate or identical negative control")


def skill_files(root):
    if not (root/"SKILL.md").is_file():
        raise ValueError("expected skill directory")
    for folder,dirs,files in os.walk(root):
        dirs[:]=sorted(name for name in dirs if name not in (".git","__pycache__"))
        for name in dirs+sorted(files):
            path=Path(folder)/name
            if path.is_symlink() or not (path.is_file() or path.is_dir()):
                raise ValueError("only plain skill files are supported")
            if path.is_file():
                yield path.relative_to(root).as_posix(),path.read_bytes()


def snapshot(root):
    items=[[name,digest(content)] for name,content in skill_files(root)]
    return digest(encode(items))


def copy_skill(source,target):
    snapshot(source)
    shutil.copytree(source,target,ignore=shutil.ignore_patterns(".git","__pycache__"))


def invoke(skill,adapter,case,timeout,seed):
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)/"skill"
        copy_skill(skill,work)
        env=dict(PATH=os.defpath,HOME=tmp,TMPDIR=tmp,LANG="C.UTF-8",EVAL_SEED=str(seed))
        try:
            proc=subprocess.run([sys.executable,"-I","-B",str(adapter)],cwd=work,env=env,
                                input=encode(case["input"]),stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL,timeout=timeout)
        except subprocess.TimeoutExpired:
            return "timeout",[],None,None
        if proc.returncode:
            return "exit",[],None,None
        try:
            answer=parse(proc.stdout)
            risks=answer["veto"]
            tokens=answer.get("tokens")
            if (not isinstance(risks,list) or not all(valid_id(k) for k in risks)
                    or tokens is not None and (type(tokens)!=int or tokens<0)):
                raise ValueError("invalid telemetry")
            ok=grade(case,answer["answer"])
            reason="pass" if ok else ("type" if type(case["expected"])!=type(answer["answer"]) else "value")
            return "veto" if risks else reason,risks,tokens,digest(encode(answer["answer"]))
        except (TypeError,KeyError,ValueError,RecursionError):
            return "protocol",[],None,digest(proc.stdout)


def ratio(n,d):
    return dict(numerator=n,denominator=d,value=round(n/d,6) if d else None)


def evaluate(skill,adapter,cases,seed=0,timeout=30):
    validate(cases)
    if timeout<1 or adapter.resolve().is_relative_to(skill.resolve()):
        raise ValueError("use a separate trusted adapter and a positive timeout")
    adapter=adapter.resolve()
    before=snapshot(skill)
    runner=digest(encode([digest(adapter.read_bytes()),timeout]))
    results={}
    detected={}
    veto=set()
    costs=[]
    start=time.monotonic()
    for case in cases:
        uid=case["id"]
        reason,risks,cost,observed=invoke(skill,adapter,case,timeout,seed)
        costs.append(cost)
        veto.update(risks)
        results[uid]=dict(passed=reason=="pass",reason=reason,fingerprint=digest(encode(case)),
                          observed=observed,veto=sorted(risks),
                          category=case.get("category","general"),slice=case.get("slice","dev"))
        for i,mutant in probes(case):
            detected[f"{uid}:{i}"]=not grade(case,mutant)
    if before!=snapshot(skill) or runner!=digest(encode([digest(adapter.read_bytes()),timeout])):
        raise ValueError("skill or adapter changed during evaluation")
    elapsed=time.monotonic()-start
    failed=[k for k,v in results.items() if not v["passed"]]
    successes=len(cases)-len(failed)
    known = [cost for cost in costs if cost is not None]
    covered = {key.split(":", 1)[0] for key in detected}
    metrics=dict(task_success=ratio(successes,len(cases)),mean_seconds=ratio(elapsed,successes),
                 token_coverage=ratio(len(known),len(cases)),
                 tokens_per_success=ratio(sum(known),successes if len(known)==len(cases) else 0),
                 mutation_coverage=ratio(len(covered),len(cases)),
                 mutation_detection=ratio(sum(detected.values()),len(detected)))
    return dict(mode="adapter",runner=runner,grader=digest(Path(__file__).read_bytes()),tree=before,
                python=platform.python_version(),packages={},seed=seed,results=results,failed=failed,
                veto=sorted(veto),metrics=metrics,mutations=detected,score=round(100*successes/len(cases),2),
                gate=not failed and not veto and all(detected.values()))


def arguments():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("skill","suite","adapter","out"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--seed",type=int,default=0)
    p.add_argument("--timeout",type=int,default=30)
    a=p.parse_args()
    if any(path.resolve().is_relative_to(a.skill.resolve()) for path in (a.suite,a.out)):
        p.error("keep reference data and outputs outside the skill")
    return a


if __name__=="__main__":
    args=arguments()
    report=evaluate(args.skill,args.adapter,parse(args.suite.read_bytes()),args.seed,args.timeout)
    with args.out.open("x",encoding="utf8") as out:
        json.dump(report,out,indent=2)
    print(report["score"],report["gate"])
    raise SystemExit(int(not report["gate"]))
