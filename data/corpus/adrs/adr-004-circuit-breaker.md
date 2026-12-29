# ADR-004: Adaptive Circuit Breaker Configuration

## Decision
Trip Envoy and SDK circuit breakers at NC_CIRCUIT_BREAKER_THRESHOLD=0.50 (50% error rate over >=20 calls in 10s).

## Recovery
Keep circuit open for 15 seconds before admitting 3 half-open probe requests.
