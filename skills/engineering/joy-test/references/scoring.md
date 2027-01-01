# 独立评分与输出变异

反馈实验使用 compare_candidates.py 中的 check_replay(first, repeat) 核对同一技能树的两份适配器报告。先检查运行条件与题目指纹，再比较逐题输出摘要、判定、风险、变异和总门禁。changed 列出结果变化的题号。即使两次评分都在数值容差内，输出摘要变化仍表示未复现。耗时和 Token 波动不影响一致性。stable 只表示复现，送审还要求 gate 通过。

选取一个只含待测文件的可信技能目录、一个独立的可信 Python 适配器和仓库外的合成题集。工具只用 Python 3.10+ 标准库。示例命令从 joy-test 根目录运行。

```sh
python3 scripts/evaluate.py --skill "$SKILL" --adapter "$ADAPTER" --suite suite.json --out score.json --timeout 30 --seed 41
```

题集为非空 JSON 数组。例如：

```json
[
  {"id":"title","category":"case","input":"draft","expected":"DRAFT","mutants":["draft","DrafT"]},
  {"id":"count","input":"items","rule":"numeric","tolerance":0.01,"expected":4,"mutants":[3,5],"slice":"frozen"}
]
```

- 每题在全新的技能副本中执行，适配器读取当前目录，stdin 只收该题的 input，EVAL_SEED 为固定种子。stdout 必须输出单个 JSON 对象，例如 `{"answer":"DRAFT","veto":[]}`，可附实测 tokens 整数。veto 是可信适配器独立观察到的风险代码列表；禁止由被测模型自行判定。适配器须在待测目录之外，使用绝对路径或明确解析后的路径，按模型、工具、预算和依赖固定适配器版本。
- exact 默认逐值精确比较，键顺序无关，区分布尔值和数字。unordered 对数组忽略顺序且保留次数。numeric 使用绝对容差。每题都必须通过正向参考检查。
- mutants 为人工确认应当拒绝的错误输出。用相同评分器逐个打分，任何漏检均拦截。重复或与期望完全相同的样本被拒绝。无变异时检出率缺测。测试范围限交付输出，源码变异和真实运行环境另测。
- 超时、进程异常、协议错误、答案类型或内容错误、风险否决均单独记录。报告只保留指纹、公开标签、结果和计量。全部案例通过且无否决和漏检才返回 0。零成本与未测量分开，失败耗时与已知 Token 均计入总量。
- 每次用新路径保存报告，配对时使用 compare_candidates.py 比较基线和候选。检查真实依赖版本和授权，不能把摘要等同于可信签名。临时副本只防止正常任务互相污染。对不受信任的代码必须在额外的进程、网络和文件系统沙箱内运行，不挂载答案和客户资料。
