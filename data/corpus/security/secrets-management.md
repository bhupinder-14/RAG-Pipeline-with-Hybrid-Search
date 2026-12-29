# Security Policy: Zero-Plaintext Secrets Management

## Vault Injection
Workloads fetch dynamic secrets from HashiCorp Vault via K8s ServiceAccount JWT into tmpfs (/vault/secrets); DB leases expire in <=12 hours.

## CI Enforcement
gitleaks blocks any commit containing .env credentials or high-entropy keys.
