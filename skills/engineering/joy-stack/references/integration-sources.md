# JoyStack 融合记录索引

2026-11-24，当前有价值方法的补强、按需落点、替代入口与仍未引入部分见[Matt 方法补强](matt-method-completion.md)。原来源记录和历史快照继续保留，不能把这次补强倒写成最初就有的能力。

不同来源独立记录原作者、固定核对版本、当前方法落点、未吸收部分与证据边界。方法参考、软件改编和运行依赖不是同一状态；对应原则可能交叉，不能把所有相似能力都归为单个来源。

基于 2026-11-23 固定源码的[Matt/pstack 当前能力对比](https://github.com/youngjunning/joystack/blob/main/docs/research/2026-11-23-matt-pstack-current-comparison.md)单列已覆盖、部分覆盖、未覆盖与待讨论的增量建议；它不是最初来源重建，也不表示本次新增运行能力。此链接是仓库报告导航，证据仍以报告内固定 SHA 为准；独立安装不依赖仓库外层 docs 目录。

| 来源 | 原作者 | 记录 | 归属与当前状态 |
| --- | --- | --- | --- |
| Matt Pocock Skills | Matt Pocock | [Matt Skills 融合记录](matt-pocock-integration.md) | 初期工程方法参考；本次固定快照核对当前覆盖，最初上游 SHA 未记录 |
| pstack | Lauren Tan（poteto） | [pstack 融合记录](pstack-integration.md) | 初期工程方法参考；与 Matt/tstack 分开，最初上游 SHA 未记录 |
| tstack | Theo Browne | [tstack 融合记录](tstack-integration.md) | joy-loop 实质改编已有 LICENSE/NOTICE；九个 Skill 的局部方法映射与契约验收另列 |
| oil dev skills | oil-oil/oil-dev-skills 维护者 | [oil dev skills 融合记录](oil-dev-integration.md) | 六类方法已独立表述；只作来源，不安装、调用或作为可选执行/降级依赖 |
| Plannotator | backnotprop/plannotator 维护者 | [Plannotator 审阅方法融合](plannotator-integration.md) | 异步、定点、版本化反馈进入既有模块契约；不引入上游界面或运行时 |
| codex-token-skills | lokikill123/codex-token-skills 维护者 | [Token 来源与适配记录](https://github.com/youngjunning/joystack/blob/main/skills/engineering/joy-token/references/sources.md) | 固定快照的方法参考，独立表述为 joy-token；不引入上游运行流程，不采用其节省比例或取消验证规则 |

新增记录不表示新增能力或安装上游。上游版本为每次实际核对所得，未知的最初版本保持未知；重新融合前核对原始内容、许可证、差异和真实目标任务，不自动同步上游变更。安装了其它独立专业 Skills，也不改变 JoyStack 基础能力不依赖这些来源套件的事实。

本索引与配套记录只保存可公开的方法/许可/源码定位，不保存内部资料、凭据、用户私密经验或完整会话。历史评估和方案原文留所属仓库文档，不把源码相似当用户贡献、因果或运行验收证据。
