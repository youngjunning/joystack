# PostgreSQL and Prisma field design

For each table, identify who writes to it, which predicates and joins matter, and what needs to be retained or restored. Document field semantics, nullability, default generation, and the write path responsible for changes. Use PostgreSQL constraints for invariants that every writer must follow.

## Design in this order

| Decision | Question to answer | What to write down |
| --- | --- | --- |
| Row meaning | What does exactly one row represent? Which facts can occur more than once? | One sentence per table. Give independently queried or retained occurrences their own rows. |
| Ownership and relationships | Who owns it? Can the relationship be missing? What happens when a parent is deleted? | Cardinality, FK columns, nullability, and deletion policy. Use an explicit join model when a relationship has fields or its own lifecycle. |
| Identity and invariants | How do callers refer to a row? What must be unique, even if requests race? | Primary key, scoped business keys, foreign keys, and any required CHECK. Use PostgreSQL's nullable-unique semantics only when multiple missing values are intended. |
| Fields and writers | What fact does each field represent? Who writes it, and when can it be empty? | Type, nullability, default, writer, and lifecycle. Put fields that are queried, joined, or constrained in typed columns. Use JSONB for genuinely variable payloads. |
| Query paths | What exact scope, filter, ordering, and pagination does the service need? | A few representative queries and the indexes that serve them. Check whether the primary/unique constraint already supplies an index. |
| Lifecycle | Can a record be modified, retried, restored, or expired? | State transitions, timestamp semantics, concurrency rules, and retention. Keep inherited table mappings distinct from newly owned schema. |

Design from the data first, express it in Prisma, then compare the approved DDL with the model. Where the chosen Prisma schema or tooling does not express a required database invariant, record it alongside the SQL and verify the actual database object.

## Choose time types and conversion boundaries

- Use `timestamptz(3)` for new instants such as creation, execution, completion and expiry when millisecond precision fits. Use `timestamp without time zone` only for a deliberate wall-clock date and time whose meaning is local. Preserve the actual type and precision when mapping an existing column. [PostgreSQL date/time types](https://www.postgresql.org/docs/current/datatype-datetime.html#DATATYPE-TIMESTAMPS)
- Accept API instants with an explicit offset and serialize them as UTC ISO 8601 with `Z`. Format for the user's or business's named time zone at the presentation boundary. Compare database epoch values with parsed API times to distinguish a display difference from a shifted instant. Treat an offset-free legacy value according to its verified source zone at the data-access boundary. Avoid fixed hour arithmetic and appending `Z` to an offset-free value of unknown origin.
- Keep recurring schedules as a cron expression plus an IANA time zone. Use the same zone for scheduling and preview. Actual executions and a calculated next execution can be represented as instants.
- Where a project enforces this convention in CI, check newly added instant fields in both the generated ORM contract and migration DDL. Keep legacy exceptions specific to the affected columns. In integration tests, write a known instant, read it through the application's normal API, and compare it with the stored epoch under different process or database session zones.

## Common field template

### Choose the schema

Use `public` for new application-owned tables by default, including the common Prisma Model template. Qualify physical names in migration SQL, such as `public.example_records`, and verify that the Prisma contract targets the same schema. Preserve the actual schema when mapping existing tables.

Create a dedicated schema when the application has a defined isolation requirement, such as separate module ownership, different role access to a collection of objects, or independently managed namespaces for multiple applications. Specify the owner, permitted roles, `USAGE` and `CREATE` grants, object privileges, Prisma mapping, and migration workflow before adopting it.

`public` is a schema name; `PUBLIC` is the grant recipient representing all roles. Schema access and table access are separate privileges. Check effective privileges, ownership, role membership and default privileges in each environment. A dedicated schema adds a namespace-level privilege boundary; per-user row isolation requires an appropriate application access policy or row-level security. For PostgreSQL 15 and later, verify the actual `public` schema grants, especially on upgraded or managed databases. See [PostgreSQL schemas](https://www.postgresql.org/docs/current/ddl-schemas.html) and [privileges](https://www.postgresql.org/docs/current/ddl-priv.html).

### Name new tables and columns

Use lowercase `snake_case` for new PostgreSQL tables and columns. Use `PascalCase` for Prisma model names and `camelCase` for Prisma fields. Map model names to physical table names with `@@map`, and map field names to physical column names with `@map` where they differ. For example, `ExampleRecord` uses `@@map("example_records")`, and `updatedAt` uses `@map("updated_at")`. A field such as `id` already matches its column name.

When mapping an existing table, use its actual physical identifiers. Any rename is a separate migration decision.

### Select the default fields

Use each row whose scope matches the new model.

| Scope | Default fields | Field descriptions |
| --- | --- | --- |
| Ordinary mutable business entity | `id`, `created_at`, `updated_at` | `id` is the stable record identifier. `created_at` is when the row was created. `updated_at` is the time of the latest write covered by the update policy, initialized on insert. Use `timestamptz(3)` when millisecond precision fits. |
| User-managed record | `created_by`, `updated_by` | `created_by` identifies the actor that created the record. `updated_by` identifies the latest actor under the update policy. Use stable IDs from the trusted identity context and define the identity of automated writers. |
| User-managed record with a normal delete action | `deleted_at`, `deleted_by` | `deleted_at` is when the record was soft-deleted. `deleted_by` identifies the actor that deleted it. Use recoverable deletion where retention and erasure requirements permit it. Both fields start as `NULL`. |

A composite key may identify a pure relationship row. Use `created_at` for the creation timestamp in the common template. Add a separate business timestamp when the domain tracks a distinct event. Append-only events and temporary data choose fields according to their own lifecycle.

For an ordinary user-managed entity with recoverable deletion, the template below assumes every writer has an authenticated user or system identity. Adapt the stable actor ID type to the identity contract and add the required business fields and constraints for the model.

#### Prisma 8 native contract

Use this form when the project authors its contract in Prisma 8 syntax. The example targets PostgreSQL 18; choose capability sets for the actual minimum supported database version. Native `DateTime` maps to `timestamptz(3)` and JavaScript `Date`. The database initializes both timestamps, and Prisma advances `updatedAt` on ORM updates. The optional expiry extension is described immediately after the model.

```prisma
// use prisma-8
capabilities {
  +postgres18
  +postgresDriver
}

model ExampleRecord {
  /// Stable record identifier, generated by PostgreSQL.
  id        Uuid      @id @default(sql`gen_random_uuid()`)
  /// Record creation time.
  createdAt DateTime  @default(now()) @map("created_at")
  /// Latest write covered by the update policy, initialized on creation.
  updatedAt DateTime  @default(now()) @onUpdate(now()) @map("updated_at")
  /// Identity of the actor that created the record.
  createdBy String    @map("created_by")
  /// Identity of the actor that made the latest covered write.
  updatedBy String    @map("updated_by")
  /// Soft-deletion time; NULL means the record is active.
  deletedAt DateTime? @map("deleted_at")
  /// Identity of the actor that deleted the record; cleared on restore.
  deletedBy String?   @map("deleted_by")

  @@map("example_records")
}
```

Optional field when the record has a defined expiry rule and an enforcement or cleanup owner:

```prisma
/// Expiration time; NULL means no scheduled expiration.
expiresAt DateTime? @map("expires_at")
```

See [Prisma 8 integration and soft deletion](prisma8.md) for emission, typed collection access and atomic audit-field writes. If Prisma 8 reads a Prisma 7 schema through `prisma7Schema(...)`, use the following authoring format instead; converting the runtime does not require renaming or retyping stored columns.

#### Prisma 7 schema or Prisma 8 `prisma7Schema(...)` compatibility input

```prisma
model ExampleRecord {
  /// Stable record identifier.
  id        String    @id @default(dbgenerated("gen_random_uuid()")) @db.Uuid
  /// Record creation time.
  createdAt DateTime  @default(now()) @map("created_at") @db.Timestamptz(3)
  /// Latest write covered by the update policy, initialized on creation.
  updatedAt DateTime  @default(now()) @updatedAt @map("updated_at") @db.Timestamptz(3)
  /// Identity of the actor that created the record.
  createdBy String    @map("created_by")
  /// Identity of the actor that made the latest covered write.
  updatedBy String    @map("updated_by")
  /// Soft-deletion time; NULL means the record is active.
  deletedAt DateTime? @map("deleted_at") @db.Timestamptz(3)
  /// Identity of the actor that deleted the record; cleared on restore.
  deletedBy String?   @map("deleted_by")

  @@map("example_records")
}
```

Initialize `createdBy` and `updatedBy` from the trusted identity context on creation. Advance `updatedBy` on normal changes, deletion and restoration. Set and clear the paired deletion fields atomically; if every delete has an actor, use a PostgreSQL CHECK to enforce that both fields are NULL or both are populated.

### Document every new field

Describe what the field means in the business domain. Include units, the meaning of `NULL`, or who sets the value when those details matter to a reader. Add a PostgreSQL column comment in the DDL and, when the table has a Prisma Model, a matching `///` description above the field. For library-owned tables without a Prisma Model, use the locked dependency's storage contract to describe each physical column. Verify the physical comments when a field's meaning changes.

```prisma
/// Time of the latest write covered by the record's update policy.
updatedAt DateTime @default(now()) @updatedAt @map("updated_at") @db.Timestamptz(3)
```

```sql
COMMENT ON COLUMN public.example_records.updated_at
  IS 'Time of the latest write covered by the record update policy.';
```

## Fields driven by the use case

- Use `occurred_at` or `recorded_at` when those events have distinct meanings. Add `expires_at` for a defined deadline with an enforcement or cleanup path.
- Use `status` for a business state machine. Add `version` for optimistic concurrency, checking the old value and incrementing it in the same update.
- Use `tenant_id`, `owner_id`, `source`, and `external_id` for ownership, scope, or synchronization. Include scope in the relevant queries and uniqueness constraints. Actor attribution records who acted. Ownership determines whose record it is.

Apply the template to new designs. Evaluate existing fields and indexes against their read and write paths and business contracts before proposing removals.

Use database defaults that everyone inserting the row should receive. In Prisma 7 syntax, SQL `DEFAULT gen_random_uuid()` maps to `@default(dbgenerated("gen_random_uuid()"))`; Prisma 8 native syntax uses `` @default(sql`gen_random_uuid()`) ``. Native Prisma 8 `@onCreate(uuid())` generates the value in the ORM. `DEFAULT now()` initializes a timestamp on insert. For subsequent writes, use the version-appropriate ORM update attribute or define a shared update mechanism for SQL jobs and other services. Prisma 8 native `Jsonb` preserves PostgreSQL JSONB; bare `Json` means PostgreSQL JSON.

For soft deletion, define active queries, related records, authorization, and restoration in the data access layer. Confirm nested operations and raw SQL separately. When eligible business keys can be reused, enforce active-row uniqueness with a PostgreSQL partial unique index and handle restore collisions. Use stable primary keys for references to records. Verify the index predicate and validity after migration.

Write `deleted_at` and `deleted_by` together on deletion. Clear them together on restore. Use an audit record when deletion and restoration history must survive restoration.

### Verify the first model that uses soft deletion

- Check that ordinary detail, list, count, relationship, and raw SQL queries hide deleted rows. Verify that normal updates cannot change deleted rows and that the trash view and restore action enforce the same access scope as the live record.
- Delete and restore with a single conditional update per action. Include authorized scope and the expected deletion state in the predicate, and update both deletion fields atomically. If all deleters have an identity, a database check can require the two fields to be null or populated together.
- On real PostgreSQL, verify repeated deletion, concurrent state transitions, and restoration. If an active unique key can be reused, verify that a new record can take the key and that restoring the old record reports a conflict without altering either record.
- Decide how related records are exposed while a parent is deleted, who can purge records, and how long they are retained. Exercise the entity's actual service or API against the target schema before describing the mechanism as ready.

## Worked example: a task and its runs

This example uses Prisma 7 schema syntax, also accepted by Prisma 8 through `prisma7Schema(...)`. For native Prisma 8 contracts, use the type and generator mappings in [Prisma 8](prisma8.md).

Assume users list their task definitions and can start a task more than once. Each execution has its own status and history. Retrying the same submission must return the same run; a deliberate new execution uses a new request key. Runs remain available for investigation.

```prisma
enum TaskRunStatus {
  QUEUED
  RUNNING
  SUCCEEDED
  FAILED

  @@map("task_run_status")
}

model Task {
  id        String    @id @default(dbgenerated("gen_random_uuid()")) @db.Uuid
  ownerId   String    @map("owner_id")
  title     String
  createdAt DateTime  @default(now()) @map("created_at") @db.Timestamptz(3)
  updatedAt DateTime  @default(now()) @updatedAt @map("updated_at") @db.Timestamptz(3)
  runs      TaskRun[]

  @@index([ownerId, createdAt(sort: Desc), id(sort: Desc)])
  @@map("tasks")
}

model TaskRun {
  id          String        @id @default(dbgenerated("gen_random_uuid()")) @db.Uuid
  taskId      String        @map("task_id") @db.Uuid
  requestKey  String        @map("request_key")
  status      TaskRunStatus @default(QUEUED)
  createdAt   DateTime      @default(now()) @map("created_at") @db.Timestamptz(3)
  updatedAt   DateTime      @default(now()) @updatedAt @map("updated_at") @db.Timestamptz(3)
  startedAt   DateTime?     @map("started_at") @db.Timestamptz(3)
  finishedAt  DateTime?     @map("finished_at") @db.Timestamptz(3)
  task        Task          @relation(fields: [taskId], references: [id], onDelete: Restrict)

  @@unique([taskId, requestKey])
  @@index([taskId, createdAt(sort: Desc), id(sort: Desc)])
  @@map("task_runs")
}
```

- The FK binds every run to an existing task, and `Restrict` requires an explicit retention decision before deleting a task with history. Here `ownerId` is an external identity; if ownership is managed in this database, design the appropriate FK and match the owner's ID type.
- The task list filters by `ownerId`; the run history filters by `taskId`. Both sort by descending creation time and ID, with ID breaking timestamp ties for pagination. The idempotency constraint has a different purpose: it protects concurrent requests that submit the same key for the same task.
- `created_at` tells when the run was queued. The nullable `started_at` and `finished_at` record separate facts. A worker should update the status and its timestamp in the same write, conditioned on the prior state if workers can race. The enum limits valid values; the write rules control transitions.
- Treat `requestKey` as part of the API contract. Authorize access to the parent task before creating or looking up a run. If the same key arrives with a different payload, define whether the request is rejected or resolves to the original run.

See [Prisma Schema API](https://www.prisma.io/docs/orm/v7/reference/prisma-schema-reference), [PostgreSQL UUID functions](https://www.postgresql.org/docs/current/functions-uuid.html), and [partial indexes](https://www.postgresql.org/docs/current/indexes-partial.html).
