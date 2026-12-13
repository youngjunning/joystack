---
name: joy-worktree
license: MIT
description: 盘点、登记和续接 Git 工作树；任务验收通过时立即路由合回项目主目录，再核验安全关闭。通过主栈 SQLite 台账登记用途、交付关联和经人工确认的隔离计划。 Inspect Git worktrees, track tasks and delivery links, plan isolation, and verify safe cleanup.
metadata:
  author: 杨俊宁
  email: luozhu2021@gmail.com
---

# JoyStack · Worktrees

有人问“这个目录在做什么”“这个 MR 对应哪棵工作树”“能不能收回目录”，或 Agent 需要隔离、续接或交接任务时使用本模块。输入可以是仓库、精确目录、任务、会话或交付单号。输出包含 Git 现场、SQLite 中登记的任务、观察到的交付状态、保留原因及清理阻塞。

Codex 等宿主创建的 worktree 由宿主管理创建、会话 Handoff、快照恢复和删除。JoyStack 增强其任务与交付台账、Git 事实核对；登记 Codex 托管目录时标明 `--source codex-managed`，不调用 JoyStack 的 `create` 或 `close` 接管其生命周期。仅凭路径位于 `$CODEX_HOME/worktrees` 不能判断归属。

## 查找与交接

从本 Skill 的实际目录运行 [工作树 CLI](scripts/worktrees.py)。需要同时安装 `joy-stack`。宿主分别挂载两者时，通过 `JOYSTACK_CORE_SKILL_DIR` 指向已发现的核心目录。已有目录时只查看指定目录；已知仓库时限定盘点范围。人也可以使用[本机网页](scripts/worktree_web.py)维护同一台账。

```sh
python3 "$SKILL_DIR/scripts/worktrees.py" show --path "$WORKTREE" --json
python3 "$SKILL_DIR/scripts/worktrees.py" list --repo "$REPO" --search "$TICKET" --json
python3 "$SKILL_DIR/scripts/worktree_web.py" --no-open
```

人交接任务时说明用途、会话、目标分支、平台状态的观测时间和下一步。Agent 从结构化记录读取相同字段，同时检查 Git 读取错误、占用和清理阻塞。用途未知的目录维持未知；平台对象由所属适配器回读后，通过 `update --delivery-link` 写入。台账默认在 `~/.joystack/state/joystack.sqlite3`。

本地工作台的 `#board` 只显示明确登记的任务，人可在页面维护；Agent 通过 `joy-stack` 的 `ledger.py board list/create/update` 读写相同记录。工作树用途与交付记录在“工作树与交付”页，创建或登记工作树不会自动产生看板任务，其台账阶段也不代表实时 Git 验证。工作台还显示 Ollama 委派、调用用量与 Spotlight 文字索引；可打开 `#local-model` 查看本地模型记录。macOS 需要登录后持续可用时，使用 `worktree_web.py --install-service` 注册 `launchd` 保活；`--remove-service` 停用。页面只提供私有归档的元数据，不对外提供图片。

## 生命周期

1. **盘点与登记。** `list` 只读；`scan` 保存盘点快照。确认已有 linked worktree 的用途后用 `register` 登记。用 `update` 维护任务阶段、交付关联与保留原因。
2. **创建准入门。** 优先当前 checkout 或可复用 worktree。任务文件可分时，即使分支有其他未推送提交，也先原地提交本任务文件；推送历史含其他任务时交给 `joy-git` 从最新目标基线只交付本任务，不据此新建目录。Agent 确需自建时，逐项核对原地方案和已有 worktree，展示计划并取得本次人工确认，才可执行 `create --apply`。宿主创建则使用宿主入口，JoyStack 只在创建后回读与登记。
3. **任务验收与成果采用。** `show --path "$WORKTREE" --json` 给出目标采用情况。JoyStack 自建目录按[合回步骤](references/worktrees.md#任务验收后的合回)核验主 checkout；Codex 托管目录可在 worktree 内完成分支与 PR，目标已采用即可记录 `done`，需要进入 Local 时由宿主 Handoff。
4. **关闭。** JoyStack 自建目录核验主目录后按授权关闭。已认领但来源不明的目录，删除前还须确认不受宿主管理。Codex 托管目录由 Codex 关闭与恢复；JoyStack `close` 拒绝删除。`cleanup-plan` 与 `close --path` 默认仅预览。

完整字段、准入证据、SQLite 迁移、失败恢复和关闭参数见[生命周期协议](references/worktrees.md)。

[行为检查](references/behavior-checks.md)覆盖目录复用、人工确认、失败恢复与关闭前置条件。
