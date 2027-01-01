# MySQL 变更与恢复

## 判定每个环境是否缺变更

1. 从实际发布版本、调用方和模型出发，找出依赖的表、列、约束、索引及数据前提。核对本次差异和历史迁移目录、校验值、执行记录。没有新增 SQL 也可能缺历史前置项。
2. 在获准环境核对[实际会话](diagnosis.md)，区分写节点与只读副本。查询目标对象，和预期逐列比较。以下示例使用当前库的 `item_key`。标识符取自已确认的对象清单，数据值用参数绑定。

```sql
SHOW CREATE TABLE item_key;
SHOW INDEX FROM item_key;
SELECT ENGINE, TABLE_COLLATION, TABLE_COMMENT
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'item_key';
SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT, EXTRA,
       GENERATION_EXPRESSION, COLLATION_NAME, COLUMN_COMMENT
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'item_key'
ORDER BY ORDINAL_POSITION;
```

3. 对每项标记已一致、待执行、部分完成、结构漂移或证据不足。权限不足、选错库或副本延迟都可能导致误判。区分缺表、缺列和仅缺备注。执行记录与实际结构不符时先解释差异，避免整份重放。`IF NOT EXISTS` 不能证明结构相同。

## 存量表切换有效行唯一键

对照[有效行模型](modeling.md)，先确认两个业务键均非空。按实际唯一键的目标排序规则查重复。以下查询假设 slug 的排序规则不变。

```sql
SELECT tenant_id, slug, COUNT(*) AS active_count
FROM item_key
WHERE deleted_at IS NULL
GROUP BY tenant_id, slug
HAVING COUNT(*) > 1;
```

从最终清理到新约束生效，控制所有写入路径，防止并发插入重新制造重复。根据业务引用确认保留的主键，无法判定时停止清理。旧索引若包含 `deleted_at`，同组历史行的删除时间也受唯一性限制。批量写相同的 `NOW(3)` 可能冲突。先核对已有历史和同批时间精度，不能擅自改写审计时间。

在隔离环境演练分步迁移。先清理并确认重复组归零，再增加生成列及新唯一索引。核对新约束已生效、旧索引的外键和查询依赖已处理，才能按实际名称移除旧索引，验证并恢复写入。写入无法受控时，先设计并验证并发保护方案。

## 交付顺序

- **预检**。核对版本、引擎、分区、外键、触发器、表量、长事务、磁盘余量和复制延迟。按目标排序规则检查重复、空值、溢出、截断和孤儿记录。先评估全表检查的成本。记录可接受的耗时、锁等待、复制延迟和停止条件，确认备份可恢复。
- **DDL**。给出完整、可复核的结构 SQL。新表与新增或变更的列保留有业务意义的 `COMMENT`。用 `MODIFY COLUMN` 或 `CHANGE COLUMN` 时从实际定义重建完整列属性，避免丢失默认值、精度、字符集或备注。核对[在线 DDL 支持矩阵](https://dev.mysql.com/doc/refman/8.4/en/innodb-online-ddl-operations.html)。按操作选择已验证的 `ALGORITHM=INSTANT` 或 `ALGORITHM=INPLACE, LOCK=NONE` 等限制，禁止不经评估去掉限制后重跑。INSTANT 使用默认锁选项。在线变更仍可能等待元数据锁。用获准变更会话的 `lock_wait_timeout` 控制元数据锁等待，行锁的 `innodb_lock_wait_timeout` 无法替代它。检查平台是否复用同一会话，异常后恢复原设置并先核对执行进度。
- **DML**。先以相同范围的 SELECT 预览主键、数量和脱敏样本。回填按稳定主键区间分批，限定旧值或版本，避免覆盖并发更新。小事务内检查影响行数与数据条件，异常即回滚。提交后才推进检查点。重跑已完成批次应无额外影响。需要反向修复时提前受控保存主键、旧值和版本。
- **切换**。先扩展兼容结构，再部署兼容读写、回填和复核，最后切换读取并按批准窗口收紧约束或清理旧列。分别交付 DDL、DML、验证 SQL 和恢复步骤，标清执行顺序、目标和执行人。迁移工具、平台工单与手工脚本只选一个实际执行入口。
- **失败处理**。常见 DDL 如 ALTER TABLE 会[隐式提交](https://dev.mysql.com/doc/refman/8.4/en/implicit-commit.html)。不要承诺把 DDL 放进业务事务就能整批回滚。中断或超时后先查正在执行的操作、实际结构、数据及迁移记录，再决定继续、前向修复或从已验证备份恢复。回退应用前确认旧版本仍能读写现有结构。
- **验收**。回读表列备注、索引列序与可见性、约束定义和数据不变量。覆盖真实业务客户端写入、读取、冲突、异常回滚和旧版兼容。记录观察窗口内的错误、延迟、锁等待与副本追平情况。
