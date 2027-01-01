"""Generate an offline report from trusted evaluation summaries, without raw answers."""
import argparse
import json
import math
import re
from html import escape
from pathlib import Path

METRICS={"task_success":"任务成功率","match_precision":"匹配精确率","match_recall":"匹配召回率",
         "miss_rate":"漏报率","false_discovery":"报警中误报占比","mutation_detection":"变异检出率",
         "correction_rate":"纠正率","rework_rate":"返工率","recurrence":"历史复发率",
         "tokens_per_success":"每成功任务 Token","mean_seconds":"每成功任务秒数",
         "mutation_coverage":"变异覆盖题目","token_coverage":"Token 计量覆盖"}
COST={"tokens_per_success","mean_seconds"}
SAFETY={"mutation_detection","mutation_coverage"}


def label(value,pattern):
    return escape(value) if isinstance(value,str) and re.fullmatch(pattern,value) else "—"


def metric(data,key):
    item=data.get(key,{})
    n,d=item.get("numerator"),item.get("denominator")
    if not all(type(x) in (int,float) and math.isfinite(x) and x>=0 for x in (n,d)) or not d:
        return "—"
    return f"{n/d:,.2f}" if key in COST else f"{n/d:.1%} · {n}/{d}"


def line(name,value):
    return f"<li><span>{name}</span><b>{value}</b></li>"


def card(title,rows):
    return f"<article><h2>{title}</h2><ul>"+("".join(rows) or "<li>暂无记录</li>")+"</ul></article>"


def summary(data):
    rows=data["results"]
    if not rows or any(type(v.get("passed")) is not bool for v in rows.values()):
        raise ValueError("Missing case outcomes")
    passed=sum(v["passed"] for v in rows.values())
    revision=label(data.get("commit",data.get("tree","")),r"[a-f0-9]{7,64}")[:10]
    mode=label(data.get("mode"),r"[a-zA-Z0-9_-]{1,24}")
    guard=data.get("gate")
    veto=data.get("veto")
    conflict=any(row.get("veto") or row.get("risks") for row in rows.values())
    if data.get("mode")=="adapter":
        conflict=conflict or any(row.get("reason")!="pass" or not row.get("observed")
                                 or row.get("veto")!=[] for row in rows.values())
        conflict=conflict or "mutations" not in data or data.get("score",100)!=100
    missed=any(flag is not True for flag in data.get("mutations",{}).values())
    status=("拦截" if guard is False or veto or passed<len(rows) or conflict or missed or data.get("failed") else
            "离线通过" if guard is True and veto==[] else "未核实")
    return revision,mode,passed,len(rows),status


def render(reports,experiment=None,usage=None):
    data=reports[-1]
    revision,mode,passed,count,status=summary(data)
    cases=data["results"]
    failed=[key for key,v in cases.items() if not v["passed"]]
    frozen=[v for v in cases.values() if v.get("slice")=="frozen"]
    metrics=data.get("metrics",{})
    history=[]
    for i,report in enumerate(reports,1):
        rev,kind,n,d,gate=summary(report)
        scope="工作区" if report.get("dirty") else kind
        history.append(line(f"{i:02} · {rev} / {scope}",f"{n}/{d} · {gate}"))
    def measures(source,keys):
        return [line(METRICS[k],metric(source,k)) for k in METRICS if k in keys]
    experiment=experiment or {}
    trials=[]
    if experiment.get("stable") is False:
        trials.append(line("基线","对照不一致"))
    if isinstance(experiment.get("blockers"),dict) and experiment["blockers"]:
        trials.append(line("基线",f"{len(experiment['blockers'])} 题存在执行异常或安全否决"))
    attempts=experiment.get("attempts",[])
    if "attempts" not in experiment and {"eligible","failed"}<=experiment.keys():
        attempts=[experiment]
    for i,t in enumerate(attempts,1):
        name=label(t.get("name"),r"[a-zA-Z0-9_-]{1,64}")
        result="可送审" if t.get("eligible") is True and not t.get("veto") and not t.get("blockers") and not t["failed"] else "未入选"
        if t.get("replay",{}).get("stable") is False:
            result="复测不一致 · 未入选"
        trials.append(line(f"#{i} · {name}",f"{len(t['failed'])} 题失败 · {result}"))
    field=[]
    if usage:
        tag=label(usage.get("version"),r"v[0-9]+\.[0-9]+\.[0-9]+")
        field=[line("独立观察版本",tag),line("L5",metric(usage,"L5"))]+measures(usage,usage)
        if "effect" in usage:
            effects={"lower":"下降","higher":"上升","unchanged":"持平","insufficient":"样本不足","unlinked":"未关联"}
            field.append(line("问题率变化",effects.get(usage["effect"],"未知")))
        decision=usage.get("eligible")
        state="拦截" if usage.get("veto") or usage.get("blockers") or decision is False else (
            "通过" if decision is True and usage.get("veto")==[] and usage.get("blockers")==[] else "未核实")
        field.append(line("推广判定",state))
    veto=data.get("veto")
    safety=[line("否决项数",len(veto) if type(veto) is list else "—")]
    safety+=measures(metrics,SAFETY)
    cost=measures(metrics,COST | ({"token_coverage"} & metrics.keys()))
    known=metrics.get("tokens_per_success",{}).get("numerator")
    if type(known) is int and known>=0 and "token_coverage" in metrics:
        cost.append(line("已计量 Token",known if metrics["token_coverage"].get("numerator") else "—"))
    layers=data.get("layers",{})
    quality=[line(k,metric(layers,k)) for k in ("L1","L2","L3","L4") if k in layers]
    quality+=measures(metrics,metrics.keys()-COST-SAFETY-{"token_coverage"})
    changes=data.get("comparison",{})
    recovery=[line("修复 / 退步",f"{len(changes['fixed'])} / {len(changes['regressed'])}")] if changes else []
    previous=next((summary(r)[0] for r in reversed(reports[:-1])
                   if r.get("dirty") is False and summary(r)[-1]=="离线通过"),"—")
    recovery+=[line("当前结果",status),line("上次离线通过的干净提交",previous),line("发布与回滚","需独立核验")]
    if data.get("dirty"):
        revision+=" · 工作区"
    cards=[card("历史成绩",history),card("本次失败",[line(label(k,r"[a-zA-Z0-9_.-]{1,64}"),"未通过") for k in failed]
            or [line("失败数",0)]),card("业务指标",quality),
           card("冻结回归",[line("通过 / 总数",f"{sum(v['passed'] for v in frozen)} / {len(frozen)}")] if frozen else []),
           card("候选实验",trials),card("使用反馈",field),card("安全与变异",safety),
           card("本次成本",cost),card("发布与回滚",recovery)]
    return PAGE.replace("@summary",f"{passed} / {count}").replace("@mode",f"{mode} · {revision} · {status}").replace("@cards","".join(cards))


PAGE="""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>技能评测记录 · JoyStack</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:1220px;background:#f3f6f5;color:#182f35;
font:15px/1.6 system-ui,sans-serif;padding:4vw 3vw;font-variant-numeric:tabular-nums}
header{background:#10333c;border-radius:18px;padding:28px 34px;color:white}
small{color:#99e7c7;letter-spacing:2px}h1{font-size:clamp(25px,4vw,52px);margin:10px 0 0}
h2{font-size:17px;margin:0 0 12px}p{color:#486167}main{display:grid;gap:14px;
grid-template-columns:repeat(auto-fit,minmax(min(100%,335px),1fr))}
article{border:1px solid #d8e2df;border-radius:14px;background:white;padding:22px}
ul{margin:0;padding:0;max-height:330px;overflow:auto}li{display:flex;gap:12px;justify-content:space-between;
padding:8px 0;border-top:1px solid #edf0f0;font-size:14px;overflow-wrap:anywhere}
b{color:#075e54;text-align:right}input{border:1px solid #a6bcb8;border-radius:8px;font:inherit;padding:7px 14px;width:100%}
@media print{input{display:none}ul{max-height:none}article{break-inside:avoid}}
</style><header><small>JOYSTACK / EVOLVE</small><h1>本次通过 @summary</h1>@mode</header>
<p>历史按输入顺序排列。不同题集、裁判和环境的成绩不可直接比较。横线表示缺少观测。</p>
<input type="search" placeholder="筛选栏目、指标或失败案例" aria-label="筛选报告"><p id="count" aria-live="polite"></p>
<main>@cards</main><script>
document.querySelector('input').oninput=function(){
 let shown=0;
 for(const card of document.querySelectorAll('article')){
 card.hidden=!card.textContent.toLowerCase().includes(this.value.toLowerCase().trim());
 if(!card.hidden)shown++;
 }
 document.getElementById('count').textContent='显示 '+shown+' / 9 栏';
};
</script></html>"""


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports",nargs="+",type=Path)
    parser.add_argument("--experiment",type=Path)
    parser.add_argument("--usage",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    def read(path):
        return json.loads(path.read_text(encoding="utf8")) if path else None
    usage=read(args.usage)
    page=render([read(path) for path in args.reports],read(args.experiment),
                usage.get("usage",usage) if usage else None)
    with args.out.open("x",encoding="utf8") as stream:
        stream.write(page)
