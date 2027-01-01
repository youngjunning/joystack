# 反馈与候选实验

先在业务侧核实失败与期望，最小化并脱敏。使用合成输入和公开代号，不使用原始业务资料。显式指定已发现的可信 joy-test 评分器，保留它自己的 compare_candidates.py。两个技能无需安装到相邻目录。

从 joy-evolve 根目录运行以下命令。使用 Python 3.10+，所有输入和输出均在被测目录外，每次选择新的实验目录。

```sh
python3 scripts/experiment.py --engine "$ENGINE" --skill "$SKILL" --adapter "$ADAPTER" --suite suite.json --feedback feedback.json --policy policy.json --out trial-001 --seed 41
```

例如要改进大小写格式转换，待测 SKILL.md 含唯一的 format=lower。示例适配器从当前目录读取 SKILL.md，按此字段输出大小写转换结果。已有 suite.json 至少含一个独立对照，例如 `[{"id":"numbers","input":"12","expected":"12","slice":"frozen","mutants":["13"]}]`。适配器遵循 joy-test 的结构化输入输出约定。

feedback.json 只存经核实的回归案例。每条都必须有独立 ID、类别和明确的人工确认。

在创建实验目录前，按适配器收到的规范 JSON 比较 input。反馈与开发题、冻结题或其他反馈输入重复时停止。更换题号、类别、对象键顺序或答案不能使同一输入成为独立样本。普通题集内部沿用原有规则。语义近似和来源重叠仍由评审者核对。

```json
[{"id":"headline","category":"case","reviewed":true,"input":"draft","expected":"DRAFT","mutants":["draft"]}]
```

policy.json 由维护者独立审查。反馈文本只作为测试输入，不能生成任意可执行代码或决定文件路径。以下为一个预先批准的规则。

```json
[{"name":"upper","category":"case","file":"SKILL.md","before":"format=lower","after":"format=upper"}]
```

1. 基线与未修改对照各运行一次，逐题比对输出摘要与风险代码。diagnosis.json 记录反馈失败类别、类型、频次与根因假设。控制组不稳定时阻断选择。未复现时不创建修复候选。普通题集不得声明 feedback 切片，该切片只接收审核文件中的案例。
2. 对可复现的值或类型错误，按类别从策略中各选一条规则生成独立副本和补丁。只允许替换 SKILL.md 或 references 下 JSON、Markdown、纯文本文件中的唯一片段。变更目录不可包含符号链接。超时、协议及安全异常需先查明原因。
3. 保留每次评分、补丁、decision.json、rejected.jsonl 和 board.html。复现、单一变更和独立重测共同提供原因证据。诊断本身只是假设。无修复、退步、变异漏检、否决或未修复反馈均不得送审。零退出码表示存在可送审候选。
4. 保存实验目录、反馈与策略版本、原提交和实际发布版本。候选不改原技能、不自动上线。配套评审核对修复机理、其他样本及回滚点，确认后把回归用例并入正式评测。再按同一口径核对真实使用与复发。

需要向 JoyStack 提交候选时，按[公开贡献流程](contributing.md)预览或配置 --auto-pr。开启后退出码还要求指定规则取得 PR 地址。

## 复测与阻断

使用含 check_replay 的 joy-test 版本。decision.json 顶层 stable 仅指基线对照，control.changed 列出变化题号。任一切片出现超时、退出异常、协议错误或安全否决时，blockers 按题号记录原因，即使另有可修复反馈也不生成候选。

每个初筛合格的候选额外执行一轮完整题集，沿用种子和单题超时。首轮保存在 NAME.json，复测保存在 NAME.replay.json。检查 attempts 中的 replay.changed、veto 和 gate。复测不一致的候选写入拒绝记录，不影响其他候选。以 decision.json 的 review 为准。两次一致不能估算长期失败率。
