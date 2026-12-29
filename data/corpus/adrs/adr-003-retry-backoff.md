# ADR-003: Decorrelated Jitter Backoff and Retry Budgets

## Decision
Enforce decorrelated jitter backoff capped at NC_MAX_RETRY_BACKOFF_MS=8000 (100ms base, max 3 attempts) plus a 10% retry token bucket.

## Non-Retryable Rules
Never retry HTTP 400, 401, 403, 404, 409, 422, or POST requests without an x-idempotency-key header.
