---
name: joy-pg
license: MIT
description: Design, migrate, troubleshoot and verify PostgreSQL across self-managed and managed providers, including Prisma schema design, fields, timestamps, soft deletion, constraints, indexes, SQL migrations, TLS and role privileges. Use the Alibaba Cloud RDS and DMS reference when that platform is involved. PostgreSQL 建模、迁移、软删除与运行验收，按目标平台选择专项指南。
metadata:
  author: 杨俊宁
  email: luozhu2021@gmail.com
---

# JoyStack · PostgreSQL

Own PostgreSQL data design, migration semantics and database evidence. Identify the target PostgreSQL version, write paths, deployment environment, database and schema, ORM and provider before making changes. Select the database rules first and apply the target platform's supported execution and authorization workflow.

## Choose the task

| Task | Reference | Output |
| --- | --- | --- |
| Schema and model design, field defaults, constraints, indexes, timestamps, soft deletion and Prisma | [Modeling](references/modeling.md) | Model, physical identifiers, business invariants, write rules and representative queries |
| Prisma 8 adoption, contract generation, model-backed data access, runtime and soft deletion | [Prisma 8](references/prisma8.md) | Version-compatible contract, client and repository boundaries, upgrade checks and local integration evidence |
| Application connection, version, TLS and effective privileges | [Session checks](references/session-checks.md) | Per-environment connection and role evidence |
| Whether a code change needs SQL or existing migrations remain unapplied | [Migration discovery](references/migration.md#discover-required-and-pending-migrations) | Per-environment decision with artifact, execution record and read-only database evidence |
| New or existing schema migration, DDL, DML, backfill, recovery and verification | [Migration workflow](references/migration.md) | Ordered change SQL, verification queries, recovery plan and environment-specific execution evidence |
| Alibaba Cloud RDS for PostgreSQL or Data Management (DMS) | [Alibaba Cloud platform guide](references/aliyun/README.md) | RDS configuration, DMS registration, ticket selection, precheck, troubleshooting and readback |

For other managed services or self-managed PostgreSQL, use the same database workflow and verify the provider's actual version, privileges, TLS, connection and change-control mechanisms against its current documentation. If platform-specific details are unavailable, report the unknowns and proceed with portable design and authorized read-only checks.

Own migration discovery when a change or release might depend on database changes. Check both whether the current change adds SQL and whether the target still lacks an existing prerequisite. Use authorized read-only probes before handing off to implementation, verification or release.

## Design a model

- In a Prisma project, map every application-owned table and every fixed shared table used by the service to a Prisma Model, including audit, history, and authorization tables. Route application reads and writes through the model-backed data access layer. Follow the [Prisma access rules](references/prisma8.md#central-data-access-layer) for transactions that also require PostgreSQL locks, catalog queries, or DDL.
- Establish row meaning, relationships, ownership, required invariants and query paths. Use PostgreSQL constraints to enforce invariants across writers, and verify Prisma mappings against the physical schema.
- Place new application-owned tables in `public` by default. Create a dedicated schema when there is a defined ownership, namespace or access-isolation requirement. Preserve existing schema mappings and follow the [schema selection rules](references/modeling.md#choose-the-schema).
- For ordinary mutable business entities default to a stable primary key, `created_at`, `updated_at` and required business fields. User-managed records default to `created_by` and `updated_by`; ordinary recoverable deletion defaults to paired `deleted_at` and `deleted_by`. Add optional `expires_at` when a defined expiry and enforcement or cleanup path exist. Use `snake_case` for new PostgreSQL tables and columns, `camelCase` for Prisma fields and `@map` / `@@map` as needed. Document model fields and physical column comments.
- Default new instant fields to `timestamptz(3)` where millisecond precision fits. Follow [timestamp design](references/modeling.md#choose-time-types-and-conversion-boundaries) and [legacy timestamp migration](references/migration.md#preserve-instants-when-changing-timestamp-types). Inspect the Prisma version and contract authoring format. Prisma 7 `@updatedAt` and Prisma 8 `@onUpdate(now())` are ORM-managed; direct SQL and other clients need a shared update policy. Keep existing physical mappings until their rename is independently approved.
- For soft deletion, concentrate scoped reads, updates, atomic deletion and restoration in the data access layer. Hide deleted rows from ordinary queries and validate relationship operations, raw SQL, concurrent state changes and restore collisions on real PostgreSQL. Use an active-row partial unique index when a business key can be reused; choose retention and purge based on the record lifecycle.

## Verify each environment

- Treat table and column descriptions as part of the migration contract. Cover every new table and every new or changed column in executable PostgreSQL `COMMENT ON` statements, including handwritten migrations and library-managed tables initialized by the project. Follow the [migration verification gate](references/migration.md#verify-database-comments) before handing off SQL.

1. Confirm the intended endpoint, database, schema, version and deployed application. In the authorized runtime, use the business client and injected configuration to read the current session; if opening a fresh probe connection, close it and distinguish that evidence from an existing connection. Keep credentials inside the runtime.
2. Record database name, server version, login and effective roles, TLS, schema rights and relevant table rights. Compare environments and deployments and record the sample size.
3. Check each hop through any proxy. PostgreSQL reports encryption for the connection it receives; verify client-to-proxy encryption and hostname validation at the client separately. Budget connections across replicas, workers and deployment overlap.

## Handoff and acceptance

Give model decisions and reviewed SQL to the implementation owner. Apply the actual environment's change approval, permissions and execution rules. Pass implementation and behavior tests to `joy-build` and `joy-test`, and actual database and application evidence to `joy-verify`. A generated model, syntax check, successful migration ticket and successful application operation are distinct results. If the deployment platform restricts automated changes, prepare a manual checklist and read back the state after authorized execution. No Skill invocation grants credentials or permission to mutate a database.

See [source and license](references/source-review.md).
