#!/usr/bin/env python3
"""Build the public JoyStack site from this repository's catalog."""
from html import escape
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "site" / "_build"
CATALOG = json.loads((ROOT / "catalog.json").read_text())
SOURCE = "https://github.com/youngjunning/joystack"


def link(path, label, current):
    active = ' aria-current="page"' if path == current else ""
    return f'<a href="{path}"{active}>{label}</a>'


def page(title, current, content):
    nav = "".join(link(path, label, current) for path, label in [
        ("/", "总览"), ("/workflow/", "工作流"),
        ("/modules/", "能力模块"), ("/contract/", "工程契约")])
    return f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · JoyStack</title><meta name="description" content="JoyStack 让工程能力按任务和风险自动出现。">
<link rel="canonical" href="https://joystack.youngjunning.com{current}"><link rel="stylesheet" href="/style.css"></head>
<body class="js-site"><a class="js-skip" href="#main">跳到正文</a>
<header class="js-header"><a class="js-brand" href="/" aria-label="JoyStack 首页"><span class="js-brand-mark" aria-hidden="true"><i></i><i></i><i></i></span><span><strong>JOYSTACK</strong><small>ENGINEERING CAPABILITY SYSTEM</small></span></a>
<nav class="js-nav" aria-label="站内导航">{nav}</nav><a class="js-back" href="https://youngjunning.com">俊宁的主页 ↗</a></header>
<main id="main" class="js-main">{content}</main>
<footer class="js-footer"><div><strong>JOYSTACK</strong><span>描述目标，能力按需出现。</span></div><div><a href="{SOURCE}">GitHub ↗</a><a href="https://youngjunning.com">俊宁的主页 ↗</a></div></footer></body></html>'''


def card(item):
    name = escape(item["name"])
    summary = escape(item["summary"])
    path = escape(item["path"])
    return f'<article data-lane="core"><div><small>ENGINEERING MODULE</small></div><h3>{name}</h3><p>{summary}</p><a href="{SOURCE}/tree/main/{path}">查看源码 ↗</a></article>'


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "site" / "style.css", OUT / "style.css")
    modules = [x for x in CATALOG if x["category"] == "engineering"]
    featured = [x for x in modules if x["name"] in {"joy-understand", "joy-shape", "joy-build", "joy-verify"}]
    home = f'''<section class="js-hero"><div class="js-hero-copy"><p class="js-kicker"><span>ENGINEERING / 00</span> 自动路由，不是固定流水线</p><h1>描述目标。<br><em>能力自己出现。</em></h1><p class="js-lead">JoyStack 把工程协作拆成可组合能力。根据当前事实、目标和风险，选择需要的模块。</p><div class="js-actions"><a class="js-action-primary" href="/workflow/">看一次任务怎样流动 →</a><a class="js-action-secondary" href="#install">安装 JoyStack ↓</a></div></div><div class="js-console"><div class="js-console-top"><span>LIVE TASK ROUTER</span><span class="js-live">● READY</span></div><div class="js-prompt"><span>INPUT</span><p>“给现有产品增加一个页面，完成验证并安全交付。”</p></div><ol class="js-route-core">{''.join(f'<li><span>0{i}</span><div><strong>{escape(x["name"])}</strong><small>{escape(x["summary"])}</small></div></li>' for i,x in enumerate(featured,1))}</ol><div class="js-console-foot"><span>FACTS</span><span>RISK</span><span>EVIDENCE</span></div></div></section>
<section class="js-principle-band"><p><span>01</span><strong>小任务直接完成</strong>明确、低风险的改动保持简洁。</p><p><span>02</span><strong>风险决定检查</strong>跨系统、权限、数据或发布时加相称门禁。</p><p><span>03</span><strong>证据分层报告</strong>测试、部署与真实结果分别核验。</p></section>
<section class="js-overview-section"><div class="js-section-heading"><div><span class="js-eyebrow">CAPABILITY MAP</span><h2>工程能力，<br>按需组合。</h2></div><p>常见路径从理解、定形、构建到验证。排障、评审、Git 交付和续接在触发时接入。</p></div><div class="js-module-waterfall">{''.join(card(x) for x in featured)}</div><a class="js-text-link" href="/modules/">查看全部模块 →</a></section>
<section class="js-install" id="install"><div><span class="js-eyebrow">INSTALL / ONE COMMAND</span><h2>装好以后，照常描述任务。</h2><p>入口会选择够用的模块组合。</p></div><div class="js-command"><span>$</span><code>npx skills add youngjunning/joystack</code></div><p class="js-source-note">能力清单来自本仓库 <a href="{SOURCE}/blob/main/catalog.json">catalog.json</a></p></section>'''
    workflow = '''<header class="js-page-head"><p class="js-kicker"><span>WORKFLOW / 01</span> 路径由事实与风险决定</p><h1>不是一张必须走完的<br><em>流程图。</em></h1><p>已经清楚的事实无需重复调查；目标明确时直接做；出现异常再排障。</p></header><section class="js-workflow-board"><div class="js-board-label"><span>PRIMARY ROUTE</span><small>常见但非强制</small></div><ol class="js-workflow-main"><li><div><h3>Understand</h3><p>正在发生什么？</p></div></li><li><div><h3>Shape</h3><p>做到什么算完成？</p></div></li><li><div><h3>Build</h3><p>最小完整改变是什么？</p></div></li><li><div><h3>Verify</h3><p>什么证据能证明它？</p></div></li></ol></section><section class="js-scenario"><div><span class="js-eyebrow">CONDITIONAL ROUTES</span><h2>按触发条件接入</h2><p>Debug 处理异常，Review 检查重要变更，Git Delivery 处理交付，Continue 留下可续接状态。</p></div></section><nav class="js-next"><span>NEXT / 02</span><a href="/modules/">查看能力模块 →</a></nav>'''
    ledger = ''.join(f'<article><div class="js-module-no"><span>{i:02d}</span></div><div class="js-module-name"><small>{escape(x["name"])}</small><h2>{escape(x["name"].removeprefix("joy-"))}</h2></div><div><small>负责什么</small><p>{escape(x["summary"])}</p></div><div><a href="{SOURCE}/tree/main/{escape(x["path"])}">源码 ↗</a></div></article>' for i,x in enumerate(modules))
    module_page = f'<header class="js-page-head"><p class="js-kicker"><span>MODULES / 02</span> 从仓库目录生成</p><h1>能力可组合，<br><em>边界不含糊。</em></h1><p>以下模块与当前 catalog.json 保持一致。</p></header><section class="js-module-ledger" aria-label="工程能力模块">{ledger}</section><nav class="js-next"><span>NEXT / 03</span><a href="/contract/">查看工程契约 →</a></nav>'
    contract = '''<header class="js-page-head"><p class="js-kicker"><span>CONTRACT / 03</span> 用稳定边界连接不同能力</p><h1>流程会变化，<br><em>交付事实不打折。</em></h1><p>结果、边界、事实、证据和续接让能力可以按任务组合。</p></header><section class="js-contract-grid"><article><span>01</span><h2>结果</h2><p>先说用户真正得到什么。</p></article><article><span>02</span><h2>边界</h2><p>任务范围、权限和外部影响清楚可见。</p></article><article><span>03</span><h2>事实</h2><p>事实、推断和未知项分别说明。</p></article><article><span>04</span><h2>证据</h2><p>源码、测试、构建、部署和真实结果分别报告。</p></article><article><span>05</span><h2>续接</h2><p>保留下次安全继续所需的信息。</p></article></section><nav class="js-next"><span>BACK / 00</span><a href="/">回到总览 →</a></nav>'''
    for path, title, body in [("", "总览", home), ("workflow", "工作流", workflow), ("modules", "能力模块", module_page), ("contract", "工程契约", contract)]:
        target = OUT / path
        target.mkdir(parents=True, exist_ok=True)
        (target / "index.html").write_text(page(title, f'/{path}/' if path else '/', body))


if __name__ == "__main__":
    build()
