# JoyStack

[更新日志](https://joystack.youngjunning.com/changelog/) · [技术选型目录](skills/joy-select/references/choices.md)

项目改动发版或上线时，JoyStack 将[官网同步](skills/joy-stack/references/stack-contract.md#官网同步)纳入同一次交付。更新受影响页面和更新日志来源，发布后从正式入口核对版本或上线日期，分别报告产品发布和官网生效情况。

公开站点：[joystack.youngjunning.com](https://joystack.youngjunning.com)。站点源码在 [`site/`](site/)，模块列表从 [`catalog.json`](catalog.json) 生成。

[English](README.md) | **简体中文**

JoyStack 是一套供 coding agent 使用的工程与长期学习 Skills。描述目标后，Agent 按任务需要调用理解、规划、实现、验证、排障、评审和 Git 交付等能力；用户明确要求系统学习时，也可在当前目录维护有使命、来源、课件、练习和学习记录的教学工作区。明确的小改或一次性答疑保持简短，复杂工作再增加必要的检查与交接。

它依托宿主已有的模型、工具和权限运行。最终回执会附上当前环境实际存在的 JoyStack 台账链接。它不提供独立 Agent runtime，也不要求安装其他 Skill 套件。实际能执行的动作取决于当前宿主与项目授权。

## 开始使用

[定期自进化](.github/workflows/evolution.yml)每周一汇总上游增量，用公开案例生成并复测候选补丁。维护者可在 Actions [核对实验结果](docs/quality.md#scheduled-evolution)。任务只读，不推进核对基线或发布技能。

改进技能时，按[候选版本对照](skills/joy-test/references/ai-agent-evals.md#候选版本对照)复跑相同任务，检查退步、真实修复和独立安全否决。反馈实验遇到基线执行异常或安全否决时停止改写，初筛合格的候选须复测一致才能送审。用户可以[预授权一条规则自动提草稿 PR](skills/joy-evolve/references/contributing.md)，也可以先在本地审核差异。

按[真实使用闭环](skills/joy-evolve/references/field-cycle.md)接入任务结果，即可从用户纠正、重复失败和返工生成多个候选，独立评测后追踪合入效果和复发。中断的实验在下次同组触发时自动重跑，事后纠正保留原样本数。每 100 次独立顶层调用，JoyStack 检查当前 GitHub 账号是否已点 Star，仅向未点亮的用户发出邀请。用户明确同意后才操作。运行 `python3 skills/joy-stack/scripts/stars.py mute` 可关闭提醒。

要求实现时，JoyStack 默认在本次任务中做完并验证已授权的工作。复杂任务可以拆步骤执行，不自行分期。若某一步确实受阻，先完成其他工作，再说明缺口。明确要求只分析或分期交付时，以你的要求为准。

委托优化后，你只需审阅效果、决定关键取舍。Agent 会核实建议，直接落实目标内有依据且风险可控的改进，验证后展示结果。互补的改进一起做，等价的实现自行选择。遇到需要你权衡的方案或缺少授权的动作时，Agent 会说明推荐理由和影响，同时继续其他工作。

同一句“还能优化什么？”，在持续委托下会接着做，单独咨询时只给建议。之前的暂停或范围限制依然有效。你保留决定权的事项如果不影响本次验收，Agent 会维持现状，不催你表态。可用[追问场景测试](docs/quality.md#follow-up-trials)核对实际行为。

评测结构化交付物时可以[逐字段注入错误](skills/joy-test/references/scoring.md)，分别查看测试覆盖了多少题、检出了多少错误。原样重跑成功不能作为候选改进证据，反馈输入也不能同时充当独立对照。

**安装到自己的项目。** 在项目根目录运行以下命令，需要已登录且支持 `gh skill` 的 GitHub CLI。

```bash
gh skill install youngjunning/joystack --all --agent codex --scope project --pin v1.0.0
```

重新打开 Codex 会话，让它只读追踪一个你关心的行为，指出决定结果的代码和最小验证命令。要试一道有已知答案的题，可以使用 JoyStack 仓库：

```bash
gh repo clone youngjunning/joystack
cd joystack
gh skill preview youngjunning/joystack joy-stack
gh skill install youngjunning/joystack --all --agent codex --scope project
```

在该目录打开新的 Codex 会话，贴入下面这个真实的回归问题：

> 两个人打开同一条任务记录。一个人删除了交付链接，另一个人用旧页面修改任务名称。旧链接会被重新写回吗？找出决定前端提交哪些链接的代码，运行最小的相关测试，告诉我结果和这项测试还没覆盖什么。保持文件只读。

你可以自己复核答案。前端只提交新增或变化的链接，所以旧页面只改任务名称时，链接更新列表为空。使用 Node.js 18 或更新版本，在仓库根目录运行下面的命令可复现两项测试。它们覆盖前端差异计算，同时打开两个真实浏览器会话的结果仍需单独验证。[实现](skills/joy-git/scripts/worktree_delivery_links.mjs) · [测试](skills/joy-git/scripts/test_worktree_delivery_links.mjs)

```bash
node --test skills/joy-git/scripts/test_worktree_delivery_links.mjs
```

上面的固定版本命令可复现 1.0.0。省略 `--pin` 即选择最新正式版。[查看所有版本](https://github.com/youngjunning/joystack/releases)。

**使用跨宿主 Skills CLI**。以下安装方式需要可运行 `npx` 的 Node.js 环境，可在提示中选择宿主。[Skills CLI 文档](https://github.com/vercel-labs/skills/blob/main/docs/commands.md)

项目级安装，在目标项目目录执行：

```bash
npx skills add youngjunning/joystack
```

希望跨项目使用时，选择全局安装：

```bash
npx skills add youngjunning/joystack -g
```

按安装提示选择模块和目标宿主，核对安装范围与目录。只支持文件导入的平台，可按其流程导入各 Skill 的完整目录，保留目录内的配套文件。安装不会自动运行项目任务、初始化数据目录或执行 Git 交付。

## 日常使用

无需记住或逐个点名模块，直接说明任务和限制，例如：

- “先说明上传链路现在如何工作，暂时不要改代码。”
- “修复大文件上传偶发失败，补上能复现问题的测试。”
- “检查这次修改是否符合原目标，并复验发现的问题。”
- “列出这些仓库的 worktrees，说明用途和清理条件，先不要删除。”
- “整理当前进度，让下次能继续；这轮不要提交。”
- “保持我选的模型和验收要求，全程减少 Token 浪费。”
- “我想用这个目录系统学习 Rust，每次给我一节短课并记录真正学会的内容。”

Agent 根据可用 Skills 选择所需能力。缺少模块、工具、权限或独立 reviewer 时，应明确说明，不把未执行的检查当作通过。

可以在用户或项目指令中持续授权小步 commit 和 push。JoyStack 把每批独立验证通过的改动交给 [joy-git](skills/joy-git/SKILL.md)，按任务范围提交、推送到获准的远端分支并回读，逐仓报告结果。项目规则和当次要求优先。

执行中可以随时补充要求、纠错或询问进度。JoyStack 会根据新消息重排剩余工作；回答临时问题后继续仍开放的原任务。明确暂停、取消或替换时才停止原任务。具体判断见[任务连续性契约](skills/joy-stack/references/task-continuity.md)。

计划、原型和代码变更可以接受定位到具体产物版本的人工批注。批注默认异步：没有反馈时继续已有授权的工作；需要人决定的具体步骤才等待。批注入口由宿主或产品提供，JoyStack 负责将反馈交给对应工程模块处理并复验，详情见[审阅契约](skills/joy-stack/references/plannotator-integration.md)。

## 工程能力

`joy-stack` 入口和[共享契约](skills/joy-stack/references/stack-contract.md)规定了各模块的共同优先级。先保证正确性、完整性和专业深度，再避免重复劳动和无效调用，最后才在同等质量下优化 Token。单独安装某个模块时，宿主未必会加载共享契约，可将这一优先级写入宿主的全局规则。

学习、研究、设计、架构和知识蒸馏保留必要的探索。例如评审一段操作录像时，截图能定位问题，判断转场还要看前后连续画面。详见[分场景操作](skills/joy-token/references/optimization.md)。

| 模块 | 何时使用 | 主要结果 |
| --- | --- | --- |
| [joy-stack](skills/joy-stack/SKILL.md) | 跨项目设计、目标模糊、收到插话、需要验证与续接，或明确建立长期教学工作区 | 选择必要模块、给出项目发布顺序、恢复开放任务，或维护学习使命、短课、练习与学习证据 |
| [joy-token](skills/joy-token/SKILL.md) | 上下文过大、调用重复或希望省 Token | 复用有效证据，缺少关键依据时扩大核查，用可比的宿主用量检验同等质量下的节省效果 |
| [joy-understand](skills/joy-understand/SKILL.md) | 不清楚系统行为、原因、影响范围，或回答没有对齐问题 | 当前事实、来源、推断、未知项与重建后的共同上下文 |
| [joy-select](skills/joy-select/SKILL.md) | 技术选型、框架对比、推荐或替换依赖 | 对照现状核查硬约束和恢复能力，给出复评条件和配套技能 |
| [joy-arch](skills/joy-arch/SKILL.md) | 业务、产品、技术或 AI 架构有实质取舍 | 同口径比较方案，决定系统边界和可验收的方向 |
| [joy-shape](skills/joy-shape/SKILL.md) | 产品还能做什么、还能优化什么，或范围、开放决定、规格/拆票、重复工作流或验收尚未明确 | [现有用途、改进与新机会](skills/joy-shape/references/product-discovery.md)、可实施目标、问卷、工作流规格、纵向拆票、区分调研与决定的决策地图、Agent 文档与验收条件 |
| [joy-build](skills/joy-build/SKILL.md) | 已有清楚的实现目标 | 最小可反馈的改动与局部验证 |
| [joy-test](skills/joy-test/SKILL.md) | 测试策略、TDD、受影响测试选测、Web/API 验收或 Agent evals | 测试实现、选测依据、运行结果、失败分类与质量治理；不替代完整交付验收 |
| [joy-evolve](skills/joy-evolve/SKILL.md) | 用已核实失败或使用反馈改进技能 | 用 [joy-test 评分引擎](skills/joy-test/references/scoring.md)运行[反馈实验](skills/joy-evolve/references/experiments.md)，保留诊断、候选补丁、失败记录和离线看板，发布前交独立评审 |
| [joy-prisma](skills/joy-prisma/SKILL.md) | Prisma 模型、客户端或契约生成、查询、事务、软删除与升级 | 数据库映射、生成物、实际调用路径和事务回归证据 |
| [joy-pg](skills/joy-pg/SKILL.md) | PostgreSQL 物理建模、约束索引、SQL 迁移、实际连接与权限验收 | 数据库字段与约束、分阶段变更 SQL、环境回读及 RDS/DMS 等平台专项指南 |
| [joy-mysql](skills/joy-mysql/SKILL.md) | MySQL 物理建模、排序规则、SQL 迁移、慢查询与 InnoDB 锁 | 物理约束、变更与回读 SQL、会话权限、执行计划及阻塞证据 |
| [joy-bullmq](skills/joy-bullmq/SKILL.md) | 开发、评审或排查 BullMQ 队列与 Worker | 原生队列配置、重复机制的评审标准、业务幂等与恢复证据 |
| [joy-spotlight](skills/joy-spotlight/SKILL.md) | 浏览器或 App 的关键状态及操作流程 | 本地脱敏截图和逐帧带说明的连续录屏，普通公开链接保持可读。扫描或索引异常时返回私有复核包。 |
| [joy-verify](skills/joy-verify/SKILL.md) | 需要判断能否上线、验收公网 API 或证明交付结果 | 上线条件、路由与权限回验，以及逐项证据缺口 |
| [joy-debug](skills/joy-debug/SKILL.md) | 出现异常、日志漏采或构建部署变慢 | 真实场景复现、采集覆盖或耗时归因、修复与回归 |
| [joy-review](skills/joy-review/SKILL.md) | 需要独立检查当前变更 | 对照原目标的 finding 与评审结论 |
| [joy-loop](skills/joy-loop/SKILL.md) | 代码行为改动（含发布逻辑）或公网接入、权限等安全敏感平台配置需要评审、修正与复验 | 有限轮次后的 APPROVE 或 BLOCKED |
| [joy-govern](skills/joy-govern/SKILL.md) | 文档、测试、tracker 配置/分流、规则或 Git 卫生需要治理 | 有证据的治理清单、triage 结论与最小处置建议 |
| [joy-git](skills/joy-git/SKILL.md) | Git 交付、冲突处理或工作树管理 | 按任务范围提交和推送，目标分支进展核对、工作树盘点、交接与安全关闭 |
| [joy-continue](skills/joy-continue/SKILL.md) | 跨轮继续、暂停或移交 | 回读代码与 tracker，保留稳定身份、frontier、开放目标、关键决定的理由与改选条件 |

[Joyally Skills](https://github.com/youngjunning/joyally-skills) 按专业成果组织技能。领域判断与验收由专业技能负责，其中可跨项目复用的工程方法按 [Govern 甄选约定](skills/joy-govern/references/skill-promotion.md)评估。Spotlight 已在主栈维护，私有图片保留原位，截图索引与工作树、交付关联共用 JoyStack 的 SQLite 文件。

新建 Skill 时，JoyStack 会先找优秀的现成技能，按同一任务比较原文、许可、效果和适用边界，再把方法融入自己的技能。只有 shadcn 这类需要跟随官方开发工具演进的 Skill 才以 `vendor` 保留上游原件。

实现、评审与验证按 [HERO 范围判断](skills/joy-stack/references/hero-integration.md)报告受支持用法可触发的真实问题，再根据触发条件选择相称修法。新增哈希、兼容层和重复检查要能改变当前行动。项目明确要求的安全、迁移与评审照常执行。改名后默认只保留新入口。确需兼容旧名时，写明受支持的调用方和移除条件。

模块按技能名从当前宿主发现和加载，不要求相邻安装目录。每个 Skill 的 `references/`、`scripts/` 和资产从其自身入口目录解析；本 README 的链接仅供浏览源码。

`joy-arch` 从公开的 `youngjunning/joyally-skills` 中原 `joyally-arch` 晋升，保留原 MIT 许可证与来源说明。它负责有后果的架构决策，`joy-shape` 负责实施契约。

### 测试工作

joy-test 负责测试策略、test-first、受影响测试选测、单元/集成/契约与关键 E2E、Web/API/辅助技术目标环境、性质/fuzz/变异测试、AI/Agent evals 和测试质量治理。默认运行足以覆盖改动和风险的最小检查。仅在用户要求、当前操作适用的门禁或具体风险需要时扩大至完整套件。joy-build 管产品实现，joy-verify 汇总交付证据，joy-loop 保留同一评审闭环。缺少 joy-test 时仅以现有工具取得当前任务能证明的结果，必要测试门禁未覆盖必须明示，不自动安装或用构建通过冒充测试通过。

该模块于 2026-11-24 从 joyally-test 迁入，安装入口使用 joy-test；原有五份测试参考与来源归属随包保留，不需要另装旧入口。来源和许可见[测试来源复核](skills/joy-test/references/source-review.md)。

## 工作方式与边界

2026-11-24 起持续维护的[方法补强与入口收敛](skills/joy-stack/references/matt-method-completion.md)把双轴评审、诊断、领域/模块设计、决策发现、规格拆票、tracker 治理、Agent 文档、冲突解决、研究与架构体检接入既有模块。2026-12-12 又把 `teach` 的完整长期教学契约合入 `joy-stack` 的[显式教学工作区](skills/joy-stack/references/teaching-workspace.md)。这些原入口不再是运行依赖；普通解释不会自动创建教学状态。

获准写入项目后，[工程记录](skills/joy-stack/references/stack-contract.md#工程记录)优先沿用项目约定。没有约定时，`joy-understand` 把可复用的调研结论和来源写入 `docs/research/YYYY-MM-DD-slug.md`。澄清过程中，`joy-shape` 把已确认的领域术语写入 `GLOSSARY.md`，与 `joy-arch` 一起记录改选成本高、原因不显然且有真实取舍的架构决定（ADR），从 `docs/adr/0001-slug.md` 开始编号。首次有内容才建档，普通答疑和只读评审不写文件。

讨论产品方向或有实质取舍的技术方案时，即使没提供竞品名单，`joy-arch` 也会主动开展[市场、竞品与技术调研](skills/joy-arch/references/market-and-technical-research.md)。它会比较同类产品或实现，说明哪些做法可以组合、要按项目约束调整什么，以及如何与现状对照验证。明确的局部修复直接推进。

推荐开源项目或选择依赖前，用[开源选型检查](skills/joy-arch/references/market-and-technical-research.md#open-source-selection)核对采用度、维护状态、实现质量、场景适配、许可与供应链，以及改选成本。

任务涉及模型判断、确定性操作、多供应商或人工复核时，按[混合架构](skills/joy-arch/references/hybrid-architecture.md)逐步判断谁能做决定、谁持有状态、失败后从哪里安全恢复。单一路径足够时保持简单。

需要设计反复运行的工作时，`joy-shape` 的[重复工作流设计](skills/joy-shape/references/recurring-workflows.md)按需确定触发、状态、必要的人审、失败恢复与可实施条件。它处理工作流规格；`joy-loop` 仍处理代码行为与安全敏感平台配置的独立评审闭环。

- **先确定任务范围。** 当前代码、配置与运行状态是事实来源，历史摘要只作定位线索。其他任务的文件和未提交改动保持原样。
- **按风险选择检查。** 简单修改不强制走完整套流程；代码行为改动和安全敏感平台配置按 `joy-loop` 进行独立评审、修正与复验，重要问题未解决时保留阻塞原因。
- **实现前检查实质方案取舍。** JoyStack 由 `joy-arch` 主导同口径比较，将选择依据和改选条件带入实施，并按同一标准回验结果。[方案决策检查](skills/joy-stack/references/stack-contract.md#方案决策检查)
- **前提变化时重跑备选方案。** 已确定的部分继续实现，有分歧的部分用同一接口做对照。合入时保存备选的重建方法。调用方、输入或评分规则变化后，分别检查旧例能否说明优势、其他输入有没有出现反例。[运行缓存策略示例](skills/joy-test/references/decision-replay.md)
- **从 Git 变更反查历史决策。** Agent 编辑前检查拟改路径，编辑后按实际差异补扫，包括改名前后的路径。命中后沿行号回读当前和旧版决策记录，判断前提是否变化。[使用只读扫描器](skills/joy-stack/references/decision-impact.md)
- **补查旧记录的监测路径。** 即使工作区没有改动，扫描器也会从历史记录中推荐已跟踪文件，并给出来源行供维护者核对，不自动写回。
- **追踪改名失效的监测路径。** 扫描器列出原声明、Git 改名证据和建议的新路径。若新路径已有监测覆盖，会提示核对重复声明。[核对改名](skills/joy-stack/references/decision-impact.md#核对改名)
- **核对目录整体迁移。** 扫描器汇总多条文件改名证据，推荐新的目录监测范围，并提示额外覆盖的文件数量。[核对目录迁移](skills/joy-stack/references/decision-impact.md#核对目录迁移)
- **核对目录拆分。** 按目标目录汇总文件去向、留存文件和未配对项。专用目录可建议整组监测，共享目录只建议尚未覆盖的文件。[核对目录拆分](skills/joy-stack/references/decision-impact.md#核对目录拆分)
- **串联拆分时间线。** 跨多批提交按第一父链串联迁移先后、文件去向和每批监测范围变化，并保留未配对证据。[回看跨提交的拆分时间线](skills/joy-stack/references/decision-impact.md#回看跨提交的拆分时间线)
- **检查依赖方并同步项目文档。** 验证受影响的使用入口，随实现一起交付受影响的现有文档和示例。[依赖方影响检查](skills/joy-stack/references/stack-contract.md#依赖方影响检查) · [项目文档同步](skills/joy-stack/references/stack-contract.md#项目文档同步)
- **分别报告证据。** 测试、构建、提交、推送、部署和真实业务结果分别确认，前一步成功不代表后一步已完成。
- **在授权内交付。** 平台权限是上限，项目协议与用户当次要求决定具体动作。已授权的自动交付正常推进；安装 Skills 不授予提交、推送、合并、删除或发布权限。

详细输入、输出与交接条件见[套件契约](skills/joy-stack/references/stack-contract.md)。

## Git 工作树管理

**主工作树**（main worktree）是仓库原有的工作树，**附加工作树**（linked worktree）通过 `git worktree add` 关联到同一个仓库。每棵工作树有自己的文件、HEAD 和暂存区，共享 Git 对象库与大多数引用。主工作树的身份由 Git 登记决定，和当前分支名无关。

`joy-git` 将任务目录的创建、用途登记、状态续接和清理判断放在同一条生命周期中，使用原生 Git 与 Python 3.9+ 标准库。按模块安装时，领域模块同时需要 `joy-stack` 核心。运行 `python3 skills/joy-stack/scripts/ledger.py status` 查看统一台账摘要，Agent 可追加 `--json`。

网页和 CLI 共用本机 SQLite 台账。工作看板只统计明确登记的任务，按待开始、进行中、待评审、待合回、待验证、暂停/阻塞和已完成展示。看板支持项目、负责人和关键词筛选、在列内新建、拖动卡片改阶段，也可在编辑表单中改阶段。任务不依赖工作树：人可在页面登记、推进任务；Agent 用 `ledger.py board list/create/update` 读写同一批任务，不论其工作发生在主工作树还是附加工作树。工作树用途与交付单独在“工作树与交付”页维护，创建或登记工作树不会自动产生任务。“项目时间线”先选项目，再按最近日期回看任务、工作树、变更和 Codex 会话；同次查询的变更折叠展示，未确认归属的变更留在项目层，不画成某棵工作树的成果。同名仓库分别展示，无法唯一归属仓库的任务单列；顶层 Codex 会话显示最近提问和消息，可展开最近 50 条，每类最多展示最近 200 条并提示截断。升级旧目录时先停止台账客户端，用 `ledger.py migrate-state` 预览，再加 `--apply` 执行。旧 JSON 记录随后通过 `worktrees.py init` 导入。桌面客户端改读 `exports/worktrees.json`。网页可按任务、分支、会话或交付单号查询并维护关联；既有本地模型记录可通过 `ledger.py local-model summary` 查询。

看板任务可关联一个应用 ID 或函数应用的准确名称。所属适配器可写入未完成变更、能取得的终态分项计数及查询时间；页面刷新仅重读本地快照，不自动推进任务阶段。公开主栈不保存内部凭据或直接查询内部平台。

本地工作台默认使用 `http://127.0.0.1:8765/`；重复启动只返回同一地址，不会重复打开浏览器页面。端口被占用时明确报错，不自动换端口。

配置交付适配器后，工作台会显示对应的待处理栏目。每项包含涉及的版本、原因、依据、下一步和观测时间。栏目从[本机快照](skills/joy-stack/references/global-home.md#delivery-attention)只读展示。

默认使用当前工作树。遇到具体阻塞时，先检查已有附加工作树能否安全复用，再核对按路径暂存、当前目录任务分支、补丁转移和等待释放。只有新建能解除阻塞，或用户明确要求新建时，才展示只读计划；待用户确认这次的路径、分支、基线、合回目标与清理条件后再执行。创建后回读 Git 和台账，并立即告知用户。详见[创建准入门](skills/joy-git/references/worktrees.md#创建准入门)。

一个会话可以处理多个项目。每个项目首次确定的工作树在该会话内固定。可以只读盘点其他工作树；需要在同一项目的另一工作树继续任务时，须在目标目录开启新会话。最终回复列出本轮实际使用的 Skill，并按仓库报告已核验的 Git 状态。

worktree、工作分支、PR/MR 和非 Git 发布/变更对象分别判断。项目约定长期复用一个工作分支时继续沿用；worktree、commit 或 push 完成不会自动创建 PR/MR 或平台变更对象。PR/MR 仍按项目规则或用户要求及 head/base、review 门禁处理，发布单、变更单等非 Git 对象还需单独核对目标、归属、环境、风险、回滚与授权。

获准的 PR/MR 在该项目已确定的工作树中核对源提交与远端 head 后提交。平台若要求使用其他工作树，交接到目标目录的新会话。

JoyStack 自建 worktree 的成果进入采用目标后，还需安全回收到项目日常主工作树。需要写入主工作树时，在绑定该目录的新会话执行。Codex 托管 worktree 的创建、快照与清理由 Codex 负责；JoyStack 登记任务和交付事实，不强制回收至 Local。确认来源后用 `register --source codex-managed` 标注；JoyStack `close` 拒绝删除该来源，来源不明的已认领目录在删除前须明确核实归属。目录位于 `$CODEX_HOME/worktrees` 不足以证明归属。

台账等持久状态默认放在**当前运行环境解析出的用户家目录下的 `.joystack/state`**；新建工作树默认放在 Codex 的 `$CODEX_HOME/worktrees`（未配置时为 `~/.codex/worktrees`）。家目录由环境决定，不写死账号路径，也不从 cwd 或工作区推断。

```text
~/.joystack/
└── state/
    ├── joystack.sqlite3
    ├── exports/
    ├── runtime/
    ├── logs/
    ├── backups/
    └── recovery/

$CODEX_HOME/worktrees/
└── <repo>-<repository-id>/<task-slug>/
```

- 创建计划默认不写入并返回绑定规范化参数与当前 refs 的 `plan_id`；人确认具体计划后，Agent 自建目录统一由 `joy-git` 的 `create --apply --human-confirmed --confirmation-evidence ... --expected-plan-id ...` 复核计划未漂移，再创建并登记任务、会话、基线、目标分支、确认依据与清理条件，随后回读 Git 列表和台账。项目或用户明确指定位置时才覆盖默认根目录，但仍需本次人工确认；直接执行 `git worktree add` 不算完成 JoyStack 创建流程。
- 总览覆盖已登记、明确指定、Codex 工作树根目录与旧 `.joystack/worktrees` 分组目录内发现的仓库；JoyStack 创建时保证按仓库分组，旧平铺目录不主动发现。`scan` 将观察事实写入独立 JSON 快照，未知用途、未识别目录、读取失败和未检查的占用分别说明。
- 旧目录与 Codex 托管的 worktree 不自动搬迁或认领；共用目录不意味着 Codex 会自动管理 JoyStack 自建目录。目录很久未使用只能触发复查。
- 仓库搬迁后先用 Git `worktree repair` 恢复关联；旧目录经原生 Git 移除且确认不存在时，`forget --replacement-repo` 核验新仓库不再登记该目录后注销旧台账记录。
- 可运行 `python3 skills/joy-git/scripts/worktree_web.py` 打开本机网页台账：工作看板显示任务阶段，工作树页按仓库查看状态、扫描指定仓库、登记或更新任务用途。服务在后台运行，重复执行会打开现有页面；增加 `--stop` 可停止。网页不创建或删除 worktree。
- 本地工作台把同一 SQLite 台账中的 Spotlight 脱敏图片显示为可搜索图册，点击缩略图可看大图和证明内容，也可下载这张脱敏归档图。图片仍在本机私有归档，经受会话保护的本机接口读取，不暴露原图和文件路径。macOS 可运行 `python3 skills/joy-git/scripts/worktree_web.py --install-service` 安装登录后启动且退出后自动重启的服务，固定地址为 `http://127.0.0.1:8765/`（可用 `--port` 改端口）；`--remove-service` 卸载。
- 清理计划不删除目录。桌面界面通过同一 CLI 认领、更新和预览，不自行改写台账。仅对 JoyStack 自建或确认不受宿主管理的目录，在核对成果采用、未保存文件、保留原因及会话/进程占用后，`close --apply --sessions-clear` 携带预览的 HEAD 与目标 commit 复查现场；来源为 `adopted` 时另加 `--external-ownership-confirmed`。

`JOYSTACK_HOME` 可在明确配置时覆盖数据根目录。受限平台通过 `JOYSTACK_WORKSPACE` 或 `--workspace` 提供允许的路径边界；边界不改变家目录，默认位置不兼容时应报告，而不是静默搬到 cwd。路径检查不代替平台沙箱，也不豁免 Git hooks 等原生副作用。

操作入口见[worktree 生命周期](skills/joy-git/references/worktrees.md)，目录与平台适配见[全局目录约定](skills/joy-stack/references/global-home.md)。

从旧版升级时统一使用 `joy-git` 的工作树和工作台入口，并沿用 SQLite 台账。macOS 保活仍指向旧路径时，按[迁移步骤](skills/joy-git/references/worktrees.md#本地网页台账)重新挂载。

## 更新

更新前核对安装来源、项目级或全局范围，以及是否有本地定制。先保存需要保留的修改；不要用更新覆盖来解决冲突，也不要删除 `.joystack` 或旧 worktrees。

### 通过 Skills CLI 安装

在原项目目录一键更新 JoyStack 全部模块，并补装上游新增模块：

```bash
npx skills add youngjunning/joystack --skill '*' -y
```

全局安装使用：

```bash
npx skills add youngjunning/joystack -g --skill '*' -y
```

这两条命令只从 JoyStack 仓库安装当前完整模块集，覆盖同名的现有安装；`-y` 跳过确认并使用 CLI 检测到的宿主。只更新 Codex 时可加 `-a codex`。有本地定制时先备份，或去掉 `-y` 查看覆盖清单。`npx skills update -g` 会更新**所有来源**的全局 Skill，不适合作为只更新 JoyStack 的命令。具体选项见 [Skills CLI 文档](https://github.com/vercel-labs/skills/blob/main/docs/commands.md)。

### 从源码 checkout 使用

如果 Skill 入口链接到本地 JoyStack 仓库，在该仓库先检查状态；确认需要保留的修改已妥善保存且 upstream 正确后，再快进更新：

```bash
git status --short --branch
git pull --ff-only
```

存在分叉或冲突时停止处理，不强制覆盖。符号链接指向更新后的源码；若安装方式是复制，还需按原流程将审核后的 Skill 目录同步到安装位置。

### 通过平台文件导入

重新获取已选版本，先备份本地定制，再按平台提供的更新或替换流程导入各 Skill 的完整目录。保留配套引用、脚本、LICENSE 与 NOTICE，不合并来源不明的版本。平台没有更新入口时，不自行卸载旧安装。

更新后核对当前宿主能发现所需模块；是否需重载由宿主决定。Skills 文件更新与 `.joystack` 运行数据分开管理，不自动清理台账、移动目录或重跑历史任务。

## 版本与发布

**公开兼容范围。** 公开契约包括目录内的 Skill 名、文档列出的 CLI 命令、已有 JSON 回执字段及其含义，以及任务记录和截图记录的升级路径。兼容的新增能力使用次版本发布；移除公开入口、改变退出码含义或要求不兼容的数据迁移时使用主版本。

**从带有 `joy-worktree` 的版本升级。** 安装同一标签的 `joy-stack`、`joy-git` 和 `joy-spotlight`。使用 `joy-git` 中的 CLI 和工作台入口，沿用现有 SQLite 台账和私有归档。macOS 保活服务仍指向旧目录时，按[服务迁移步骤](skills/joy-git/references/worktrees.md#本地网页台账)重新挂载。

**从 0.x 升级。** 调用 Spotlight 的自动化需处理退出码 `4`（`cleanup_required`）：脱敏图已归档，私有暂存清理失败。复用返回的归档记录，在本地处理回执指定的暂存包；退出码 `3` 仍表示需要私有复核。[Spotlight 回执](skills/joy-spotlight/SKILL.md) · [存储与升级](skills/joy-stack/references/global-home.md)

[`main` 的发布工作流](.github/workflows/release.yml)通过仓库校验和测试后，自动为验证过的提交创建 `vX.Y.Z` tag，并在 [GitHub Releases](https://github.com/youngjunning/joystack/releases) 发布说明。稳定版本以 tag 为准，不另存手工版本号；首版为 `v0.1.0`。

面向用户的改动在提交正文中用独立的 `Release-Note: 变更对使用者的影响` 行编写摘要，可写多条。发布时自动汇总上个稳定版本以来的变更，缺少摘要的提交使用标题，并保留 GitHub 的完整变更链接。

- 此后的增量以自上一个稳定 tag 以来的提交为准：Conventional Commit 标题中的 `!` 或正文的 `BREAKING CHANGE:` / `BREAKING-CHANGE:` 升 major；`feat:` 或 `feat(scope):` 升 minor；其余改动升 patch，包括文档和工作流维护。多个提交取最大升级级别，短时间内的推送可合并为一次发布。
- 发布任务串行执行，过时的提交不分配新版本。同一提交已发布时不会重复发版；若 tag 已创建但 Release 失败，重跑该提交的原 Actions 运行，补发仍属于 `main` 历史的同一 tag，再重跑最新的 `main`。前一个稳定 tag 尚未发布时，不会跳过它发下一版。验证失败不会发版；可从 `main` 手动运行，无需输入版本号。

## 开发与验证

[质量验收案例](docs/quality.md)列出只读任务、截图脱敏、损坏台账和发布重试的可观察结果。根据本次改动选择案例，记录仍需在真实宿主上验证的部分。

2026-11-23 从 tstack 局部吸收旧变更语义重审、接手贡献保留、问题优先的 PR/评论、观察门禁分离和有界评审生命周期。均补强已有模块，不新增 Full Send/Stop、可执行 watcher 或强制三供应商 Council。映射、十二个案例与验收边界见[tstack 融合记录](skills/joy-stack/references/tstack-integration.md)，实施原文见[融合方案](docs/plans/2026-11-23-tstack-integration.md)。静态契约测试不证明真实 PR/MR 或多模型运行成功。

`skills/` 是模块维护源，`catalog.json` 是目录索引。从仓库根目录执行：

在已激活的 Python 虚拟环境中运行：

```bash
python3 -m pip install Pillow PyYAML==6.0.3
python3 scripts/validate.py
python3 -m unittest discover -s scripts -p 'test_*.py'
python3 -m unittest discover -s skills/joy-git/scripts -p 'test_*.py'
```

校验检查模块元数据、目录一致性、配套资源与公开边界；测试覆盖独立挂载与 worktree 管理。受限平台的测试临时目录遵守其工作区约定。

修改能力时同步模块契约、目录索引和两版 README；保留作者元数据、上游归属和许可文件。验证结果仍按实际执行范围报告，不用文档或本机测试冒充目标平台验收。

## 来源与许可

JoyStack 的“上游同步”默认指有机融合。未指定范围时核对全部登记来源，按职责吸收适用方法，验证后记录取舍并推进已核完的基线。例如评审时检查读取差异期间的改动，多项优化合并后重新实测收益。

维护者可运行 `python3 scripts/upstream_diff.py matt`，从[已核对的上游提交](skills/joy-stack/references/upstreams.json)比较增量。推进基线的条件见[核对协议](skills/joy-stack/references/integration-sources.md)。

本轮[上游核对](skills/joy-stack/references/integration-sources.md)补充了三个常见场景：审阅时区分作者说明与评审意见，续接时核对替代 PR 是否已在目标分支生效，重构时用相同输入比较改动前后的行为。

[12 月上游核对记录](skills/joy-stack/references/matt-pocock-integration.md)说明 JoyStack 如何从指定决策地图选票、把父规格的验收要求带入实现，以及怎样发现与真实依赖不一致的 mock。

JoyStack 采用 [MIT License](LICENSE)。

- 工程方法参考分别记录：[Matt Pocock Skills](skills/joy-stack/references/matt-pocock-integration.md)、[Lauren Tan 的 pstack](skills/joy-stack/references/pstack-integration.md)、[Theo Browne 的 tstack](skills/joy-stack/references/tstack-integration.md)。每份说明来源、核对版本、实际方法落点、未吸收部分与验证边界；最初版本未记录时如实标明，不将重新核对版本冒充历史。另见[Matt/pstack 当前能力对比](docs/research/2026-11-23-matt-pstack-current-comparison.md)，区分覆盖、缺口与尚未实施的增量建议。
- `joy-stack` 的教学工作区改编自 Matt Pocock 的 `teach`，保留[固定来源、NOTICE 与 MIT 许可](skills/joy-stack/references/teaching/NOTICE.md)；适配只增加显式路由和 JoyStack 边界，不引入上游 runtime。
- [oil dev skills](https://github.com/oil-oil/oil-dev-skills) 只作方法来源，不安装、调用或作为可选执行实现；能力由 JoyStack 与宿主工具提供。六类方法、固定版本与归属见[oil 融合记录](skills/joy-stack/references/oil-dev-integration.md)。完整入口见[融合记录索引](skills/joy-stack/references/integration-sources.md)。
- 用户提供的 [oil-ui-pro 0.39.0 复核记录](skills/joy-stack/references/oil-ui-pro-integration.md)只保留有边界的来源评估。其可公开方法已由现有模块覆盖。压缩包未附许可证或公开源码基线，因此 JoyStack 不复制、不安装、不调用其包、脚本和资产，也不依赖它运行。
- `joy-loop` 改编自 [t3dotgg/tstack](https://github.com/t3dotgg/tstack/tree/11e37a74d0a6868c121cd0910ab2b3bd9873b92a) 的 `sol-loop`，保留[上游 MIT 许可](skills/joy-loop/LICENSE)；原作者与改编范围见 [NOTICE](skills/joy-loop/NOTICE.md)。
- `joy-token` 参考 [codex-token-skills](https://github.com/lokikill123/codex-token-skills)，适用于不同模型与宿主。缓存、推理控制和计量按实际接口能力处理。固定版本、可选官方案例与测量边界见[来源记录](skills/joy-token/references/sources.md)。缓存命中、Token 总量与账单节省分别验收，不承诺未经实测的降幅。

这些来源不是运行依赖，无需安装上游套件即可使用 JoyStack。
