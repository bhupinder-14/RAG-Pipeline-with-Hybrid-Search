# ADR-001: PostgreSQL Over MongoDB for Billing Ledger

## Decision
Use PostgreSQL 16 with synchronous multi-AZ WAL replication for double-entry billing ledgers and invoices; restrict MongoDB to UI audit logs.

## Trade-offs
Adds ~1.8ms p99 commit latency (<12,000 TPS) in exchange for strict multi-row ACID transactions and monthly range partitioning.
