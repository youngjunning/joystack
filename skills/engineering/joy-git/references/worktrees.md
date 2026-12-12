# Worktree 生命周期入口

按名称发现 `joy-worktree`，从其安装目录读取 `references/worktrees.md`。工作树 CLI 与网页已经迁入该模块，SQLite 路径和命令参数沿用原契约。

旧调用者仍可运行本模块的 [CLI](../scripts/worktrees.py) 或[网页入口](../scripts/worktree_web.py)。标准套件布局会定位同一套件的 `joy-worktree`。宿主将模块独立挂载时，使用宿主发现的绝对路径设置 `JOYSTACK_WORKTREE_SKILL_DIR`，或直接运行新模块入口。
