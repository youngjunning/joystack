# Matt 方法补强与入口收敛

2026-11-24，对照 Matt Pocock 的 [固定源码](https://github.com/mattpocock/skills/tree/abeeaf95660ba9e8b7c753eb38f441ca707a8823) 与本次移除前的已安装文本，把仍有价值的工程方法独立编写为现有模块的按需分支。上游按 MIT 归属 Matt Pocock，见[许可证](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/LICENSE)；2026-12-12 合入教学工作区时保留了四份格式契约并随包附带 NOTICE 与上游 MIT，不复制 HTML scaffold、脚本或运行时，也不重建未知的最初采用版本。

## 当前落点

| 原入口/资料 | 现有主栈模块与方法 | 本次保留与取舍 |
| --- | --- | --- |
| code-review | joy-review 的 review-axes.md | 比较对象与工作区、规格定位、Standards/Spec 独立结论和 12 类维护性线索；不强制两名 reviewer，不覆盖项目标准 |
| diagnosing-bugs | joy-debug 的 diagnosis-loop.md | 红灯反馈、缩小、竞争假设、实验、性能证据、原场景回验和临时资源清理；不带上游 HITL runner、无限重试或线上授权 |
| tdd | joy-test 的 test-methods.md 与主栈入口 | 已迁入的测试 seam、独立 oracle、有效 Red/Green 和保护质量；不照搬每次强制询问或禁止所有 refactor 的默认值 |
| domain-modeling、grill-with-docs | joy-shape 的 domain-modeling.md | 逐轮维护已确认的词表和 ADR，复用 joy-arch 的决定与已有记录。无约定时按需创建 GLOSSARY.md 和 docs/adr/ |
| codebase-design | joy-shape 的 module-design.md | caller 全部约定、深度/locality、seam、依赖类别、adapter、方案比较和保护迁移；不强制词汇替换、多模型或删除内部测试 |
| prototype | joy-shape 的 prototypes.md | 逻辑/UI 分支、状态可见、可操作场景、原页面同内容 variant、键盘、生产隔离与结果留存；UI 交设计专业能力，不削减用户视觉与交互要求 |
| research | joy-understand 的 primary-research.md | 获准项目中保存可复用的一手证据、版本和限制。无约定时使用 docs/research/ 是 JoyStack 的默认选择。普通问答不写文件 |
| improve-codebase-architecture | joy-govern 的 architecture-audit.md → joy-shape | 范围/热点、真实摩擦、候选 before/after、实际收益/风险、选择后再设计；HTML/图表交专业能力，不默认 CDN 或全仓改造 |
| teach | joy-stack 的 teaching-workspace.md | 显式长期学习意图、MISSION/资源/术语/学习记录、短课与复用资产、最近发展区、检索/间隔/交错练习；普通答疑不建持久状态，工程实践仍交专业模块验收 |

本记录只作来源与能力导航。调用时按名称发现对应模块，从其实际目录读取上述参考，不要求模块相邻，不从此表拼装宿主路径。

## 2026-11-29：loop-me 的工作流规格方法

另核对 [loop-me 固定源码](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/skills/in-progress/loop-me/SKILL.md) 及同版本 [MIT 许可](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/LICENSE)。它设计反复发生的生活或工作活动；JoyStack 取其「一次运行的触发与边界、按需人审、准备好再请求决定、可实施的规格」这一方法，独立写入 joy-shape 的重复工作流设计参考。规格仍按项目已有位置保存；不要求安装上游 Skill、使用其生活笔记工作区或调用其 `/grilling` 入口，也不改变 joy-loop 的代码评审职责。文档与校验只能证明路由和边界，实际工作流效果需由目标任务验证。

## 2026-12-12：剩余手动工程入口收敛

再次核对本机仍安装的 Matt 工程 Skills，并在同一 MIT 归属下用独立表述补入现有所有者。JoyStack 不复制上游正文、脚本、HTML 或固定 tracker 工作区，也不把“idea → spec → tickets”设成每项任务必经流程。

| 原入口 | JoyStack 落点 | 保留的方法与边界 |
| --- | --- | --- |
| grilling、to-questionnaire | joy-shape 的 decision-discovery.md | 决策树与当前 frontier、Agent 查事实/人做取舍、建议默认值和异步问卷；小改不强制质询，问卷不产生写入授权 |
| to-spec、to-tickets、wayfinder | joy-shape 的 tracker-planning.md | 最小规格、纵向 build tickets、显式 blockers、expand-contract、destination/decision map/fog/frontier/claim；规划不自动写 tracker 或授权实现 |
| writing-for-agents | joy-shape 的 agent-documents.md | 上下文指针、渐进披露、共置、单一事实源、完成条件、用户/模型调用边界；不复制写作模板，不把文件存在当行为验证 |
| setup-matt-pocock-skills、triage | joy-govern 的 tracker-governance.md | 发现并复用项目 tracker、完整读取与查重、区分已实现/拒绝/重复、耐久 brief 与写后回读；不安装默认 tracker 或未经授权改对象 |
| resolving-merge-conflicts | joy-git 的 merge-conflicts.md | 识别 merge/rebase 状态、逐 hunk 保留双方兼容意图、定向复验并继续；不自动 abort、force push 或发明行为 |
| wait-what | joy-understand 入口 | 回答失配时用项目语言重建问题、上下文、当前点和下一决定；不重复原答或派生实现动作 |

共享 tracker 语义集中在 joy-stack 的 tracker-contract.md：发现项目适配器，保留稳定身份、父项、blocking、状态与 claim，并执行只读检查、草稿、授权写入和 readback。joy-continue 在恢复时回读这些对象，不信任过时 handoff。

`teach` 是完整学习工作区，包含课程状态、练习与教学循环，不应被拆成某个工程模块的默认步骤。2026-12-12 按用户最新决定，将其作为 `joy-stack` 的显式教学分支整体承接：只有明确长期学习意图或既有教学目录才进入，不让普通解释产生持久状态。上述工程入口和 `teach` 在路由、共享契约、来源许可与回归检查通过后不再是 JoyStack 运行依赖，可从全局安装中移除并保留可恢复归档。

## 历史删除范围与当前状态

2026-11-24 可移除的独立全局入口是 codebase-design、domain-modeling、prototype、research、improve-codebase-architecture、grill-with-docs。2026-12-12 又收敛上述十个工程入口，并在本次把 `teach` 合入 `joy-stack`；其常用有价值分支已接入现有所有者，原宿主绑定和过度固定的默认值有意不引入，不称为上游运行时的等价复制。删除前仍需核对安装来源、配套文件、调用方、替代模块、测试和恢复档案。

ask-matt、implement、handoff 的核心路由/实施/交接已有主栈承接，历史差异见原融合记录；`teach` 的教学状态、课件、练习和学习证据现由 `joy-stack` 的显式教学工作区承接。本次不恢复旧总控、不改变其他平台权限，也不把移除全局入口等同于删除上游来源或许可记录。

## 验证边界

可验：入口与参考路由、独立安装资源、来源/许可导航、关键正反场景的契约保护、已移除名字不再作为执行依赖。不可由文档测试证明：真实 Agent 总能选对分支、独立 reviewer 已运行、测试质量/性能提升或所有业务任务等价。真实任务需按新入口记录方法选择、实际结果、失败和剩余证据，不能以文件存在或清单映射充当效果验收。
