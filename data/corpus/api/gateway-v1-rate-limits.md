# API Reference: Gateway v1 Rate Limits (Legacy)

## Tier Quotas (Fixed Window)
Legacy /v1/* uses a 60s fixed-window Redis counter (deprecated 2026-12-31): Free 60 req/min, Pro 600 req/min, Enterprise 3,000 req/min.

## Throttling Headers
Returns HTTP 429 ERR_RATE_V1_LIMIT with X-RateLimit-Limit, X-RateLimit-Remaining, and Retry-After.
