# Postmortem: Auth Token Outage (ERR_AUTH_4092)

## Root Cause
Key rotation promoted RSA-4096 kid=nc-prod-2026-01b before Envoy cache (jwks_cache_ttl_sec=900) expired, causing HTTP 401 ERR_AUTH_4092.

## Mitigation
Run `ncctl auth jwks-flush --cluster=all --force-refresh` and set `NC_JWKS_PROMOTION_DELAY_MS=1200000` (20 min).
