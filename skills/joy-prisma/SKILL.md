---
name: joy-prisma
license: MIT
description: Prisma schema and Model design, client or contract generation, typed queries, transactions, soft deletion and version upgrades across database providers. Prisma 建模、客户端与契约生成、读写路径、事务及版本升级。适用于使用或计划引入 Prisma 的项目。
metadata:
  author: 杨俊宁
  email: luozhu2021@gmail.com
---

# JoyStack · Prisma

Start with the installed Prisma toolchain and an actual application call site. Preserve the application's chosen database, client and migration workflow unless the task changes them.

## Identify the path

| Request | Inspect | Verify |
| --- | --- | --- |
| Add or change a model | Schema inputs, mappings, naming and generated types | Match physical identifiers, types, nullability, defaults, keys and index semantics with the approved schema. Identify any required database changes. |
| Generate or upgrade | Lockfile, CLI config, generator or contract output, runtime imports and deployment build | Rebuild from source, typecheck an actual consumer, check the packaged output and exercise the runtime. |
| Fix a query, transaction or visibility rule | Request scope, repository, model call, driver and transaction owner | Run the real caller with authorized and denied cases, rollback and a representative failure or race. |
| Compare providers | Separate each config, input, output path, driver and client | Prove which client each caller uses. Check each provider's decoding, uniqueness and failure semantics independently. |

For Prisma Client projects, retain the configured generator and the project's normal generation command. Check where the application imports its client, including workers and test bundles. For contract-based runtimes, inspect the emitted storage and runtime bindings. A schema written in an older syntax can feed a newer runtime. Use the [Prisma 8 integration and upgrade guide](references/prisma8.md) only for the matching toolchain or an explicit migration.

## Trace one operation end to end

1. Across Prisma versions, require a Model for every application-owned table and every fixed shared table used by the service, including authorization, audit and history tables. Check physical names and trace real callers. Flag missing mappings and raw business CRUD that bypasses a declared Model.
2. Route fixed-table business reads and writes through Model operations or a supported typed query plan derived from the Model. A driver may execute a bound plan on the same transaction session. Keep migrations, backfills, catalog inspection, lock controls and authorized administrative SQL separate. Bind values and constrain dynamic identifiers. A fixed audit write inside an administrative operation still follows the Model rule.
3. Keep client and pool ownership explicit. Reuse the injected runtime for the same target and role. Execute dependent writes through the transaction client or its bound session. Inject a failure after the first write and verify that both changes roll back. Resolve an uncertain commit by reading the business key before retrying.
4. Derive actor and tenant from trusted context. Apply visibility and ownership to lists, counts, details, nested operations, updates and restores. Verify concurrent changes using affected rows, retained history and the resulting data. Exercise duplicate submissions and conflicting payloads separately.

## Handoff and acceptance

Report the installed versions, provider, source and output artifacts, caller evidence, physical changes required and tests by environment. Separate successful generation, applied migrations and verified application behavior. Never sign or modify a shared database as a side effect of generation, build or startup.

When storage, locking, permissions, migrations or live database evidence matter, identify the actual engine and use `joy-pg` for PostgreSQL or `joy-mysql` for MySQL by name if available. Exchange the model-to-column mapping, queries and required constraints. For other providers use their own rules. With only this Skill installed, complete the Prisma checks and identify any unverified provider-specific work. Route implementation, regression and environment evidence to `joy-build`, `joy-test` and `joy-verify` when available.
