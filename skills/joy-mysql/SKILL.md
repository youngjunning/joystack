---
name: joy-mysql
license: MIT
description: Design, migrate and diagnose MySQL databases with or without an ORM. MySQL 物理建模、DDL 与 DML、待执行迁移、慢 SQL、InnoDB 锁等待与死锁、字符集和排序规则、连接及权限回读。适用于 MySQL 存储层任务。
metadata:
  author: 杨俊宁
  email: luozhu2021@gmail.com
---

# JoyStack · MySQL

先从实际调用方确认驱动、目标库、读写节点、引擎和版本。下列示例以 MySQL 8.4 和 InnoDB 为基准。连接串或 ORM 中的 `mysql` 也可能指向兼容服务。对 MariaDB、分布式兼容库和云代理，先核对实际产品的 DDL、事务、权限和诊断能力，标明未验证的差异。

| 任务 | 按需阅读 | 交付 |
| --- | --- | --- |
| 建表、改字段、唯一性、软删除、时间精度 | [物理模型](references/modeling.md) | 模型到物理列的映射、约束、查询路径与冲突用例 |
| 判断是否需要 SQL、增量变更、数据修复、发布前检查 | [迁移与回读](references/migration.md) | 分环境差异、分开的 DDL 和 DML、预检、恢复与验收 SQL |
| 连接失败、权限、慢查询、锁等待或死锁 | [会话与诊断](references/diagnosis.md) | 会话证据、执行计划、阻塞关系、原因和复测结果 |

## 协作与验收

- 项目使用 Prisma 时，先按名称使用 `joy-prisma` 核对或补齐 Model、物理映射、生成物和读写调用。把真实列、索引、默认值与约束差异交回应用侧验证。纯 SQL、其他 ORM 或现有库诊断沿用项目工具，不引入 Prisma。缺少配套 Skill 时继续可独立完成的核验，指出剩余缺口。
- 区分生成 SQL 与执行 SQL。先做获准的只读检查。写入、账号或权限修改、终止会话和切换节点都要有对应范围的授权。遵循项目指定的变更入口。没有环境访问时交付待执行清单，不代填线上结果。
- 分环境列出目标版本、实际检查、差异与证据、未验证项和恢复条件。区分生成完成、变更已执行、结构与数据已回读、业务调用已验收。实现、回归及部署证据按需交 `joy-build`、`joy-test` 和 `joy-verify`。

[参考实现与取舍](references/source-review.md)记录甄选范围与验证边界。
