# ADR-007: Read-Replica Routing and Causal Consistency

## Decision
Writes return x-nc-consistency-lsn; reads within 5s pass this token so the router waits up to 150ms for replica replay or routes to primary.

## Impact
Eliminates stale-read race conditions caused by 40-250ms streaming replication lag.
