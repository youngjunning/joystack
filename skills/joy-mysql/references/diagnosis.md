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

## 恢复与复测

[InnoDB 错误处理](https://dev.mysql.com/doc/refman/8.4/en/innodb-error-handling.html)区分死锁与锁超时。死锁牺牲者回滚整个事务，锁等待超时默认只撤销当前语句，需核对 `innodb_rollback_on_timeout`。由事务所有者先显式回滚仍在进行的失败事务，确认外部副作用和幂等边界，再对可安全重试的完整事务做有上限的退避。提交结果未知时先按业务键回读。用相同并发和数据量复测耗时、锁等待、写入次数及业务不变量。
