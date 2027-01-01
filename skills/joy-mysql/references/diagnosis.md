# MySQL 会话、慢 SQL 与锁

## 从应用连接确认现场

在授权的业务连接中执行适用的只读检查，记录环境、部署版本、读写角色、代理路径和采样时间。新开管理会话只能证明该连接的状态。对导出的证据遮盖账号、主机、授权对象、SQL 参数和业务数据。

```sql
SELECT VERSION(), @@version_comment, DATABASE(), USER(), CURRENT_USER(),
       CURRENT_ROLE(), @@session.sql_mode, @@session.time_zone,
       @@session.transaction_isolation, @@session.autocommit,
       @@character_set_connection, @@collation_connection,
       @@global.read_only, @@global.super_read_only;
SHOW SESSION STATUS LIKE 'Ssl_cipher';
SHOW GRANTS FOR CURRENT_USER;
```

核对登录身份与实际匹配的授权账号、活动角色及目标对象权限。必要时按实际激活角色核对 [SHOW GRANTS 的 USING 子句](https://dev.mysql.com/doc/refman/8.4/en/show-grants.html)。检查连接池借还后会话状态是否改变。区分 Unix socket 和 TCP。服务器看到的 TLS 状态无法证明代理前一跳或客户端主机名校验。副本可见性需要另查复制状态和读写路由。

## 发布期间连接耗尽

按每个数据库节点分别核算。对每类服务累加“发布期间同时运行的副本数 × 每副本进程数 × 每进程指向该节点的连接池上限之和”，再加独立任务与运维预留。将应用账号的份额与账号限额比较，将全体峰值与实例上限比较。读库故障转移时按实际路由重算。经代理时单独核对前端连接和后端复用，避免将二者相加。

例如 4 个副本滚动发布时额外启动 2 个，每副本 2 个进程，每进程一个上限为 10 的池，潜在连接从 80 增至 120。实例上限若为 130，预留 20 后已无法覆盖峰值。用以下数据与同期应用池等待、连接占用和超时对照。历史峰值不代表本轮发布的瞬时使用量。先查长事务、慢查询和未归还连接，再评估池大小或发布并行度。

```sql
SELECT @@global.max_connections, @@session.lock_wait_timeout,
       @@session.innodb_lock_wait_timeout;
SHOW GLOBAL STATUS WHERE Variable_name IN
  ('Threads_connected', 'Threads_running', 'Max_used_connections');
```

## 定位耗时

1. 分开测量连接池等待、建立连接、服务器执行、结果传输与应用解码。记录脱敏语句形状、实际绑定类型、命中和未命中、数据分布及事务边界。用请求预算比较各段。
2. 先用普通 `EXPLAIN` 核对访问方式、候选及实际索引、估算行数、排序与临时表。对照 `SHOW INDEX`、隐式转换、函数、字符集与联合索引前缀。避免在未知函数或不可信 SQL 上直接探测。[EXPLAIN ANALYZE](https://dev.mysql.com/doc/refman/8.4/en/explain.html) 会执行语句，只在获准且负载可控的环境运行已审查的查询。
3. 同时采集[行锁等待](https://dev.mysql.com/doc/refman/8.4/en/performance-schema-data-lock-waits-table.html)和[元数据锁](https://dev.mysql.com/doc/refman/8.4/en/metadata-locking.html)。下例查当前库，替换为已确认的表名。结果为空还要检查采样时间、权限和监测是否启用。

```sql
SELECT w.REQUESTING_THREAD_ID, w.BLOCKING_THREAD_ID, l.OBJECT_NAME,
       l.INDEX_NAME, l.LOCK_MODE
FROM performance_schema.data_lock_waits AS w
JOIN performance_schema.data_locks AS l
  ON l.ENGINE = w.ENGINE AND l.ENGINE_LOCK_ID = w.REQUESTING_ENGINE_LOCK_ID
WHERE l.OBJECT_SCHEMA = DATABASE() AND l.OBJECT_NAME = 'item_key'
LIMIT 20;

SELECT OBJECT_NAME, LOCK_TYPE, LOCK_DURATION, LOCK_STATUS, OWNER_THREAD_ID
FROM performance_schema.metadata_locks
WHERE OBJECT_SCHEMA = DATABASE() AND OBJECT_NAME = 'item_key'
LIMIT 30;
```

区分 Performance Schema 线程号与连接号。按线程关联语句、事务开始时间、访问顺序及持锁范围，检查未提交的空闲事务。元数据锁的待授予和已授予记录仅提供排查线索，需核对锁类型是否冲突。死锁已消失时查看获准获取的最近一次 InnoDB 死锁记录，按时间和事务对齐，避免把别的请求归因于本次故障。

## 识别高累计耗时的查询

对照[语句摘要表](https://dev.mysql.com/doc/refman/8.4/en/performance-schema-statement-summary-tables.html)找出高频请求的累计代价。示例只返回指纹和计数，按[计时单位](https://dev.mysql.com/doc/refman/8.4/en/performance-schema-timing.html)换算秒数。

```sql
SELECT DIGEST, COUNT_STAR, ROUND(SUM_TIMER_WAIT / 1e12, 6) AS total_seconds,
       SUM_ROWS_EXAMINED, SUM_ROWS_SENT
FROM performance_schema.events_statements_summary_by_digest
WHERE SCHEMA_NAME = DATABASE() AND DIGEST IS NOT NULL
ORDER BY SUM_TIMER_WAIT DESC
LIMIT 10;
```

这是累计排名。分析一次发布时，保存前后同库同指纹的完整相关计数，在同一采集周期内计算增量。不能只对两次前十名相减。排除重启或计数重置，区分调用量上升和单次变慢。再按授权取代表性查询及计划，检查扫描行数、返回行数和锁等待。扫描多也可能是合理的聚合。

删除疑似冗余索引前确认约束、外键、批任务和低频查询。对支持的二级索引，可在获准的隔离环境比较设为 [INVISIBLE](https://dev.mysql.com/doc/refman/8.4/en/invisible-indexes.html) 前后的计划与耗时。记录原可见性及 `use_invisible_indexes` 设置，验证后还原。隐藏的索引仍承担写入维护和唯一性检查，无法据此测出删除后的写入收益。

## 恢复与复测

[InnoDB 错误处理](https://dev.mysql.com/doc/refman/8.4/en/innodb-error-handling.html)区分死锁与锁超时。死锁牺牲者回滚整个事务，锁等待超时默认只撤销当前语句，需核对 `innodb_rollback_on_timeout`。由事务所有者先显式回滚仍在进行的失败事务，确认外部副作用和幂等边界，再对可安全重试的完整事务做有上限的退避。提交结果未知时先按业务键回读。用相同并发和数据量复测耗时、锁等待、写入次数及业务不变量。
