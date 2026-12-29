# Runbook: Production PostgreSQL Failover

## Scope & Approval
Covers nc-prod-pg-* 3-node Patroni synchronous clusters (RPO=0, RTO<=90s). Requires SEV-1 + Database On-Call Lead & IC sign-off. Never use --skip-fencing.

## Procedure
Pause PgBouncer (`ncctl pgbouncer pause --env=prod`), run fenced switchover (`ncctl db failover --env=prod --fence-old-primary=true`), resume traffic, and rebuild via pg_rewind.
