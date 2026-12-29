# Postmortem: Postgres Pool Exhaustion (DB_POOL_714)

## Root Cause
Unindexed JSONB query on invoices locked rows during autovacuum, saturating 400 PgBouncer connections with DB_POOL_714.

## Mitigation
Set statement_timeout=4000ms, PgBouncer query_wait_timeout=3.0, and create concurrent GIN index idx_invoices_campaign_code.
