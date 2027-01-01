---
name: joy-continue
license: MIT
description: 核对跨轮续接、接手他人工作或旧变更的当前价值，保留来源与贡献，产出可继续的事实、处置建议和验收条件；用于继续、接手、暂停、移交或复盘。 Resume interrupted work, assess inherited changes, or prepare an evidence-based handoff.
metadata:
  author: 杨俊宁
  email: luozhu2021@gmail.com
---

# JoyStack · Continue

跨技能交接按名称使用当前宿主已发现的 Skill，不要求相邻安装目录；缺少所需能力时报告缺项，不猜路径或擅自安装。

只保留下一位执行者真正需要的状态：已完成结果及证据、当前分支/文件或运行位置、已确认决定及其适用范围、未解决风险、下一步与阻塞条件。把用户决定、当前事实、方案推断和待验证项分开，保留时间与受众精度。

不要把整个对话、凭据、敏感资料、未经验证的结论或仅供本轮思考的草稿自动写入长期系统。需要持久化时，遵循目标项目的受众、去重、写入和验证协议。未获交接记录的保存授权时只在对话内交接，不影响已有的项目实施权限。

接到“还能优化什么？”等追问时，逐项核对项目、目标、委托期限和最新限制。正在执行或明确持续委托的改进在原范围内直接推进。一次性授权已结束、只读或仍暂停的事项不自动恢复。保留仍有效的验收证据，完成独立可做的工作并复验。用户保留决定权的事项若不影响本次验收，保持现状，不催促决定。

续接时先核对记录所指的代码、配置或外部状态是否仍然成立；历史交接是定位线索，不代替当前事实。共享交接标准见套件契约（按技能名发现 `joy-stack`，再从其实际目录读取 `references/stack-contract.md`）。

续接 tracker 支撑的规格、build tickets 或 decision map 时，按技能名发现 `joy-stack` 并使用其 `references/tracker-contract.md`：回读当前对象、评论、blockers、claim/owner 和状态，保留稳定身份/URL，再选择仍在 frontier 的工作。不要只凭本地 handoff 重建票、复用已关闭 claim，或把过时依赖当作当前阻塞。

接手 PR/分支/Agent 工作、恢复中断任务或更新旧变更时，先执行[继承工作核对](references/inherited-work.md)：恢复原目标与最新纠正，判断继续、重做或已被替代，再在授权范围内交给实现与 Git 模块。Git 无冲突不等于方案仍有效，接手也不转移原作者署名或扩大写入权限。

同一对话中用户插话后的即时重计划由 `joy-stack` 的 `references/task-continuity.md` 负责；本模块只在跨轮、暂停、移交或需要核对旧现场时提供最小交接。交接须列出仍开放的原目标及其最新纠正，不把最近一条旁问写成整项任务的替代目标。
