# ADR-002: Apache Kafka Over RabbitMQ for Telemetry

## Decision
Adopt Apache Kafka 3.7 (KRaft, RF=3, min.insync.replicas=2) for >45k msg/sec telemetry; keep RabbitMQ only for delayed task queues.

## Trade-offs
7-day log retention enables replayable ML backfills; salt enterprise tenant_id keys across 4 buckets to avoid hot partitions.
