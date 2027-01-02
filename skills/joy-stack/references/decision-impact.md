# 从路径反查历史决策

修改代码、配置、依赖或测试输入前，用[只读扫描器](../scripts/decision_impact.py)检查拟改文件。改完用实际 Git 差异补扫，防止漏掉临时增加的文件。评审复用相同快照或按评审范围重跑。工具由 Agent 调用，不安装钩子、不执行记录里的命令，不自动更改 ADR。

## 给前提留下查找入口

先确认项目记录目录与格式。默认递归查找 `docs/adr` 下的 Markdown。为有实际影响的假设在原记录旁写一行，说明为什么要看该路径。例如某项缓存决策依赖调用方的重试行为和请求样本。

```markdown
- Watch: `config/client.yml` 重试次数影响重复请求比例，调整后复测两种策略。
- Watch: `tests/traces/` 新增请求序列可能出现反例，重跑双方。
```

使用仓库根目录相对路径。文件精确匹配，目录以 `/` 结尾，匹配其中任意层级。使用实际拼写与大小写，不展开通配符。不要为了扫描批量重写历史记录。旧记录中反引号包裹的路径和简单裸路径也会作为较弱线索。相对文档的链接、别名、变量、未写出的间接依赖都可能漏掉。

## 选定范围

以下从已发现的 joy-stack 目录运行，`repo` 指向目标项目。脚本只需 Python 3.9+ 和 Git。

```sh
# 动手前。重复 --path 添加拟改文件，保留工作区现有变化。
python3 scripts/decision_impact.py --repo "$repo" --path config/client.yml
# 动手后。默认分别收集已暂存、未暂存、非忽略的未跟踪文件。
python3 scripts/decision_impact.py --repo "$repo"
# 已确认的起点到 HEAD，再加工作区。指定自定义目录会替代默认目录。
python3 scripts/decision_impact.py --repo "$repo" --base "$base" --adr docs/adr --adr design/decisions
# 只看两个确定提交间的差异，排除本地修改。
python3 scripts/decision_impact.py --repo "$repo" --base "$base" --head "$head"
```

分支评审需先确认评审起点。例如要求按共同祖先比较时，用 `git merge-base` 核对共同祖先并把它的 SHA 传给 `--base`。脚本不会自行选择主分支。重命名按删除与新增两端查找。工作区扫描也会查被改删记录的暂存版和 HEAD 版，提交比较还会查起点被改删的记录。不会遍历整个提交历史。固定提交范围不叠加拟改路径。并行任务产生的匹配要核对归属。

稀疏检出时，未展开的已跟踪记录从索引读取，不恢复到磁盘。普通索引版本 `index` 用 `git show ":$record"` 回读。若记录有未解决的合并冲突，`index:1`、`index:2`、`index:3` 分别对应共同祖先、当前侧、合入侧。按实际存在的阶段用 `git show ":$stage:$record"` 回读，其中 `stage` 为数字。先核清冲突，不把任一侧当作已确认结论。

## 处理结果

1. 先看 `directories`、`records` 和 `counts`。退出码 2 表示扫描失败，核对仓库和引用，必要时人工查找。返回 0 表示完成扫描。记录为零时先确认项目是否另有目录，检查 `gaps` 中缺少明确路径、格式异常、链接或非 UTF-8 文件等缺口。未命中不能证明前提不变。
2. 按 `matches` 中的 `record`、`version` 和 `line` 读取原记录。版本为工作区、索引或提交 SHA。对照 `path`、`sources` 与 `premise`。优先查明确声明的 `watch`，再核对普通引用 `mention`。同一决定的多条证据合并说明，检查拟议、已采纳和被替代状态。
3. 沿真实调用链检查假设。仅移动文件且行为不变时说明依据，在获准范围内修正路径。发现前提可能变化时，按[方案对照与复审](stack-contract.md#方案对照与复审)重验或列明缺口。交接时写明“哪个变更涉及哪条决定、什么前提、用什么证据验证”，不要仅凭路径宣告决策失效。
