# oil dev skills 融合记录

## 2027-01-01 增量核对

从 `f27d042afea561b67231034894e18c2b568d4b25` 到 `94126e28b4b1e2c8885eef6dcb8ce8100e56c957`，全仓 2 个提交。[固定比较](https://github.com/oil-oil/oil-dev-skills/compare/f27d042afea561b67231034894e18c2b568d4b25...94126e28b4b1e2c8885eef6dcb8ce8100e56c957) · [本批验证](integration-sources.md#2027-01-01-批次)

Debug 先证伪连续失败的共同前提，Test 用已有 CI 记录和对照组分析批量失败，Verify 固定量尺、交替采样并核对完成量。计划与重构分流、风险证据和治理检查沿用现有职责。跳过独立优化器、周期执行和自动改门禁，避免重复工具及扩大授权。

## 2026-12-23 增量核对

从 `d911ea9ef26bf53b7c16e12786bd5704a6fa58c6` 到 `f27d042afea561b67231034894e18c2b568d4b25`。[完整比较](https://github.com/oil-oil/oil-dev-skills/compare/d911ea9ef26bf53b7c16e12786bd5704a6fa58c6...f27d042afea561b67231034894e18c2b568d4b25) [本批验证](integration-sources.md#2026-12-23-批次)

一个提交修改 oil-plan 与 oil-code-review。Loop 区分原样执行已审流程与改变发布行为，前者仍核验执行结果。保留本地风险判断、独立评审触发和项目审批，不沿用固定等级与重复确认。

## 2026-12-12 增量核对

从 `9bcd9000cfd08ef40546420f403e04a4df1c31f2` 到 `d911ea9ef26bf53b7c16e12786bd5704a6fa58c6`。[完整比较](https://github.com/oil-oil/oil-dev-skills/compare/9bcd9000cfd08ef40546420f403e04a4df1c31f2...d911ea9ef26bf53b7c16e12786bd5704a6fa58c6) [本批验证](integration-sources.md#2026-12-12-批次)

核对全部 6 个提交及其技能、脚本和测试变动，MIT 许可未变。Debug 吸收测试批量失败的分组、代表样例与整批复跑；Build 吸收重构前后用同一入口验证等价的方法，例如读写包含未知字段的旧记录。其余变化中，一手资料研究已由 Understand 承接，风险升高时重新定范围、交付前评审、按成本分层验证均已有入口。固定行数、固定并行数、偏好存储、强制落盘和外部审查脚本没有进入套件。

来源为 [oil-oil/oil-dev-skills](https://github.com/oil-oil/oil-dev-skills) 的 `9bcd9000cfd08ef40546420f403e04a4df1c31f2`，核对日期为 2026-11-22，上游许可为 MIT。JoyStack 保留来源与方法归属，以自己的能力边界和文字实现，不复制上游脚本、资产、个人配置或运行时。

| 上游能力 | JoyStack 落点 | 吸收的决策增量 | 不引入的依赖 |
| --- | --- | --- | --- |
| Explore | Understand | 按未知范围分级探索；只读摸底；核对复用基建、仓库约定和真实测试入口 | 仓库扫描脚本、固定模型与并行偏好 |
| Plan | Shape、Build、Verify、Git Delivery | 任务重量分级；事实就绪门；实现范围与快检/门禁契约；结果回验 | 固定模板、强制 worktree 流程、上游合并编排 |
| Delegate | Build、Continue | 宿主中立的委托契约、停止条件与返回结果回验 | 外部 CLI 选择器、会话包装器、`~/.oil-dev` 配置 |
| Code Review | Review | 先查范围漂移，按风险选择轻审或深审，聚焦五类可行动问题 | 上游 review helper 与固定审查运行时 |
| Bug Fix | Debug | 复现优先、根因成立条件、源头修复、系统性扫描与止损 | 固定会诊 runner、自动修改常驻规则 |
| Govern | Govern | 事实采集与语义判断分离；文档单源、测试分层、确定性检查、分支/worktree 看板 | 上游 audit 脚本、固定文档体积阈值、自动删除 |

上述能力始终由 JoyStack 自身与宿主现有工具完成。oil dev skills 仅作为工程方法来源，不安装、不调用，也不作为可选执行实现或缺失能力的降级依赖。保留来源、许可与方法归属；上游后续变化不会自动同步，重新吸收方法前应再次核对来源、许可和行为差异。
