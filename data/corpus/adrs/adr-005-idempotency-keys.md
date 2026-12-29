# ADR-005: Distributed Idempotency Layer

## Decision
Mutating /v2/billing/* and /v2/clusters/* routes require a 36-char UUIDv4 x-idempotency-key stored in Redis with SHA-256 body hash for 24h (86400s).

## Conflict Semantics
Same key + identical payload returns cached response (x-idempotent-replay: true); mismatched payload returns HTTP 422 ERR_IDEMPOTENCY_PAYLOAD_MISMATCH.
