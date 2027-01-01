---
name: joy-evolve
license: MIT
description: 从真实任务纠正、重复失败与返工发现问题，生成多种优化策略并独立复测，追踪合入后的效果、复发与社区经验。Use for feedback-driven skill evolution, candidate trials and post-merge monitoring.
metadata:
  author: 杨俊宁
  email: luozhu2021@gmail.com
---

# Joy Evolve

用户要求技能持续改进或有复发证据时使用。普通修复由 joy-build 负责，单次测试交 joy-test。目标是让下一次同类任务获得可核验改善。

已接入的任务按[真实使用闭环](references/field-cycle.md)运行 scripts/cycle.py。已授权的宿主在任务结束时调用 observe，后续纠正调用 correct。返回 awaiting_agent 时由当前 Agent 读取 request.json，自主提出多个假设和修改，再用 --reply 交给 learn 评分。目标版本采集到复发时重新诊断。缺少独立案例时先核实反馈，不把模型预测当期望。

1. 记录经授权的匿名任务编号、版本、失败类别、影响和验证人给出的期望。原文与原件留在业务边界内。合成反例和通过对照由独立方复核。开发、冻结、私有盲测、实际使用分别计数。按实际发送给适配器的输入排除重复反馈，避免同一输入同时担任反馈和独立对照。
2. 固定裁判、输入摘要、运行环境、随机种子和预算。用基线复现，缩小故障范围，记录假设和反证。未复现时保留记录，不能宣称已修复。裁判错误须重放两个版本。基线有执行异常或否决时暂停改写。初筛合格的候选须按相同条件复跑全部题目，输出摘要或风险变化时保留差异并停止该候选送审。
3. 在隔离目录生成最小候选、替代候选与无改动对照。允许使用审核规则，或在授权边界内由 Agent 自主提出仅修改 SKILL.md 的候选。禁止执行反馈文本。改动不能覆盖原件、裁判、盲测答案或用户安装。
4. 用 joy-test 的 compare_candidates.py 传基线和一个或多个报告。同一题必须实质修复，未解决失败、退步或安全否决禁止入选。评估质量通过后再比较相同预算下的成本、用时和改动范围。保留每个目录的输入摘要、补丁、失败证据、评测报告和选择理由，避免重复尝试同一失败补丁。
5. 交 joy-loop 独立复核，joy-verify 检查实际交付。记录上线前可回滚版本及恢复验证方法。发布按原仓库授权执行。复发、真实效果恶化或安全问题时暂停推广，在授权范围内恢复已核实版本、重跑受影响案例并核实运行端。将复发问题纳入下一轮。缺少真实样本时标明未知。

## 贡献到 JoyStack

经用户明确授权，按[公开贡献流程](references/contributing.md)把入选改动自动提交为 JoyStack 草稿 PR。默认仅本地运行。支持逐次审核差异或用 --auto-pr 预授权固定规则。核实官方模块基线、账户、实际变更与复测证据，禁止上传实验材料。交维护者独立复核，不自动合并或发布。

## 本地看板

需要可执行改进时，按[反馈与候选实验](references/experiments.md)用本模块的 `scripts/experiment.py`。从实际可用的 joy-test 模块取得评分器路径，显式传入。没有评分器时仍可读取已有报告，不把未经重测的修改评为通过。

```sh
python3 scripts/board.py baseline.json candidate.json --experiment decision.json --usage observed.json --out board.html
```

按时间顺序传入一个或多个可信成绩文件。每份包含 results 对象，使用公开案例 ID，逐题提供 passed、可选 slice。可选 commit、mode、grader、gate、veto、metrics、layers。指标按 numerator、denominator、value 记录。可选实验报告接受单个比较结果或包含 attempts 数组的报告，每项使用 eligible 和 failed。可选使用报告含 version、L5、blockers、veto 和 eligible，推广通过需 eligible 为 true，blockers 和 veto 都是空数组。未传使用报告则不作推广判断。看板生成静态 HTML，默认不覆盖文件，仅展示聚合数据、公开案例 ID 和版本摘要。文件仍应限于授权本地范围。不同口径只用于历史查看，不能凭图中变化认定提升。
