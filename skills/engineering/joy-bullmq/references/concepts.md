# BullMQ 核心概念

| 对象 | 职责 |
| --- | --- |
| `Queue` | 命名队列的操作入口。生产者用 `queue.add(name, data, options)` 提交任务，也可以用 Queue 查询和配置队列。 |
| `Job` | 单条任务。包含 ID、名称、数据、尝试次数及结果。Job ID 与业务主键各自定义。 |
| `Worker` | 从队列领取 Job，调用业务处理函数。处理函数成功返回或抛出错误。 |
| 后端 | 保存 Job、状态、锁和事件。Redis 接入要对齐目标实例、队列名和 key 前缀。其他后端按实际版本核对。 |
| `QueueEvents` | 跨 Worker 监听队列事件，例如完成、失败和进度。业务结果通过约定的持久化记录回读。 |
| `FlowProducer` | 建立父子任务的依赖，父任务在条件满足后才可处理。按业务要求验证子任务失败的传播方式。 |

[官方概览](https://docs.bullmq.io/guide/introduction) · [Flows](https://docs.bullmq.io/guide/flows/)

## 一条 Job 怎样执行

普通任务从 `waiting` 进入 `active`，处理成功后进入 `completed`。异常时按 Job 选项重试或进入 `failed`。延迟或有退避的 Job 可在 `delayed` 等到符合执行条件。有子任务依赖的父 Job 可能进入 `waiting-children`。

Worker 持有并续期 Job 锁。进程退出或续锁失败时，BullMQ 的 stalled 检查可以让 Job 回到等待队列，超过允许次数后会失败。业务处理器需要容忍重复执行。固定 jobId 可以在 Job 保留期间抑制重复入队，业务操作仍需要识别已经产生的副作用。 [Stalled Jobs](https://docs.bullmq.io/guide/workers/stalled-jobs) · [Job IDs](https://docs.bullmq.io/guide/jobs/job-ids)

## 什么时候需要更多选项

- 多个 Worker 的活跃 Job 总量用队列全局并发控制。限制单位时间内的请求数时看限流。
- 用 Job Schedulers 定义周期任务的产生规则，用 Flow 表达父子任务的执行依赖。先核对所装版本。
- 正常退出时用 `worker.close()` 停取并等待当前任务。强制退出后依赖 stalled 检查与业务幂等。

[全局并发](https://docs.bullmq.io/guide/queues/global-concurrency) · [全局限流](https://docs.bullmq.io/guide/queues/global-rate-limit) · [Job Schedulers](https://docs.bullmq.io/guide/job-schedulers/) · [优雅停机](https://docs.bullmq.io/guide/workers/graceful-shutdown)
