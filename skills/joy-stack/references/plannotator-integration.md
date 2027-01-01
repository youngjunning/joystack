# Plannotator 审阅方法融合

## 2027-01-01 增量核对

从 `caa8f672b25929433b0fd341868fa05723ac6c33` 到 `32ddff0953b399af52ca654871b0f03a486732ae`，全仓 2352 个提交。[固定比较](https://github.com/backnotprop/plannotator/compare/caa8f672b25929433b0fd341868fa05723ac6c33...32ddff0953b399af52ca654871b0f03a486732ae) · [本批验证](integration-sources.md#2027-01-01-批次)

限核心审阅技能、批注、代码与计划审阅指南及 Inbox 决策交接。Review 加入读取前后核对差异和本地意见的发送边界，避免把读取后的新版本误认为已审版本。沿用现有人工待决规则。跳过界面、云端协调、账号及宿主发布流程。

## 2026-12-23 增量核对

从 `c3821c8fb7ba64ba73f877eb79cbb9ceaf5a68a5` 到 `caa8f672b25929433b0fd341868fa05723ac6c33`。[完整比较](https://github.com/backnotprop/plannotator/compare/c3821c8fb7ba64ba73f877eb79cbb9ceaf5a68a5...caa8f672b25929433b0fd341868fa05723ac6c33) [本批验证](integration-sources.md#2026-12-23-批次)

两个端点间 6,875 个提交、4,320 个路径。按定点反馈、审阅交接和人工决定范围核对核心 Skill、审阅与批注指南、Inbox 决策和版本协议。Shape 吸收可独立阅读的问题和按版本核对答复。切换决策渠道仍保持待决。跳过平台适配、界面、运行服务及依赖消息反应推断批准的规则。

## 2026-12-12 增量核对

从 `8e5bc9b15b48cd2cc8cc5b8523049fb66b66af7f` 到 `c3821c8fb7ba64ba73f877eb79cbb9ceaf5a68a5`。[完整比较](https://github.com/backnotprop/plannotator/compare/8e5bc9b15b48cd2cc8cc5b8523049fb66b66af7f...c3821c8fb7ba64ba73f877eb79cbb9ceaf5a68a5) [本批验证](integration-sources.md#2026-12-12-批次)

用完整 Git 历史列出 2,450 个提交和端点间 3,186 个变更路径。按本来源的既定用途核对定点批注、反馈归属、异步交接和人工决定，结合核心 Skill 差异、审阅指南、协议及对应测试；移动端、Inbox 运行时、托管服务、安装器与界面实现归上游产品。MIT 与 Apache-2.0 许可文件无变化。Review 吸收两条可复核的约定：作者给出的背景说明保留来源，不能转述成 reviewer 的 finding；人工决策门关闭时保留未决定状态及恢复入口，普通可选反馈仍异步。原会话不可恢复的宿主只说明现状。上游依据见[定点说明的角色](https://github.com/backnotprop/plannotator/blob/c3821c8fb7ba64ba73f877eb79cbb9ceaf5a68a5/apps/marketing/src/content/docs/integrations/external-annotations-api.md)和[关闭标签页的协议测试](https://github.com/backnotprop/plannotator/commit/01f9fba4f9d61d9baa0c55c04e5962cb74a8f788)。

2026-12-01 核对 [backnotprop/plannotator](https://github.com/backnotprop/plannotator/tree/8e5bc9b15b48cd2cc8cc5b8523049fb66b66af7f)，固定 HEAD 为 `8e5bc9b15b48cd2cc8cc5b8523049fb66b66af7f`。上游仓库同时提供 Apache-2.0 与 MIT 许可文件；本次仅吸收审阅方法，用 JoyStack 原有文字表达，不复制源码、界面或运行时。上游 Inbox 允许 Agent 留下问题与产物继续工作，人的回复稍后返回原会话；这不构成所有宿主都有相同回传能力的保证。

## 能力卡

| 项 | JoyStack 落点 |
| --- | --- |
| 触发 | Agent 交出计划、规格、原型、代码 diff 或验收材料，且具体位置的人工反馈有助于修正 |
| 输入 | 任务目标、产物身份与版本、可定位的段落/文件/行、现有权限和执行状态 |
| 输出 | 批注及其位置、原产物版本、反馈归属、处理结果与复验证据；真正待决的问题另列停止条件 |
| 验证 | 无人批注时任务仍按原契约推进；收到批注后能回到正确版本与位置；旧版本批注不会被当作当前版本的批准 |
| 边界 | 批注入口不授予提交、发布、覆盖原稿或长期记忆写入权限；无批注不等于批准；无法回传的宿主仅保留可复制的反馈，不宣称已送达 |

## 异步审阅契约

1. 将产物交给可用审阅面时，保留稳定产物 ID、版本或内容指纹、定位点和原任务/会话引用。无法稳定定位时只引用整个产物，并说明粒度。
2. 默认把批注视为可选反馈。Agent 可以继续做已有授权且不依赖人工决定的工作；产物等待人看，不占住运行中的会话。无人批注保持“未收到反馈”，既不自动批准，也不阻止原有验证与交付。
3. 只有目标存在互斥解释、权限不足或项目规则要求人工决定时，列出具体待决问题、受影响步骤和可继续的独立工作。停在该依赖步骤，不把普通“请看看”升级成全任务审批。
4. 反馈到达时核对产物版本和归属，逐条判断是否成立、如何修正、由什么证据复验。已完成的任务将反馈作为新一轮输入；不得悄悄改写旧结论。位置失效时先重新定位，不凭旧行号修改新内容。

Shape 负责提出需要审阅的产物与真正待决的选择；Review 负责将定位批注转成有触发条件的 finding；Loop 只处理已进入代码行为复查闭环的 finding；Continue 保留未处理反馈与版本。JoyStack 不内置浏览器批注器或 Inbox 服务，具体界面与回传由产品或宿主负责。
