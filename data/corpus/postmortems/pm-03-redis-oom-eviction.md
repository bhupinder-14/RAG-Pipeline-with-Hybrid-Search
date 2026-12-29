# Postmortem: Redis OOM Cascade (REDIS_OOM_503)

## Root Cause
Cart history keys `sess:cart:history:*` lacked TTL on redis-session-shard-04 (32 GiB, maxmemory-policy noeviction), triggering REDIS_OOM_503.

## Mitigation
Run `ncctl redis scan-delete --shard=redis-session-shard-04 --pattern="sess:cart:history:*" --batch-size=1000` and enforce DEFAULT_CART_HISTORY_TTL_SEC=3600.
