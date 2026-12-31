# BullMQ 开发与上线验收

## 从已有项目接入

从锁文件、运行时包版本和构建产物确认 `bullmq`、Redis 客户端与后端类型。核对所用 API 在该版本的类型定义、源码或发布文档，尤其是 Job Scheduler、deduplication、全局限流和 Worker 关闭方法。官方当前文档可能描述更新版本或其他后端。托管 Redis 的连接方式和支持项以实际部署环境为准。

沿正常入口定位 submit、业务记录、`Queue.add`、Worker、状态查询、通知和关闭。复用现有的连接来源、环境隔离、队列和任务命名、指标和权限。选择拆队列时判断两个任务是否有不同的吞吐、下游配额、执行资源、失败策略或权限。只需区分任务类型时可用同一队列的 Job 名称。先实现一条从提交到结果可查询的路径，再按实测缺口加功能。

## 定义任务契约

- 说明谁可以提交和查看，何时返回已受理，调用方如何获得原 taskId，任务何时完成或失败，是否允许自动重试。提交和状态查询的成功率分别统计。提交链路涉及数据库查询时，按调用方超时预算验证实际 SQL、数据量和索引。
- 将业务归属、入参、状态和结果保存在业务库。Queue payload 通常只放业务引用和必要的版本或跟踪信息。保留滚动发布期间对积压任务的兼容，避免把 Cookie、密钥、个人信息或大型结果写入 Redis 和日志。
- 使用稳定 requestId 或业务唯一键合并并发提交，并用业务库支持的原子约束或条件认领保护副作用。为同 ID 携带不同业务入参的情况定义明确行为，按现有契约判断是否拒绝冲突。区分队列 jobId 与业务主键。jobId 只在相应队列、对应 Job 仍被保留时去重。自定义 ID 遵守所装版本的格式限制，Redis 后端通常使用不带冒号的标识。
- 设计业务库写入成功而 `add` 结果未知的处理。调用方能安全重提时复用原业务 ID 和 jobId，查回队列状态再决定是否重试。若系统承诺受理后无需调用方补投，明确如何发现和补齐已落库但未入队的记录，再评估已有事务外盒、发送记录或对账任务能否覆盖这一职责。
- 按至少一次投递设计处理器。把下游幂等键、数据库状态更新和通知交付放到各自的责任边界。核对崩溃在副作用前、成功写入后但 ACK 前以及通知失败时会发生什么。若下游既没有幂等键，也无法查询副作用结果，保留待核对状态并停止自动重做。

## 配置生产者、Worker 和连接

| 部分 | 开发检查 |
| --- | --- |
| 生产者 `Queue` | 使用有界的连接失败和命令等待策略，符合调用方请求预算。Redis 写入超时可能发生在写入已经完成之后。稳定 jobId 与业务状态支持重提。 |
| 消费者 `Worker` | 录入并校验 Job 名称与载荷。使用符合版本要求的可重连连接。用已有 ioredis 实例供 Worker 使用时核对 `maxRetriesPerRequest: null` 的要求。阻塞取单连接采用 Worker 自己的连接策略。注册错误监听，防止 Worker 连接错误逃出处理边界。 |
| 事件与指标 | 有跨进程监听需求时选 `QueueEvents`，预算单独的阻塞连接。跟踪提交耗时、等待时长、执行时长、失败、stalled、重试和每环境是否有可用 Worker。Redis 队列状态、业务终态及消息送达分别验证。 |
| Redis | 由 BullMQ 的 `prefix` 管理命名。现有 ioredis 的 `keyPrefix` 与 BullMQ 不兼容时，在迁移前核实两套实际键空间。集群核对一次 Lua 操作的全部键同槽，尤其是 Flows、跨 Job 依赖和自有辅助键。生产环境核对持久化、`noeviction`、资源预算与托管实例支持项。 |
| 生命周期 | 按 I/O、CPU 和故障隔离需要选择 Worker 的部署方式。平台能监管独立 Worker 时复用平台能力。应用自己 fork 时让监管只负责本机子进程退出、卡死检测和停机。收到 SIGTERM 后用 `Worker.close()` 停取并等待在途任务，再关闭依赖。按实际停机预算验证强杀后的行为。 |

默认使用 BullMQ 自带的 Job 锁、续期、stalled 回收与 Redis 重连。按实测执行时长和事件循环延迟调整锁相关选项，避免仅通过加长锁来掩盖阻塞或连接故障。限制多个 Worker 的 Job 总并发时用队列级设置。如果仍需要业务锁、外盒或人工确认，写清它保护的具体业务约束、原生能力覆盖不了的失败场景，以及验证方法。先在任务的责任边界补齐缺口。

## 队列机制评审门槛

| 核对项 | 通过条件与阻断项 |
| --- | --- |
| 并发、取单与锁 | 以 Worker `concurrency` 或队列全局并发控制活跃 Job，由 BullMQ 持锁、续锁及回收。仅为限制同一批 Job 而新增数据库并发槽、进程抢占锁或定时清理活跃 Job，列为阻断项。 |
| 重试和终态 | 可重试错误抛给 Worker，由有限的 `attempts` 和 backoff 管理。永久失败或原生重试耗尽后，按业务契约写入终态。把所有异常统一转为 `UnrecoverableError`，或在自动重试还有余量时写入会阻断同轮执行的终态，列为阻断项。 |
| 同轮接管 | 模拟 Worker 在写入 `running` 后退出。同一 Job 被 BullMQ 重新领取时，处理器按业务轮次和已持久化的进度决定安全续跑或对账。仅凭业务行是 `running` 就成功返回，或仅凭业务 `updated_at` 就判定活跃 Job 已失败，列为阻断项。若副作用结果未知且无法幂等，进入可回查的待核对状态。 |
| 入队与写回补偿 | 仅处理可证明的跨系统缺口，例如业务已落库但未成功入队，或 Job 已终态但结果未写回。按同一环境、队列、jobId 和业务轮次查证，再用条件更新或幂等操作补齐。对确认缺失的 Job 使用原稳定 ID 补投。现有终态 Job 使用适用版本的 `Job.retry(state)` 需要先确认业务允许，并保持重试预算可追溯。定时删 Job 再重新 `add`，重置原生重试预算，或重投仍在等待、延迟、暂停或活跃的 Job，列为阻断项。 |

提出应用层例外时，评审必须看到具体失败点、原生机制无法覆盖的证据，以及复现和回读结果。至少验证改动所涉及的同轮接管、暂态失败或写入与入队之间的故障。使用多 Worker 的改动应验证两个恢复者同时操作时，Job 和业务副作用各发生几次。

## 按需求挑选原生能力

| 需求 | 能力与边界 |
| --- | --- |
| 单个 Worker 的并发 | Worker 的 `concurrency` 约束该 Worker 实例的在途 Job。同一进程可创建多个 Worker，按实际数量核算进程和部署副本的浏览器、数据库连接及 CPU。 |
| 所有 Worker 的总并发 | 使用 `queue.setGlobalConcurrency` 并回读配置，确认已确认的上限在 Worker 开始消费前生效。跨实例测活跃 Job 总数。上限限制队列活跃 Job，外部副作用仍由业务保证幂等。 |
| 每时间窗口的调用频率 | 根据版本使用全局限流或 Worker limiter，并按共享队列的语义核对作用范围。验证下游 429 和等待时长。并发与速率需要分别设定。 |
| 同一作业重复提交 | 保留期内复用固定 jobId。只需抑制在途重复、短期合并或保留最新输入时再考虑原生 deduplication，与业务幂等分别验证。 |
| 短暂依赖故障 | 在业务允许重做的前提下设置有限的 `attempts`、backoff 和保留策略。`attempts` 包含首次执行。永久无效的输入可用 `UnrecoverableError` 结束。外部副作用未确认时先回读业务，避免批量重试。 |
| 手工重试 | 先读业务状态。原业务仍待执行并且输入有效时，可以补投或用 `job.retry('failed')` 重试原 Job。业务已终态时，按业务契约创建后继执行，保留原结果、重跑关系和调用方关联。管理员独立发起的执行需要自己的结果读取路径，避免向原任务调用方发送它无法匹配的通知。界面承诺重试当前失败记录时，核对 `attemptsMade`、`finishedOn`，并用业务约束阻止并发请求重复建单。 |
| 固定时间或重复窗口 | 单次使用 delay，周期运行优先核对版本是否支持 `upsertJobScheduler`。调度器 ID 稳定，回读模板和频率，迁移旧 repeat 配置时核对已有调度。滚动期间新旧 Worker 都可能领取新模板生成的 Job。先验证所有消费者兼容，再启用模板。回滚前移除调度器，处理已有的执行，并核对业务恢复仍可继续。压力大时检查实际调度间隔。 |
| 父任务等待子任务 | 需要依赖及失败传播时使用 `FlowProducer`。明确子任务失败时父任务是继续、失败还是需要人工处置。普通线性步骤可以先保留在一个处理器中。 |

下游有严格的同时在途配额时，先把 Job 和外部调用对齐。只有共享同一队列、每个 Job 同时最多持有一个外部请求，且等待外部实际完成后才退出 active，队列上限才能约束这条消费链的正常在途数量。多队列、同一 Job 内并发、其他调用方，或 Worker 崩溃后远端仍执行，均可能绕过这一对应关系。必须严格覆盖这些情况时，由下游或既有共享网关执行配额，并在确认外部操作已结束后释放额度。

## 适用的验收路径

1. 静态检查真实提交入口、配置读取、管理端的权限以及会被旧代码读到的 Job 格式。检查队列名和前缀变更是否留存历史积压。
2. 在一次性本地 Redis 实例运行[最小示例](../examples/worker-demo.cjs)，再用项目的实际连接形态与真实入口测提交、同 ID 去重、临时失败后的重试、永久失败、最终查询或通知。测两个 Worker 的全局并发，并加一条丢 Redis 连接或 SIGKILL 后的恢复用例。Job 重新领取后观察业务副作用次数。若承诺外部在途硬配额，注入客户端已超时但远端仍运行的故障，断言远端真实在途峰值持续符合配额。
3. 发布时逐环境区分代码、制品、部署版本、实际 Redis、Worker 进度和业务结果。滚动发布前对齐队列名、Job 格式和并发配置。引入新队列或前缀时，先记录老队列的等待中、延迟和活跃 Job，制定并验证迁移或排空路径。目标环境的写入与发布按原有授权执行。

### 本地示例

在已安装 `bullmq` 和 `ioredis` 的 Node.js 项目目录运行。用已可使用的 Docker 或本地 Redis 提供独立实例，先读取实际端口。把示例复制到项目的临时目录，确保它从项目解析依赖，然后运行 `node worker-demo.cjs <一次性 Redis 端口>`。脚本只连接 `127.0.0.1`，使用随机队列名，有界重试只用于烟测，退出时关闭连接。烟测结束后清理测试实例。示例验证队列层行为，业务幂等需要项目自身的持久层和外部调用证据。

## 参考来源

- API 与版本语义优先读官方 [文档索引](https://docs.bullmq.io/llms.txt)、[连接](https://docs.bullmq.io/guide/connections)、[生产建议](https://docs.bullmq.io/guide/going-to-production)、[业务幂等](https://docs.bullmq.io/patterns/idempotent-jobs)、[重试](https://docs.bullmq.io/guide/jobs/retrying-failing-jobs)、[手工重试](https://docs.bullmq.io/guide/jobs/retrying-job)、[Job ID](https://docs.bullmq.io/guide/jobs/job-ids)、[优雅停机](https://docs.bullmq.io/guide/workers/graceful-shutdown) 和 [stalled](https://docs.bullmq.io/guide/workers/stalled-jobs)。
- 按需核对官方 [全局并发](https://docs.bullmq.io/guide/queues/global-concurrency)、[全局限流](https://docs.bullmq.io/guide/queues/global-rate-limit)、[去重](https://docs.bullmq.io/guide/jobs/deduplication)、[Job Schedulers](https://docs.bullmq.io/guide/job-schedulers/) 与 [Flows](https://docs.bullmq.io/guide/flows/)。
- 社区参考 [emirce 的 BullMQ Skill](https://github.com/emirce/skills/blob/a162421f34ce081b0366c80c6544e2d757377e6f/skills/bullmq/SKILL.md) 的生产者与 Worker 拆分、有限保留和按场景选择作业机制。检查框架接入时参考 [NestJS 队列指南](https://docs.nestjs.com/techniques/queues)。本指南按官方语义和项目事实重新编写。
