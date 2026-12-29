# Runbook: Layer-7 Edge DDoS Mitigation

## Trigger
Ingress rate >3.5x baseline p95 for 2 minutes with elevated HTTP 499/503 responses.

## Procedure
Run `ncctl waf set-mode --profile=under-attack --challenge=managed-js --ttl-min=30`, apply BGP Flowspec for >40 Gbps floods, and isolate /v2/auth/token.
