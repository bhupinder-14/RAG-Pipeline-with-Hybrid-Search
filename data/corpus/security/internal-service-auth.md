# Security Policy: Internal Service mTLS + SPIFFE

## Requirements
East-west RPC requires TLS 1.3 mTLS using short-lived X.509 SPIFFE SVIDs (`spiffe://prod.novacloud.internal/ns/<ns>/sa/<sa>`).

## Restrictions
Static API keys and shared DB passwords are banned internally; Envoy enforces default-deny SPIFFE RBAC.
