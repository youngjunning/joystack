# Alibaba Cloud PostgreSQL

Use this platform guide when the target is Alibaba Cloud ApsaraDB RDS for PostgreSQL or its Data Management (DMS) workflow. General PostgreSQL [modeling](../modeling.md), [migration](../migration.md) and [session checks](../session-checks.md) apply independently of the platform.

## RDS instance and application verification

1. Confirm the account, region, instance ID, endpoint, intended database and environment. Read the RDS configuration for TLS and certificate policy. The console version label, running PostgreSQL version and application connection are separate facts.
2. Run the read-only PostgreSQL session probes through the deployed business client. Compare the actual database name, version, TLS and effective privileges with RDS configuration. When a proxy is present, verify both hops and client hostname validation.
3. For DMS access confirm resource registration, target schema, the DMS control mode and execution role independently of the business application's role. Use the target's approved workflow and verify scoped readback after authorized execution.

See [RDS PostgreSQL TLS configuration](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/configure-ssl-encryption-for-an-apsaradb-rds-for-postgresql-instance).

## DMS

- [DMS guide](dms-guide.md) covers registration, access, supported change workflows, precheck, approval, execution, per-environment status, database readback and recovery.
- [DMS troubleshooting](dms-troubleshooting.md) covers SQL grouping, parser and statement shapes, DDL/DML separation, scoped retries and post-change checks.

Public-cloud features and organization's own DMS controls can differ. Confirm the actual environment's rules before proposing execution. If an organization has its own platform workflow, give its authorized operator the reviewed SQL and verification checklist.
