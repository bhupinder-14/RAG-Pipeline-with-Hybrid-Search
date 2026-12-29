# Runbook: Kafka Partition Reassignment

## Trigger
Broker disk >80% or 10 Gbps NIC saturation from skewed partition leadership.

## Procedure
Run `ncctl kafka plan-rebalance --cluster=prod-telemetry --throttle-bytes-per-sec=52428800`, wait for UnderReplicatedPartitions=0, then run `ncctl kafka clear-throttle`.
