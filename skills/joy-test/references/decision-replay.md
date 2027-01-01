# 重放方案对照

当团队以“在约定输入上逐项不差，至少一项更好”为由淘汰备选，复查时要回答两个问题。旧例子还能说明优势吗？其他输入上出现了哪怕一处劣势吗？这套规则只适用于两个合格方案、有限输入和确定的逐项比较。加权平均、带噪测量、需要用户判断的成本取舍沿用各自标准。

## 运行一个可推翻的选择

从本 Skill 目录执行。示例比较两种缓存淘汰策略，缓存最多保留两个键，每条请求序列从空缓存开始，命中次数越多越好。每个字符是一次访问。输入清单只代表这次试验。

```sh
out=$(mktemp -d)
python3 examples/cache_trial.py abaca abacaa abc --save abaca > "$out/old.json"
python3 scripts/replay_decision.py "$out/old.json" --max-invalidated 1

python3 examples/cache_trial.py abacaa abc > "$out/removed.json"
python3 scripts/replay_decision.py "$out/old.json" "$out/removed.json"

python3 examples/cache_trial.py abaca abacaa abc abacb > "$out/added.json"
python3 scripts/replay_decision.py "$out/old.json" "$out/added.json"
```

第一次比较 LRU 在两条序列上获胜，保存了 `abaca`。第二次删掉它，`abacaa` 仍以 3 比 2 获胜，结果为 `replace`。第三次保留原有输入，增加 `abacb`。这一次 FIFO 以 2 比 1 赢下新输入，结果为 `reopen`，预期退出码为 1。两个旧优势仍在，总分也仍领先，原来的逐项优势已经不成立。

## 换成项目里的试验

1. 对照实际调用接口，固定两个实现、依赖、复位步骤、硬门槛、独立判定规则和同分处理。先从需求定义输入清单，再运行双方。硬门槛单独检查，一次违规即可淘汰。查证改变了约定就更新前提并重跑双方。只运行已审查、获准的项目命令。
2. 用项目测试程序导出下面的 JSON。每次使用稳定输入身份，例如规范中的原始输入内容或其摘要，避免用可变行号。不同输入换 ID，相同输入改期望值时重新计分。保留原始输出、门槛证据和复建命令，记录关联的源文件、配置与版本。脚本只读数据，无法验证输入清单是否真实完整、两边是否真的复位或运行。
3. 首次调用只传原始文件。得到 `record` 后，将选取的胜例 ID 写入该快照的 `examples` 并核对，再冻结快照。只有 `record` 支持这一项严格偏好。`counterexample` 表示存在劣势，`no_preference` 表示全部打平。
4. 当变更触及前提，重验双方资格。默认在新清单上完整重跑。若有充分证据证明部分结果未变，可由外部测试程序合并已验证的旧值和新观察，再提交完整矩阵。新增、所涉依赖变化和需重评分的项不能直接沿用。无法证明映射或覆盖时重建清单，未核实的观察留空缺，不能当作平局。用原始和当前文件调用脚本，把结果交回评审。再次复审前保存新基线与例子并保留原记录。

```json
{
  "pair": ["LRU-v1", "FIFO-v1"],
  "premises": {"capacity": "2", "utility": "hits-v1"},
  "gates": [true, true],
  "cases": ["abaca", "abacaa", "abc"],
  "scope_verified": true,
  "scores": {"abaca": [2, 1], "abacaa": [3, 2], "abc": [0, 0]},
  "examples": ["abaca"]
}
```

- `pair` 按选定方案、备选方案排列，使用固定版本。换实现或对调顺序要建新基线。`premises` 映射前提到版本，脚本报告变化的键，不从差异猜测影响范围。
- `gates` 与 `scores` 均按相同顺序给出。门槛用布尔值，未知用 `null`。分数使用整数效用，越大越好。其他确定的比较可先无损转为胜、平、负对应的 [1,0]、[0,0]、[0,1]。只提交已核实属于当前范围的成对观察，未执行的 ID 留在 `cases` 中且从 `scores` 省去。
- `scope_verified` 表示已独立确认清单完整，未确认填 `false`。`examples` 可省略，等同未存例子。复审只跟踪旧快照保存的胜例，`surviving_examples` 表示本次仍胜的旧例。

## 读复审结果

| 动作 | 需要的证据 | 交接 |
| --- | --- | --- |
| `reclassify` | 任一硬门槛失败 | 先处理资格，停止比较分数 |
| `reopen` | 双方合格，至少一处核实的劣势，即使其他输入尚未完成 | 提交反例和未查范围，不能据此直接切换 |
| `unresolved` | 门槛未知，或未发现劣势但范围为空、覆盖不明或缺分 | 补查缺口 |
| `keep` / `replace` | 双方合格、覆盖完整、无劣势且仍有胜例 | 尚有旧例获胜就保留，否则换用当前胜例 |
| `withdraw` | 双方合格、覆盖完整、全部平局 | 撤回严格偏好，若保留实现另记理由 |

退出码 0 表示支持原方向的逐项优势，1 表示其他判定，2 表示数据或调用有误。若下一次变更最多使 m 个旧观察失效，现有 k 个胜例，`--max-invalidated m` 建议保存 min(k, m+1) 个不同胜例。这样只要还有不变的旧胜例，至少能直接展示一个。这个保证只管一次变更和例子展示，排查新劣势仍需覆盖所有可能受影响的输入。未指定时仅推荐一个，不预测变更范围。
