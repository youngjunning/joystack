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

## 查找与交接

从本 Skill 的实际目录运行 [工作树 CLI](scripts/worktrees.py)。需要同时安装 `joy-stack`。宿主分别挂载两者时，通过 `JOYSTACK_CORE_SKILL_DIR` 指向已发现的核心目录。已有目录时只查看指定目录；已知仓库时限定盘点范围。人也可以使用[本机网页](scripts/worktree_web.py)维护同一台账。

```sh
python3 "$SKILL_DIR/scripts/worktrees.py" show --path "$WORKTREE" --json
python3 "$SKILL_DIR/scripts/worktrees.py" list --repo "$REPO" --search "$TICKET" --json
python3 "$SKILL_DIR/scripts/worktree_web.py" --no-open
```

人交接任务时说明用途、会话、目标分支、平台状态的观测时间和下一步。Agent 从结构化记录读取相同字段，同时检查 Git 读取错误、占用和清理阻塞。用途未知的目录维持未知；平台对象由所属适配器回读后，通过 `update --delivery-link` 写入。台账默认在 `~/.joystack/state/joystack.sqlite3`。

## 生命周期

1. **盘点与登记。** `list` 只读；`scan` 保存盘点快照。确认已有 linked worktree 的用途后用 `register` 登记。用 `update` 维护任务阶段、交付关联与保留原因。
2. **创建准入门。** 优先当前 checkout 或可复用 worktree。确需新建 worktree 时，先逐项核对路径暂存、当前任务分支、补丁迁移、等待现有 checkout，以及全部已有 worktree；只读计划同时绑定主目录、目标 ref、脏路径与预计合回路线。向人展示仓库、路径、分支、基线和理由，取得当前计划的人工确认后才可执行 `create --apply`。回读 Git 和台账，立即告知创建结果。
3. **任务验收通过即合回。** 在本轮交付前，分别确认主 checkout 路径和项目日常使用的目标分支；主目录停在任务分支，不等于日常目标已有成果。用 `show --path "$WORKTREE" --json` 读取 `primary_checkout`、已登记的 `target` 和 `handback_action`，立即交给 `joy-git` 完成目标采用及主目录回收。回读日常目标分支、主目录当前分支和 HEAD 的包含关系后，才可报完成或标 `done`；仅有任务分支推送或主目录路径正确都不算合回。Agent 不切换主 checkout 的分支；需要切换时保持 `merge` 并交给人操作。主目录无关未提交内容不阻塞安全快进；实际重叠、Git 操作或历史冲突须报告并续接。详细动作见[合回步骤](references/worktrees.md#任务验收后的合回)。
4. **关闭。** 核验主目录后记录 `done`，再检查会话占用并按具体授权关闭。`cleanup-plan` 与 `close --path` 默认仅预览，保留分支。

完整字段、准入证据、SQLite 迁移、失败恢复和关闭参数见[生命周期协议](references/worktrees.md)。

[行为检查](references/behavior-checks.md)覆盖目录复用、人工确认、失败恢复与关闭前置条件。
