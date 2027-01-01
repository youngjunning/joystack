#!/usr/bin/env python3
"""Build the public JoyStack site using only repository data."""
from html import escape
import json
from pathlib import Path
import shutil

SITE = Path(__file__).resolve().parent
OUT = SITE / "_build"
SOURCE = "https://github.com/youngjunning/joystack"
MODULES = {row["name"]: row for row in json.loads((SITE.parent / "catalog.json").read_text())
           if row["category"] == "engineering"}
NAV = {"/": "总览", "/workflow/": "工作流", "/modules/": "能力模块", "/contract/": "工程契约"}
SCENARIOS = [
    ("功能开发", "给订单页加一个导出按钮，验证后提交。", [
        ("understand", "确认范围", "查清筛选条件、数据权限与已有导出接口。"),
        ("build", "实现导出", "复用订单查询，补齐空结果和下载失败提示。"),
        ("verify", "验证文件", "用不同权限导出，逐行核对内容和列名。"),
        ("git", "提交改动", "只提交本次变更，核对提交和远端分支。")]),
    ("故障排查", "列表偶尔出现重复数据，找出原因并修复。", [
        ("debug", "复现故障", "在慢网络下连续切换筛选项，记录返回顺序。"),
        ("test", "锁定反例", "模拟旧请求晚到，断言列表只保留新结果。"),
        ("build", "修复竞态", "忽略已过期的请求，保留当前页的加载状态。"),
        ("verify", "检查回归", "重放乱序响应，再验证正常翻页和空列表。")]),
    ("技能优化", "让技能指南里的脚本链接可以直接打开。", [
        ("evolve", "收集案例", "固定无法点击的入口和一个已能打开的链接。"),
        ("test", "对照评测", "在副本上测试不同写法，同时检查无效链接。"),
        ("review", "独立评审", "核对目标文件、可读性和补丁影响范围。"),
        ("verify", "验收结果", "在渲染后的指南中点击，核对实际打开的文件。")]),
]
RULES = [
    ("结果", "使用者现在能做什么？", "写清新增能力和入口。例如，订单页可以按当前筛选条件导出文件。"),
    ("边界", "这次操作影响哪里？", "明确可修改的项目、权限与外部影响。提交代码与发布到生产环境分别确认。"),
    ("事实", "哪些判断已经核实？", "区分观察、推断和未知项。日志显示请求超时，原因仍需复现。"),
    ("证据", "用什么证明它有效？", "分别记录测试、构建、部署和真实使用结果。只有构建成功时，线上效果仍待验收。"),
    ("续接", "下次从哪里继续？", "保留分支、提交、未完成项和重试条件，说明遇到异常时如何恢复。"),
]


def page(path, body):
    nav = "".join(f'<a href="{url}"' + (' aria-current="page"' if url == path else '') +
                  f'>{title}</a>' for url, title in NAV.items())
    return f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>JoyStack · {NAV[path]} · 编程 Agent 的工程技能栈</title>
<meta name="description" content="给编程 Agent 安装 JoyStack，按任务组合开发、排障、评审和验证技能。">
<link rel="canonical" href="https://joystack.youngjunning.com{path}">
<link rel="icon" href="/mark.svg"><link rel="stylesheet" href="/style.css"><script src="/site.js" defer></script></head>
<body><a class="skip" href="#main">跳到正文</a>
<header><div class="wrap bar"><a class="brand" href="/"><img src="/mark.svg" width="33" height="33" alt="">JoyStack</a>
<nav aria-label="站内导航">{nav}</nav><a class="repo" href="{SOURCE}"><svg viewBox="0 0 24 24" width="19" height="19" aria-hidden="true"><path fill="currentColor" d="M12 .7a11.5 11.5 0 0 0-3.64 22.4c.57.1.78-.25.78-.55v-2.16c-3.2.7-3.87-1.36-3.87-1.36-.52-1.33-1.28-1.68-1.28-1.68-1.04-.72.08-.7.08-.7 1.15.08 1.76 1.18 1.76 1.18 1.03 1.76 2.69 1.25 3.35.95.1-.74.4-1.25.73-1.54-2.55-.29-5.23-1.27-5.23-5.68 0-1.26.45-2.29 1.18-3.09-.12-.29-.51-1.46.11-3.04 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.74 0c2.2-1.49 3.16-1.18 3.16-1.18.63 1.58.24 2.75.12 3.04.74.8 1.18 1.83 1.18 3.09 0 4.42-2.69 5.39-5.25 5.68.41.36.78 1.06.78 2.14v3.17c0 .31.21.66.79.55A11.5 11.5 0 0 0 12 .7Z"/></svg>GitHub ↗</a></div></header>
<main id="main">{body}</main><footer><div class="wrap"><b>JoyStack</b><a href="{SOURCE}/blob/main/catalog.json">catalog.json ↗</a><a href="{SOURCE}/releases">版本记录 ↗</a><a href="https://youngjunning.com">俊宁的主页 ↗</a></div></footer></body></html>'''


def demo():
    controls, panels = [], []
    for i, (label, prompt, steps) in enumerate(SCENARIOS):
        controls.append(f'<button aria-controls="case-{i}" aria-pressed="{str(i == 0).lower()}">{label}</button>')
        route = "".join(f'<li><a href="/modules/#joy-{name}"><small>0{j}</small><strong>{title}</strong>'
                        f'<code>joy-{name}</code><p>{detail}</p></a></li>'
                        for j, (name, title, detail) in enumerate(steps, 1))
        panels.append(f'<article id="case-{i}"><h3><span>›</span>{prompt}</h3><ol>{route}</ol></article>')
    return f'''<section class="demo wrap"><div class="row"><h2>任务怎么跑？</h2>
<div class="switch" hidden>{''.join(controls)}</div></div>{''.join(panels)}
<a class="more" href="/modules/">浏览全部 {len(MODULES)} 个模块 →</a></section>'''


def home():
    return f'''<section class="field"><div class="wrap hero"><div>
<div class="eyebrow">OPEN SOURCE &nbsp; / &nbsp; AGENT SKILLS</div>
<h1>JoyStack<span>.</span></h1><h2>编程 Agent 的工程技能栈</h2>
<p>说出你的目标，JoyStack 会按任务挑选技能，从理解代码、实现功能到验证交付，沿用你现有的工具和权限。</p>
<div id="install"><span>$</span><code>npx skills add youngjunning/joystack</code><button hidden aria-label="复制安装命令"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><rect x="8" y="8" width="13" height="13" rx="2"/><path d="M15 5V4q0-1-2-1H5Q3 3 3 5v8q0 2 2 2h1"/></svg></button><output></output></div>
<div class="actions"><a href="/workflow/">探索工作流 <span>→</span></a><a href="{SOURCE}/blob/main/README.zh-CN.md">安装指南 ↗</a></div></div>
<img class="stack" src="/stack.svg" width="600" height="530" alt="JoyStack 分层示意图，任务输入、技能组合、验证交付"></div></section>
{demo()}<section class="wrap band"><div><h2>每次交付，留下可核对的证据。</h2><p>明确改了什么、验证了什么，以及哪些结果还不能确认。</p></div><a href="/contract/">阅读工程契约 →</a></section>'''


def heading(label, title, text):
    return f'<div class="field"><div class="wrap intro"><div class="eyebrow">{label}</div><h1>{title}</h1><p>{text}</p></div></div>'


def modules():
    rows = "".join(f'''<article id="{escape(name)}"><small>{i:02}</small><h2>{escape(name)}</h2>
<p>{escape(item["summary"])}</p><a href="{SOURCE}/tree/main/{escape(item["path"])}">查看源码 ↗</a></article>'''
                   for i, (name, item) in enumerate(MODULES.items(), 1))
    return heading("SKILL LIBRARY", "能力模块", "按任务或模块名查找技能，查看每个模块的职责与源码。") + f'''
<section class="wrap library"><div class="row"><h2 aria-live="polite">共 {len(MODULES)} 个模块</h2>
<input type="search" hidden aria-label="搜索能力模块" placeholder="搜索名称或职责，如「验证」"></div>
{rows}<p hidden id="empty">没有匹配的模块，请尝试其他关键词。</p><a class="more" href="/contract/">阅读工程契约 →</a></section>'''


def build():
    contract = heading("ENGINEERING CONTRACT", "工程契约", "用五个问题核对一次交付，让下一位接手者能继续工作。")
    contract += '<section class="rules wrap">' + "".join(
        f'<article><small>0{i}</small><h2>{name}</h2><div><h3>{q}</h3><p>{text}</p></div></article>'
        for i, (name, q, text) in enumerate(RULES, 1)) + f'<a class="more" href="{SOURCE}/blob/main/skills/joy-stack/references/stack-contract.md">查看完整契约 ↗</a></section>'
    workflow = heading("WORKFLOW", "工作流", "目标清楚时直接动手。范围不明时先澄清，出现异常时再排障。下方示例展示不同任务可能用到的技能。")
    workflow += demo() + f'''<section class="wrap band"><div><h2>从反馈中改进技能</h2><p>每周核对上游变化，用公开案例复测候选补丁。通过后交给维护者评审。</p></div><a href="{SOURCE}/actions/workflows/evolution.yml">查看运行记录 ↗</a></section>'''
    OUT.mkdir(parents=True, exist_ok=True)
    for asset in ("style.css", "site.js", "mark.svg", "stack.svg"):
        shutil.copyfile(SITE / asset, OUT / asset)
    for path, body in {"/": home(), "/workflow/": workflow, "/modules/": modules(), "/contract/": contract}.items():
        target = OUT / path.strip("/")
        target.mkdir(exist_ok=True)
        (target / "index.html").write_text(page(path, body))


if __name__ == "__main__":
    build()
