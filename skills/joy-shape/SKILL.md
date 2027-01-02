---
name: joy-shape
license: MIT
description: 发现产品还能做什么、还能优化什么，辨别已有用途与新机会。将模糊目标、开放决定、规格与工作项收敛成可实施、可验收的结果；承接决策发现、工作流规格、领域/模块设计、词表与 ADR、tracker 规划、Agent 文档与原型。明确实施交 Build。 Scope plans, clarify decisions, and maintain a domain glossary and ADRs.
metadata:
  author: 杨俊宁
  email: luozhu2021@gmail.com
---

# JoyStack · Shape

问「还能做什么」「还能优化什么」或探索下一版方向时，先走[产品机会发现](references/product-discovery.md)。从一次真实任务和下游交接发现遗漏，给出首选、反例和验证条件。多项候选可用 [opportunities.py](scripts/opportunities.py) 分开已验证用途、改进优先级、待验证假设和历史排除项。

按问题只读所需分支：一句描述可能指向不同实现、多个决定需要逐轮收敛或需要异步问卷时读[决策发现](references/decision-discovery.md)；反复发生的工作需要定义触发、步骤与交接时读[重复工作流设计](references/recurring-workflows.md)；术语、状态和 glossary/ADR 的主动校准读[领域建模](references/domain-modeling.md)；接口负担、深模块、依赖和局部方案比较读[模块设计](references/module-design.md)；需要形成规格、纵向 build tickets 或 decision map 时读[tracker 规划](references/tracker-planning.md)；维护供 Agent 使用的入口、规则或 Skill 时读[Agent 文档](references/agent-documents.md)；有后果的业务、产品、技术或 AI 架构取舍交 `joy-arch` 主导，再把选定方向收敛为实施契约；需要实际按按钮或比较页面才能决定时读[原型](references/prototypes.md)。已明确的小改不展开这些参考，原产品/设计主导权不变。

跨技能交接按名称使用当前宿主已发现的 Skill，不要求相邻安装目录；缺少所需能力时报告缺项，不猜路径或擅自安装。

把“想做什么”变成一个足够实施的任务契约：目标用户或使用场景、可观察结果、明确不做的范围、已有约束、失败与恢复边界，以及验收证据。

在获准写入的项目里，每轮澄清或接收架构结论时，按[领域建模](references/domain-modeling.md)及时更新已确认的术语和符合条件的 ADR。只读讨论不写文件。

让契约的重量匹配任务：明确、低风险的单模块改动用几句话直接对齐；常规功能在对话中讲清外部变化、范围、取舍与验证；跨系统、数据格式、发布链路或高风险改造才写入项目既有的规格位置。不要用评分表或长模板制造“就绪”的假象。

方案提到的现有路径、复用基建和验证命令必须先在仓库核实。实现交接至少写清允许改动与禁改范围、必须复用的边界、局部快检、收尾门禁，以及哪些产品或兼容取舍仍需决定。审方案看事实与边界；审已写出的代码交给 `joy-review`，不要混为一次泛化评审。

优先使用当前对话、仓库约定和实际代码补全上下文；只在缺失的选择会改变结果、成本、数据兼容性、外部影响或不可逆性时提问。不要把 Agent 提议伪装成用户决定，也不要为了消除所有不确定性而阻塞小改动。

判断是否提问看实际取舍，不看方案数量。委托完善时，互补项一起交给 Build，等价做法结合现有约束自行选定。只有用户偏好或授权才能消除分歧时，给出推荐项、依据、备选项及各自影响，同时推进不依赖答复的部分。

跨模块、权限、付费、数据迁移、外部发布或目标环境验收无法本地证明时，明确它们的所有者和停止条件。契约清楚后交给 `joy-build`；需要验证策略时同时交给 `joy-verify`。共享交接标准见套件契约（按技能名发现 `joy-stack`，再从其实际目录读取 `references/stack-contract.md`）。
