# Runbook: Redis Cluster Shard Failover

## Diagnostics
Run `ncctl redis cluster-info --cluster=prod-cache-01` and inspect 16,384 hash slots.

## Recovery
Promote highest slave_repl_offset replica via CLUSTER FAILOVER (or TAKEOVER if quorum lost), confirm cluster_state:ok, and drain api-gateway pools.
