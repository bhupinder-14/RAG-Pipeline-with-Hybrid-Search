from pathlib import Path

import fitz

CORPUS = Path("data/corpus")

MD_DOCS = [
    (
        "postmortems/pm-01-auth-token-storm.md",
        "Postmortem: Auth Token Outage (ERR_AUTH_4092)",
        "Root Cause",
        "Key rotation promoted RSA-4096 kid=nc-prod-2026-01b before Envoy cache (jwks_cache_ttl_sec=900) expired, causing HTTP 401 ERR_AUTH_4092.",
        "Mitigation",
        "Run `ncctl auth jwks-flush --cluster=all --force-refresh` and set `NC_JWKS_PROMOTION_DELAY_MS=1200000` (20 min).",
    ),
    (
        "postmortems/pm-02-kafka-consumer-stall.md",
        "Postmortem: Kafka Consumer Stall (KAFKA_LAG_901)",
        "Root Cause",
        "48-level nested JSON exceeded max.poll.interval.ms (300000ms) on billing-aggregator-cg, triggering rebalance storms and KAFKA_LAG_901.",
        "Mitigation",
        "Run `ncctl kafka skip-poison --group=billing-aggregator-cg --topic=nc.telemetry.raw.v3 --max-records=500` and set MAX_JSON_NESTING_DEPTH=12.",
    ),
    (
        "postmortems/pm-03-redis-oom-eviction.md",
        "Postmortem: Redis OOM Cascade (REDIS_OOM_503)",
        "Root Cause",
        "Cart history keys `sess:cart:history:*` lacked TTL on redis-session-shard-04 (32 GiB, maxmemory-policy noeviction), triggering REDIS_OOM_503.",
        "Mitigation",
        'Run `ncctl redis scan-delete --shard=redis-session-shard-04 --pattern="sess:cart:history:*" --batch-size=1000` and enforce DEFAULT_CART_HISTORY_TTL_SEC=3600.',
    ),
    (
        "postmortems/pm-04-db-pool-exhaustion.md",
        "Postmortem: Postgres Pool Exhaustion (DB_POOL_714)",
        "Root Cause",
        "Unindexed JSONB query on invoices locked rows during autovacuum, saturating 400 PgBouncer connections with DB_POOL_714.",
        "Mitigation",
        "Set statement_timeout=4000ms, PgBouncer query_wait_timeout=3.0, and create concurrent GIN index idx_invoices_campaign_code.",
    ),
    (
        "postmortems/pm-05-tls-cert-drift.md",
        "Postmortem: Mesh mTLS Failures (TLS_HANDSHAKE_882)",
        "Root Cause",
        "Blocked UDP port 123 caused +14m clock skew on SPIRE agents, failing 15m X.509 SVID handshakes with TLS_HANDSHAKE_882.",
        "Mitigation",
        "Allow UDP 123 to ntp1.novacloud.internal and raise SPIRE_DEFAULT_SVID_TTL=3600s.",
    ),
    (
        "adrs/adr-001-postgresql-billing.md",
        "ADR-001: PostgreSQL Over MongoDB for Billing Ledger",
        "Decision",
        "Use PostgreSQL 16 with synchronous multi-AZ WAL replication for double-entry billing ledgers and invoices; restrict MongoDB to UI audit logs.",
        "Trade-offs",
        "Adds ~1.8ms p99 commit latency (<12,000 TPS) in exchange for strict multi-row ACID transactions and monthly range partitioning.",
    ),
    (
        "adrs/adr-002-kafka-telemetry.md",
        "ADR-002: Apache Kafka Over RabbitMQ for Telemetry",
        "Decision",
        "Adopt Apache Kafka 3.7 (KRaft, RF=3, min.insync.replicas=2) for >45k msg/sec telemetry; keep RabbitMQ only for delayed task queues.",
        "Trade-offs",
        "7-day log retention enables replayable ML backfills; salt enterprise tenant_id keys across 4 buckets to avoid hot partitions.",
    ),
    (
        "adrs/adr-003-retry-backoff.md",
        "ADR-003: Decorrelated Jitter Backoff and Retry Budgets",
        "Decision",
        "Enforce decorrelated jitter backoff capped at NC_MAX_RETRY_BACKOFF_MS=8000 (100ms base, max 3 attempts) plus a 10% retry token bucket.",
        "Non-Retryable Rules",
        "Never retry HTTP 400, 401, 403, 404, 409, 422, or POST requests without an x-idempotency-key header.",
    ),
    (
        "adrs/adr-004-circuit-breaker.md",
        "ADR-004: Adaptive Circuit Breaker Configuration",
        "Decision",
        "Trip Envoy and SDK circuit breakers at NC_CIRCUIT_BREAKER_THRESHOLD=0.50 (50% error rate over >=20 calls in 10s).",
        "Recovery",
        "Keep circuit open for 15 seconds before admitting 3 half-open probe requests.",
    ),
    (
        "adrs/adr-005-idempotency-keys.md",
        "ADR-005: Distributed Idempotency Layer",
        "Decision",
        "Mutating /v2/billing/* and /v2/clusters/* routes require a 36-char UUIDv4 x-idempotency-key stored in Redis with SHA-256 body hash for 24h (86400s).",
        "Conflict Semantics",
        "Same key + identical payload returns cached response (x-idempotent-replay: true); mismatched payload returns HTTP 422 ERR_IDEMPOTENCY_PAYLOAD_MISMATCH.",
    ),
    (
        "adrs/adr-006-cold-storage.md",
        "ADR-006: Tiered Cold Storage Lifecycle",
        "Decision",
        "Retain hot logs 14 days in OpenSearch, warm Zstd Parquet files days 15-90 in S3, and compliance archives in Glacier Deep Archive for 7 years.",
        "Impact",
        "Reduces monthly NVMe Elasticsearch storage spend by $68,000/month.",
    ),
    (
        "adrs/adr-007-read-replica-routing.md",
        "ADR-007: Read-Replica Routing and Causal Consistency",
        "Decision",
        "Writes return x-nc-consistency-lsn; reads within 5s pass this token so the router waits up to 150ms for replica replay or routes to primary.",
        "Impact",
        "Eliminates stale-read race conditions caused by 40-250ms streaming replication lag.",
    ),
    (
        "api/gateway-v1-rate-limits.md",
        "API Reference: Gateway v1 Rate Limits (Legacy)",
        "Tier Quotas (Fixed Window)",
        "Legacy /v1/* uses a 60s fixed-window Redis counter (deprecated 2026-12-31): Free 60 req/min, Pro 600 req/min, Enterprise 3,000 req/min.",
        "Throttling Headers",
        "Returns HTTP 429 ERR_RATE_V1_LIMIT with X-RateLimit-Limit, X-RateLimit-Remaining, and Retry-After.",
    ),
    (
        "api/gateway-v2-rate-limits.md",
        "API Reference: Gateway v2 Rate Limits (Current)",
        "Tier Quotas (Token Bucket)",
        "Current /v2/* uses distributed Redis Lua token buckets: Free 20 req/s (burst 40), Pro 150 req/s (burst 300), Enterprise 1,000 req/s (burst 2,500, max 250 concurrent).",
        "Throttling Headers",
        "Returns HTTP 429 ERR_RATE_V2_BUCKET_EMPTY with IETF RateLimit-Limit, RateLimit-Remaining, and RateLimit-Reset headers.",
    ),
    (
        "api/webhooks-spec.md",
        "API Reference: Outbound Webhooks & HMAC Verification",
        "Delivery & Retries",
        "HTTPS POST with 10s timeout; retries 8 times over 24h (1m, 5m, 15m, 1h, 3h, 6h, 6h, 7h).",
        "Signature Check",
        "Reject if abs(now - X-NC-Timestamp) > 300s; verify constant-time HMAC_SHA256(secret, f'{timestamp}.{raw_body}') against X-NC-Signature-256.",
    ),
    (
        "api/pagination-filtering.md",
        "API Reference: Cursor Pagination and Filtering",
        "Pagination",
        "Use opaque Base64URL cursor parameter and limit (default 50, max 200) ordered by (created_at DESC, id DESC).",
        "Filtering",
        "Use bracket syntax filter[status]=active; unindexed fields return HTTP 400 ERR_UNINDEXED_FILTER_FIELD.",
    ),
    (
        "api/cluster-provisioning.md",
        "API Reference: Managed Kubernetes Clusters (/v2/clusters)",
        "Constraints",
        "Requires x-idempotency-key and clusters:write scope. Supports K8s 1.30-1.32, mandatory HA control plane for prod, max 12 node pools (100 nodes/pool).",
        "Lifecycle",
        "Transitions PENDING -> PROVISIONING_CONTROL_PLANE -> JOINING_WORKERS -> READY (median 4m 20s).",
    ),
    (
        "runbooks/staging-db-failover.md",
        "Runbook: Staging PostgreSQL Failover",
        "Scope & Approval",
        "Covers nc-stg-pg-* single-AZ async replicas (RTO 10m, RPO 30s). No VP/IC approval needed; notify #eng-staging-alerts.",
        "Procedure",
        "Run `ncctl db promote --env=staging --cluster=nc-stg-pg-01 --skip-fencing`, verify Consul DNS, and run `ncctl smoke-test --env=staging --suite=db-rw`.",
    ),
    (
        "runbooks/prod-db-failover.md",
        "Runbook: Production PostgreSQL Failover",
        "Scope & Approval",
        "Covers nc-prod-pg-* 3-node Patroni synchronous clusters (RPO=0, RTO<=90s). Requires SEV-1 + Database On-Call Lead & IC sign-off. Never use --skip-fencing.",
        "Procedure",
        "Pause PgBouncer (`ncctl pgbouncer pause --env=prod`), run fenced switchover (`ncctl db failover --env=prod --fence-old-primary=true`), resume traffic, and rebuild via pg_rewind.",
    ),
    (
        "runbooks/redis-cluster-failover.md",
        "Runbook: Redis Cluster Shard Failover",
        "Diagnostics",
        "Run `ncctl redis cluster-info --cluster=prod-cache-01` and inspect 16,384 hash slots.",
        "Recovery",
        "Promote highest slave_repl_offset replica via CLUSTER FAILOVER (or TAKEOVER if quorum lost), confirm cluster_state:ok, and drain api-gateway pools.",
    ),
    (
        "runbooks/kafka-rebalance.md",
        "Runbook: Kafka Partition Reassignment",
        "Trigger",
        "Broker disk >80% or 10 Gbps NIC saturation from skewed partition leadership.",
        "Procedure",
        "Run `ncctl kafka plan-rebalance --cluster=prod-telemetry --throttle-bytes-per-sec=52428800`, wait for UnderReplicatedPartitions=0, then run `ncctl kafka clear-throttle`.",
    ),
    (
        "runbooks/k8s-node-drain.md",
        "Runbook: Safe Kubernetes Worker Node Drain",
        "Procedure",
        "Cordon node, run `kubectl drain <node> --ignore-daemonsets --delete-emptydir-data --grace-period=45 --timeout=300s`, reboot, uncordon, and check `cilium status`.",
        "Stateful Rule",
        "Never force-delete local-NVMe Kafka or Postgres pods; wait for graceful operator handoff.",
    ),
    (
        "runbooks/edge-ddos-mitigation.md",
        "Runbook: Layer-7 Edge DDoS Mitigation",
        "Trigger",
        "Ingress rate >3.5x baseline p95 for 2 minutes with elevated HTTP 499/503 responses.",
        "Procedure",
        "Run `ncctl waf set-mode --profile=under-attack --challenge=managed-js --ttl-min=30`, apply BGP Flowspec for >40 Gbps floods, and isolate /v2/auth/token.",
    ),
    (
        "runbooks/prometheus-cardinality.md",
        "Runbook: Prometheus High-Cardinality Explosion",
        "Symptoms",
        "TSDB head block >24 GiB, scrape >10s, and ERR_PROM_QUERY_MAX_SAMPLES timeouts.",
        "Remediation",
        "Check /api/v1/status/tsdb, apply metric_relabel_configs `action: labeldrop` on unbounded user_id/path labels, and reload via POST /-/reload.",
    ),
    (
        "security/internal-service-auth.md",
        "Security Policy: Internal Service mTLS + SPIFFE",
        "Requirements",
        "East-west RPC requires TLS 1.3 mTLS using short-lived X.509 SPIFFE SVIDs (`spiffe://prod.novacloud.internal/ns/<ns>/sa/<sa>`).",
        "Restrictions",
        "Static API keys and shared DB passwords are banned internally; Envoy enforces default-deny SPIFFE RBAC.",
    ),
    (
        "security/external-partner-oauth.md",
        "Security Policy: External Partner OAuth 2.1",
        "Grants & Lifetimes",
        "Requires OAuth 2.1 auth_code + PKCE (S256) or private_key_jwt. Access tokens expire in 15m (900s); refresh tokens rotate single-use over 14d.",
        "Scopes",
        "Maximum 5 granular scopes per token; wildcard (*) scopes are rejected.",
    ),
    (
        "security/secrets-management.md",
        "Security Policy: Zero-Plaintext Secrets Management",
        "Vault Injection",
        "Workloads fetch dynamic secrets from HashiCorp Vault via K8s ServiceAccount JWT into tmpfs (/vault/secrets); DB leases expire in <=12 hours.",
        "CI Enforcement",
        "gitleaks blocks any commit containing .env credentials or high-entropy keys.",
    ),
]

TXT_DOCS = {
    "api/error-code-catalog.txt": "CODE | HTTP | OWNER | ACTION\nERR_AUTH_4092 | 401 | Identity | ncctl auth jwks-flush\nERR_IDEMPOTENCY_PAYLOAD_MISMATCH | 422 | Gateway | Same x-idempotency-key with different body\nERR_RATE_V1_LIMIT | 429 | Gateway | v1 fixed window exceeded\nERR_RATE_V2_BUCKET_EMPTY | 429 | Gateway | v2 token bucket empty\nKAFKA_LAG_901 | 503 | Telemetry | Skip poison offsets in billing-aggregator-cg\nREDIS_OOM_503 | 503 | Cache | Unlink unbounded sess:cart:history:* keys\nDB_POOL_714 | 504 | Data | Check PgBouncer wait queue\nTLS_HANDSHAKE_882 | 502 | Mesh | Fix NTP clock skew (<500ms)\n",
    "runbooks/ncctl-cli-flags.txt": "NCCTL CLI REFERENCE v4.12.0\nGlobal: --env <dev|staging|prod>, --dry-run, --output <table|json>, --timeout-sec <int>\nDB: ncctl db failover --env=prod --cluster=<id> --candidate=<node> --fence-old-primary=true\nDB Staging: ncctl db promote --env=staging --cluster=<id> --skip-fencing (BLOCKED in prod)\nAuth: ncctl auth jwks-flush --cluster=<all|region> --force-refresh\nRedis: ncctl redis scan-delete --shard=<shard> --pattern=<glob> --batch-size=1000\nKafka: ncctl kafka skip-poison --group=<cg> --topic=<topic> --max-records=<int>\n",
    "api/env-variable-matrix.txt": "VARIABLE | DEV | STAGING | PROD\nNC_MAX_RETRY_BACKOFF_MS | 2000 | 5000 | 8000\nNC_CIRCUIT_BREAKER_THRESHOLD | 0.75 | 0.60 | 0.50\nNC_JWKS_PROMOTION_DELAY_MS | 60000 | 300000 | 1200000\nSPIRE_DEFAULT_SVID_TTL | 3600s | 3600s | 3600s\nDEFAULT_CART_HISTORY_TTL_SEC | 600 | 1800 | 3600\nREDIS_MEM_WARN_PCT | 85 | 80 | 78\nPGBOUNCER_QUERY_WAIT_TIMEOUT | 10.0 | 5.0 | 3.0\n",
}

PDF_DOCS = {
    "security/soc2-key-rotation-policy.pdf": [
        "SOC 2 Type II Key Rotation Policy (SEC-014)\n\n1. Schedule:\n- KMS Data Encryption Keys (DEKs): rotate every 90 days.\n- Master Key Encryption Keys (KEKs): rotate every 365 days.\n- JWT Signing Keys (JWKS): rotate every 30 days with 20m overlap.\n- SSH Bastion CA certs: max 4-hour validity.",
        "2. Emergency Revocation:\nRevoke compromised keys within 15 minutes via `ncctl kms emergency-rotate --key-arn=<arn> --reencrypt-active=true`.\n\n3. Audit Retention:\nStream all KMS API calls to immutable WORM S3 Object Lock buckets for 7 years (2,555 days).",
    ],
    "api/v2-gateway-sla.pdf": [
        "NovaCloud Gateway v2 SLA (Effective 2026-01-01)\n\n1. Availability Commitment:\nMonthly Uptime >= 99.99% (max 4m 23s unplanned downtime/month) across multi-region /v2/* clusters.\n\n2. Edge Latency SLO:\np50 <= 4 ms, p99 <= 12 ms excluding customer origin.",
        "3. Error Budget Burn Alerts:\nPage on-call if 2% of 30-day error budget burns in 1h (14.4x) or 5% in 6h (6x).\n\n4. Service Credits:\n99.90%-99.99%: 10% credit | 99.00%-99.90%: 25% credit | <99.00%: 50% credit.",
    ],
}


def main() -> None:
    if CORPUS.exists() and any(CORPUS.iterdir()):
        raise SystemExit("Corpus directory is populated. Choose an empty destination.")
    for rel, title, h1, b1, h2, b2 in MD_DOCS:
        p = CORPUS / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"# {title}\n\n## {h1}\n{b1}\n\n## {h2}\n{b2}\n", encoding="utf-8")
    for rel, text in TXT_DOCS.items():
        p = CORPUS / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    for rel, pages in PDF_DOCS.items():
        p = CORPUS / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        doc = fitz.open()
        for page_text in pages:
            page = doc.new_page()
            page.insert_textbox(fitz.Rect(50, 60, 545, 790), page_text, fontsize=11)
        doc.save(p)
        doc.close()
    print(f"Generated {len(MD_DOCS) + len(TXT_DOCS) + len(PDF_DOCS)} docs in {CORPUS}")


if __name__ == "__main__":
    main()
