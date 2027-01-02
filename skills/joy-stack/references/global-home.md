# JoyStack 全局目录

JoyStack 持久运行数据默认放在当前运行环境解析出的用户家目录下的 `.joystack`。脚本通过 `Path.home()` 解析家目录；遵循当前环境的 home 信息，不写死账号或宿主路径，不从 cwd、仓库路径或工作区反推家目录。下文 `~` 只表示这个环境家目录。

`JOYSTACK_HOME` 是明确的 JoyStack 数据目录覆盖，不会修改或重新定义家目录。只有平台配置、用户明确指定或隔离测试时使用。模块按用途使用子目录，不各自在宿主配置目录里创建一套状态。

当前落地结构：

```text
~/.joystack/
└── state/
    ├── joystack.sqlite3
    ├── exports/
    ├── runtime/
    ├── logs/
    ├── backups/
    └── recovery/

$CODEX_HOME/worktrees/            # 未配置 CODEX_HOME 时是 ~/.codex/worktrees/
└── <repo>-<repository-id>/
    └── <task-slug>/              # JoyStack 自建 Git worktree
```

- Skills 源码和发现入口继续遵循用户已有安装约定；这个目录存运行数据，不复制一套 Skills 或配置宿主。
- 平台独立挂载各技能时，按名称发现并加载对应入口；跨技能不拼接相邻目录。相对路径仅用于该技能自己的配套文件；它们从该技能实际入口解析。缺模块或文件时报告缺项，不按本机账号路径猜文件、不另建副本或擅自安装。
- `joy-stack` 统一维护 SQLite 表、锁、迁移和桌面兼容视图。通过[台账 CLI](../scripts/ledger.py)运行 `status` 可只读查看全库摘要。独立挂载时，通过 `JOYSTACK_WORKTREE_SKILL_DIR`、`JOYSTACK_SPOTLIGHT_SKILL_DIR` 指向已发现的领域模块，通过 `JOYSTACK_CORE_SKILL_DIR` 指向核心。`joy-git` 负责工作树生命周期；详细操作见 worktree 生命周期（按技能名发现 `joy-git`，再从其实际目录读取 `references/worktrees.md`）。其他模块调用同一入口，不建立另一份 worktree 清单。
- `init` 是显式初始化动作：创建当前需要的目录和空台账，保留已有记录；普通查询和创建计划不初始化目录。不预建未实现的日志、缓存或服务目录。
- 已有 `.joystack/worktrees` 分组目录、散落目录或宿主管理的 worktree 保留原路径，先盘点、确认用途后登记。新根目录只约束经人工确认后新建的目录，不授权搬迁旧目录。Codex 只能管理人已确认由它创建的 worktree；共用目录不转移 JoyStack 任务的清理责任。
- 台账只存本机必要任务信息，不纳入项目源码、公开 Git 或内容索引；不能用文件锁、目录年龄、提交时间推断会话活跃。读写失败保留现场，不重置记录。

升级仍在顶层存放 `worktrees.sqlite3` 或 `worktrees.json` 的布局时，停止旧客户端和工作树网页，运行 `ledger.py migrate-state` 预览，再用 `ledger.py migrate-state --apply` 移动文件。操作保留原库、备份及恢复材料的内容，遇到同名目标停止，未知文件留在原处。只读桌面客户端需改读 `exports/worktrees.json`。快照放在 `exports/`，进程状态和并发锁放在 `runtime/`，网页日志放在 `logs/`。历史文件放在 `backups/`，人工恢复材料放在 `recovery/`。各目录在有内容时创建。

Spotlight 的截图索引、主题、关系和文章引用写入同一个 `joystack.sqlite3`。私有图片库和复核暂存包放在 `JOYSTACK_HOME/spotlight` 与 `JOYSTACK_HOME/spotlight-staging`。早期独立 SQLite 索引须先在旧根运行 `ledger.py spotlight --root OLD_ARCHIVE import-index`，然后运行 `ledger.py migrate-spotlight` 预览，再用 `--apply` 搬迁目录并更新索引及旁证中的路径；旧 `spotlight-private` 复核材料归入 `spotlight-staging/legacy-private`。受限宿主须先核实共享数据库、图片库和暂存目录的真实路径均获准且适合存储私有素材；若需覆盖，使用获准的 `--root` 和 `--staging-root`。

以后模块确有持久运行数据时，也使用这个根目录并说明目录用途、恢复和清理条件；独立产品的用户数据仍归其产品，不因为使用 JoyStack 就迁移过来。

## 看板任务操作

用 `ledger.py board list` 查找现有任务和阶段，再用 `board create` 或 `board update` 记录。更新须带已读版本，在阶段变化时同步下一步，完成验收后才标为 `done`。需要跨阶段续接的工程任务适用此规则，各类工作树共用同一流程。简单问答无需登记。使用 `ledger.py status --json` 读取存储位置和记录数。

## Delivery attention

经用户启用的交付适配器在 `state/exports/delivery-attention.json` 原子替换当前待处理快照。当前入口接收一个适配器，快照包含 `version: 1`、`provider`、`observed_at` 和 `items`。每项提供 `project`、`kind`、`reference`、`reason`、`next` 和带时区的 `observed_at`，可补充文本数组 `details` 和来源地址 `url`。只保存当前待处理项和必要的定位信息；同一问题重复出现时更新原项。查询或发布失败时保留上次快照与原观测时间。适配器停用时移除此投影文件，保留所属平台原始记录。

工作台在 `#attention` 通过受会话保护的本机接口读取快照。这个视图由既有平台状态派生，可重新生成。刷新只重读本机文件，任务阶段、实时门禁和平台写入仍由各自入口负责。

## 受限平台

平台只允许当前工作区读写时，由调用层读取平台明确给出的边界，设置 `JOYSTACK_WORKSPACE`，或在脚本子命令前传 `--workspace`。边界不是家目录，不因设置边界自动改 JoyStack 位置：

- 环境家目录与 Codex worktree 根目录在允许区域内：分别使用 `.joystack/state` 和 `$CODEX_HOME/worktrees`。
- 环境家目录不在允许区域内：停止目录写入并报告不兼容；只有平台或用户明确给出覆盖位置时设置 `JOYSTACK_HOME`，不静默搬到 cwd、不自行改 HOME。
- 在执行 Git 或创建/登记之前校验真实路径：当前 cwd、JoyStack home、台账和锁文件、Codex worktree 根目录/目标目录、Git directory/common-dir 均须在指定工作区内；创建分支也检查实际 ref 与 reflog 路径。`--index`、`--root` 和已存在的符号链接不豁免检查；附加工作树在内但其 common-dir 在外时也拒绝。
- 盘点可显示 Git 提供的工作区外目录条目，但不读取其状态或进入目录；标为边界阻塞。台账有越界路径或仓库读取失败时明确报告，不当作空列表，不重置旧记录。
- 测试在 `JOYSTACK_WORKSPACE` 设置时使用工作区内的临时目录；未设置时才使用系统临时目录。夹具清除继承的 Git 路径重定向，并限定虚拟仓库发现范围；拒绝测试仅向产品子进程显式注入重定向。运行测试也遵守平台授权，不因为这是测试而访问外部用户数据。

调用示例（变量由平台确认，不自行把任意 cwd 认定为授权边界）：

```bash
python3 "$SKILL_DIR/scripts/worktrees.py" --workspace "$JOYSTACK_WORKSPACE" list --repo "$REPOSITORY" --json
```

这些检查是操作前校验，不是安全沙箱；原生 Git 的 hooks、filters、fsmonitor 或并发路径变化仍可能带来外部副作用，必须由平台执行权限/沙箱约束。调用层在权限不能证明满足时只读或停止，不用脚本参数绕过平台。提交、推送、合并、删除与安装各自需要已有授权；安装 JoyStack 不自动授予它们，模块中的自动交付仅在平台允许且项目授权满足时适用。
