# MySQL 参考实现与取舍

本轮在首版发布后补做甄选。共同问题是发布期间请求变慢，团队准备增加连接或删除索引。只对照下列固定版本的相关指南，未运行第三方脚本，也不依赖上游套件。

| 来源及许可 | 融入的方法 | 不沿用的假设 |
| --- | --- | --- |
| [PlanetScale · MySQL](https://github.com/planetscale/database-skills/tree/c8f8149737c2928c67c3888dc716d98acb129c14/skills/mysql) · [MIT](https://github.com/planetscale/database-skills/blob/c8f8149737c2928c67c3888dc716d98acb129c14/LICENSE) | 将索引维护与连接管理放到实际查询和读写拓扑下验证，先评估隐藏索引的影响 | 不预选托管厂商，不按固定连接数或表规模下决定 |
| [Evgeniy Patlan · Percona Query Optimization](https://github.com/EvgeniyPatlan/percona-mysql-skills/blob/3ba1b7a0772f2af896526eabb4af6bc16f0b721a/percona-query-optimization/SKILL.md) · [MIT](https://github.com/EvgeniyPatlan/percona-mysql-skills/blob/3ba1b7a0772f2af896526eabb4af6bc16f0b721a/LICENSE) | 汇总同类查询的累计成本，再查单次计划与索引代价 | 普通 MySQL 用现有 Performance Schema 证据，不假设 Percona 扩展计数器可用，不改全局采集设置 |
| [Rafael Peixer · MySQL Connections](https://github.com/rafapeixer/db-skills/blob/c1c9e1fe842dc3577c63f025c5efe6749967e755/skills/mysql-connections/SKILL.md) 与 [Online DDL](https://github.com/rafapeixer/db-skills/blob/c1c9e1fe842dc3577c63f025c5efe6749967e755/skills/mysql-online-ddl/SKILL.md) · [MIT](https://github.com/rafapeixer/db-skills/blob/c1c9e1fe842dc3577c63f025c5efe6749967e755/LICENSE) | 按滚动部署峰值核算连接，分开看元数据锁与行锁等待 | 不套用云实例默认值、固定超时或自动重试策略 |

复核时用隔离实例验证语句摘要、可见性和唯一性。应用连接上限、代理复用率、历史访问周期及真实负载需要在目标环境另行取证。
