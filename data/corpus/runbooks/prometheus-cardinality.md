# Runbook: Prometheus High-Cardinality Explosion

## Symptoms
TSDB head block >24 GiB, scrape >10s, and ERR_PROM_QUERY_MAX_SAMPLES timeouts.

## Remediation
Check /api/v1/status/tsdb, apply metric_relabel_configs `action: labeldrop` on unbounded user_id/path labels, and reload via POST /-/reload.
