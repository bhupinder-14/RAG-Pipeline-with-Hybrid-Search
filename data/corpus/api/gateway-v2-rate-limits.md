# API Reference: Gateway v2 Rate Limits (Current)

## Tier Quotas (Token Bucket)
Current /v2/* uses distributed Redis Lua token buckets: Free 20 req/s (burst 40), Pro 150 req/s (burst 300), Enterprise 1,000 req/s (burst 2,500, max 250 concurrent).

## Throttling Headers
Returns HTTP 429 ERR_RATE_V2_BUCKET_EMPTY with IETF RateLimit-Limit, RateLimit-Remaining, and RateLimit-Reset headers.
