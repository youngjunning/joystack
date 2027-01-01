# 从本地实验贡献到 JoyStack

默认仅在本机实验。用户明确授权公开一项改进后，才选择下列一种方式。草稿 PR 和 fork 上的提交都对外可见。不要把使用技能、确认反馈或同意本地改写当成公开授权。

适用于官方 youngjunning/joystack 的单个模块。使用 Python 3.10+、同版本的可信 joy-test 和 joy-evolve、登录 github.com 的 GitHub CLI。账户需要向自己的公开 fork 写入内容和向上游创建 PR 的权限。使用者先准备同名直属 fork，维护者可用上游本身。贡献程序不会修改本机 Git 工作区。

## 逐次审核

在 joy-evolve 根目录运行。ENGINE 指向可信的 joy-test/scripts/evaluate.py。示例使用名为 clarify 的入选规则，目标是 joy-test。先运行[反馈实验](experiments.md)，再离线预览。

```sh
python3 scripts/contribute.py --engine "$ENGINE" --trial trial-001 --module joy-test --candidate clarify
```

独立核对 diff 的公开性、通用性和正确性。将输出的 approval 复制给 APPROVAL，OWNER 填当前 GitHub 登录名。首次需要新建公开 fork 时可显式追加 --create-fork。若 fork 尚未就绪，待创建完成后不带该选项重试。

```sh
python3 scripts/contribute.py --engine "$ENGINE" --trial trial-001 --module joy-test --candidate clarify \
  --owner "$OWNER" --publish "$APPROVAL"
```

## 按规则预授权

用户可为自己的自动化任务预先审核 policy.json 中的目标文件、原文和替换文本。用以下命令查看文件摘要，把审核时的固定值与模块、账户和规则名一起存入受信任的任务配置。不要在每次执行时从待运行文件自动计算授权值。撤销时从任务移除 --auto-pr。用户的调度器决定何时运行。

```sh
python3 -c 'import hashlib,pathlib; print(hashlib.sha256(pathlib.Path("policy.json").read_bytes()).hexdigest())'
```

在已有 fork 上，给[实验命令](experiments.md)追加以下参数。每轮使用新的输出目录。

```sh
--auto-pr joy-test "$OWNER" clarify "$APPROVED_POLICY_SHA256"
```

仅指定规则入选、复测一致且实际修改与已批准的唯一替换相符时才提交。即使其他规则入选，指定规则未通过仍返回非零。decision.json 记录本地评测，pull-request.json 单独保存确认的 PR 地址。摘要用于检查变化，无法替代信任隔离或证明报告真实。只在可信环境运行，禁止让候选、外部反馈或不可信适配器控制授权参数或访问凭据。

## 公开范围与失败恢复

- 基线所有文件必须与官方 main 上的目标模块一致。安装副本若有额外文件或版本已落后，在干净的官方模块上重新实验。不得把本地业务技能或私有改动搬进公开仓库。
- 只写一份 SKILL.md 或 references 下已有的 Markdown、文本、JSON 文件。GitHub 接收完整变更文件、账户身份、派生分支名和固定的提交与 PR 说明。反馈、适配器、题目、日志、看板、补丁文件和实验报告不随请求上传。用户须自行确认替换内容不含隐私。
- 目标固定为 youngjunning/joystack 的 main。分支按修改摘要命名。中断后用同一实验重试，已有分支须匹配父提交和整棵文件树。已关闭、被修改或基线过期时停止，检查远端后再决定。网络错误可能发生在远端写入之后。
- 维护者独立复核并验证，补充适用的公开回归案例、目录或协议。草稿不代表通过审核，不自动合并、安装或发布。
