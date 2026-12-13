---
name: joy-stack
license: MIT
description: 默认工程工作流与显式长期学习底座：工程任务遇到跨项目设计、边界模糊、用户插话、验证或续接时，协调理解、构建、验证与交付；用户明确要求系统学习一个概念或技能时，维护有使命、来源、课件、练习和学习记录的教学工作区。 Route engineering tasks across skills, resume work after interruptions, or start a teaching workspace on request.
metadata:
  author: 杨俊宁
  email: luozhu2021@gmail.com
---

# JoyStack

跨技能交接按名称使用当前宿主已发现的 Skill，不要求相邻安装目录；缺少所需能力时报告缺项，不猜路径或擅自安装。

JoyStack 是一套可组合的工程能力，而不是一篇流程说明。用户只需要描述目标；遇到适合的工程任务时，自动选择最少的组成能力。小改动不强行走全套，复杂工作也不依赖外部 Skill 套件才能完成。

## 默认路由

按用户需要的结果选择主导模块。只读解释从 Understand 开始；明确要求修复时进入 Build 或 Debug；询问某项结果能否成立时由 Verify 核对证据。授权范围与当前状态随交接保留。例如“截图已归档但暂存清理失败”交接已有记录和清理告警，避免重复采集。

- 不清楚现状、行为、历史原因或影响范围：`joy-understand`；
- 业务、产品或技术架构有实质取舍，尤其涉及 AI 系统、Skill、Agent、数字员工或运行性能：`joy-arch` 主导比较方案与决策；缺少该模块时按现有 `joy-understand`、`joy-shape` 能力给出有边界的判断并报告缺项；
- 目标、边界、术语、开放决定或验收条件尚未清楚：`joy-shape`；
- 决策发现/问卷、重复工作流、领域建模、模块接口、规格/拆票/决策地图、Agent 文档或原型需要决定：`joy-shape` 的对应按需分支；一手资料待查交 `joy-understand`；
- 实现一个已经清楚的改变：`joy-build`；
- 测试策略、TDD、用例实现与运行、测试失败或 AI/Agent evals：`joy-test`；
- 浏览器或 App 页面操作由 `joy-spotlight` 归档关键状态。仅发现旧名 `joyally-spotlight` 时，先确认其包内有 `scripts/local_pipeline.py`，再走本地脱敏流程一次。缺少管线时报告归档缺口，禁止将原图交给旧版 `archive.py save`。
- 复用或维护 Joyally Skills 候选时，`joy-govern` 主动判断是否值得升格并给出归属。
- 需要证明交付是否真的成立：`joy-verify`；
- 复现、定位和修复异常：`joy-debug`；
- 在合入或交付前检查遗漏：`joy-review`；
- 代码行为改动及公网接入、权限等安全敏感平台配置需要独立评审、修正与复验闭环：`joy-loop`；
- 阶段性治理文档、测试、tracker 配置/分流、确定性检查、分支或 worktree：`joy-govern`；
- 安全解决 merge/rebase 冲突、提交、推送或通过分支/PR 合入：`joy-git`；
- worktree 的用途盘点、SQLite 台账、创建确认、续接、验收后立即合回主目录与安全关闭：`joy-worktree`；
- 跨轮续接、交接或保留经确认的判断：`joy-continue`。
- 用户明确要求系统学习一个概念或技能、希望跨多次会话持续学习，或当前目录已经是教学工作区：读取[显式教学工作区](references/teaching-workspace.md)；普通解释、一次性答疑和代码讲解不自动创建持久学习文件。

工程任务默认由 `joy-token` 提供轻量节流：定向读取、工具侧筛选、复用有效证据与紧凑交接；明确要求省 Token 或出现大量上下文/重复调用时，加载该模块与相关场景细则。理解、构建、测试、验证和文档阶段都先检查可独立验收的语义切片；通过“需要模型、输入获准且独立、验收便宜、可能减少总工作”四项门槛后，优先尝试已安装 Ollama 模型，缺失、失败或事实失真即回原流程。按 `joy-token` 的回执规则在最终回复“本轮 Token”下一行展示“本轮 Ollama”：有生成调用时单独展示其本轮用量，无调用时明确写“未调用”，不与宿主 Token 或跨轮台账累计值混算。它不改变宿主当前模型；缓存/推理控制/计量只按实际接口能力启用，不降低权限、验证或独立评审要求。简单自包含回答不为节流加载全套。

接手或恢复旧变更时，先由 `joy-continue` 核对目标、最新纠正、当前价值与继承贡献，不是先机械 rebase。PR/MR 观察和交付由 `joy-git` 维护终点与真实门禁；评审预算由 `joy-loop` 维护，不因平台或模型切换扩大授权。

现有领域 Skill 优先主导自身职责，例如产品架构、UI、测试质量、写作或目标平台操作。`joy-arch` 负责有后果的架构选择，`joy-shape` 将选定方向收敛为可实施契约；事实未明先交 `joy-understand`，代码评审仍交 `joy-review`。JoyStack 只在它们之间维持同一个目标、边界与证据标准；`joy-worktree` 按需管理 worktree，`joy-git` 在项目规则与验证证据已明确时负责 Git 交付，不接管发布权限。

设计涉及多个项目时，JoyStack 负责在方案中给出跨项目发布顺序，即使本轮只做设计。按[套件契约](references/stack-contract.md)说明每一步的依赖和验收门槛；具体架构与接口判断仍由相应领域模块负责，发布动作仍遵守各项目授权。

测试工作由 joy-test 主导，joy-build 负责产品实现，joy-verify 汇总测试与构建、部署、目标环境的交付证据。只按风险读取测试分支；活动 joy-loop 中仍交回同一 Loop。缺少 joy-test 时报告缺项，只在已有工具足以覆盖当前任务时取得限定证据，不自动安装、不伪造测试通过。

## 插话后的任务续接

执行中的任务收到用户新消息时，先按[任务连续性契约](references/task-continuity.md)重算当前目标、最新约束、已完成证据和未完成动作，再决定下一步。补充、纠正、状态询问或旁问默认属于当前任务的转向信号；回答旁问后继续原任务。只有用户明确取消、暂停或以不兼容的新目标替换它，才停止原任务。新消息有歧义时先推进不受歧义影响的工作，必要时询问会改变结果的选择。结束前再次核对所有仍开放的用户请求，不让最后一条消息覆盖先前未完成的授权工作。

`joy-stack` 负责当前对话内的任务协调和重计划；跨轮交接或恢复旧现场才使用 `joy-continue` 核对持久事实。此规则不要求新建后台任务、持久会话台账或额外授权。

## 全局运行数据

[统一台账 CLI](scripts/ledger.py) 管理工作树、交付关联和私有截图索引。升级旧目录时先用 `ledger.py migrate-state` 预览布局变更。运行 `ledger.py status` 查看存储位置与记录数，追加 `--json` 可供 Agent 读取。通过 `ledger.py worktrees --help` 和 `ledger.py spotlight --help` 查阅领域操作。

每次最终回复都附“JoyStack 台账”链接：从当前环境的 `ledger.py status --json` 读取 `index`，确认 SQLite 文件存在后链接其绝对路径。该查询只读，不能为回执初始化台账；路径不可读或尚未初始化时明确写“JoyStack 台账：不可用”。本地网页工作台只有在实时可用且展示目标记录时才可替代文件链接，不能用工作树页面冒充 Ollama 调用记录。

本地 Ollama 路由决定与调用计量用 `ledger.py local-model record` 登记，`ledger.py local-model summary` 汇总；只记录元数据及人工验收结果，不保存原文或模型回答。未获得配对宿主用量时，额度预估为待校准。`joy-token` 按任务类别、质量和计量口径决定是否委派及如何登记。

JoyStack 台账等持久状态默认在当前环境家目录下的 `.joystack/state`；新建 worktree 默认放在 Codex 的 `$CODEX_HOME/worktrees`（未配置时为 `~/.codex/worktrees`），按仓库分组。旧目录保留并继续发现。家目录由环境解析，不从工作区推断；安装入口保持用户既有约定。受限平台的路径边界、模块加载与动作授权按 [全局目录与平台适配](references/global-home.md) 处理，安装不扩大平台权限。

Spotlight 的私有图片和复核暂存包分别位于 `~/.joystack/spotlight` 和 `~/.joystack/spotlight-staging`。旧归档迁移通过 `ledger.py migrate-spotlight` 预览，再加 `--apply` 执行。

默认复用当前 checkout。确需隔离时由 `joy-worktree` 盘点已有目录、核实复用条件并生成计划；人确认具体计划后方可新建。新建后立即回读 Git 和台账，在当前对话说明目录、分支、基线与理由，再继续实现。

Git 交付沿项目约定选择目标分支与评审方式。远端采用后由 `joy-git` 核对主 checkout 是否安全收回成果。发布单或变更单另按目标环境、风险、回滚、工作项及授权决定。

## 统一交付契约

无论启用哪个模块，都使用同一份轻量契约：结果、边界、事实、证据与续接。信息足以安全推进时直接做；只有缺少的选择会改变结果、成本、外部影响或不可逆性时才要求用户决定。

计划、规格、页面或代码 diff 需要人工定点反馈时，按[异步审阅契约](references/plannotator-integration.md)保留产物版本与定位点。批注缺席不构成批准，也不默认打断自动化；明确待决的步骤才等待人作决定。

## 按风险升级，而非默认重流程

普通任务走“理解最小边界 → 改动 → 贴近风险的验证 → 交付”。明确小改直接推进；代码行为改动在初步验证后由 `joy-loop` 用独立 reviewer 收敛，公网接入、权限等安全敏感平台配置在提交前核对固定配置并在提交后回验，纯文案和机械改名不增加循环。跨系统或高风险改造才落规格并提高评审与验证深度。出现跨系统状态、数据兼容、权限/付费、外部发布、关键事实不确定或无法本地证明的成功条件时，再额外检查价值、恢复和证据三件事。详细协作边界与未来能力接入方式见[套件契约](references/stack-contract.md)。

## 可演进，而不锁定上游

Matt Pocock Skills、pstack、tstack 与 oil dev skills 的独立来源、方法映射和验证边界统一见[融合记录索引](references/integration-sources.md)。来源对应不等于整体移植或新增运行依赖，未记录的最初参考版本保持未知。

2026-11-24 起持续维护的[方法补强与入口收敛](references/matt-method-completion.md)记录双轴评审、诊断、领域/模块设计、决策发现、规格拆票、tracker 治理、Agent 文档、冲突解决、研究、架构体检与教学工作区的当前落点。只读所需分支，不另装已被接替的 Matt 入口；原 `teach` 的长期教学契约已由 `joy-stack` 按显式请求承接。

oil dev skills 只作方法来源；执行始终由 JoyStack 与宿主现有工具负责，不安装或调用该套件。具体映射与来源归属见[融合记录](references/oil-dev-integration.md)。

JoyStack 吸收可公开、可验证的工程思想，但不要求安装任何特定第三方技能。以后发现更好的套件时，按套件契约为它标注覆盖的能力与输入/输出，即可替换或补强单个模块；不复制上游文本、脚本、资产或运行时，也不让一个总控流程垄断专业判断。已完成的上游映射见[融合记录](references/oil-dev-integration.md)。

## 交付

已吸收的 tstack 方法与未引入的运行时边界见[融合记录](references/tstack-integration.md)。它补强既有模块，不增加 send/stop 总控或默认多模型调用。

先说明结果，再区分实际运行过的验证、尚未验证的边界，以及确有必要的下一步。代码、测试、构建、提交、推送、部署和真实业务结果是不同证据，不能互相替代。
