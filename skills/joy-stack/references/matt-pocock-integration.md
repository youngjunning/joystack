# Matt Pocock Skills 融合记录

## 2027-01-01 增量核对

从 `6634aff3416b6cd9cc6ac825ab68349096ff35eb` 到 `558baad362af1352fb24c7998d758ba15ed8d581`，全仓 8 个提交。[固定比较](https://github.com/mattpocock/skills/compare/6634aff3416b6cd9cc6ac825ab68349096ff35eb...558baad362af1352fb24c7998d758ba15ed8d581) · [本批验证](integration-sources.md#2027-01-01-批次)

领域建模补充同一语境内按所属对象区分通用词，跨语境保留当地叫法。实现前的行为保护沿用 Test 的风险选测和 TDD 约定，不强制调用外部技能。问答终止规则已撤回。文档互链、报告模板的 Mermaid 设置不适用于本地实现。

## 2026-12-23 增量核对

从 `8497ce434abe59d36dc159ef47d46b4f84912c4f` 到 `6634aff3416b6cd9cc6ac825ab68349096ff35eb`。[完整比较](https://github.com/mattpocock/skills/compare/8497ce434abe59d36dc159ef47d46b4f84912c4f...6634aff3416b6cd9cc6ac825ab68349096ff35eb) [本批验证](integration-sources.md#2026-12-23-批次)

15 个提交，32 个路径。按 wayfinder 的变化补入 Shape 决策地图，调研解除事实阻塞，空 frontier 还要检查 fog。复用已有的任务范围核对，不按整个会话收集并行提交。工具安装、命令、助理更名、配置向导及教学引用规则不直接迁移。

## 2026-12-12 主干增量

对照 [11 月全量快照到本次提交的 46 个提交](https://github.com/mattpocock/skills/compare/abeeaf95660ba9e8b7c753eb38f441ca707a8823...8497ce434abe59d36dc159ef47d46b4f84912c4f)。中途的 `bbadaa6` 核对针对 loop-me。下表按最终源码取舍；当前固定提交为 `8497ce434abe59d36dc159ef47d46b4f84912c4f`，[许可证](https://github.com/mattpocock/skills/blob/8497ce434abe59d36dc159ef47d46b4f84912c4f/LICENSE)为 MIT。以下方法在现有模块中独立表述。

| 上游变化 | JoyStack 的落点与验证问题 |
| --- | --- |
| [wayfinder](https://github.com/mattpocock/skills/blob/8497ce434abe59d36dc159ef47d46b4f84912c4f/skills/engineering/wayfinder/SKILL.md)、[地图查询](https://github.com/mattpocock/skills/blob/8497ce434abe59d36dc159ef47d46b4f84912c4f/skills/engineering/setup-matt-pocock-skills/issue-tracker-github.md)、[拆票](https://github.com/mattpocock/skills/blob/8497ce434abe59d36dc159ef47d46b4f84912c4f/skills/engineering/to-tickets/SKILL.md) | Shape 从指定地图的子项分页取票；保留排序、领取和阻塞关系。独立任务允许无父项。结论归入已决事项。 |
| [grilling](https://github.com/mattpocock/skills/blob/8497ce434abe59d36dc159ef47d46b4f84912c4f/skills/productivity/grilling/SKILL.md)、[implement](https://github.com/mattpocock/skills/blob/8497ce434abe59d36dc159ef47d46b4f84912c4f/skills/engineering/implement/SKILL.md) | Shape 在提问前收齐影响选项的事实；Build 从子票读回父规格的测试边界。事实不可访问时保留阻塞。 |
| [TDD](https://github.com/mattpocock/skills/blob/8497ce434abe59d36dc159ef47d46b4f84912c4f/skills/engineering/tdd/SKILL.md) | Test 用独立证据核对替身的返回值、错误和副作用，防止测试只证明一套虚构协议。 |
| [perfect-docs 草案](https://github.com/mattpocock/skills/blob/8497ce434abe59d36dc159ef47d46b4f84912c4f/skills/in-progress/perfect-docs/SKILL.md)、[TS 深模块检查草案](https://github.com/mattpocock/skills/blob/8497ce434abe59d36dc159ef47d46b4f84912c4f/skills/in-progress/setup-ts-deep-modules/SKILL.md) | Govern 吸收按使用方式运行首用示例、分清概念/指南/参考、校准扫描范围及类型边的方法。沿用项目文档工具和检查器。 |
| [handoff](https://github.com/mattpocock/skills/blob/8497ce434abe59d36dc159ef47d46b4f84912c4f/skills/productivity/handoff/SKILL.md) | Continue 给易变事实加观测时间，续接时按稳定对象回读。 |

未另建上游同名入口。工作区中的未提交改动已在 Review 比较范围内；原型、领域词表和 PR 交付已有专门契约。保留 JoyStack 教学格式的已有使用者。上游[撤回了 ADR 与代码必须同时提交的规则](https://github.com/mattpocock/skills/blob/8497ce434abe59d36dc159ef47d46b4f84912c4f/.out-of-scope/doc-landing-flow.md)，提交时机继续服从项目约定。强制子代理、自动在 PR 公开评审报告、个人事务代理、安装器和市场版本同步也留在上游。

2026-11-24 起持续维护的[方法补强](matt-method-completion.md)已把领域/模块设计、原型、研究、架构体检、评审/诊断，以及 2026-12-12 收敛的决策发现、规格拆票、tracker 治理、Agent 文档、冲突解决和显式教学工作区接入主栈；以下对照保留历史核对范围，不应把历史“未整体引入”当作当前完全缺失，也不称本次为上游默认值或运行时的全量复制。

后续核对见[2026-11-23 当前能力对比](https://github.com/youngjunning/joystack/blob/main/docs/research/2026-11-23-matt-pstack-current-comparison.md)：以 JoyStack `950183f1fd3af4a45e112c3c608994f382535a7f` 和下述上游快照分析当前差异，保留最初参考版本未知的事实；建议与实际采用分别记录。链接用于报告导航，不作为漂移版本的能力证据。

## 来源与核对范围

来源为 Matt Pocock 的 [mattpocock/skills](https://github.com/mattpocock/skills)，MIT / Copyright 2026 Matt Pocock。本次核对日期为 2026-11-23，上游固定快照为 `abeeaf95660ba9e8b7c753eb38f441ca707a8823`，主要读取 README、engineering 目录的相关 Skill、productivity/handoff 和 LICENSE。源码链接均固定该快照，不使用漂移的 main 作为本记录证据。

JoyStack 首次提交 [cce7d14](https://github.com/youngjunning/joystack/commit/cce7d148bd716d40d650010c22f0dea69462b61a) 于 2026-11-20 已注明 Matt Skills 是工程思想参考，包含独立的 Shape、Build、Verify、Debug、Review、Continue 等模块；**未记录当时读取的上游 SHA，也没有逐项移植日志**。本次版本是重新核对版本，不冒充最初参考版本。当前方法落点按 JoyStack `a7e74279fcb03933d026778366922827a30d72eb` 回查。

## 方法、落点与差异

下表记录已在 JoyStack 契约中体现的方法和保留差异，不声称每项只来自 Matt，也不声称本轮新增了这些运行能力。

| 来源方法 | JoyStack 落点 | 当前已体现的规则 | 未整体引入的部分 |
| --- | --- | --- | --- |
| README、ask-matt：小而可组合的工程能力、按情景选路 | joy-stack、共享套件契约 | 按未知、目标、实现、验证、排障与续接组合最少模块；简单任务不走全套 | ask-matt 手动口令、完整 idea→ship 主流程、每次强制质询 |
| grill-with-docs、domain-modeling：先收敛概念与决定 | joy-shape | 核对目标、边界、术语与验收；复用项目 GLOSSARY/ADR，不明确的决定先收敛 | 固定文档布局、每个任务强制建 glossary/ADR 或复制领域建模全集 |
| codebase-design：深模块与可替换 seam | joy-review、joy-shape | 检查复用基建、公共边界、调用复杂度与维护成本；领域架构由相应专业 Skill 主导 | 专用词汇/深模块设计工具全集；不能把语义对应说成完整实现 codebase-design |
| tdd：行为接口与 red-green 反馈 | joy-build、joy-verify | 每个纵向切片取得可观察反馈；测试先行适合时采用，定向验证而非凑覆盖率 | 所有任务强制 TDD、上游测试模板/配套参考全文；无行为文案不额外补测试 |
| diagnosing-bugs：复现、假设与证据迭代 | joy-debug | 建立可重复失败、验证/反驳假设、定位坏状态源头，再取得回归证据 | 上游诊断流程的阶段细节、独有工具与默认参数；当前模块不是该 Skill 副本 |
| code-review：Standards 与 Spec 双轴 | joy-review | 分开核对原目标是否实现、现有契约和维护性是否破坏；不把偏好当阻断项 | 原仓库的 standards 文件体系、tracker 与 review 工具约定 |
| prototype：用可运行的试验回答一个不确定问题 | joy-shape 的取舍与验证选择 | 根据目标/成本/不可逆性收敛最小结果；需要原型时由已有专业能力承接 | JoyStack 不内置完整 prototype 流程，也不默认保存临时分支或搭原型应用 |
| handoff：压缩状态、引用已有成果、去除敏感信息 | joy-continue | 保留下一位执行者需要的当前结果、决定、证据、位置、未解项和恢复条件；历史摘要回查当前事实 | 自动写入 OS 临时目录、强制推荐 Skills 段、完整会话或长期记忆写入 |
| teach：有状态的长期教学工作区 | joy-stack 的 teaching-workspace.md | 显式学习使命、可信来源、短课与练习、术语和有证据的学习记录；课件与资产留当前工作区 | 普通答疑自动落盘、上游宿主命令和 HTML scaffold、把课件生成当作掌握 |

实际模块文件在各自的安装目录；跨 Skill 按名称发现，不从本记录拼兄弟路径。以上方法可能与 pstack、oil dev skills、tstack 及一般工程实践交叉；本表不建立独占作者、全部采用或性能提升的结论。

## 依赖、归属与验证边界

2026-11-24，测试专项已从独立的 joyally-test 迁入主栈 joy-test：TDD 红绿反馈、独立 oracle、测试层级与质量、目标环境和 Agent evals 现在由主栈模块承接，不要求另装旧测试 Skill。上述历史表保留当时核对范围；当前测试的完整来源、未复制部分和许可见 [joy-test 来源复核](https://github.com/youngjunning/joystack/blob/main/skills/joy-test/references/source-review.md)。这次迁移不表示 Matt 的每项默认值已原样采用，也不证明其他评审或诊断缺口已补齐。

JoyStack 不依赖安装 Matt Skills，也不把其插件、tracker、运行时、模型配置或脚本作为基础能力前提。2026-12-12 的后续收敛覆盖本机剩余十个通用工程入口和 `teach`；验证与可恢复归档后可移除这些全局安装。用户在其它宿主主动安装或使用上游 Skills，与 JoyStack 的基础能力是否依赖它们是两个问题。

本记录的工程方法使用独立表述及短方法定位；教学工作区保留的四份格式契约随包附带 NOTICE 与上游 MIT，主契约使用 JoyStack 自有边界重新表述，未复制上游脚本或运行时。未来实质复制仍需保留 MIT 与版权声明。Matt 是原方法资料的作者，JoyStack 的适配和取舍归本项目维护者；保存或安装不证明掌握、实践或本人参与上游开发。

本记录可核验：上游固定文件存在、来源/许可、JoyStack 初始历史与当前契约、映射和相对导航。文档/契约测试仅能防止链接或记录丢失，**不能证明逐条原始因果、真实 Agent 触发、任务成功率或质量提升**。2026-11-23 原核对轮次没有新增功能或真实平台操作；2026-12-12 新增了上述 JoyStack 路由与行为契约，但没有执行 tracker 或其他真实平台写入。

## 固定版本一手资料

- [README](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/README.md)、[LICENSE](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/LICENSE)
- [ask-matt](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/engineering/ask-matt/SKILL.md)
- [grill-with-docs](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/engineering/grill-with-docs/SKILL.md)、[domain-modeling](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/engineering/domain-modeling/SKILL.md)
- [codebase-design](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/engineering/codebase-design/SKILL.md)、[tdd](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/engineering/tdd/SKILL.md)
- [diagnosing-bugs](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/engineering/diagnosing-bugs/SKILL.md)、[code-review](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/engineering/code-review/SKILL.md)
- [prototype](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/engineering/prototype/SKILL.md)、[handoff](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/productivity/handoff/SKILL.md)
- [teach](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/productivity/teach/SKILL.md)、[teach formats](https://github.com/mattpocock/skills/tree/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/productivity/teach)
- [grilling](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/productivity/grilling/SKILL.md)、[to-questionnaire](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/productivity/to-questionnaire/SKILL.md)、[wait-what](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/productivity/wait-what/SKILL.md)
- [writing-for-agents](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/productivity/writing-for-agents/SKILL.md)、[Skill mechanics](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/productivity/writing-for-agents/SKILL-MECHANICS.md)
- [setup-matt-pocock-skills](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/engineering/setup-matt-pocock-skills/SKILL.md)、[triage](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/engineering/triage/SKILL.md)
- [to-spec](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/engineering/to-spec/SKILL.md)、[to-tickets](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/engineering/to-tickets/SKILL.md)、[wayfinder](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/engineering/wayfinder/SKILL.md)
- [resolving-merge-conflicts 归档说明](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/docs/engineering/resolving-merge-conflicts.md)；该固定快照只有归档文档，没有同名 Skill 目录，本次冲突方法以此页和移除前本机安装文本共同核对
