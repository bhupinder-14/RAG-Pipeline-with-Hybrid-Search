# Postmortem: Kafka Consumer Stall (KAFKA_LAG_901)

## Root Cause
48-level nested JSON exceeded max.poll.interval.ms (300000ms) on billing-aggregator-cg, triggering rebalance storms and KAFKA_LAG_901.

## Mitigation
Run `ncctl kafka skip-poison --group=billing-aggregator-cg --topic=nc.telemetry.raw.v3 --max-records=500` and set MAX_JSON_NESTING_DEPTH=12.
