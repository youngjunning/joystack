---
name: joy-bullmq
license: MIT
description: 设计、开发、审查和排查 Node.js 或 TypeScript 的 BullMQ 后台任务。用于 Queue、Job、Worker、QueueEvents、Flows、Job Schedulers、Redis 连接、幂等、重试、全局并发、积压和停机接管。纯 Redis 缓存与其他消息系统走各自的专项流程。
metadata:
  author: 杨俊宁
  email: luozhu2021@gmail.com
---

# JoyStack · BullMQ

从提交到可查询的业务结果定义任务契约。区分 Job 状态、业务库状态和外部副作用。先核对锁文件、实际后端、连接方式和 [BullMQ 官方文档](https://docs.bullmq.io/llms.txt)，使用当前安装版本支持的原生能力。

| 任务 | 参考 | 输出 |
| --- | --- | --- |
| 学习 Job、Queue、Worker、QueueEvents 和 FlowProducer | [核心概念](references/concepts.md) | 对象职责、任务状态和原生能力边界 |
| 实现生产者、Worker、重试、调度或部署 | [开发与验收](references/development.md) | 可运行链路、业务幂等、连接与并发配置、回归方式 |
| 排查提交超时、积压、重复执行、断连或看板差异 | [排障](references/troubleshooting.md) | 同环境同 Job 的可验证根因、恢复条件和覆盖缺口 |

按正常入口定位业务记录、`Queue.add`、Worker、结果查询、通知和关闭。BullMQ 负责队列调度、Job 锁、stalled 恢复、重试、限流和队列级并发。业务层负责业务状态、执行轮次、检查点、幂等、副作用和结果。复用部署平台已有的 Worker 生命周期管理。

设计、实现和评审都要执行[队列机制评审门槛](references/development.md#队列机制评审门槛)。并行维护作业计数、租约、重试或回收策略，或者应用逻辑阻断原生重试和接管，均列为阻断项。保留自定义机制前，先证明所用版本和后端的原生能力存在具体缺口，并验证两层交互及失败后的行为。

沿处理器返回之后继续追踪结果分析、汇总、通知等用户依赖的工作，也要查周期对账从哪里启动。承诺可恢复的结果如果仅由进程内异步调用交付，列为阻断项。按实际计量对象区分 Job 并发、模型请求速率和外部在途配额。

只读审查按影响给发现、触发条件、位置和证据。通用根因定位交 `joy-debug`，数据库执行计划和约束按实际引擎处理（MySQL 交 `joy-mysql`，PostgreSQL 交 `joy-pg`），故障注入和回归交 `joy-test`，环境验收交 `joy-verify`。队列暂停、重试、清理和发布遵循项目协议与授权。分别报告本地验证、部署版本和实际业务结果。
