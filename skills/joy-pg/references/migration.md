# PostgreSQL migration and environment evidence

Use this workflow for self-managed PostgreSQL or any managed provider. Establish the actual database and schema before preparing SQL. For Alibaba Cloud DMS, also follow the [platform guide](aliyun/README.md).

Follow the [schema selection rules](modeling.md#choose-the-schema): default new application-owned tables to `public`, introduce dedicated schemas for defined isolation requirements, and preserve the physical schema of existing tables. Verify the chosen schema and effective privileges in the target database before executing DDL.

## Discover required and pending migrations

1. Pin the code revision being delivered, including the upstream service when a client depends on it. Compare schema, SQL and read/write paths with the baseline to identify new DDL or backfills and existing prerequisites. For a project inventory, include handwritten SQL, ORM migrations and init or upgrade alternatives. Exclude superseded scripts after verifying the replacement. Report unrelated pending changes separately from release prerequisites.
2. For each target environment, resolve the exact database and schema from deployment configuration. Read the migration ledger, change ticket or execution receipt for the same SQL and environment. Use authorized read-only queries to verify live types, defaults, constraints, indexes or backfill invariants. File placement, build results and receipts from another environment are discovery clues. Use the target database to settle current state.
3. Report each migration and environment as **applied** when the receipt and current effects agree, **effects present, provenance unverified** when effects match without a receipt, **required** when a necessary change is absent, **partial or drifted** when only some effects match, **not applicable** when the target revision excludes it, or **unverified** when evidence is unavailable. A change that adds zero SQL can still depend on existing migrations.
4. Give the target, artifact or revision, evidence and remaining decision for each relevant item. Compare a partial application with the exact SQL before preparing recovery. Run database writes through the target's approved workflow with execution authorization.

## Prepare a change

Generate migration SQL files and their companion readback SQL without `--` line comments or `/* ... */` block comments. Put prerequisites, execution order, expected results and recovery instructions in the accompanying migration record. Add executable `COMMENT ON TABLE` for each new table and `COMMENT ON COLUMN` for each new column. When a column's meaning changes, update its description. Bare `CREATE TABLE` or `ADD COLUMN` is incomplete.

1. Record the exact target endpoint or instance, database, schema, PostgreSQL version, environment, change purpose, SQL revision, expected affected rows, rollout window and recovery plan. Capture the existing columns, comments, owner, grants, constraints and indexes plus data invariants relevant to the change. Use the actual DML predicate and joins in a read-only estimate.
2. Separate fresh-schema initialization from migration of existing data. For a required field on a populated table, expand compatibly, deploy compatible writers when necessary, backfill in bounded ranges, verify rows, and then enforce constraints. Remove obsolete fields after consumers have switched. Keep each schema or data change and readback separately reviewable.
3. For large DML, decide on a stable range or key, a pending condition, progress checkpoint, stopping count and concurrent-write strategy. Consider locks, replication lag and downtime budget. Use a transaction where supported by the intended operation; a partial outcome or retry requires readback and a fresh plan.
4. `CREATE INDEX CONCURRENTLY` needs execution outside a transaction block and can leave an invalid index if interrupted. For suitable foreign key or CHECK constraints, consider `NOT VALID` followed by `VALIDATE CONSTRAINT`. Check the server version, actual lock behavior, supported syntax and the deployment's change mechanism. See [CREATE INDEX](https://www.postgresql.org/docs/current/sql-createindex.html) and [ALTER TABLE](https://www.postgresql.org/docs/current/sql-altertable.html).
5. Test SQL semantics and migration ordering on matching PostgreSQL and an appropriate dataset. Prepare the approved execution mechanism or a manual checklist. Never infer actual database state from a schema file, pending directory or change request alone.

### Verify database comments

1. Inventory the tables and columns introduced or changed by the SQL, including columns added with `ALTER TABLE`. Match every expected description to a schema-qualified `COMMENT ON` statement, preserving exact identifier case. For an already-applied migration, prepare a separately reviewable metadata change for missing or outdated descriptions.
2. Apply the change in an isolated database and read back `obj_description(oid, 'pg_class')` for tables and `col_description(attrelid, attnum)` for columns. Assert the expected tables and columns exist and that their descriptions are present and accurate. Include missing descriptions in the read-only target check. A successful DDL run or the presence of a table alone is insufficient evidence.
3. For an ORM-backed table, match physical comments to its model descriptions. For a library-owned schema, derive field meanings from the locked dependency's storage contract and write the descriptions in SQL. Preserve the library's expected types, identifiers and constraints.

### Verify indexes for request-path queries

For lookups on a growing table, capture the generated SQL, predicate, casts, representative row count, statistics, and plans for both a present and a missing key. A json/jsonb text extraction used for equality lookup may need a matching expression index. Compare the plan and buffer usage at realistic cardinality. Start with plain `EXPLAIN`. Use `EXPLAIN (ANALYZE, BUFFERS)` only when authorized to execute the statement and its load is acceptable. [PostgreSQL EXPLAIN](https://www.postgresql.org/docs/current/sql-explain.html)

For concurrent index creation, verify that the runner can execute outside a transaction and check the write workload and lock budget. Ordinary creation can block writers. After the change, read back `pg_get_indexdef` and `pg_index.indisvalid` in the target database. `IF NOT EXISTS` can accept a same-name index with the wrong definition or an invalid one. An index that accelerates lookup does not establish uniqueness. Compare the actual application plan and end-to-end latency before calling the incident resolved. [PostgreSQL CREATE INDEX](https://www.postgresql.org/docs/current/sql-createindex.html)

### Preserve instants when changing timestamp types

Read the actual column type, precision and default in each target before choosing DDL. If the physical column already has the intended type, align the ORM contract to its existing precision. If the table is absent, handle initialization separately.

For a stored `timestamp without time zone`, establish the original wall-clock zone from historical writers, database session settings and samples tied to trusted instants. A current session setting or a bare wall-clock value alone cannot establish that history. Check for mixed writer conventions and ambiguous times around daylight-saving transitions before applying a single conversion.

Use an explicit `USING` expression so the conversion is independent of the migration session's zone. This example assumes the existing column has millisecond precision and all historic values were written as Shanghai wall time. Use `'UTC'` for values verified to represent UTC wall time. [PostgreSQL `AT TIME ZONE`](https://www.postgresql.org/docs/current/functions-datetime.html#FUNCTIONS-DATETIME-ZONECONVERT)

```sql
ALTER TABLE public.example_events
  ALTER COLUMN occurred_at TYPE timestamptz(3)
  USING (occurred_at AT TIME ZONE 'Asia/Shanghai');
```

Capture expected epoch values by stable key before migration and compare them afterward. Preserve nullability and verify the precision, default, indexes and application reads and writes. Account for locking, any table rewrite, and ORM compatibility during rollout. Validate the conversion under more than one session zone before execution.

### Preserve transaction boundaries across SQL entry points

Confirm whether the chosen console, change-ticket workflow or migration runner accepts explicit `BEGIN` and `COMMIT`, and whether it groups the submitted statements atomically. If the console rejects transaction control, preserve the transactional migration for a supported, approved runner. Removing the wrappers is safe for dependent DDL only when the replacement workflow guarantees a single transaction. Test a failure in a later statement and verify that earlier changes roll back.

When an administrative workbench accepts a specific reviewed migration while rejecting generic transactions, keep the submitted artifact aligned with the server-owned statement set. Use the parsed statements to identify the reviewed migration. Verify the target and operator permission, bind confirmation to the precheck snapshot, run the server-owned DDL in one transaction and verify the result before commit. Keep separately executable read-only checks and per-environment execution records with the project migration.

### Batch field renames from an administrative SQL editor

An administrative workbench can accept a bounded batch of independent column renames on a single verified table. Parse PostgreSQL syntax into structured rename operations, resolve the schema explicitly, validate distinct source and target names, check source existence and target absence, and retain the precheck snapshot. Generate quoted, canonical SQL from the structured input. Use the existing authorized schema-change workflow for review, confirmation, execution and readback. Bind the approval to the exact target and reviewed operation set, recheck structure before execution, and execute the approved related renames atomically where supported. Reject mixed statement types, ambiguous chains, cross-table batches, protected objects and unsupported operations; review them through their specific workflows. Do not treat a workbench's SQL preview as authorization to run DDL, and verify all application readers and writers for old column-name dependencies before approving a rename.

### Visual database administration

Prefer structured table, field, index, constraint and row forms that generate a change draft and show the SQL, target, expected effect and risks for confirmation. Keep the SQL editor available as a separate entry. Use visual selection of the table and every primary-key column. If results are formatted or truncated for rendering, provide trustworthy editability metadata or a separate exact key; never reconstruct a mutation key from truncated presentation text. Database-generated keys and ordinary defaults should be supported with an operation identity that remains stable during retries, a transactional deduplication record when required, and explicit readback after an ambiguous result. Include actual column typmod (precision or length) and relevant constraints/defaults in reviewed structure snapshots. Ordinary length, conversion, constraint and lock risks can be advisory with confirmation; database authorization, environment identity, execution scope and platform approvals still apply. Effects that cannot be bounded by the selected operation need their appropriate reviewed workflow.

## Read-only schema checks

Replace `app` and `example_items` with the verified target. Confirm the session and table exist before interpreting an empty column, constraint or index result.

```sql
SELECT current_database() AS database_name, current_schema() AS search_path_schema,
       session_user AS login_role, current_user AS effective_role,
       to_regclass('app.example_items') AS target_table;

SELECT column_name, udt_schema, udt_name, is_nullable, column_default
FROM information_schema.columns
WHERE table_schema = 'app' AND table_name = 'example_items'
ORDER BY ordinal_position;

SELECT attname AS column_name, col_description(attrelid, attnum) AS description
FROM pg_attribute
WHERE attrelid = to_regclass('app.example_items') AND attnum > 0 AND NOT attisdropped
ORDER BY attnum;

SELECT conname, convalidated, pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid = to_regclass('app.example_items')
ORDER BY conname;

SELECT indexrelid::regclass AS index_name, indisready, indisvalid,
       pg_get_indexdef(indexrelid) AS definition
FROM pg_index
WHERE indrelid = to_regclass('app.example_items')
ORDER BY index_name;
```

Add a data check with the actual predicate or key, such as remaining nulls, duplicates, or missing parent rows. Run large validation scans within the target's read workload budget. Verify role and TLS using the [session probes](session-checks.md). Compare the deployed ORM schema and run the relevant business smoke test when authorized.

## Link SQL to the actual database

Maintain one discoverable status record next to the migration files for each change and target environment. Record the exact SQL revision, target instance/database/schema, stage, approval or execution ID if applicable, timestamp, execution outcome, PostgreSQL readback including expected and observed results and relevant counts, application acceptance, and remaining recovery work. Preserve historical evidence if a later readback reveals drift.

Archive a pending environment-specific SQL file once successful execution and matching readback are established. If the object exists but its execution provenance is missing, record the observed state and mark provenance unverified. Directory names describe repository organization; the verification record and current database evidence determine whether another action is needed.

## Recover using observed state

If precheck fails before execution, diagnose the precheck mechanism. If a task fails after starting, identify committed statements or batches before retrying. For incorrect DML, review the reverse operation or verified backup and account for legitimate later writes. For incorrect DDL or row loss, compare historical schema and actual backup/PITR coverage; reversing schema changes cannot reconstruct lost rows. Choose resume, compensation, or restore under the approved change process. Reread schema and data after recovery.
