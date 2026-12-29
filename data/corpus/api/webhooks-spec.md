# API Reference: Outbound Webhooks & HMAC Verification

## Delivery & Retries
HTTPS POST with 10s timeout; retries 8 times over 24h (1m, 5m, 15m, 1h, 3h, 6h, 6h, 7h).

## Signature Check
Reject if abs(now - X-NC-Timestamp) > 300s; verify constant-time HMAC_SHA256(secret, f'{timestamp}.{raw_body}') against X-NC-Signature-256.
