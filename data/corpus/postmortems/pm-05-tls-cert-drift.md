# Postmortem: Mesh mTLS Failures (TLS_HANDSHAKE_882)

## Root Cause
Blocked UDP port 123 caused +14m clock skew on SPIRE agents, failing 15m X.509 SVID handshakes with TLS_HANDSHAKE_882.

## Mitigation
Allow UDP 123 to ntp1.novacloud.internal and raise SPIRE_DEFAULT_SVID_TTL=3600s.
