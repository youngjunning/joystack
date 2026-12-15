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

本地工作台的 `#board` 只显示明确登记的任务，人可在页面维护；Agent 通过 `joy-stack` 的 `ledger.py board list/create/update` 读写相同记录。工作树用途与交付记录在“工作树与交付”页，创建或登记工作树不会自动产生看板任务，其台账阶段也不代表实时 Git 验证。工作台还显示 Ollama 委派、调用用量与 Spotlight 脱敏图册；可打开 `#local-model` 查看本地模型记录，或打开 `#evidence` 搜索图片、查看大图并下载脱敏归档图。图册只经受会话保护的本机接口读取已索引脱敏图；图片缺失需交回 Spotlight 检查归档。macOS 需要登录后持续可用时，使用 `worktree_web.py --install-service` 注册 `launchd` 保活；`--remove-service` 停用。

本地工作台默认固定在 `127.0.0.1:8765`；重复执行启动命令会复用同一服务并只打印地址，不会再打开浏览器页面。需要其他端口时显式传 `--port`，端口被占用时不自动换到随机端口。

需要按时间回看项目时打开本地工作台的 `#timeline`。先选项目，再按最近日期、记录类型查看任务、工作树、交付状态快照、应用变更快照和最近七天能按工作目录归属的 Codex 会话。同次查询的应用变更折为一张卡片；未登记到工作树的变更只在项目层展示。工作树卡片只标已登记的直接交付关联数，不推断相邻记录的因果关系或工作树已合并。每段顶层会话显示最近提问与最近消息，可展开读取最近 50 条文字原文；子 Agent 会话不作为用户发言展示，Codex 工具输出、附件和注入的工作区指令不进入页面。同名仓库按仓库 ID 分开；只写项目名且无法唯一归属仓库的任务单列为「未指定仓库」。每类最多展示最近 200 条并标出截断；目录未登记或超出七天范围的对话不显示。时间线只读，台账不是完整历史；需要核对实时 Git 或平台状态时交回本模块的 `show/list` 和所属平台适配器。

## 生命周期

1. **盘点与登记。** `list` 只读；`scan` 保存盘点快照。确认已有 linked worktree 的用途后用 `register` 登记。用 `update` 维护任务阶段、交付关联与保留原因。
2. **创建准入门。** 优先当前 checkout 或可复用 worktree。任务文件可分时，即使分支有其他未推送提交，也先原地提交本任务文件；推送历史含其他任务时交给 `joy-git` 从最新目标基线只交付本任务，不据此新建目录。Agent 确需自建时，逐项核对原地方案和已有 worktree，展示计划并取得本次人工确认，才可执行 `create --apply`。宿主创建则使用宿主入口，JoyStack 只在创建后回读与登记。
3. **任务验收与成果采用。** `show --path "$WORKTREE" --json` 给出目标采用情况。JoyStack 自建目录按[合回步骤](references/worktrees.md#任务验收后的合回)核验主 checkout。Codex 托管目录由宿主执行 Handoff。任务需要提交 PR/MR 时，先把成果交回主 checkout，再走 `joy-git` 的主目录提交门禁。宿主管理目录达到目标采用时可记录 `done`。
4. **关闭。** JoyStack 自建目录核验主目录后按授权关闭。已认领但来源不明的目录，删除前还须确认不受宿主管理。Codex 托管目录由 Codex 关闭与恢复；JoyStack `close` 拒绝删除。`cleanup-plan` 与 `close --path` 默认仅预览。

完整字段、准入证据、SQLite 迁移、失败恢复和关闭参数见[生命周期协议](references/worktrees.md)。

[行为检查](references/behavior-checks.md)覆盖目录复用、人工确认、失败恢复与关闭前置条件。
