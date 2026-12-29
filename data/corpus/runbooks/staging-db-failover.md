# Runbook: Staging PostgreSQL Failover

## Scope & Approval
Covers nc-stg-pg-* single-AZ async replicas (RTO 10m, RPO 30s). No VP/IC approval needed; notify #eng-staging-alerts.

## Procedure
Run `ncctl db promote --env=staging --cluster=nc-stg-pg-01 --skip-fencing`, verify Consul DNS, and run `ncctl smoke-test --env=staging --suite=db-rw`.
