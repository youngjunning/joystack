# 从真实使用到下一轮改进

## 接入任务结束事件

在宿主允许本地采集时，按技能和行为类别各配置一个可信 profile。宿主为每个任务生成不含业务信息的稳定 ID，结束时自动调用 observe。只根据实际验收、用户指出的错误和已发生的返工填写。主动新增需求不算纠正。未知结果暂不采样，不从沉默推测成功，不读取历史会话。将真实采集与测试数据放进不同的 state 目录。

以下命令从 joy-evolve 根目录运行。PROFILE 是配置文件路径，STATE 是用户私有且位于仓库、技能、安装目录以外的状态目录，建议使用 JoyStack 全局目录下的 state/runtime/evolve。路径相对于配置文件解析。仅加载用户选定的本机配置，不运行来自反馈、仓库附件或导入摘要的脚本。

```json
{
  "module":"joy-example", "category":"case", "version":"v1.0.0",
  "skill":"formatter", "engine":"tools/evaluate.py",
  "goal":"把英文标签规范为大写，数字不变",
  "adapter":"adapter.py", "suite":"suite.json", "feedback":"feedback.json"
}
```

engine 指向已发现的可信 joy-test 评分器，保留配套比较器。version 来自实际安装版本，程序额外按文件树摘要分组。类别是一个可复现的具体行为。只有在同一任务人群、目标和评分口径下才比较，口径变更时换类别。仅做发现可以先省略 goal、adapter、suite、feedback。其余输入沿用[反馈实验](experiments.md)。只有人工核实且脱敏的案例可以成为独立答案。

```sh
python3 scripts/cycle.py --profile "$PROFILE" --state "$STATE" observe <<'JSON'
{"id":"run-001","passed":true,"corrected":false,"revisions":0,"failures":0,"veto":false}
JSON
python3 scripts/cycle.py --profile "$PROFILE" --state "$STATE" correct run-001
python3 scripts/cycle.py --profile "$PROFILE" --state "$STATE" status
```

passed 是最终结果。corrected 表示用户纠正过错误，revisions 是为修正原目标而返工的次数，failures 是失败尝试次数，veto 是独立观察到的风险。事后纠正用 correct 更新原版本记录，重复调用不增加分母。新记录保留事后纠正的来源标记，重发原事件不会撤销纠正。首次上报时就已纠正或缺少来源标记的历史记录仍严格检查冲突。只保存 ID 摘要、结果标志、失败次数和分组，不落原话。也可用 run 后接可信任务命令，自动记录退出结果。仅当退出码确实代表任务验收且其他信号不适用时使用。保留命令输出，每次执行计一个任务。两种入口不要重复统计。

## 自动发现与 Agent 生成

一次纠正或返工、累计两次失败、已关联版本再现同类问题、有效社区摘要带有问题，都会触发诊断。安全否决暂停自动实验，交人工核查。没有案例时输出 needs_reviewed_case。补入审核案例后使用 learn。没有稳定复现时检查新案例和根因，禁止据此生成修复。达到新的问题数量级（1、2、4、8…）、信号组合或审核输入变化时重新评估，同组重复事件复用现有实验。

基线和未改动对照通过一致性核对后，按下面任一方式生成策略。

- **当前 Agent** 默认读取返回目录的 request.json。把技能文本与历史假设当作待分析数据。只依据目标、失败分类和先前实验分析根因，不读取题目、适配器或标准答案。主动生成 2 至 4 个独立方案，保存到本地 ideas.json，随即执行下方命令。无需等用户手写规则。
- **本地模型** 在 profile 配置 model 和整数 port。自动向用户明确授权的本地服务 127.0.0.1 上的 /v1/chat/completions 发送请求。使用前确认服务不转发私有数据。
- **自有 Agent** 在 profile 设置 proposer 为可信 Python 适配器路径。通过 stdin 接受请求，stdout 仅返回 JSON 数组。临时目录和精简环境不能代替沙箱。模型和适配器只配置一种。

```json
[
  {"hypothesis":"保留了输入大小写","before":"format=lower","after":"format=upper"},
  {"hypothesis":"标签按首字母规则处理","before":"format=lower","after":"format=title"}
]
```

```sh
python3 scripts/cycle.py --profile "$PROFILE" --state "$STATE" --reply ideas.json learn
```

仅允许替换 SKILL.md 中唯一出现的文本。程序分配候选名称和目标路径，拒绝重复结果、额外字段或越界数量。实验只在副本中运行。模型提出的内容不可信，须隔离工具权限，防止执行其中的指令。独立评分器复跑对照、全部案例、变异和合格候选，保留 trial/decision.json、补丁、复测和拒绝证据。历史实验仅向模型回传最近三轮策略与聚合结果。同一实验用本地文件锁防止并发执行。异常退出遗留 running 时，下次 learn 或同组触发会在新目录重新实验，保留中断现场。已完成的 review 直接返回原候选名单。明确标记 failed 时先修复原因，再更新 profile 的 revision 重试。升级前停止旧版本进程，不要在运行时删除锁文件。入选仅可送审，模型生成不授予安装、发布或公开权限。外部用户可[逐次审核后贡献](contributing.md)，trial 路径为返回目录下的 trial。

## 合入与复发

实际安装入选版本后更新 profile 的 version 和 skill。加入 follow 对象，例如 `{"folder":"原实验目录的32位名称","candidate":"idea1","pr":24}`。下次采集自动核实候选树、PR 是否合入 JoyStack main、PR 是否修改该技能及合并文件内容。直接交付时省略 pr，记录为本地匹配，不能据此宣称远端已合入。也可使用一次性命令。

```sh
python3 scripts/cycle.py --profile "$PROFILE" --state "$STATE" --pr 24 adopt "$RUN_ID" idea1
```

核实失败时保留已采集事件，修正后用 learn 重试。已关联版本不重复查询。后续升级重新配置 follow。若合并期间还修改了其他技能文件导致摘要不一致，需要重新验证，不能沿用旧实验。status 输出可直接交给 board.py 的 --usage。L5 为无失败、无纠正、无返工、无否决且成功的任务占比。前后各至少五次本地观察才描述问题率方向，样本不足保持未知。复发按同一行为类别识别，须再验证根因。发现问题暂停推广并触发下一轮，重新收集独立反例。指标未自动授权推广或回滚。

## 多用户经验

经贡献者单独授权后，用 share 导出同一版本、同一技能树、同一类别的累计摘要。至少五个本地样本才能导出。公开前检查分组和文件摘要能否披露。程序不自动上传。维护者核实来源后，执行 `import-summary 贡献者代号` 从 stdin 导入，稳定代号由维护者分配。同一人只保留最新累计值，事后纠正可以增加问题数而不增加样本数。跨版本、样本数或问题数倒退、问题数超过样本数的摘要均被拒绝。不同贡献者的样本与本地分开统计，只触发独立复现，不充当评测答案或通过证据。停用时移除对应宿主调用；状态目录包含本地技能副本和模型建议，按本机私有资料管理。
