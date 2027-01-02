# 按场景找候选

以下是比较起点。每次使用前重新核查项目版本、官方来源和适配条件。新增条目需给出同职责对照、失败测试和退出条件，项目私有偏好留在项目内。

| 场景 | 首先比较什么 | 反例与验收 | 可选交接 |
| --- | --- | --- | --- |
| TypeScript Agent 编排 | 需要多步工具调用和中断恢复时，优先评估 [Mastra](https://mastra.ai/docs) 与 [LangGraph JS](https://docs.langchain.com/oss/javascript/langgraph/overview)，对照现有状态机 | 批准后、写入前终止进程，重启并重复发送批准。检查仅执行一次且能回读结果。现有状态机已满足时保留 | `mastra` |
| 模型调用与流式响应 | 多提供方统一接口评估 [AI SDK](https://ai-sdk.dev/docs) 与直接使用提供方 SDK | 单一模型只需流式输出时先测现有客户端。中途取消后检查上游是否停止、错误是否可见 | `ai-sdk` |
| UI 组件与交互 | 交给 `joyally-design` 维护领域选择，优先比较 Base UI 与当前基础库 | 用同一组复杂表单、搜索选择、多选、键盘、主题和错误恢复场景验证。确认候选更好后直接迁移，迁移工作量只影响拆票与回滚准备，不能作为否决依据 | `joyally-design` |
| 关系数据与访问层 | 数据库比较 [PostgreSQL](https://www.postgresql.org/docs/) 与 [MySQL](https://dev.mysql.com/doc/)。已定数据库时只比较 [Prisma](https://www.prisma.io/docs) 与现有驱动 | 在副本验证大表迁移、查询计划和恢复。访问层改造不默认换库 | `joy-pg`、`joy-mysql`、`joy-prisma` |
| 后台任务 | 有 Redis 运维能力且需要延迟重试时，比较 [BullMQ](https://docs.bullmq.io/) 与现有任务执行器 | 外部写入后、确认前杀掉 worker。重投不得重复扣款。禁止新增 Redis 时排除该方案 | `joy-bullmq` |
| HTTP 服务 | 对照现有路由，分别评估 [Hono](https://hono.dev/docs/) 和 [NestJS](https://docs.nestjs.com/) 在目标运行时的适配成本 | 同一路由验证鉴权失败、冷启动、取消和部署包大小。单接口优先复用已有服务 | `joy-build` |
| 回归测试 | 单元测试比较 [Vitest](https://vitest.dev/) 与现有测试器，浏览器流程比较 [Playwright](https://playwright.dev/) 与已有端到端工具 | 同一回归先失败再通过，检查 CI 隔离和失败证据。不同测试层不能互相替代 | `joy-test` |

## 示例

“已有 AI SDK，新增退款审批，是否换成 Mastra？”先确认谁保存审批状态。如果后台执行器已负责幂等和恢复，保留模型接入层并测试重放。如果恢复无人负责，把现有状态机与两个编排候选放在同一故障点复测。只有通过恢复、数据边界和成本检查才推荐切换。保留旧任务读取路径直到在途审批全部结束。

## 甄选依据

对照 Alireza Rezvani 的 [tech-stack-evaluator](https://github.com/alirezarezvani/claude-skills/tree/7c0ac67af0f9f4043685519f9913c84b31fc658e/engineering-team/skills/tech-stack-evaluator)（MIT）与 Antigravity Awesome Skills 的 [architecture-decision-records](https://github.com/sickn33/antigravity-awesome-skills/tree/bd9a398bc4c2bf3028396500d6b1b98c05485a01/skills/architecture-decision-records)（MIT，源自 rmyndharis）。前者的迁移与维护成本适合比较审批方案，但评分不能证明重放安全。后者适合记录决定，单纯流式调用尚无决策时无需建立 ADR。仅对照公开指南和示例，未运行上游评分脚本或复制实现。
