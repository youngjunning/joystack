# JoyStack 融合记录索引

## 上游同步默认做有机融合

从用户可能遇到的失败出发，将每项新增方法与现有约定逐条对照。已有等效保护就指出落点，仍有缺口时用 JoyStack 的语言补到负责该任务的模块，并给出会改变判断的正反例。多来源解决同一问题时合并为一套做法，分别注明贡献。上游删除入口时核实本地调用方和原需求，独立决定去留。不得直接覆盖本地技能、批量安装依赖或仅刷新版本号。

未指定来源时遍历基线表。按来源区分无变化、已有覆盖、已融合、明确跳过与未核完，列出范围和证据。只读查询止于差异说明。某一来源受阻时保留其基线，继续其余独立项。

## 增量核对

[上游基线表](upstreams.json)按来源保存当前有效的 `base_commit`，即这个来源在约定范围内最近一次完成核对的完整上游 SHA。历史适配记录、版权说明中的 SHA 继续表示当次来源。

1. 在 JoyStack 仓库运行 `python3 scripts/upstream_diff.py matt`（需要已登录的 GitHub CLI），或用 `--head <完整 SHA>` 重放指定目标。独立安装的 Skill 可直接读取随包的 JSON，在上游 Git 仓库比较两个提交。先固定目标 SHA，并确认基线是它的祖先。历史分叉、基线不可访问或网络失败时，保留原基线并排查。
2. 在上游 checkout 用 `git log BASE..HEAD_SHA` 阅读提交，用 `git diff BASE HEAD_SHA` 查看最终变化。命令的计数覆盖整个上游仓库；有 `path` 时只甄选该目录及影响它的共享协议、许可与依赖。大范围比较用完整 Git 历史核对，避免网页/API 截断。
3. 在该来源的融合记录写明旧基线、目标 SHA、范围、采用和跳过的理由及验证结果。已完成评审但无适用变化也可推进；只查看 HEAD、只抽查一个文件或仍有未评估范围时保留基线。提交前回读基线，若已被他人推进则重新确定剩余区间。来源记录、合入改动和新 `base_commit` 一起提交。只读查询不会改动基线。

## 2027-01-01 批次

八项固定端点均完成核对。Matt、oil、Plannotator 和 gstack 的方法进入现有模块。pstack 目标范围无变化，HERO 仅更新图片。tstack 和 codex-token-skills 的远端 HEAD 等于原基线。六个前进区间均用 Git 验证祖先关系，按下表来源范围检查提交、端点差异和许可，仅独立表述方法。

仓库校验通过。test_upstream_diff、test_integration_sources、test_oil_integration、test_tstack_integration、test_method_completion 和 test_joy_test 共 45 项通过，覆盖基线溯源和方法入口。正反例见仓库 docs/quality.md。未执行上游软件或真实宿主评测。

## 2027-01-02 oil-ui-pro 压缩包复核

对用户提供的 `oil-ui-pro` 0.39.0 压缩包完成了静态盘点，并与可得的 0.34.0 包做了路径和内容差异核对。范围覆盖入口文档、参考文档、脚本、测试和资产。包内没有许可证、NOTICE 或公开源码提交，且 README 指向购买账号登录，因此不复制包内文本、脚本和资产，不执行其安装或联网流程，也不推进 `upstreams.json` 基线。

其中关于范围收敛、按请求展开比较、相同视口与状态的页面对照、独立评审和设计规范回查的方法，分别已由 `joy-shape`、`joy-build`、`joy-review` 与 `joy-verify` 覆盖。本次新增来源记录，结论为已有覆盖，不新增模块或运行依赖。详见 [oil-ui-pro 融合记录](oil-ui-pro-integration.md)。

## 2026-12-23 批次

[Matt](matt-pocock-integration.md)、[pstack](pstack-integration.md)、[tstack](tstack-integration.md)、[oil](oil-dev-integration.md) 和 [Plannotator](plannotator-integration.md) 的端点均通过 Git 祖先检查。HERO 与 codex-token-skills 的远端 HEAD 等于基线。[gstack](gstack-integration.md) 首次限定到发布观测、回归与性能比较三个入口。

复核方法见[验收案例](https://github.com/youngjunning/joystack/blob/main/docs/quality.md)。仓库校验与维护测试检查结构和基线记录。按契约推演时，调研已完但仍有未定方案的地图保持开放，发布后首次测得超限保留失败且无法判断变化。尚未测量真实宿主执行率。

## 2026-12-12 批次

Matt 和 codex-token-skills 的固定目标等于各自基线，无待审提交。其余四个来源已分别记录旧基线、目标和取舍：[pstack](pstack-integration.md)、[tstack](tstack-integration.md)、[oil dev skills](oil-dev-integration.md)、[Plannotator](plannotator-integration.md)。

在只含本批补丁的源码快照上运行仓库校验与 75 项维护脚本测试，全部通过。独立评审按契约推演了三例：审阅页关闭且仅有作者说明时保留待决；替代 PR 仍开放时保留原问题；评测候选未加载时保留该次运行，交换顺序导致偏好翻转时记为无法区分。这里验证的是规则与来源一致性，尚未测量这些规则在真实宿主中的执行率或质量提升。

HERO 是本批之后单独核对的新来源：首次基线、能力卡、模块落点与不引入的运行依赖见[HERO 范围判断融合](hero-integration.md)。本批原有测试计数不包含这次融合。

## 来源与历史

2026-11-24，当前有价值方法的补强、按需落点、替代入口与仍未引入部分见[Matt 方法补强](matt-method-completion.md)。原来源记录和历史快照继续保留，不能把这次补强倒写成最初就有的能力。

不同来源独立记录原作者、固定核对版本、当前方法落点、未吸收部分与证据边界。方法参考、软件改编和运行依赖不是同一状态；对应原则可能交叉，不能把所有相似能力都归为单个来源。

基于 2026-11-23 固定源码的[Matt/pstack 当前能力对比](https://github.com/youngjunning/joystack/blob/main/docs/research/2026-11-23-matt-pstack-current-comparison.md)单列已覆盖、部分覆盖、未覆盖与待讨论的增量建议；它不是最初来源重建，也不表示本次新增运行能力。此链接是仓库报告导航，证据仍以报告内固定 SHA 为准；独立安装不依赖仓库外层 docs 目录。

| 来源 | 原作者 | 记录 | 归属与当前状态 |
| --- | --- | --- | --- |
| Matt Pocock Skills | Matt Pocock | [Matt Skills 融合记录](matt-pocock-integration.md) | 初期工程方法参考；本次固定快照核对当前覆盖，最初上游 SHA 未记录 |
| pstack | Lauren Tan（poteto） | [pstack 融合记录](pstack-integration.md) | 初期工程方法参考；与 Matt/tstack 分开，最初上游 SHA 未记录 |
| tstack | Theo Browne | [tstack 融合记录](tstack-integration.md) | joy-loop 实质改编已有 LICENSE/NOTICE；九个 Skill 的局部方法映射与契约验收另列 |
| oil dev skills | oil-oil/oil-dev-skills 维护者 | [oil dev skills 融合记录](oil-dev-integration.md) | 六类方法已独立表述；只作来源，不安装、调用或作为可选执行/降级依赖 |
| oil-ui-pro 0.39.0 | oil-ui-pro 压缩包（来源与许可未随包提供） | [oil-ui-pro 融合记录](oil-ui-pro-integration.md) | 公开方法与现有模块已有覆盖；不复制、不安装、不调用，不推进上游基线 |
| Plannotator | backnotprop/plannotator 维护者 | [Plannotator 审阅方法融合](plannotator-integration.md) | 异步、定点、版本化反馈进入既有模块契约；不引入上游界面或运行时 |
| codex-token-skills | lokikill123/codex-token-skills 维护者 | [Token 来源与适配记录](https://github.com/youngjunning/joystack/blob/main/skills/joy-token/references/sources.md) | 固定快照的方法参考，独立表述为 joy-token；不引入上游运行流程，不采用其节省比例或取消验证规则 |
| gstack | Garry Tan | [发布验收方法](gstack-integration.md) | Verify 分项核验发布基线与性能波动，仅跟踪 canary、qa-only 和 benchmark 的相关方法 |
| HERO-Anti-OverDefense | Ruofeng Yang | [HERO 融合记录](hero-integration.md) | 范围判断补入现有 Build、Review、Verify 与任务连续性；不引入定时器或独立交接格式 |

新增记录不表示新增能力或安装上游。上游版本为每次实际核对所得，未知的最初版本保持未知；重新融合前核对原始内容、许可证、差异和真实目标任务，不自动同步上游变更。安装了其它独立专业 Skills，也不改变 JoyStack 基础能力不依赖这些来源套件的事实。

本索引与配套记录只保存可公开的方法/许可/源码定位，不保存内部资料、凭据、用户私密经验或完整会话。历史评估和方案原文留所属仓库文档，不把源码相似当用户贡献、因果或运行验收证据。
