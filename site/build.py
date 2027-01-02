#!/usr/bin/env python3
"""Build the public site, optionally caching published releases on Vercel."""
from html import escape
from http.client import HTTPException
import json
import os
from urllib.request import urlopen
from pathlib import Path
import shutil

SITE = Path(__file__).resolve().parent
OUT = SITE / "_build"
SOURCE = "https://github.com/youngjunning/joystack"
MODULES = {row["name"]: row for row in json.loads((SITE.parent / "catalog.json").read_text())
           if row["category"] == "engineering"}
NAV = {"/": "总览", "/workflow/": "工作流", "/modules/": "能力模块", "/contract/": "工程契约", "/changelog/": "更新日志"}
RELEASES = "https://api.github.com/repos/youngjunning/joystack/releases?per_page=30"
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
<title>JoyStack · {'让 Agent 写完代码，再证明它能用' if path == '/' else NAV[path]}</title>
<meta name="description" content="给编程 Agent 安装 JoyStack，按任务组合开发、排障、评审和验证技能。">
<link rel="canonical" href="https://joystack.youngjunning.com{path}">
<link rel="icon" href="/mark.svg"><link rel="stylesheet" href="/style.css"><script src="/site.js" defer></script>
{'<script type="module" src="/releases.mjs"></script>' if path in ('/', '/changelog/') else ''}
{'<script type="module" src="/hero.js"></script><script type="module" src="/lab.js"></script>' if path == '/' else ''}</head>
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
    scripts = f"{SOURCE}/blob/main/skills/joy-git/scripts"
    return f'''<div class="sky"><canvas aria-hidden="true"></canvas>
<button class="motion" hidden aria-label="暂停主视觉动画"><svg aria-hidden="true" width="16" height="16" viewBox="0 0 16 16" fill="currentColor"><path d="M3 2h3v12H3zm7 0h3v12h-3z"/><path d="M3 1 15 8 3 15Z"/></svg></button>
<section class="pitch wrap">
<a class="eyebrow" href="/modules/"><i></i>MIT 开源 &nbsp; / &nbsp; {len(MODULES)} 个 Agent Skills <span>→</span></a>
<h1>让 <em>Agent</em> 写完代码，<br><span>再证明它能用。</span></h1>
<p>给 Codex 等编程助手装上 JoyStack。你说「修好这个 Bug」，它会先复现问题，再修复代码，最后给你能重跑的回归测试。</p>
<div class="launch"><a class="run" href="#lab"><svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="M3 1L15 8 3 15Z" fill="currentColor"/></svg>试跑真实案例</a>
<div id="install"><span aria-hidden="true">$</span><code>npx skills add youngjunning/joystack</code><button hidden aria-label="复制安装命令"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><rect x="8" y="8" width="13" height="13" rx="2"/><path d="M15 5V4q0-1-2-1H5Q3 3 3 5v8q0 2 2 2h1"/></svg></button><output></output></div>
</div><div class="hint">支持项目级安装 <span>·</span> <a id="latest" href="/changelog/">更新日志</a> <span>·</span> <a href="#start">快速上手 ↓</a></div></section>
<section id="lab" class="lab wrap" aria-label="浏览器回归实验">
<div class="chrome"><div class="dots" aria-hidden="true"><i></i><i></i><i></i></div><span>joy-git / regression</span><a href="{scripts}/worktree_delivery_links.mjs">源码 ↗</a></div>
<div class="labbody"><div class="story"><div class="tag">并发编辑 · 真实回归案例</div>
<h2>同事删掉的链接，<br>会被旧页面写回来吗？</h2>
<p>你们同时打开一条任务。同事删掉了链接，你在没刷新的页面上改了标题，点了保存。</p>
<div class="modes" hidden><button aria-pressed="true">只改标题</button><button aria-pressed="false">也改链接状态</button><button aria-pressed="false">也删除链接</button></div>
</div><div class="console"><div class="tag">deliveryLinkChanges()</div>
<pre id="payload">只改标题时，预期提交的链接更新为空。</pre>
<div id="verdict" role="status"></div>
<button hidden id="execute">▷ 运行测试</button>
<a href="{scripts}/test_worktree_delivery_links.mjs">查看原始测试 ↗</a></div></div>
<div class="limit">浏览器用示例数据运行前端函数，不调用模型。两个人同时操作时服务端如何处理，还需要联调。</div>
<details><summary>用自己的 Agent 复查这道题</summary>
<p>克隆 <a href="{SOURCE}">JoyStack 仓库 ↗</a>，在仓库根目录<a href="#start">安装技能</a>。用 Node.js 18 或更高版本，在新会话里试试下面的问题。</p>
<div class="prompt"><p>两个人打开同一条任务记录。一个人删除了交付链接，另一个人用旧页面修改任务名称。旧链接会被重新写回吗？请定位前端提交逻辑，运行最小相关测试，说明结果和未覆盖的场景。不要修改文件。</p><button hidden>复制问题</button><output></output></div>
<p>可以用这条命令核对仓库里的两项测试。</p>
<code>node --test skills/joy-git/scripts/test_worktree_delivery_links.mjs</code></details></section></div>
<section class="wrap walkthrough"><div><div class="tag">从提问到验收</div><h2>装上之后，<br>你只需描述问题。</h2><p>比如上面的并发问题，Agent 可以这样查。点击技能名，查看它具体遵循哪些规则。</p><a class="more" href="/workflow/">探索其他工作流 →</a></div>
<div class="trace">
<article><a href="{SOURCE}/blob/main/skills/joy-understand/SKILL.md">joy-understand ↗</a><h3>找到决定行为的代码</h3><p>沿着保存操作追到 deliveryLinkChanges，确认旧页面会提交哪些字段。</p></article>
<article><a href="{SOURCE}/blob/main/skills/joy-test/SKILL.md">joy-test ↗</a><h3>换一个条件，检验结论</h3><p>只改标题时不应提交链接。再改一次链接状态，确认真正的修改仍能提交。</p></article>
<article><a href="{SOURCE}/blob/main/skills/joy-verify/SKILL.md">joy-verify ↗</a><h3>交付能复查的结果</h3><p>附上测试命令和未覆盖的场景。前端计算通过后，还要单独验证服务端如何处理并发写入。</p></article>
</div></section>
<section class="wrap start" id="start"><div class="tag">快速上手</div><h2>在你的项目里，先试一次只读排查。</h2>
<p>在项目根目录运行 <a href="#install">安装命令 ↑</a>，按提示选择宿主和技能。打开新会话，把这段话发给编程助手。</p>
<div class="prompt"><p>找出这个项目中一次保存操作的完整调用链。指出哪段代码决定提交内容，给出最小验证命令和它未覆盖的场景。只读分析，不改文件。</p><button hidden>复制提示词</button><output></output></div>
<a class="more" href="{SOURCE}/blob/main/README.zh-CN.md">查看安装指南 ↗</a></section>
{demo()}<section class="wrap band"><h2>交付前还要检查什么？</h2><a href="/contract/">阅读工程契约 →</a></section>'''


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


def snapshot():
    if os.getenv("VERCEL") != "1":
        return []
    try:
        with urlopen(RELEASES, timeout=6) as response:
            return [{key: row[key] for key in ("tag_name", "published_at", "body")}
                    for row in json.load(response) if not row["draft"] and not row["prerelease"]]
    except (HTTPException, OSError, ValueError, KeyError, TypeError) as error:
        print("Release snapshot unavailable:", error)
        return []


def build():
    changelog = heading("CHANGELOG", "更新日志", "按发布时间查看近期正式版本，点击版本号可阅读 GitHub Release 原文。")
    changelog += f'''<section class="wrap history"><p id="release-status" role="status"></p>
<div id="releases"></div><a class="more" href="{SOURCE}/releases">查看全部历史版本 ↗</a></section>'''
    contract = heading("ENGINEERING CONTRACT", "工程契约", "用五个问题核对一次交付，让下一位接手者能继续工作。")
    contract += '<section class="rules wrap">' + "".join(
        f'<article><small>0{i}</small><h2>{name}</h2><div><h3>{q}</h3><p>{text}</p></div></article>'
        for i, (name, q, text) in enumerate(RULES, 1)) + f'<a class="more" href="{SOURCE}/blob/main/skills/joy-stack/references/stack-contract.md">查看完整契约 ↗</a></section>'
    workflow = heading("WORKFLOW", "工作流", "目标清楚时直接动手。范围不明时先澄清，出现异常时再排障。下方示例展示不同任务可能用到的技能。")
    workflow += demo() + f'''<section class="wrap band"><div><h2>从反馈中改进技能</h2><p>每周核对上游变化，用公开案例复测候选补丁。通过后交给维护者评审。</p></div><a href="{SOURCE}/actions/workflows/evolution.yml">查看运行记录 ↗</a></section>'''
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SITE.parent / "skills/joy-git/scripts/worktree_delivery_links.mjs",
                    OUT / "worktree_delivery_links.mjs")
    (OUT / "releases.json").write_text(json.dumps(snapshot(), ensure_ascii=False))
    for asset in ("style.css", "site.js", "mark.svg", "lab.js", "hero.js", "releases.mjs"):
        shutil.copyfile(SITE / asset, OUT / asset)
    for path, body in {"/": home(), "/workflow/": workflow, "/modules/": modules(), "/contract/": contract,
                       "/changelog/": changelog}.items():
        target = OUT / path.strip("/")
        target.mkdir(exist_ok=True)
        (target / "index.html").write_text(page(path, body))


if __name__ == "__main__":
    build()
