# 从业务约束到 MySQL 物理模型

先写出一行代表什么、谁可以写、哪些值必须唯一，以及最常见的过滤、排序与分页组合。对存量表先读 `SHOW CREATE TABLE` 和 `SHOW INDEX`。保留约定的物理名称，核对大小写规则、主外键类型及有无符号、字符集、排序规则、默认值、空值、索引顺序和备注。检查现有数据和全部写入方，再选变更方式。

- InnoDB 二级索引携带主键值。评估主键宽度、写入局部性和二级索引成本。按真实查询设计联合索引并用代表性数据核对计划。前缀唯一索引只比较前缀，可能拒绝不同的完整业务键。
- 明确文本是否区分大小写、重音、尾随空格。按目标排序规则预查冲突，在应用与库中验证相同样本。标识符必须逐字节相等时考虑二进制类型。转换字符集前确认字节长度、索引上限和无法转换的数据。
- 金额明确 `DECIMAL(p,s)` 的进位规则。检查大整数的驱动解码、无符号边界、JSON 的 SQL NULL 与 JSON null。用实际客户端往返极值、空值及精度样本。
- [时间字段](https://dev.mysql.com/doc/refman/8.4/en/datetime.html)要区分瞬时与当地时间。`TIMESTAMP` 读写受会话时区转换影响，还需核对可表示范围。`DATETIME` 保留日历值，存 UTC 时统一客户端与转换边界。按业务精度统一列、默认时间和自动更新时间。分别验证两个时区、跨日与毫秒值。明确由数据库还是应用维护更新时间，覆盖旁路写入。

## 同一租户内仅有效记录唯一

先决定删除后能否复用业务键。不能复用时保留普通唯一键。允许复用时，`UNIQUE (tenant_id, slug, deleted_at)` 会放过多条 `deleted_at IS NULL` 的有效记录。可把有效行映射到同一个非空标记，历史行映射到 NULL，利用 [MySQL 唯一索引的 NULL 语义](https://dev.mysql.com/doc/refman/8.4/en/create-index.html)。所有业务键部分必须非空。

以下为隔离库中的最小示例。排序规则在这里有意忽略大小写和重音。生产表另按生命周期补充审计字段、保留期限与清理策略。

```sql
CREATE TABLE item_key (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '记录主键',
  tenant_id BIGINT UNSIGNED NOT NULL COMMENT '租户',
  slug VARCHAR(96) NOT NULL COMMENT '租户内业务键',
  deleted_at DATETIME(3) NULL COMMENT '删除时间，UTC',
  deleted_by BIGINT UNSIGNED NULL COMMENT '删除操作者',
  active_key TINYINT GENERATED ALWAYS AS
    (IF(deleted_at IS NULL, 1, NULL)) VIRTUAL COMMENT '有效行唯一标记',
  PRIMARY KEY (id),
  UNIQUE KEY uq_live (tenant_id, slug, active_key),
  CONSTRAINT ck_delete_pair CHECK ((deleted_at IS NULL) = (deleted_by IS NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
  COMMENT='可复用的租户业务键';
```

- 复测同租户 `Cafe` 与 `café` 冲突、跨租户成功、连续两次删除并复用、恢复与新记录冲突、删除字段不成对失败。用两个连接同时抢同一有效键，确认只有一个成功。恢复冲突应保留历史并返回明确结果。
- 读、计数、关联和普通更新都按租户与有效状态过滤。删除和恢复用带当前状态的条件更新，同时写两列，检查影响行数。核对[生成列](https://dev.mysql.com/doc/refman/8.4/en/create-table-generated-columns.html)与 CHECK 在目标版本确实生效，应用不得写生成值。ORM 无法完整表达时保留经评审的原生迁移，检查下次生成的差异不会删掉约束。
