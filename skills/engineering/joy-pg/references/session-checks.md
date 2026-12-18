# PostgreSQL session checks

Run these queries through the deployed application's business client. Start with the first query and add the table check when verifying permissions. The examples use `public`; substitute the verified schema when different.

```sql
SELECT current_database() AS database_name,
       current_setting('server_version') AS server_version,
       session_user AS login_role,
       current_user AS effective_role,
       s.ssl AS tls,
       s.version AS tls_version,
       pg_get_userbyid(d.datdba) AS database_owner,
       has_database_privilege(current_user, d.oid, 'CREATE') AS database_create,
       has_schema_privilege(current_user, 'public', 'USAGE') AS schema_usage,
       has_schema_privilege(current_user, 'public', 'CREATE') AS schema_create,
       r.rolsuper, r.rolcreatedb, r.rolcreaterole, r.rolreplication, r.rolbypassrls
FROM pg_database AS d
JOIN pg_roles AS r ON r.rolname = current_user
LEFT JOIN pg_stat_ssl AS s ON s.pid = pg_backend_pid()
WHERE d.datname = current_database();
```

```sql
SELECT c.relname AS table_name,
       pg_get_userbyid(c.relowner) AS table_owner,
       has_table_privilege(current_user, c.oid, 'SELECT') AS can_select,
       has_table_privilege(current_user, c.oid, 'INSERT') AS can_insert,
       has_table_privilege(current_user, c.oid, 'UPDATE') AS can_update,
       has_table_privilege(current_user, c.oid, 'DELETE') AS can_delete,
       has_table_privilege(current_user, c.oid, 'TRUNCATE') AS can_truncate,
       row_security_active(c.oid) AS rls_active
FROM pg_class AS c
JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE n.nspname = 'public'
  AND c.relkind IN ('r', 'p')
ORDER BY c.relname;
```

`tls = false` means this PostgreSQL connection is unencrypted. A missing stats row is an unknown result. Table grants can come from ownership or role membership; read schema access and row-security status alongside table permissions. These checks assess catalog privileges and do not perform writes.

See [pg_stat_ssl](https://www.postgresql.org/docs/current/monitoring-stats.html#MONITORING-PG-STAT-SSL-VIEW) and [pg_roles](https://www.postgresql.org/docs/current/view-pg-roles.html).
