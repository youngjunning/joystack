# Prisma 8 integration and upgrades

Use this guide for a contract-based runtime. The examples were tested with a Prisma release candidate on PostgreSQL. Confirm capabilities against the installed packages. For MySQL and other providers, verify the adapter, namespace, conflict handling and codecs on the target engine. Keep PostgreSQL-specific commands and SQL confined to PostgreSQL.

Prisma 8 replaces the generated PrismaClient with a contract-driven runtime and a collection API. Check the [release status](https://www.prisma.io/docs/orm/release-status), the installed CLI/runtime versions and their peer requirements before choosing a migration. A locally exercised baseline was CLI 8.0.0-rc.45, PostgreSQL runtime and platform packages 8.0.0-rc.29, pg 8.23.1, TypeScript 5.9, Node 24.22.2, and isolated PostgreSQL 18.7. This is reproducibility evidence for that release candidate, not a universal version pin or deployment recommendation.

## Model and contract

Start from the schema the project actually builds. Keep compatibility inputs in their original syntax until a deliberate conversion. Review the emitted storage contract, including physical names and native types, before changing authoring format. For PostgreSQL field templates and DDL checks use `joy-pg` when available.

For MySQL, use `joy-mysql` when available. Verify generated columns, native types and index semantics on the target engine. Check driver and contract support before reusing an example from another provider.

Native contracts start with `// use prisma-8`, specify capabilities and use `@map` and `@@map` for physical identifiers. The emitted `contract.json` describes storage and execution, and `contract.d.ts` supplies types. Keep the chosen source of truth and reproduce both emitted files in CI. For existing enums, relations, database expressions, ignored fields, and extensions, consult the [version mapping](https://www.prisma.io/docs/orm/coming-from-prisma-orm-7).

For a multi-provider build, pair each configuration with its schema, output directory, provider adapter and consuming import. Emit them separately in a clean build. Confirm that the second emission preserves the first output. Test a representative value through each client. A passing build with stale generated types can mask a wrong runtime import.

## Central data access layer

Put the runtime factory, connection ownership, raw SQL execution and transaction API in a database module. Inject environment configuration and credentials from the application; keep the reusable layer independent of provider credentials and deployment topology. Use one lazy, bounded pool per distinct database and role. The application owns shutdown. A caller-supplied `pg.Pool` must be ended by its owner after the Prisma runtime is closed. Do not establish a second pool in a domain service that already has an injected client.

Organize model-specific persistence operations into repositories, including common query fragments, audit-field writes and deletion transitions. Application services supply trusted actor IDs and authorized business scope. Keep shared or legacy models with different schemas on explicit adapters. Do not assume a missing audit column exists. Centralization does not grant access to other databases or authorize administrative SQL. Preserve the application’s role separation, approval requirements and SQL policy gates.

Use native `db.orm.<namespace>.<Model>` collections for typed data. Use `.where(...)`, `.select(...)`, `.orderBy(...)`, `.limit(...)`, `.first()` and `.all()` to construct reads; `.create(...)`, `.updateFirst(...)` and `.updateAndCount(...)` perform writes. Centralize query fragments or narrowly scoped repository methods rather than trying to transparently rewrite every ORM operation. Prisma 8 provides middleware for query lifecycle hooks and custom collections for model methods; middleware alone does not establish row visibility, actor attribution, authorization or relational semantics.

- Check both the schema and the runtime callers. For each fixed application table, trace its physical table mapping in the generated contract and its actual reads and writes through the repository or service. A Model declaration does not satisfy the check if production CRUD still uses hand-written `SELECT`, `INSERT`, `UPDATE`, or `DELETE` via `pg`, `$queryRaw`, or `$executeRaw`. Convert that path to the Model or a typed Prisma query plan built from the contract, and verify it through the normal application entry point.
- Use the Model collection for ordinary CRUD. When a query requires a feature the collection cannot express, use the contract-backed Prisma SQL builder. Keep any necessary provider-specific expression local to that plan. If model-backed writes must be atomic with database operations, run them on the same transaction session. A driver bridge may execute a typed, contract-generated plan with bound values on that session. Keep the bridge in the data access layer and verify decoding, rollback, and concurrent behavior.
- Reserve hand-written SQL for separately scoped operations such as migrations and backfills, catalog inspection, database locks and session controls, or an explicitly authorized SQL console targeting tables selected at runtime. Keep these paths behind their corresponding permission and transaction boundaries. An audit write to a fixed application table still uses the Model contract, including when it records a console operation or a schema change.

Prefer native transactions when the operations use the typed ORM. Dynamic administration/catalog queries whose result columns are unknown before execution may use the same driver pool and a dedicated checked-out connection for their transaction. Keep SQL parameters bound and raw query results typed or explicitly decoded. Do not mix pool-level calls into an active transaction. Set acquisition, lock, statement and overall transaction budgets; roll back on error and release the connection. Handle idle pool errors and checked-out client error events; discard broken connections and never commit after an observed disconnect. A commit whose result is unknown requires readback before retrying.

## Soft deletion and actor fields

Prisma 8 has no built-in paranoid/soft-delete switch. Establish an active-record predicate (`deletedAt: null`) in a reusable repository or query fragment. Scope detail, list, count, update and relation operations; expose explicit trash and restore operations for authorized callers. Raw SQL must enforce the same visibility rule. Do not implement soft deletion as a generic hard-delete interception that silently changes arbitrary operations.

The following collection example uses the standard native contract. `records` is a collection from `db.orm.public.ExampleRecord`; `actorId` comes from authenticated application context. It illustrates full-collection authorization; if records have row-level scope, apply the authorized scope to the collection before these operations, including restore. Audit attribution is distinct from ownership.

```ts
// Common base for ordinary reads and changes.
const active = records.where({ deletedAt: null });
const row = await active.where({ id }).first();

// Insert: the database initializes id and time fields.
await records.create({ createdBy: actorId, updatedBy: actorId });

// Delete: time, actor and updatedBy are set in one conditional write.
const deleted = await active.where({ id }).updateAndCount({
  deletedAt: new Date(),
  deletedBy: actorId,
  updatedBy: actorId,
});

// Restore: a repeated restore affects zero rows.
const restored = await records.where({ id })
  .where(record => record.deletedAt.isNotNull())
  .updateAndCount({ deletedAt: null, deletedBy: null, updatedBy: actorId });
```

Return a clear absent/already-changed result for zero affected rows. Verify one affected row for a primary-key transition. Add a database CHECK for paired deletion metadata when every deleter has an actor. Never let user input override actor fields, deletion state or the authorization filter. Preserve creation attribution on update, advance update attribution on each covered write, and write an audit event in the same transaction when deletion and restore history must survive the restore itself. For a reusable business key, enforce active-row uniqueness using a mechanism supported by the target database. Test that a restore collision leaves both records unchanged. Verify constraints directly when the ORM cannot represent an invariant.

Exercise this layer on an isolated instance of the target engine through the actual application entry points, covering default visibility, ordinary updates, repeated and concurrent delete/restore, actor attribution, related rows, raw SQL, and uniqueness collisions. The PostgreSQL example template has also been emitted and exercised on isolated PostgreSQL 18.7 with both deletion fields, database insert defaults, attribution, an explicitly scoped collection, and repeated transitions. That fixture evaluates the mechanism; each application's authorization rules and relationship semantics have their own acceptance cases.

## Upgrade from Prisma 7

Choose a supported upgrade path based on the caller inventory, compatibility window and rollback needs. For PostgreSQL, compare the [one-pass guide](https://www.prisma.io/docs/guides/upgrade-prisma-orm/postgresql) with the [incremental migration guide](https://www.prisma.io/docs/guides/upgrade-prisma-orm/postgresql-incremental). Check the installed version’s package documentation for the selected provider.

1. Capture the initial ORM packages, lockfile, Node/TS versions, generated directories, schema, DB owners, runtime clients and tests. Inventory all raw SQL and transactions, ORM calls, generated type imports, lifecycle hooks and build entry points. Preserve other in-progress changes.
2. Install the CLI and matching runtime/platform dependencies using the project's package manager. The CLI and runtime may have different version numbers. Keep the runtime/platform peer set compatible. The PostgreSQL baseline required `pg`, `@types/pg` and the required Temporal polyfill version. A wrong polyfill peer can make contract configuration imports fail even before a database is contacted. Regenerate the lockfile and verify the root importer.
3. For an existing schema use `definePrismaConfig({ orm: defineConfig({ contract: prisma7Schema(...), output: ... }) })`. For a native contract, point `contract` at the native PSL file instead. `prisma contract emit` replaces `prisma generate`; it can run with no live database URL. Update build and test scripts, regenerate both artifacts, and exclude obsolete generated Prisma 7 TypeScript from incremental builds after removing old Client dependencies. For a CommonJS Node application, use `module` and `moduleResolution` `nodenext`, resolve JSON imports, and use `.js` extensions on relative dynamic imports as required by the actual compiler setup.
4. Rewrite callers deliberately. `whereUnique()` in compatibility mode may only accept primary-key fields; use equality filters over the real unique business key as needed. Compound idempotency must retain the database constraint and payload comparison. For the PostgreSQL baseline, `createAndCount(rows, { onConflict: 'skip' })` returns a number. Specify `conflictOn` when only a particular constraint should be skipped. `updateFirst()` can return `null`; preserve earlier not-found behavior. Express comparisons using field operators, for example `.where(row => row.id.gt(after))`; use `.where(row => row.status.in(states))` for membership. Avoid silently changing cursor or offset semantics. Check nullable values, omission, JSON and timestamps. The old `P20xx` errors are replaced by runtime codes and SQLSTATE information; update actual catch paths.
5. Native raw queries declare result codecs; dynamic result sets may need a typed driver adapter. Verify bigint, numeric, date and JSON decoding against actual queries. Replace old interpolation helpers such as `Prisma.join` with supported parameter binding (for example a typed SQL array parameter); preserve authorization, statement limits, transaction affinity and timeout behavior. Distinguish raw query failures from ORM failures. Test connection-loss events on both idle and checked-out connections.
6. Check upgrade tests on an isolated database and run typecheck, clean builds and normal test entry points with the deployment Node version. Use ephemeral listener ports for HTTP tests and lazy client construction for configuration tests, so existing developer services and real environment connections cannot affect results. Exercise insert defaults, `updatedAt`, duplicate handling, cursor paging, raw SQL and rollback, then test each model with soft-delete fields. Run independent review for behavior changes.
7. Prisma 8 database signatures are separate from emitting a contract. A missing or mismatching signature can produce a runtime warning in the exercised RC while queries continue. Check the current version's [runtime behavior](https://www.prisma.io/docs/orm/reference/transactions-and-runtime) and [db verify](https://www.prisma.io/docs/cli/db-verify). `db sign` writes database metadata; treat it as a database change. For deployments with split databases or shared schemas, establish the contract scope and actual privileges per database before signing. Never automatically sign, migrate, initialize or update an existing managed database as part of a build, test or application startup. Follow the authorized platform workflow and verify each environment's deployed code, permissions, TLS and application reads/writes before claiming completion.

The baseline above validated contract emission, actual native UUID/timestamp defaults and update generation, idempotent creation, paging, shared-model reads, raw binding and decoding, transaction rollback, read-only transactions, and a dedicated soft-delete fixture. Deployment against managed PostgreSQL, signing split database contracts, all possible relation operations, and restore collisions are separate acceptance cases.
