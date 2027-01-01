# PostgreSQL storage checks for Prisma 8

Use this reference when a Prisma application targets PostgreSQL. For generation, repository patterns, soft-delete operations or a runtime upgrade, load `joy-prisma` by name when available. This page covers the PostgreSQL side of the contract.

## Model and contract

Compare the [native field template](modeling.md#prisma-8-native-contract) with the physical identifiers, types, lengths, defaults and constraints. These mappings describe the tested PostgreSQL toolchain. Inspect the emitted storage types for the installed version.

| Prisma 7 schema syntax | Native Prisma 8 contract syntax | Storage and behavior |
| --- | --- | --- |
| `String @db.Uuid` | `Uuid` | PostgreSQL UUID, represented by a string in application code. |
| `String @db.VarChar(64)` | `String(storage: varchar, length: 64)` | Bounded character column. Choose length based on a real invariant. |
| `DateTime @db.Timestamptz(3)` | `DateTime` | Native default is `timestamptz(3)` with JavaScript `Date`. Preserve existing `timestamp` columns explicitly. |
| `@default(now()) @updatedAt` | `@default(now()) @onUpdate(now())` | Database creation default plus ORM-managed update timestamp. |
| `@default(uuid())` | `@onCreate(uuid())` | ORM-generated UUID; use a PostgreSQL SQL-expression default when other writers also require generation. |
| `Json` | `Json(storage: jsonb)` or the supported `Jsonb` syntax | For existing `jsonb` columns, check the emitted type. Plain `Json` may emit `json` even when reads and writes succeed. |

## Central data access layer

For PostgreSQL locks, catalog queries or DDL sharing a transaction with model operations, verify the same checked-out session owns both. Exercise rollback after a partial write. Confirm pool ownership, lock and statement timeouts, and effective role on that session.

## Soft deletion and actor fields

Where a key can be reused, check that the active-row partial unique index and the application visibility predicate agree. Test a restore collision in an isolated PostgreSQL database. Ensure the original row remains deleted and the new row remains active.

## Upgrade from Prisma 7

Compare old and new mappings against the same approved schema. Check PostgreSQL-specific expressions, extension requirements and database defaults with a second writer. Test `timestamp` and `timestamptz` values in distinct session time zones. Review permission or signature changes under the [migration workflow](migration.md). Use `joy-prisma` for runtime and caller conversion.
