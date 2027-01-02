# 工作树生命周期

新建独立任务分支前，先按项目约定和远端默认分支确认主干，抓取最新主干并核对远端 SHA。默认从该提交起步，合入目标选主干。不要从当前工作目录推断基线。已有持续任务分支先核对归属与差异，保留并行分支。分别报告创建起点、当前主干、合入目标和部署快照里的其他分支。收到纠正时，核对实际历史，复现能造成偏差的路径，补充检查和反例。

`create` 离线比对起点、目标和本地缓存的 `origin/HEAD`，将结果绑定到确认计划。已配置远端但缓存缺失或悬空时，先核对远端并修复缓存，或用 `--base-reason` 记录已核实的主干依据。项目指定维护线、依赖分支或其他远端时也要写明依据。纯本地仓库只比对起点和目标。已有工作树登记不受影响。

用 `git worktree list --porcelain` 核对 Git 登记。普通仓库的第一项是主工作树（main worktree）；其余已关联的工作树是附加工作树（linked worktree）。裸仓库的第一项标有 `bare`，没有可编辑的工作目录。

每个任务目录都要能回答：做什么、为什么需要独立 worktree、谁在用、成果往哪里合、为什么保留、何时退出。Git 负责仓库事实；本机台账只记录调用方确认的任务语义。使用 Git 和 Python 3.9+ 标准库，台账使用 Python 标准库内置的 SQLite，网页服务按需启动。

## 会话内按项目固定工作树

一个会话可以处理多个项目。每个项目首次确定的工作树在该会话内固定。对 Git 项目，用解析后的 Git common-dir 识别仓库，用解析后的 `git rev-parse --show-toplevel` 识别工作树根路径。同一仓库的主工作树和附加工作树，以及已确认属于同一项目的独立 clone，都遵守该项目的工作树绑定。仅名称相同的独立项目分别处理。

编辑、运行任务验证或进行依赖工作区的 Git 与平台交付前，核对执行目录与该项目已确定的工作树一致。允许只读盘点其他工作树，以及在绑定目录外管理已获准的创建或关闭操作。不得通过 `cd`、`git -C`、绝对路径或宿主 Handoff 在原会话换到同项目的其他工作树执行任务。

确需复用已有目录、采用新建目录、从另一目录提交评审或写入主工作树合回成果时，在目标工作树的**新会话**继续。交接记录仓库、目标路径、分支或 HEAD、当前改动或提交、验证结果和下一步。宿主支持时在获准的任务范围内开启目标会话，否则保留交接信息供用户在目标目录开启。若创建目录时目标会话尚未建立，台账先使用明确标注的交接任务标识，由目标会话核验后接手登记。

## 入口与位置

### 与宿主工作树协作

Codex 托管工作树可以在 detached HEAD 中开始、在原目录建分支提交并提出 PR。会话绑定、自动清理和删除前快照属于 Codex。JoyStack 发现这些 Git 目录后可核对现场，确认宿主归属与任务后用 `register --source codex-managed` 记录用途和交付关联。目录位置或 detached HEAD 不能独立证明归属。Codex 托管目录完成目标分支采用后可标 `done`，不要求主工作树同步。需要在 Local 执行的工作交给绑定 Local 的新会话。JoyStack 不对托管目录执行 `create`、`close`、`git worktree remove`、搬迁或重新绑定会话。

JoyStack `create` 仅创建由 JoyStack 自管的目录；同在 `$CODEX_HOME/worktrees` 下不使它成为 Codex 托管目录。外部目录若来源不明，登记为 `adopted`；删除前需核验确实不受宿主管理，再传 `close --external-ownership-confirmed`。该参数不代替成果、占用与删除授权检查。

默认在当前工作树工作。编辑前检查项目规则、任务文件、当前分支/基线、已有改动和并行任务是否会实际互相干扰；交付前再检查 index、历史和目标 ref，不把交付风险提前等同于新目录需求：

- 只读查询、可安全完成的小改动，以及文件可可靠分离的任务：继续用当前工作树。无关脏文件、分支分叉、其他未推送提交、任务分支或 PR 都不单独要求新目录；先安全提交本任务文件，推送时再核对待推送历史。历史含其他任务而交付已获准时，由 `joy-git` 从最新目标基线只推送本任务。
- 人当前明确要求新建目录，或项目要求隔离且没有可复用目录，或任务文件实际重叠、并行任务占用、必要基线无法在当前目录安全使用，以及交付时确实无法避开无关暂存或历史：才考虑创建。先查当前 worktree 列表，确认仓库、分支/基线、任务归属和占用后，复用适合本任务的已有目录。项目协议、目录更干净或一般性的隔离偏好都不能跳过复用判断。

## 创建准入门

先确定任务实际要读写的文件、所需基线，以及是否需要同时保留两个现场。按下面顺序判断，并在找到可用路径时停止。

1. **用当前工作树。** 只读任务直接执行。可分离的修改在原地完成，按路径暂存。只需读取另一版本时可用 `git show` 或 `git diff`。若问题只在待推送历史，先检查能否从目标基线单独重放本任务。
2. **核对已有工作树。** 只有当前工作树有具体阻塞，才完整盘点附加工作树。逐项核对用途、占用、基线、分支和未提交改动。确认任务允许使用该目录且继续工作不会扰动现场后，在目标工作树的新会话复用。
3. **比较延后与新建。** 分别核对按路径暂存、当前目录任务分支、补丁转移和等待现场释放。考虑等待对交付的影响，以及新目录的依赖安装、验证、成果合回和清理成本。新建前说明它能解除哪个阻塞。若资料缺失或归属不明，先核对事实并继续能安全进行的工作。

按阻塞的资源选择解决办法。附加工作树可以隔离文件、HEAD 和暂存状态；共享的端口、数据库、外部环境或 Git 引用冲突，需要在对应资源上解决。

用户明确要求**新建**时，计划使用当前请求作为准入证据。Agent 或项目规则推导的新建须记录可核对的阻塞、已有工作树的逐项处置，以及四类原地或延后方案各自为何不可行。允许的类型只有：

- `explicit-requirement`：人当前明确要求**新建** worktree，而不只是要求隔离或使用 worktree；证据写明当前请求来源。
- `project-required-isolation`：项目协议强制独立 checkout；证据引用具体规则，同时仍须证明没有可复用的既有 worktree。
- `task-path-overlap`：本任务路径与未提交的并行任务实际重叠，用 `--repo` 指向受影响的工作树，并列出每个精确的 `--conflict-path`。CLI 逐项比对该处 Git 看到的已暂存、未暂存和未忽略的未跟踪路径，包含文件与目录互换造成的重叠。
- `active-checkout-use`：另一个会话或进程正在使用同一 checkout，且本任务所需操作会扰动它，证据写明占用对象和扰动方式。
- `required-baseline`：本任务必须使用的基线无法在当前工作树安全取得，证据写明基线及已排除的原地方案。
- `unsafe-delivery-history`：本次明确需要独立远端交付，且原地任务提交、`joy-git` 从最新目标基线的独立重放与现有 worktree 均不能安全交付；证据写明目标 ref、失败原因及为何新目录能解除阻塞。只有历史 ahead 不构成此准入依据。

当前工作树有未提交改动、ahead/behind 或 detached、存在可分离的 staged/unstaged/untracked 文件、任务规模较大、预计创建分支或 PR、希望目录更干净或笼统认为隔离更安全，均不是准入类型。Agent/项目推导路径至少先核对明确路径暂存、当前目录任务分支、补丁转移或等待当前目录释放等与现场相关的原地方案；CLI 只接受受控类型、观察事实和失败原因。它还把实时 Git worktree inventory 纳入计划，并要求每个 linked non-primary worktree 都有精确路径、处置状态和观察事实；`reusable` 或 `unknown` 一律拒绝创建。没有具体证据、无法完整盘点既有 worktree、不能说明原地方案为何失败，或已有合适目录可复用时，不得调用任何创建入口，继续使用当前工作树。

通过准入后，先运行不带 `--apply` 的 `create` 生成只读计划。向当前用户展示任务、仓库、目录、分支、基线提交、合回目标、清理条件和选择新建的依据。用户看到这份计划并明确确认后才能创建。即使最初已点名新建或提供目录与分支，也要先展示最终计划并等回复。计划或现场发生变化时重新展示并确认。确认依据只保留必要的非敏感说明。

Agent 自建目录统一走本页 `create --apply --human-confirmed --confirmation-evidence ... --expected-plan-id ...`；它在一次受控操作中重新计算规范化计划、拒绝参数或 ref 漂移，再调用 Git 并登记台账。宿主代建也必须在调用前完成同样的计划展示与人工确认。完成后执行 `list --repo`，回读 Git 路径、分支与台账任务、会话，逐项匹配创建计划；任一项缺失即报告创建未闭环并按失败恢复处理。原生 `git worktree add` 只用于脚本内部，不作为 Agent 的创建入口。

因本任务新建 worktree（含宿主管理的）时，先核验，再立即在当前对话发进度消息，说明任务、路径、分支（或 detached HEAD）、基线和隔离原因。后续任务操作在该目录的新会话执行。不要让工具回执、台账或最终汇报代替提醒。目录已出现但归属或登记未确认时，及时说明实际状态和待恢复事项，不称创建已闭环。只预览或复用已有目录，不称新建。

- 项目或用户明确指定的位置在平台权限内优先；默认自建目录使用 `$CODEX_HOME/worktrees/<repo>-<repository-id>/<task-slug>`（未配置 `CODEX_HOME` 时为 `~/.codex/worktrees`）。这只是共用目录，JoyStack 自建目录仍由 JoyStack 登记和清理，不能当作 Codex 托管会话自动删除。家目录由环境解析，不从 cwd/工作区推断。repository-id 来自 Git common directory 指纹，避免同名仓库互撞；目录名体现任务语义。
- 指定非默认 `--root` 时须同时传 `--root-reason`，写明项目或用户的具体位置要求；脚本在创建前拒绝缺少原因的覆盖，并把原因记入计划与台账。
- 宿主工作树保留宿主路径。已有散落目录先只读盘点，确认用途后登记；不批量搬家，不从名字、提交时间或相似 diff 推断归属。
- 项目内位置须已被 Git 忽略；脚本检查，不自动修改或提交 `.gitignore`。Git metadata 目录不作为工作目录。
- 任务台账在 `~/.joystack/state/joystack.sqlite3`，显式扫描快照在 `~/.joystack/state/exports/worktree-inventory.json`；统一根目录与安装边界见 JoyStack 全局目录（按技能名发现 `joy-stack`，再从其实际目录读取 `references/global-home.md`）。只存本机必要信息，不放进项目源码、附件或公开 Git，不记录凭据、完整会话或敏感业务正文。

## 原生脚本

入口为本 Skill 的 [scripts/worktrees.py](../scripts/worktrees.py)。`SKILL_DIR` 使用当前发现的实际 Skill 目录，不缓存某个账号的安装路径；参数以 `--help` 为准。`JOYSTACK_HOME` 明确覆盖数据根目录；`--index`、`--root` 用于明确的项目覆盖或隔离测试。

受限平台必须由调用层提供 `JOYSTACK_WORKSPACE` 或全局 `--workspace`：检查 cwd、目录/台账/锁文件与 Git common-dir 的真实路径在边界内，覆盖参数和符号链接也要检查。边界不改默认家目录；不兼容时报告缺项，不能静默换位置。原生 Git 执行仍由平台沙箱和权限控制，这些校验不构成安全沙箱。

执行 `python3 "$SKILL_DIR/scripts/worktrees.py" init` 初始化 SQLite 台账。已有 JSON 台账在首次初始化或成功写入时迁移，迁移前的只读盘点仍能读取旧记录。升级所有写入端后，确认返回的数据库路径、记录数和关联。默认库的 `repositories`、`worktrees`、`delivery_links` 表支持只读 SQL 查询；变更通过 CLI 或网页执行。Git 实况和清理门禁仍通过 CLI 核对。

首次迁移在同一生命周期锁下验证记录、备份、生成并回读新库。默认库的旧 JSON 原始字节保存在 `backups/worktrees.json.pre-sqlite`。桌面客户端从 `exports/worktrees.json` 读取原子更新的只读视图。旧版 CLI 拒绝写入该视图，新版显式传入 `--index .../worktrees.json` 会定位同目录的 SQLite 库。视图写入失败时，运行 `init` 从当前数据库重新生成。其他自定义文件名原地转换，保留同名加 `.pre-sqlite` 的备份。重复初始化保留当前状态。迁移备份只覆盖切换时点，后续恢复应使用 SQLite 备份。常规查询和创建计划不初始化目录。

精确查询单个目录用 `show --path <目录> --json`。它只核对所属仓库与指定目录，包含任务、会话、交付单号、当前 Git 状态及清理阻塞原因。去掉 `--json` 输出便于人阅读的交接摘要。

### 本地网页台账

```bash
python3 "$SKILL_DIR/scripts/worktree_web.py"
```

命令默认监听 `127.0.0.1:8765`，重复执行时复用现有实例并打印地址。使用 `--port` 时，端口被占用会直接报告。`--stop` 停止服务；`--foreground` 在终端运行，可按 Ctrl+C 停止；`--no-open` 适合无图形环境或自行复制地址。安装或普通 CLI 调用不会启动服务。运行状态位于 `~/.joystack/state/runtime/worktree-web.json`，仅用于重连和停止，不是任务台账。页面默认扫描台账已知仓库、按仓库分组的受管目录和当前 Git 仓库；输入仓库路径可临时扫描其全部 worktree，返回全部已知仓库可回到默认范围。指定仓库扫描本身不写台账；确认附加工作树用途后登记，仓库才成为台账已知仓库。

工作台的“界面证据”视图从共享 SQLite 台账只读检索最近的 Spotlight 归档文字索引，不暴露图片文件。macOS 上运行 `worktree_web.py --install-service` 会在当前用户的 LaunchAgents 安装登录启动及异常退出自动重启服务，固定监听 `127.0.0.1:8765`，可在安装时用 `--port` 改端口；已安装时用 `--remove-service` 停用，不能用 `--stop` 绕过保活。移动安装目录或改端口前先移除并重装服务。

升级旧版独立的 `joy-worktree` 后，从 `joy-git` 执行原工作树和工作台命令，并沿用现有 SQLite 和私有归档。独立挂载时，`JOYSTACK_WORKTREE_SKILL_DIR` 指向 `joy-git` 的目录。若 macOS 保活仍指向旧入口，在新入口执行 `--remove-service` 后按原端口和数据目录执行 `--install-service`，再回读工作台和台账。

`#board` 显示已登记的任务，`#timeline` 回看项目的工作树、变更快照、交付关联与近期会话，`#evidence` 检索 Spotlight 脱敏图册。

网页按仓库显示 Git 状态、用途、外部交付关联、保留原因与清理阻塞项；未记录用途的目录明确标记为未知。首次登记时选择已核实的目录来源；已有记录只显示来源，修正来源用 CLI 重新登记同一任务。登记与更新经过本 Skill 的 CLI 和台账锁，使用观察时的 HEAD 防止过期页面覆盖变化。表单按项填写平台、类型、单号、状态、链接和带时区的观测时间。保存失败时可就地纠正。页面只维护任务记录，不提供创建、删除或绕过会话占用核对的入口。服务仅在本机响应，API 写入要求同源请求与临时会话令牌；不要把端口转发或代理到公共网络。`--index` 与 `--workspace` 传给底层 CLI，工作区边界仍生效。

查找时输入任务、仓库、目录、分支、会话或交付单号，可叠加任务状态。Agent 使用同一查询，例如 `worktrees.py list --repo /path/to/repo --search MR-9 --state review --json`。关键词按不区分大小写的子串匹配，筛选结果的 `filter.total` / `filter.matched` 分别为盘点条数与命中条数。零命中时仍检查 `repository_errors` 和退出码以确认覆盖范围。

### 盘点：先事实，后认领

```bash
python3 "$SKILL_DIR/scripts/worktrees.py" list --repo /path/to/repo --json
python3 "$SKILL_DIR/scripts/worktrees.py" list --json
python3 "$SKILL_DIR/scripts/worktrees.py" scan --json
```

指定 `--repo` 时只查这些仓库，可重复该参数。未指定时查台账已知仓库、当前 Git 仓库、`$CODEX_HOME/worktrees` 下的 Codex 目录与 JoyStack 分组目录，以及旧 `.joystack/worktrees/<repo>-<12位仓库指纹>/<task-slug>` 分组目录；不主动发现旧根目录下的平铺目录。对每个发现的 Git worktree 通过原生 Git 找到所属仓库并列出该仓库的全部 worktree，包括根目录外的关联目录。不扫描其他磁盘位置或宿主历史；首次盘点其他仓库时显式传入获准路径。无法识别的受管目录单列为 `unresolved_managed_paths`，不能当作已清理。报告覆盖范围及读取失败，失败不等于无 worktree。

`list` 和 `cleanup-plan` 只读。`scan` 执行同一盘点并原子写入版本化 JSON 快照，记录观察时间、覆盖范围、任务状态、Git 阻塞项及读取错误；不创建任务台账记录，也不替未知目录推断用途。再次扫描会更新快照。`--output` 可指定获准的本机快照路径。

输出包含主工作树、附加工作树s、detached HEAD、锁定/失效目录、用途与任务状态、未提交/未跟踪/忽略文件、进行中的 Git 操作、目标包含关系，以及可用的 upstream 差异。未登记目录显示用途未知，不能当空闲。台账存在而 Git 不再登记的目录单独提示，不自动 prune 或清除记录。

读取不初始化台账、不执行 fetch、不写 Git index。ref 和 upstream 差异只依据本机缓存；`last_commit_at` 是提交时间，`updated_at` 是台账更新时间，均不是最后使用时间。`--review-days` 仅提示台账多久未复查，不授权删除。台账损坏时停止，保留原文件，不重置为空表。

### 创建：计划与执行分开

```bash
python3 "$SKILL_DIR/scripts/worktrees.py" create \
  --repo /path/to/repo --branch task/fix-search --slug fix-search \
  --task '修复搜索结果' --reason '任务文件与并行修改实际重叠' --session 'caller-task-id' \
  --admission task-path-overlap --conflict-path src/search.ts \
  --admission-evidence 'src/search.ts 有另一任务的未提交修改' \
  --in-place-blocker '两项修改触及同一函数，无法按路径或补丁可靠分离' \
  --worktree-disposition '{"path":"/path/to/other-worktree","status":"not-reusable","observed":"该目录属于另一项活动任务且基线不符"}' \
  --in-place-alternative '{"kind":"explicit-path-staging","observed":"src/search.ts 同一函数含两项未提交修改","failure_reason":"无法按 hunk 可靠拆分并独立验证"}' \
  --in-place-alternative '{"kind":"current-checkout-task-branch","observed":"当前工作树正承载另一项活动任务","failure_reason":"切换或新建当前目录分支会扰动活动现场"}' \
  --in-place-alternative '{"kind":"patch-transfer","observed":"现有改动没有稳定的独立补丁边界","failure_reason":"补丁迁移会遗漏或重复任务状态"}' \
  --in-place-alternative '{"kind":"wait-for-current-checkout","observed":"当前工作树在本任务交付窗口内不会释放","failure_reason":"等待会错过已经确认的交付窗口"}' \
  --base origin/main --target origin/main \
  --cleanup-when '成果进入目标分支，验收完成且没有会话或进程占用'
```

默认只返回位置、分支、基线、隔离理由、实时 inventory 与准入证据的创建计划，不创建目录或台账。无论默认根目录还是 `--root` 覆盖，JoyStack 创建的路径始终在 `<repo>-<repository-id>/<task-slug>` 分组下。`explicit-requirement` 只传当前人类新建 worktree 请求的 `--admission-evidence`，不得同时传技术 blocker、disposition 或 alternative。其他类型必须传 `--in-place-blocker`，并为 `explicit-path-staging`、`current-checkout-task-branch`、`patch-transfer`、`wait-for-current-checkout` 四种原地或延后方案各传一个结构化 `--in-place-alternative`；只核对其中一种不足以证明需要新建 worktree。还须为实时发现的每个 linked non-primary worktree 传一个 `--worktree-disposition`；没有附加工作树时不伪造 disposition。`task-path-overlap` 还须列一个精确冲突路径，其他类型不得伪造路径。无法获知宿主 session ID 时使用明确的本地任务标识，不编造宿主绑定。

先把上述计划展示给人。确认后重复同一命令并增加：

```bash
  --apply --human-confirmed \
  --confirmation-evidence '用户在当前会话确认了上述仓库、路径、分支、基线和隔离理由' \
  --expected-plan-id '<预览返回的 plan_id>'
```

预览的 `plan_id` 绑定仓库、目标路径、规范化分支、基线 commit、目标 ref 与 commit、任务和会话、隔离理由与准入证据、实时 inventory、逐 worktree 处置、四类已排除方案、冲突路径、清理条件，以及主工作树的路径、HEAD、分支关系、Git 操作、精确脏路径和预计合回路线。inventory、处置、参数、ref 或这些回收事实在确认后变化都会返回新 ID 并要求重新确认。`--apply` 缺少 `--human-confirmed`、非空 `--confirmation-evidence` 或对应的 `--expected-plan-id` 时，在创建 Git worktree 前拒绝；三项只表示调用方已经取得人的确认，不授权编造确认。台账保存确认 ID、时间与最小依据，供续接时区分旧版记录。只生成计划、盘点或复用既有目录不需要这些参数。按项目规则核对最新基线和创建权限后，确认过且未漂移的命令才会用 native `git worktree add` 创建并立即登记。

脚本不安装依赖、不主动运行项目脚本、不推送；native Git 仍可能触发现有 hooks，沿用其配置而不绕过。add/hook 非零退出或超时时回查实际目录和 Git 登记：报告失败原因与路径存在事实，不声称本次创建，不自动登记；即使仓库、分支与 HEAD 均吻合，也不能证明创建来源。确认归属后由 Agent 显式 register，必要时 update 为 paused 并保留 setup 原因，避免重复创建或强删。成功 add 后也核对三项身份，吻合才登记；台账保存失败时报告创建已成功、登记失败，回查后恢复。台账锁只保护台账写入，不约束外部原生 Git 操作。

### 认领与续接

```bash
python3 "$SKILL_DIR/scripts/worktrees.py" register \
  --path /path/to/existing-worktree --task '搜索修复待验收' \
  --reason '保留独立验证环境' \
  --session 'caller-task-id' --state verify --target origin/main \
  --cleanup-when '合回并验收后清理'

python3 "$SKILL_DIR/scripts/worktrees.py" update \
  --path /path/to/existing-worktree --state verify --keep-reason '等待目标环境验收'
```

worktree 可关联已经由所属平台能力回读的变更单和合并请求。`provider`、`kind`、`id` 组成稳定身份；`status` 保留平台原始状态，`observed_at` 必须是含时区的 ISO-8601 时间。URL 可以留空，非空时必须是 HTTP(S) 地址。台账只保存最近一次已观察快照，不主动联网刷新；同一对象的新观测按时间更新，更旧或同一时间但内容冲突的观测会被拒绝。关联状态是续接线索，不自动创建外部对象、不改变 worktree 任务状态，也不单独授权清理：

```bash
python3 "$SKILL_DIR/scripts/worktrees.py" update \
  --path /path/to/existing-worktree \
  --delivery-link '{"provider":"delivery-system","kind":"change-request","id":"CR-42","url":"https://delivery.example.test/changes/42","status":"executing","observed_at":"2026-12-11T08:00:00+08:00"}' \
  --delivery-link '{"provider":"code-host","kind":"merge-request","id":"MR-9","url":"https://code.example.test/repo/merge_requests/9","status":"merged","observed_at":"2026-12-11T08:03:00+08:00"}'
```

`--delivery-link` 可重复，在 `create` 计划、`register` 和 `update` 中按身份新增或更新，并会进入创建计划的 `plan_id`。删除关联只允许 `update --remove-delivery-link '{"provider":"code-host","kind":"merge-request","id":"MR-9","observed_at":"2026-12-11T08:03:00+08:00"}'`；身份和调用方最后看到的观测时间必须同时匹配，避免旧页面删除并发刷新后的新快照。删除台账关联不会删除或修改平台对象。当前支持 `change-request` 与 `merge-request` 两类，平台适配层负责把各自状态回读结果写成上述通用结构。

register 只登记真实、完整的附加工作树根路径，不登记主工作树、子目录或不存在的路径。采用已有目录时，创建时间与原始基线保持未知；确认了基线才传 `--base`，不从当前 HEAD 倒推历史。`--reason` 记录当前任务为什么使用独立目录，不推断旧目录最初的创建动机；旧台账缺此字段时显示“未记录”。重复登记同一任务/会话/分支保留状态、隔离理由和保留原因；不同任务或会话不能由 register 覆盖，须核对占用和交接权限后显式 update，并明确传入新 `--state`，不继承旧任务完成状态。分支改变后先检查，再重新登记同一任务。

Codex 托管目录用 `register --source codex-managed` 登记；已存在的同一任务记录在核实宿主归属后也可重复登记为该来源。来源未知时保留默认 `adopted`，不根据路径或 detached HEAD 猜测。

桌面管理界面可把用户确认的任务信息交给本脚本：未登记目录用 `register --state` 一次写入，已登记目录用 `update`；两者可传 `--expected-head` 防止界面观察后 HEAD 改变。界面应回读台账，不能自行改写 JSON 或把 Git 状态推断成创建原因。无法获得真实宿主会话 ID 时，使用明确标注为手工管理的本地任务标识，不冒充宿主会话。

任务状态由调用方维护：`active` 进行中、`review` 待评审、`merge` 待合回或待回收到主工作树、`verify` 保留验证、`paused` 暂缓、`done` 任务已结束。没有固定过期删除状态。`done` 要求任务 HEAD 已进入采用目标且没有进行中的 Git 操作。JoyStack 自建及来源不明目录还要求项目主工作树已包含当前采用目标；Codex 托管目录由宿主决定是否 Handoff 到 Local，不强制主工作树同步。squash/rebase 合入时同时传入平台回读的 `--adopted-commit` 与 `--adoption-evidence`。更新后回读，给出目标、阻塞事实和下一步。

`done` 的目标必须是项目日常使用的分支，不由主工作树所在路径或当前任务分支推断。JoyStack 自建及来源不明目录还要分别核对日常目标分支的采用结果与主工作树当前 HEAD；主工作树虽已包含任务提交，但仍停在另一分支时，保留 `merge`。Agent 不切换主工作树分支；需要切换才能回收成果时，明确交给人完成切换，之后继续回读与合回。

## 任务验收后的合回

在验证通过的同一轮进入合回流程，完成可在当前工作树执行的核对和已授权交付。先按项目约定或用户指明的接收方确定日常目标分支，再确认任务、会话、主工作树路径与交付授权；不得从主工作树当前分支倒推目标。用 `update --path "$WORKTREE" --state merge` 记录待合回（续接时核对当前状态）。涉及远端时先由 `joy-git` 刷新目标 ref，再读 `show --path "$WORKTREE" --json`。Git 主工作树取自 `primary_checkout`，可以与调用 CLI 的目录不同。JSON 输出位于 `worktree` 对象内，例如 `worktree.handback_action`。需要写入其他工作树时，把采用目标、任务提交、实际重叠与下一步交接到绑定目标工作树的新会话，保持 `merge` 直至回读采用结果。主工作树当前不在日常目标分支时，先核实接收方，不能把任务分支 HEAD 当作目标验收。

| `handback_action` | Agent 接下来做什么 |
| --- | --- |
| `adopt-into-target` | 让 `joy-git` 在授权的目标分支合入任务提交，或完成既定 PR 流程；成功后立刻再读现场。对 squash / rebase，先回读平台结果并登记已有的采用映射。 |
| `fast-forward-primary` | 主工作树分支已对应目标并且只落后，且本地未提交、未跟踪或忽略内容与目标变更路径不重叠。重新核对分支、HEAD 和占用，在主工作树运行 `git merge --ff-only --no-overwrite-ignore "$TARGET_COMMIT"`；无关本地改动原样保留。 |
| `reconcile-primary` | 主工作树有独有提交。让 `joy-git` 保留双方历史，按项目规则合并并复验；有语义冲突时保留现场。 |
| `verify-primary-branch` | 核实日常目标分支。配置了 upstream 时核对该关系；未配置时，已登记的远端及同名本地分支也可核实。Agent 不得切换主工作树的分支，即使目录干净或用户已授权合回；需要切换时由人执行，保持 `merge`。固定 SHA 或标签无法推断分支；人切换到确认为接收方的分支后，由 `joy-git` 核实祖先关系并执行快进或非破坏性合并，再回读。 |
| `blocked` | 回读 `cleanup_blockers`、`primary_handback_overlap_paths` 和读取错误，处理实际重叠路径、正在进行的 Git 操作或归属问题。保持 `merge`，写明路径、阻塞和继续条件。 |
| `already-in-primary` | 重新读取主工作树 `symbolic-ref HEAD`，确认实际分支就是已确定的日常本地目标；再核对其 HEAD 包含采用结果、任务与主工作树状态，才写 `done`。分支不符时即使 CLI 曾报告此动作也保持 `merge`。是否清理按独立的占用与授权检查决定。 |

每次 Git 写操作之后重读精确路径和日常目标分支，直到目标采用结果进入主工作树当前 HEAD，或出现真实阻塞。收尾时同时记录目标分支 commit、主工作树路径/分支/HEAD 与包含关系；不满足时保持 `merge`，给出具体阻塞和续接条件，不报 `done`。`show` 仅读取本地引用，不自动合并、推送或改写台账。对 squash / rebase，记录采用结果时绑定当时的任务 HEAD。任务有新提交、或旧台账缺少此绑定时，先按原生祖先关系核验；需要采用映射时重新回读平台依据。

## 清理：候选不是授权

```bash
python3 "$SKILL_DIR/scripts/worktrees.py" cleanup-plan --repo /path/to/repo --json
```

脚本只列候选与阻塞原因，不删除目录、分支或进程。仅当已登记任务为 done、无保留原因、目录存在且未锁定、无改动/未跟踪/忽略文件、无进行中 Git 操作，且当前 HEAD 是明确目标的祖先时，标记 `needs-occupancy-review`。此标记仍缺会话/进程检查和动作权限，不叫“可安全自动删除”。

执行删除前，由 Agent 再核对（仅用于非 Codex 托管目录；`close --apply` 会拒绝 Codex 托管来源）：

1. **对象与权限。** 明确路径、分支、任务和目标。主工作树、bare repo 与用途未知目录保留；已有他人/宿主资源按明确认领和清理授权处理。
2. **成果采用与主工作树回收。** 依据最新目标 ref 和已完成的 PR/merge 证据，确认成果进入实际目标，并确认项目主工作树当前分支已包含日常目标的采用结果。推送任务分支或只更新远端目标都不等于主工作树已接回。主工作树当前分支不是日常目标时，只有人能切换，任务保持 `merge`。目标变更与本地未提交、未跟踪或忽略内容没有路径重叠时，无关脏改动不阻塞快进，直接回收并回读；存在本地提交时按项目规则做非破坏性合并。实际路径重叠、Git 操作进行中或语义冲突时也保持 `merge` 并保留现场。squash/rebase 使任务 HEAD 的祖先检查不通过时，使用已回读的 result commit 和采用依据建立映射；映射 commit 必须属于目标，并继续接受主工作树检查，不自动作内容等价判断或强删。
3. **现场与占用。** 回读 staged、unstaged、untracked、ignored、子模块与 Git 操作。忽略文件可能是缓存，也可能是凭据或资料，需逐项确认可丢弃。用当前宿主可用的任务/会话接口及系统进程信息查占用；无接口或无法确定时保留，不能用不存在锁、目录干净或提交很旧替代。会话仍绑定待关闭的工作树时保留目录，结束占用后在保留工作树的新会话复查并清理。
4. **执行与回读。** 在保留的 checkout 执行 `close --path /path/to/worktree` 预览；来源为 `adopted` 时先核实宿主不管理它，执行时加 `--external-ownership-confirmed`。结果返回所见 HEAD、目标 commit、任务和会话标识。完成上面的人工作业/会话核对后增加 `--apply --sessions-clear`，并必须传入预览对应的 `--expected-head`、`--expected-target-commit`、`--expected-task` 与 `--expected-session`；缺少任一项会拒绝清理。命令在台账锁内重新检查状态、Git 事实、目标包含关系、任务归属及进程 cwd，占用或事实变化即拒绝；使用不带 `--force` 的原生 `git worktree remove`，回读目录和 Git 登记均消失后才注销台账。`--sessions-clear` 是调用方已核对会话及非 cwd 进程的声明，不能用来跳过检查。失败时保留记录和分支，逐项排查，不升级删除力度。旧的手工移除流程仍可用 `forget --path ...` 单独注销已不存在的目录。

本地分支是另一对象：开放 PR、尚未采用提交或唯一恢复入口仍需保留；只有已采用且不再被任何 worktree/任务使用时，按授权单独安全删除本地分支。没有远端分支删除授权。`git worktree prune` 仅清理失效 metadata，不清理目录；用途不明、锁定或外接盘暂不可用时不自动 prune。手工移动导致登记不一致时先检查原路径与宿主状态，按 Git repair 流程恢复，不把“不见了”当“已清理”。若仓库搬迁后旧台账的 common-dir 已不存在，先在新仓库修复或移除工作树并确认原目录消失，再用 `forget --path <旧工作树> --replacement-repo <新仓库>` 核验新仓库不再登记该目录并注销旧记录；此时返回 `old_common_dir_missing: true`，不声称旧仓库还可核验。

## 管理结果

每个 worktree 给出任务、路径、分支、目标、任务状态、Git 事实、已关联交付对象及其观测时间、保留原因、占用证据与清理条件；标明未登记、未检查、读取失败、状态未刷新和范围外对象。管理状态写入本机台账不等于更改 Git 或外部平台，也不触发空提交；实际清理与“建议清理”分别报告。
