# DMS guide for Alibaba Cloud RDS PostgreSQL

This guide covers the public-cloud DMS console and uses Alibaba Cloud's feature matrix to choose workflows for RDS PostgreSQL. An organization can expose different menus, permission rules, and approval policies. Apply the workflow available on the target instance, and verify any parser behavior observed on another deployment before treating it as a restriction.

## 1. Register the instance and establish access

1. Confirm the Alibaba Cloud account, region, RDS instance ID, endpoint, and target database. Find the instance in DMS or register it using its approved access method. Run **Test Connection** during registration. If this fails, use the returned error to distinguish network reachability, region-specific DMS IP allowlisting, account authentication, and insufficient database permissions. A connection from your workstation or application uses a different path. [Instance registration](https://www.alibabacloud.com/help/en/dms/getting-started/register-an-apsaradb-instance) · [DMS IP allowlisting](https://www.alibabacloud.com/help/en/dms/configure-an-ip-address-whitelist)
2. Record the instance's control mode: Flexible Management, Stable Change, or Security Collaboration. Also verify the selected access method and whether security hosting is enabled. Control mode, security hosting, and the database role used by DMS affect different parts of access and review. [DMS control modes](https://www.alibabacloud.com/help/en/dms/product-overview/control-modes) · [Security hosting](https://www.alibabacloud.com/help/en/dms/product-overview/security-hosting)
3. Check three layers when access fails: console login and cloud account permissions; DMS resource permissions for Query, Export, Change, or Design as needed; PostgreSQL role privileges and row-level policies. Use SQLConsole to confirm `current_database()`, `current_schema()`, `session_user`, and `current_user`. Verify the application session separately with [session checks](../session-checks.md). [DMS permissions](https://www.alibabacloud.com/help/en/dms/permissions/)
4. In **Standard Data Change**, search for the PostgreSQL target by **schema name**, then confirm the instance, database, and schema together. If several environments share `public`, match the full target identity before opening the ticket or running a query. [Standard data change](https://www.alibabacloud.com/help/en/dms/change-regular-data)

## 2. Choose the operation

| Goal | Starting point | PostgreSQL check |
| --- | --- | --- |
| Read structure, count target rows, or verify a result | SQLConsole with query permission | Use a schema-qualified table name and read-only statements. Use aggregates or small samples instead of exporting whole tables. |
| Scoped INSERT, UPDATE, or DELETE | Standard Data Change / Normal Data Modify ticket | Review SQL and expected rows. Confirm transaction, execution, and backup options on the actual ticket. |
| Large backfill | Evaluate Lockless Data Change (DML) | Public-cloud DMS lists RDS PostgreSQL support. Confirm the submitted statement and target instance are eligible, and plan for batching, row locks, and partial progress. |
| Create or alter tables, constraints, and indexes | Supported schema change entry or an approved pure-DDL ticket | The public-cloud matrix lists **Schema Change** for PostgreSQL, and marks **Lock-free Schema Change** and **Schema Design Pro** unsupported for the RDS PostgreSQL category. Verify which ticket the target deployment accepts before preparing the submission. |
| Compare schemas or recover previous DDL definitions | Schema versions, or schema comparison if the target supports it | Schema versions describe schema state. Check synchronization support and review generated SQL against the actual target before applying it. |

Use the [DMS feature matrix](https://www.alibabacloud.com/help/en/dms/product-overview/supported-database-types-and-features), [Lockless Data Change](https://www.alibabacloud.com/help/en/dms/perform-lock-free-dml-operations), and [Schema versions](https://www.alibabacloud.com/help/en/dms/manage-schema-versions) for current availability.

For Lockless Data Change, the documented statement families are `UPDATE`, `DELETE`, and `INSERT ... SELECT`. The guide lists shape restrictions, including no subqueries or `LIMIT` for update/delete, and no `LIMIT`, `ORDER BY`, or `GROUP BY` in the insert-select source. Check the detailed restrictions before picking this ticket type. For unsupported shapes, prepare a separately reviewed bounded DML plan. [Lockless DML limitations](https://www.alibabacloud.com/help/en/dms/perform-lock-free-dml-operations)

## 3. Prepare a reviewable change

Follow the provider-independent [migration workflow](../migration.md) for SQL preparation, readback and migration history; match each stage to the DMS entry supported by the actual target.

- Record the instance, database, schema, environment, purpose, SQL version, expected affected rows, rollout window, verification query, and recovery plan. Capture the current column definitions, owner, constraints and indexes, plus nulls, duplicate keys, and missing parent rows that affect the migration. For DML, estimate the intended scope with a read-only query using the same predicate and joins.
- Keep empty-schema initialization distinct from an existing-table migration. For a required new field on a populated table, expand with a compatible nullable column, deploy compatible writers when necessary, backfill in bounded batches, verify data, then enforce constraints. Keep each DDL or DML stage in its own ordered file or ticket and run verification queries separately. Plan any removal only after consumers have switched.
- For batch DML, define a stable range/key, a condition for pending rows, a progress checkpoint, and the expected stopping count. Decide how concurrent writes will be handled and how to resume from the last verified state. Review table size, expected write load, and replication lag or downtime budget.
- Plan PostgreSQL locks independently of DMS. Standard index creation can block writers. `CREATE INDEX CONCURRENTLY` requires execution outside a transaction block; confirm the selected ticket can provide that and verify index validity afterward. For suitable foreign key or CHECK constraints, consider `NOT VALID` followed by `VALIDATE CONSTRAINT` to separate enforcement for new writes from the historical scan. Verify the PostgreSQL version and ticket syntax before using either pattern. [PostgreSQL CREATE INDEX](https://www.postgresql.org/docs/18/sql-createindex.html) · [PostgreSQL ALTER TABLE](https://www.postgresql.org/docs/18/sql-altertable.html)

## 4. Precheck, approve, and execute

1. Test SQL semantics on matching PostgreSQL and an appropriate test dataset. Check precheck separately against the chosen DMS ticket. Public-cloud Standard Data Change reports statement splitting, statement type, permissions, SQL review, and scanned rows. Open the failing item and record the actual grouped statement, token, relative line, and status. For practical cases, see [troubleshooting and readback](dms-troubleshooting.md).
2. Compare DMS scanned rows with the planned workload and investigate an unexpectedly broad scan before approval. Rows examined, target rows expected to match, and actual rows changed are separate figures. Treat a precheck error as a stage result and inspect execution history before making conclusions about database state.
3. Use the target's approved submitter, approver, execution window, and operator. Before execution, inspect any available transaction, pause/batch, scheduling, and backup options. Verify the transaction scope rather than assuming one ticket or a failed task is atomic.
4. Monitor the exact task and each statement or batch. If a job is interrupted, capture the last successful statement, pending work and database evidence. For long DDL or DML, inspect lock waits, runtime and replica lag where available. Retry from the observed state using the approved workflow. [Standard data change](https://www.alibabacloud.com/help/en/dms/change-regular-data) · [DMS ticket management](https://www.alibabacloud.com/help/en/dms/ticket-management-1)

## 5. Verify in the database and record evidence

1. Match the ticket result to the exact environment and stage. Read PostgreSQL again and compare column types, default expressions, nullability, owner, effective grants, constraint validity, and index definitions against the plan.
2. For backfills, rerun expected residual-null, duplicate, and orphan checks and compare affected counts or stable key ranges. For Prisma applications, compare the deployed model and run the relevant business read or write smoke test only if authorized.
3. Report precheck, approval, execution, database readback, and application acceptance separately. Keep ticket ID, stage and SQL version, timestamp, counts, expected and observed results, and any remaining recovery work. DMS operation audit can supplement this record; a refreshed metadata view and the actual PostgreSQL catalogs answer different questions. [Operation audit](https://www.alibabacloud.com/help/en/dms/audit-operations-1) · [Schema versions](https://www.alibabacloud.com/help/en/dms/manage-schema-versions)

Use the [shared PostgreSQL readback queries](../migration.md#read-only-schema-checks) and [session checks](../session-checks.md) for role and TLS verification.

### Link repository SQL to the actual database

Maintain one status record per change and target environment. Link the exact SQL revision, instance/database/schema, DMS ticket and execution outcome, and timestamped PostgreSQL readback. Make it discoverable next to the migration files so both maintainers and agents can find it. Keep historical execution evidence when a later readback shows drift.

Archive a pending SQL file for a target once the ticket shows successful execution and the database readback matches the intended change. If the object exists but its execution provenance is missing, record the observed state and mark provenance as unverified. A directory name tracks repository organization. Use the status record and current PostgreSQL readback to determine whether an environment needs action.

## 6. Recover from failure or a bad result

| Situation | Choose recovery from the observed state |
| --- | --- |
| Precheck failed and no execution is recorded | Resolve the failing check; resubmit or edit per DMS rules. Read the state first if another stage previously ran. |
| A ticket failed after starting | Identify committed statements or batches, inspect resulting data and schema, then choose to resume, compensate, or restore. Closing a ticket can stop tasks; it cannot reverse effects already committed. |
| DML was wrong | Review prepared reverse SQL or the actual DMS backup artifact and later writes before generating a rollback ticket. Public-cloud Standard Data Change documents automatic backups for eligible UPDATE/DELETE with backup enabled. Confirm exclusions and artifact contents on the actual task. Plan independent recovery for inserts, truncation, and destructive DDL. |
| DDL was wrong or data was lost | Compare historical schema and review reverse DDL. Schema rollback cannot recreate lost row data. If needed, verify available RDS backup/PITR range and restore targets; prefer a separate restore target for comparison and selective recovery when it meets the recovery plan. |

Confirm expected rows, preservation of legitimate later writes, and application compatibility before recovery. Reread data and schema after recovery and retain that evidence with the original ticket. [DMS rollback options](https://www.alibabacloud.com/help/en/dms/change-regular-data) · [RDS PostgreSQL restoration](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/restoration-2/)
