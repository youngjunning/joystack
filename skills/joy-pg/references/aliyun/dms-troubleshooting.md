# DMS troubleshooting and readback

Use this casebook alongside the [complete DMS guide](dms-guide.md). The statement shapes below are diagnostic examples. A parser rejection observed on a managed deployment is not evidence that the public-cloud ticket rejects it.

Start with the failing check in the DMS ticket. The public-cloud Standard Data Change precheck reports SQL splitting, statement type, permissions, SQL review, and scanned rows. Open the SQL for that check and record the statement group, failing token and location, and the execution status. A precheck result and a PostgreSQL execution result refer to different stages. [DMS standard data change tickets](https://www.alibabacloud.com/help/en/dms/change-regular-data)

| Case | How to work through it |
| --- | --- |
| The console shows the schema name but the target is ambiguous. | Confirm the instance ID, database, schema, control mode, and DMS region. Match the SQLConsole session result against the intended ticket target before evaluating any SQL. |
| A ticket passes syntax checks but fails permission or scanned rows. | Check the particular failing item. Query and change permissions differ; the business app role can also differ from the DMS execution role. Compare the planned predicate and expected scope to the statement DMS inspected, including joins and schema qualification. |
| A script backfills a new column and then sets `NOT NULL`; precheck flags the trailing constraint or scanned-row check. | Check how DMS grouped the script. Split it into leading DDL, backfill DML, a separate read-only count of remaining nulls, and trailing DDL. Apply the constraint after verifying the backfill. For a unique key or foreign key, check duplicates or missing parent rows before the trailing DDL. |
| DMS highlights `IF`, `NOT`, or `ON`, and the statement works on PostgreSQL. | Inspect the exact statement and ticket type. Compare the parser result for `ALTER TABLE IF EXISTS`, `WHERE NOT EXISTS`, or `INSERT ... SELECT ... ON CONFLICT` only if it appears in the failing SQL. These are diagnostic examples; support varies by statement form and target rules. |
| A retry or rewrite needs to remain safe. | Reread schema and pending rows before preparing the next run. If a verified prerequisite guarantees a table exists and the ticket rejects an existence clause, a plain `ALTER TABLE` may express the intended step. For a missing-row backfill, an anti-join on a non-null key can select absent rows if the task accepts it, but concurrent writers still need a database uniqueness constraint and a conflict or retry plan. |
| An index build timed out or an approval window expired. | Check DMS execution history, PostgreSQL activity and locks where permitted, and the index definition and validity. An interrupted concurrent build can leave an invalid index. Plan the cleanup or replacement through the approved DDL path before retrying. |
| A ticket reports success. | Query the target database again. Check the changed columns, defaults, nullability, constraints and indexes, and quantify the expected data outcome. Record results per environment. For an index deployed through a separate ticket, confirm the predicate and index validity when relevant. |

Keep a fresh-schema bootstrap separate from a migration of an existing database. A generated create-table script can describe the end state but does not carry out backfills or transition existing constraints.

## Read-only checks for a change ticket

Run the [shared PostgreSQL schema and data readback queries](../migration.md#read-only-schema-checks) before and after the relevant ticket stage. Compare the observed state and expected outcome; retain the ticket and exact SQL revision alongside the evidence.
